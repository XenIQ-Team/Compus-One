package com.campusone.android

import com.campusone.android.core.network.ClientHeadersInterceptor
import com.campusone.android.core.network.DynamicBaseUrlInterceptor
import com.campusone.android.core.network.ServerNotConfiguredException
import com.campusone.android.core.network.SystemApiService
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory

class DynamicBaseUrlInterceptorTest {

    private val json = Json { ignoreUnknownKeys = true }

    @Test
    fun `unconfigured server throws ServerNotConfiguredException`() = runTest {
        val client = OkHttpClient.Builder()
            .addInterceptor(DynamicBaseUrlInterceptor { "" })
            .build()
        val api = Retrofit.Builder()
            .baseUrl("http://campusone.invalid/")
            .client(client)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()
            .create(SystemApiService::class.java)

        val failure = runCatching { api.getHealth() }.exceptionOrNull()
        assertTrue(failure is ServerNotConfiguredException)
    }

    @Test
    fun `rewrites base url dynamically and attaches android headers`() = runTest {
        val server = MockWebServer()
        server.start()
        try {
            server.enqueue(
                MockResponse()
                    .setResponseCode(200)
                    .setBody(
                        """
                        {
                          "status": "ok",
                          "service": "campus-one-backend",
                          "version": "0.1.0",
                          "environment": "test",
                          "uptime_seconds": 1.2,
                          "database": {
                            "ok": true,
                            "journal_mode": "wal",
                            "foreign_keys": true,
                            "sqlite_version": "3.45.1",
                            "schema_revision": "0001_initial_schema",
                            "tables_count": 28
                          }
                        }
                        """.trimIndent()
                    )
            )
            val dynamicUrl = server.url("/").toString().trimEnd('/')
            val client = OkHttpClient.Builder()
                .addInterceptor(DynamicBaseUrlInterceptor { dynamicUrl })
                .addInterceptor(ClientHeadersInterceptor("0.1.0") { "device-uuid-123" })
                .build()
            val api = Retrofit.Builder()
                .baseUrl("http://campusone.invalid/")
                .client(client)
                .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
                .build()
                .create(SystemApiService::class.java)

            val health = api.getHealth()
            assertEquals("ok", health.status)
            assertEquals("wal", health.database.journalMode)

            val recorded = server.takeRequest()
            assertEquals("/api/v1/system/health", recorded.path)
            assertEquals("android", recorded.getHeader("X-Client-Platform"))
            assertEquals("0.1.0", recorded.getHeader("X-Client-Version"))
            assertEquals("device-uuid-123", recorded.getHeader("X-Device-Id"))
        } finally {
            server.shutdown()
        }
    }
}
