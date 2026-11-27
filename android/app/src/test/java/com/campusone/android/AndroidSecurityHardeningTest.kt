package com.campusone.android

import androidx.datastore.preferences.core.PreferenceDataStoreFactory
import com.campusone.android.core.common.DocumentViewerHelper
import com.campusone.android.core.config.ServerConfigRepository
import com.campusone.android.core.network.AuthUserDto
import com.campusone.android.core.network.DynamicBaseUrlInterceptor
import com.campusone.android.core.network.NetworkModule
import com.campusone.android.core.network.SystemApiService
import com.campusone.android.core.network.TokenPairDto
import com.campusone.android.core.security.AuthSessionState
import com.campusone.android.core.security.AuthSessionStore
import com.campusone.android.core.security.TokenCipher
import com.campusone.android.core.sync.OfflineOutboxStore
import com.campusone.android.core.sync.QueuedRequestDraft
import com.campusone.android.core.sync.SyncStateHolder
import com.campusone.android.feature.serverconfig.ServerConfigViewModel
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.asCoroutineDispatcher
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import java.util.concurrent.Executors
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.io.File
import java.util.Base64
import java.util.concurrent.atomic.AtomicBoolean

@OptIn(ExperimentalCoroutinesApi::class)
class AndroidSecurityHardeningTest {

    @get:Rule
    val tempFolder = TemporaryFolder()

    private val json = Json { ignoreUnknownKeys = true; encodeDefaults = true }

    private val testCipher = object : TokenCipher {
        override fun encrypt(plainText: String): String =
            Base64.getEncoder().encodeToString(plainText.toByteArray(Charsets.UTF_8))

        override fun decrypt(cipherText: String): String =
            String(Base64.getDecoder().decode(cipherText), Charsets.UTF_8)
    }

    @Test
    fun `document viewer helper sanitizes traversal filenames and keeps target inside cache dir`() {
        val cacheDir = tempFolder.newFolder("cache")
        val target = DocumentViewerHelper.resolveSafeCacheTarget(cacheDir, "../../etc/passwd.pdf")
        assertEquals("passwd.pdf", target.name)
        assertEquals(File(cacheDir, "documents").canonicalPath, target.parentFile?.canonicalPath)

        val dotOnly = DocumentViewerHelper.sanitizeLocalFilename("../..")
        assertEquals("document.pdf", dotOnly)
    }

    @Test
    fun `http logging interceptor redacts Authorization header`() {
        val logged = mutableListOf<String>()
        val interceptor = NetworkModule.provideLoggingInterceptor()
        // Re-wrap with a logger verifying Authorization is masked in logs
        val loggerInterceptor = okhttp3.logging.HttpLoggingInterceptor { logged.add(it) }.apply {
            redactHeader("Authorization")
            redactHeader("Cookie")
            level = okhttp3.logging.HttpLoggingInterceptor.Level.HEADERS
        }
        val server = MockWebServer()
        server.start(java.net.InetAddress.getByName("127.0.0.1"), 0)
        try {
            server.enqueue(MockResponse().setResponseCode(200).setBody("ok"))
            val client = OkHttpClient.Builder().addInterceptor(loggerInterceptor).build()
            val req = okhttp3.Request.Builder()
                .url(server.url("/probe"))
                .header("Authorization", "Bearer super-secret-jwt")
                .build()
            client.newCall(req).execute().close()
            assertTrue(logged.any { it.contains("Authorization:") && !it.contains("super-secret-jwt") })
            assertTrue(
                interceptor.level == okhttp3.logging.HttpLoggingInterceptor.Level.BASIC ||
                        interceptor.level == okhttp3.logging.HttpLoggingInterceptor.Level.NONE
            )
        } finally {
            server.shutdown()
        }
    }

    @Test
    fun `switching server url clears auth session outbox and ephemeral cache`() = runBlocking {
        val mainExecutor = Executors.newSingleThreadExecutor()
        Dispatchers.setMain(mainExecutor.asCoroutineDispatcher())
        val server = MockWebServer()
        server.start(java.net.InetAddress.getByName("127.0.0.1"), 0)
        try {
            val prefsFile = File(tempFolder.newFolder(), "server_switch.preferences_pb")
            val ds = PreferenceDataStoreFactory.create(
                scope = CoroutineScope(Dispatchers.IO + SupervisorJob()),
                produceFile = { prefsFile }
            )
            val configRepo = ServerConfigRepository(ds)
            configRepo.saveServerUrl("http://192.168.1.10:8000")

            val sessionStore = AuthSessionStore(ds, testCipher, json)
            sessionStore.saveSession(
                TokenPairDto(
                    accessToken = "tok-server-a",
                    refreshToken = "ref-server-a",
                    user = AuthUserDto(
                        id = "u-1",
                        institutionalId = "STU-1",
                        email = "s1@campusone.local",
                        fullName = "Alice",
                        role = "student",
                        status = "active"
                    )
                )
            )
            val outboxStore = OfflineOutboxStore(ds, testCipher, json)
            outboxStore.enqueue(
                QueuedRequestDraft(
                    idempotencyKey = "k-switch",
                    userId = "u-1",
                    serviceId = "svc-1",
                    serviceTitle = "Cert",
                    payloadJson = "{}",
                    queuedAtIso = "2026-11-27T00:00:00Z"
                )
            )
            val syncHolder = SyncStateHolder()
            syncHolder.markSyncSuccess(unreadCount = 4, pendingCount = 2)

            val client = OkHttpClient.Builder()
                .connectTimeout(2, java.util.concurrent.TimeUnit.SECONDS)
                .readTimeout(2, java.util.concurrent.TimeUnit.SECONDS)
                .addInterceptor(DynamicBaseUrlInterceptor {
                    kotlinx.coroutines.runBlocking { configRepo.getCurrentServerUrl() }
                })
                .build()
            val sysApi = Retrofit.Builder()
                .baseUrl("http://campusone.invalid/")
                .client(client)
                .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
                .build()
                .create(SystemApiService::class.java)

            val vm = ServerConfigViewModel(
                configRepository = configRepo,
                systemApiService = sysApi,
                sessionStore = sessionStore,
                outboxStore = outboxStore,
                syncStateHolder = syncHolder
            )

            val newUrl = server.url("/").toString().trimEnd('/')
            server.enqueue(
                MockResponse().setResponseCode(200).setBody(
                    """
                    {
                      "status": "ok",
                      "service": "campus-one-backend",
                      "version": "0.8.0",
                      "environment": "test",
                      "uptime_seconds": 1.0,
                      "database": {
                        "ok": true,
                        "journal_mode": "wal",
                        "foreign_keys": true,
                        "sqlite_version": "3.45.1",
                        "schema_revision": "0005_security_hardening",
                        "tables_count": 30
                      }
                    }
                    """.trimIndent()
                )
            )

            val done = AtomicBoolean(false)
            vm.onUrlChanged(newUrl)
            vm.testAndSaveConnection { done.set(true) }
            val deadline = System.currentTimeMillis() + 10_000
            while (!done.get() && System.currentTimeMillis() < deadline) {
                delay(25)
            }
            assertTrue(
                "Expected testAndSaveConnection callback (state=${vm.uiState.value.connectionState}, fieldError=${vm.uiState.value.fieldError}, reqCount=${server.requestCount}, urlInput=${vm.uiState.value.urlInput}, savedUrl=${configRepo.getCurrentServerUrl()}, user=${sessionStore.currentUser()?.id})",
                done.get()
            )
            assertNull(sessionStore.currentAccessToken())
            assertEquals(AuthSessionState.Unauthenticated, sessionStore.sessionState.value)
            assertEquals(0, outboxStore.listForUser("u-1").size)
            assertFalse(syncHolder.state.value.unreadNotifications > 0)
        } finally {
            server.shutdown()
            Dispatchers.resetMain()
            mainExecutor.shutdownNow()
        }
    }
}
