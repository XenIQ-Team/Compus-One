package com.campusone.android

import androidx.datastore.preferences.core.PreferenceDataStoreFactory
import com.campusone.android.core.network.AuthTokenInterceptor
import com.campusone.android.core.network.AuthUserDto
import com.campusone.android.core.network.CampusApiService
import com.campusone.android.core.network.DynamicBaseUrlInterceptor
import com.campusone.android.core.network.TokenPairDto
import com.campusone.android.core.network.TokenRefreshAuthenticator
import com.campusone.android.core.security.AuthSessionState
import com.campusone.android.core.security.AuthSessionStore
import com.campusone.android.core.security.TokenCipher
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.io.File

class AuthInterceptorAndRefreshTest {

    @get:Rule
    val tempFolder = TemporaryFolder()

    private val json = Json { ignoreUnknownKeys = true; encodeDefaults = true }

    private val plainTestCipher = object : TokenCipher {
        override fun encrypt(plainText: String): String = "enc:$plainText"
        override fun decrypt(cipherText: String): String = cipherText.removePrefix("enc:")
    }

    @Test
    fun `attaches bearer token and automatically refreshes on 401`() = runTest {
        val server = MockWebServer()
        server.start()
        try {
            val baseUrl = server.url("/").toString().trimEnd('/')
            val ds = PreferenceDataStoreFactory.create { File(tempFolder.root, "prefs1.preferences_pb") }
            val store = AuthSessionStore(ds, plainTestCipher, json)
            store.saveSession(
                TokenPairDto(
                    accessToken = "old-access",
                    refreshToken = "old-refresh",
                    user = AuthUserDto(
                        id = "u1",
                        institutionalId = "STU-101",
                        email = "s1@campusone.local",
                        fullName = "Alice Student",
                        role = "student",
                        status = "active"
                    )
                )
            )

            // 1. First /profile call returns 401
            server.enqueue(MockResponse().setResponseCode(401).setBody("""{"error":{"code":"TOKEN_EXPIRED","message":"Expired"}}"""))
            // 2. Refresh call returns rotated tokens
            server.enqueue(
                MockResponse().setResponseCode(200).setBody(
                    """
                    {
                      "access_token": "new-access",
                      "refresh_token": "new-refresh",
                      "token_type": "bearer",
                      "expires_in": 900,
                      "user": {
                        "id": "u1",
                        "institutional_id": "STU-101",
                        "email": "s1@campusone.local",
                        "full_name": "Alice Student",
                        "role": "student",
                        "status": "active"
                      }
                    }
                    """.trimIndent()
                )
            )
            // 3. Retried /profile succeeds
            server.enqueue(
                MockResponse().setResponseCode(200).setBody(
                    """
                    {
                      "id": "u1",
                      "institutional_id": "STU-101",
                      "email": "s1@campusone.local",
                      "full_name": "Alice Student",
                      "role": "student",
                      "status": "active"
                    }
                    """.trimIndent()
                )
            )

            val refreshClient = OkHttpClient.Builder()
                .addInterceptor(DynamicBaseUrlInterceptor { baseUrl })
                .build()
            val okHttp = OkHttpClient.Builder()
                .addInterceptor(DynamicBaseUrlInterceptor { baseUrl })
                .addInterceptor(AuthTokenInterceptor(store))
                .authenticator(TokenRefreshAuthenticator(store, refreshClient, json))
                .build()
            val api = Retrofit.Builder()
                .baseUrl("http://campusone.invalid/")
                .client(okHttp)
                .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
                .build()
                .create(CampusApiService::class.java)

            val profile = api.getProfile()
            assertEquals("STU-101", profile.institutionalId)
            assertEquals("new-access", store.currentAccessToken())
            assertEquals("new-refresh", store.currentRefreshToken())

            val firstReq = server.takeRequest()
            val refreshReq = server.takeRequest()
            val retryReq = server.takeRequest()
            assertEquals("Bearer old-access", firstReq.getHeader("Authorization"))
            assertEquals("/api/v1/auth/refresh", refreshReq.path)
            assertEquals("Bearer new-access", retryReq.getHeader("Authorization"))
        } finally {
            server.shutdown()
        }
    }

    @Test
    fun `failed refresh clears session to unauthenticated`() = runTest {
        val server = MockWebServer()
        server.start()
        try {
            val baseUrl = server.url("/").toString().trimEnd('/')
            val ds = PreferenceDataStoreFactory.create { File(tempFolder.root, "prefs2.preferences_pb") }
            val store = AuthSessionStore(ds, plainTestCipher, json)
            store.saveSession(
                TokenPairDto(
                    accessToken = "old-access",
                    refreshToken = "revoked-refresh",
                    user = AuthUserDto(
                        id = "u1",
                        institutionalId = "STU-101",
                        email = "s1@campusone.local",
                        fullName = "Alice",
                        role = "student",
                        status = "active"
                    )
                )
            )

            server.enqueue(MockResponse().setResponseCode(401).setBody("""{"error":{"code":"UNAUTHORIZED","message":"Expired"}}"""))
            server.enqueue(MockResponse().setResponseCode(401).setBody("""{"error":{"code":"REFRESH_TOKEN_REUSED","message":"Revoked"}}"""))

            val refreshClient = OkHttpClient.Builder()
                .addInterceptor(DynamicBaseUrlInterceptor { baseUrl })
                .build()
            val okHttp = OkHttpClient.Builder()
                .addInterceptor(DynamicBaseUrlInterceptor { baseUrl })
                .addInterceptor(AuthTokenInterceptor(store))
                .authenticator(TokenRefreshAuthenticator(store, refreshClient, json))
                .build()
            val api = Retrofit.Builder()
                .baseUrl("http://campusone.invalid/")
                .client(okHttp)
                .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
                .build()
                .create(CampusApiService::class.java)

            val result = runCatching { api.getProfile() }
            assertTrue(result.isFailure)
            assertTrue(store.sessionState.value is AuthSessionState.Unauthenticated)
        } finally {
            server.shutdown()
        }
    }
}
