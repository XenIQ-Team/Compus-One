package com.campusone.android

import androidx.datastore.preferences.core.PreferenceDataStoreFactory
import com.campusone.android.core.config.ServerConfigRepository
import com.campusone.android.core.network.AuthTokenInterceptor
import com.campusone.android.core.network.CampusApiService
import com.campusone.android.core.network.SystemApiService
import com.campusone.android.core.security.AuthSessionState
import com.campusone.android.core.security.AuthSessionStore
import com.campusone.android.core.security.TokenCipher
import com.campusone.android.feature.auth.AuthViewModel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.io.File

@OptIn(ExperimentalCoroutinesApi::class)
class AuthDemoLoginTest {

    @get:Rule
    val tempFolder = TemporaryFolder()

    private val testDispatcher = UnconfinedTestDispatcher()
    private val json = Json { ignoreUnknownKeys = true; encodeDefaults = true }

    private val plainTestCipher = object : TokenCipher {
        override fun encrypt(plainText: String): String = "enc:$plainText"
        override fun decrypt(cipherText: String): String = cipherText.removePrefix("enc:")
    }

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
    }

    private suspend fun buildHarness(
        server: MockWebServer,
        storeName: String
    ): Triple<AuthViewModel, AuthSessionStore, MutableStateFlow<Boolean>> {
        val baseUrl = server.url("/").toString().trimEnd('/')
        val cfgStore = PreferenceDataStoreFactory.create { File(tempFolder.root, "${storeName}_cfg.preferences_pb") }
        val authStorePrefs = PreferenceDataStoreFactory.create { File(tempFolder.root, "${storeName}_auth.preferences_pb") }
        val cfgRepo = ServerConfigRepository(cfgStore).apply { saveServerUrl(baseUrl) }
        val sessionStore = AuthSessionStore(authStorePrefs, plainTestCipher, json)

        val okHttp = OkHttpClient.Builder()
            .addInterceptor(AuthTokenInterceptor(sessionStore))
            .build()
        val retrofit = Retrofit.Builder()
            .baseUrl("$baseUrl/")
            .client(okHttp)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()

        val sysApi = retrofit.create(SystemApiService::class.java)
        val appApi = retrofit.create(CampusApiService::class.java)
        val onlineFlow = MutableStateFlow(true)
        val vm = AuthViewModel(
            configRepository = cfgRepo,
            systemApiService = sysApi,
            campusApiService = appApi,
            sessionStore = sessionStore,
            isNetworkOnline = onlineFlow,
            autoRefreshOnInit = false
        )
        return Triple(vm, sessionStore, onlineFlow)
    }

    private fun healthJson(env: String): String = """
        {
          "status": "ok",
          "service": "campus-one-backend",
          "version": "1.0.0",
          "environment": "$env",
          "uptime_seconds": 1.2,
          "database": {
            "ok": true,
            "journal_mode": "wal",
            "foreign_keys": true,
            "sqlite_version": "3.45.1",
            "schema_revision": "0005_security_hardening",
            "tables_count": 58
          }
        }
    """.trimIndent()

    private fun studentTokenJson(instId: String = "STU-DEMO-01", fullName: String = "Amina Khelifi"): String = """
        {
          "access_token": "demo-acc-$instId",
          "refresh_token": "demo-ref-$instId",
          "token_type": "bearer",
          "expires_in": 900,
          "user": {
            "id": "u-demo-stu-1",
            "institutional_id": "$instId",
            "email": "amina.khelifi@northbridge-demo.edu",
            "full_name": "$fullName",
            "role": "student",
            "status": "active"
          }
        }
    """.trimIndent()

    private suspend fun awaitCondition(timeoutMs: Long = 5000, pred: () -> Boolean) {
        val deadline = System.currentTimeMillis() + timeoutMs
        while (!pred()) {
            if (System.currentTimeMillis() > deadline) break
            delay(15)
        }
    }

    @Test
    fun `demoLoginAuthenticatesStudentWhenDemoEnvironmentVerifiedAndLogoutWorks`() = runBlocking {
        val server = MockWebServer()
        server.start()
        try {
            val (vm, sessionStore, _) = buildHarness(server, "demo_ok")

            // 1. Probe detects isolated demo environment
            server.enqueue(MockResponse().setResponseCode(200).setBody(healthJson("demo")))
            vm.refreshServerStatus()
            awaitCondition { vm.loginState.value.isDemoEnvironment }
            assertTrue(vm.loginState.value.isDemoEnvironment)
            assertFalse(vm.loginState.value.isProductionEnvironment)

            // 2. Demo Login live-verifies /health, then calls real /auth/login and /auth/heartbeat
            server.enqueue(MockResponse().setResponseCode(200).setBody(healthJson("demo")))
            server.enqueue(MockResponse().setResponseCode(200).setBody(studentTokenJson()))
            server.enqueue(MockResponse().setResponseCode(200).setBody("""{"message":"Heartbeat recorded."}"""))

            vm.submitDemoStudentLogin()
            awaitCondition {
                sessionStore.sessionState.value is AuthSessionState.Authenticated && !vm.loginState.value.isSubmitting
            }

            val authState = sessionStore.sessionState.value as? AuthSessionState.Authenticated
            assertNotNull(authState)
            assertEquals("STU-DEMO-01", authState!!.user.institutionalId)
            assertEquals("student", authState.user.role)
            assertFalse(vm.loginState.value.isSubmitting)
            assertNull(vm.loginState.value.submitError)

            // Verify real /auth/login payload sent STU-DEMO-01 + DemoStudent!2026
            server.takeRequest() // initial health
            server.takeRequest() // pre-login verified health
            val loginReq = server.takeRequest()
            assertTrue(loginReq.path!!.endsWith("/api/v1/auth/login"))
            val loginBody = loginReq.body.readUtf8()
            assertTrue(loginBody.contains("\"identifier\":\"STU-DEMO-01\""))
            assertTrue(loginBody.contains("\"password\":\"DemoStudent!2026\""))

            // 3. Normal logout clears encrypted session
            sessionStore.clearSession()
            assertTrue(sessionStore.sessionState.value is AuthSessionState.Unauthenticated)
        } finally {
            server.shutdown()
        }
    }

    @Test
    fun `demoLoginBlockedOnProductionBackendWithoutSendingLoginRequest`() = runBlocking {
        val server = MockWebServer()
        server.start()
        try {
            val (vm, sessionStore, _) = buildHarness(server, "prod_blocked")

            // Probe reports production
            server.enqueue(MockResponse().setResponseCode(200).setBody(healthJson("production")))
            vm.refreshServerStatus()
            awaitCondition { vm.loginState.value.isProductionEnvironment }
            assertTrue(vm.loginState.value.isProductionEnvironment)
            assertFalse(vm.loginState.value.isDemoEnvironment)

            // Even if invoked directly, submitDemoStudentLogin verifies /health and refuses before /auth/login
            server.enqueue(MockResponse().setResponseCode(200).setBody(healthJson("production")))
            vm.submitDemoStudentLogin()
            awaitCondition { !vm.loginState.value.isSubmitting && vm.loginState.value.submitError != null }

            assertFalse(vm.loginState.value.isSubmitting)
            assertTrue(vm.loginState.value.submitError.orEmpty().contains("production", ignoreCase = true))
            assertFalse(sessionStore.sessionState.value is AuthSessionState.Authenticated)
            assertEquals(2, server.requestCount) // Only the two /health requests, ZERO /auth/login calls
        } finally {
            server.shutdown()
        }
    }

    @Test
    fun `demoLoginFailsGracefullyWhenBackendUnavailableAndNormalLoginRemainsFunctional`() = runBlocking {
        val server = MockWebServer()
        server.start()
        try {
            val (vm, sessionStore, _) = buildHarness(server, "offline_and_normal")

            // Backend unavailable (503) -> Demo Login blocked with useful error
            server.enqueue(MockResponse().setResponseCode(503).setBody("""{"detail":"Service unavailable"}"""))
            vm.submitDemoStudentLogin()
            awaitCondition { !vm.loginState.value.isSubmitting && vm.loginState.value.submitError != null }

            assertFalse(vm.loginState.value.isSubmitting)
            assertTrue(vm.loginState.value.submitError.orEmpty().contains("Demo Login unavailable"))
            assertFalse(sessionStore.sessionState.value is AuthSessionState.Authenticated)
            assertEquals(1, server.requestCount)

            // Regular username/password login remains completely functional
            vm.onIdentifierChanged("STU-101")
            vm.onPasswordChanged("NormalSecret!2026")
            server.enqueue(MockResponse().setResponseCode(200).setBody(studentTokenJson("STU-101", "Alice Normal")))
            server.enqueue(MockResponse().setResponseCode(200).setBody("""{"message":"Heartbeat recorded."}"""))

            vm.submitLogin()
            awaitCondition {
                sessionStore.sessionState.value is AuthSessionState.Authenticated && !vm.loginState.value.isSubmitting
            }
            val authState = sessionStore.sessionState.value as? AuthSessionState.Authenticated
            assertNotNull(authState)
            assertEquals("STU-101", authState!!.user.institutionalId)
        } finally {
            server.shutdown()
        }
    }
}
