package com.campusone.android

import androidx.datastore.preferences.core.PreferenceDataStoreFactory
import com.campusone.android.core.network.CampusApiService
import com.campusone.android.core.network.DynamicBaseUrlInterceptor
import com.campusone.android.core.network.LanDiscoveryClient
import com.campusone.android.core.network.RequestCreateDto
import com.campusone.android.core.network.TransientRetryInterceptor
import com.campusone.android.core.security.TokenCipher
import com.campusone.android.core.sync.OfflineOutboxStore
import com.campusone.android.core.sync.QueuedRequestDraft
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import retrofit2.HttpException
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.io.File
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.util.Base64
import java.util.concurrent.atomic.AtomicBoolean

class OfflineSyncAndRetryTest {

    private class DeterministicTestCipher : TokenCipher {
        override fun encrypt(plainText: String): String {
            val bytes = plainText.toByteArray(Charsets.UTF_8).map { (it.toInt() xor 0x5A).toByte() }.toByteArray()
            return Base64.getEncoder().encodeToString(bytes)
        }

        override fun decrypt(cipherText: String): String {
            val bytes = Base64.getDecoder().decode(cipherText).map { (it.toInt() xor 0x5A).toByte() }.toByteArray()
            return String(bytes, Charsets.UTF_8)
        }
    }

    @get:Rule
    val tmpFolder = TemporaryFolder()

    private val json = Json { ignoreUnknownKeys = true; encodeDefaults = true }

    private fun buildApiWithRetry(server: MockWebServer): CampusApiService {
        val url = server.url("/").toString().trimEnd('/')
        val client = OkHttpClient.Builder()
            .addInterceptor(TransientRetryInterceptor(longArrayOf(10L, 20L)))
            .addInterceptor(DynamicBaseUrlInterceptor { url })
            .build()
        return Retrofit.Builder()
            .baseUrl("http://campusone.invalid/")
            .client(client)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()
            .create(CampusApiService::class.java)
    }

    @Test
    fun `retries safe GET and Idempotency-Key POST on 503, never retries unkeyed POST`() = runTest {
        val server = MockWebServer()
        server.start()
        try {
            val api = buildApiWithRetry(server)

            // 1. Safe GET recovers after two transient 503 responses
            server.enqueue(MockResponse().setResponseCode(503))
            server.enqueue(MockResponse().setResponseCode(503))
            server.enqueue(
                MockResponse().setResponseCode(200).setBody(
                    """
                    {
                      "server_time": "2026-11-27T02:00:00Z",
                      "unread_notifications": 3,
                      "pending_requests_count": 2,
                      "schema_revision": "0004_sync_idempotency"
                    }
                    """.trimIndent()
                )
            )
            val sync = api.getSyncStatus()
            assertEquals(3, sync.unreadNotifications)
            assertEquals(2, sync.pendingRequestsCount)
            assertEquals(3, server.requestCount)

            // 2. Idempotent POST recovers on 503 and preserves Idempotency-Key header
            server.enqueue(MockResponse().setResponseCode(503))
            server.enqueue(
                MockResponse().setResponseCode(201).setBody(
                    """
                    {
                      "id": "req-9",
                      "reference_code": "REQ-20261127-999999",
                      "service_id": "svc-1",
                      "student_id": "u1",
                      "status": "submitted",
                      "priority": "normal",
                      "submitted_at": "2026-11-27T02:00:00Z",
                      "updated_at": "2026-11-27T02:00:00Z",
                      "history": [],
                      "documents": []
                    }
                    """.trimIndent()
                )
            )
            val created = api.createRequest(
                request = RequestCreateDto(serviceId = "svc-1", payload = buildJsonObject { put("reason", "Visa") }),
                idempotencyKey = "idem-123"
            )
            assertEquals("req-9", created.id)
            repeat(3) { server.takeRequest() } // drain GETs
            val post1 = server.takeRequest()
            val post2 = server.takeRequest()
            assertEquals("idem-123", post1.getHeader("Idempotency-Key"))
            assertEquals("idem-123", post2.getHeader("Idempotency-Key"))

            // 3. Non-idempotent POST (no Idempotency-Key) does NOT retry on 503
            server.enqueue(MockResponse().setResponseCode(503))
            var failed503 = false
            try {
                api.createRequest(
                    request = RequestCreateDto(serviceId = "svc-1", payload = buildJsonObject { put("reason", "No key") }),
                    idempotencyKey = null
                )
            } catch (e: HttpException) {
                failed503 = e.code() == 503
            }
            assertTrue(failed503)
        } finally {
            server.shutdown()
        }
    }

    @Test
    fun `offline outbox queues safely, prevents duplicate enqueue, flushes with key, and clears on logout`() = runTest {
        val server = MockWebServer()
        server.start()
        try {
            val api = buildApiWithRetry(server)
            val storeFile = File(tmpFolder.newFolder(), "test_outbox.preferences_pb")
            val ds = PreferenceDataStoreFactory.create(
                scope = CoroutineScope(Dispatchers.IO + SupervisorJob()),
                produceFile = { storeFile }
            )
            val outbox = OfflineOutboxStore(ds, DeterministicTestCipher(), json)

            val draft = QueuedRequestDraft(
                idempotencyKey = "draft-key-01",
                userId = "stu-1",
                serviceId = "svc-1",
                serviceTitle = "Enrollment Certificate",
                priority = "normal",
                payloadJson = """{"reason":"Housing"}""",
                queuedAtIso = "2026-11-27T02:00:00Z"
            )
            outbox.enqueue(draft)
            outbox.enqueue(draft) // duplicate key ignored
            assertEquals(1, outbox.listForUser("stu-1").size)
            assertEquals(0, outbox.listForUser("stu-2").size)
            assertFalse("Outbox should be encrypted at rest", storeFile.readText().contains("Housing"))

            server.enqueue(
                MockResponse().setResponseCode(201).setBody(
                    """
                    {
                      "id": "req-synced",
                      "reference_code": "REQ-20261127-SYNC01",
                      "service_id": "svc-1",
                      "student_id": "stu-1",
                      "status": "submitted",
                      "priority": "normal",
                      "submitted_at": "2026-11-27T02:01:00Z",
                      "updated_at": "2026-11-27T02:01:00Z",
                      "history": [],
                      "documents": []
                    }
                    """.trimIndent()
                )
            )
            val flushRes = outbox.flushPending("stu-1", api)
            assertEquals(1, flushRes.syncedCount)
            assertEquals(0, flushRes.remainingCount)
            assertEquals("draft-key-01", server.takeRequest().getHeader("Idempotency-Key"))

            // Queue another draft and verify clearForUser removes it cleanly on logout
            outbox.enqueue(draft.copy(idempotencyKey = "draft-key-02"))
            outbox.clearForUser("stu-1")
            assertEquals(0, outbox.listForUser("stu-1").size)
        } finally {
            server.shutdown()
        }
    }

    @Test
    fun `lan discovery client parses UDP responder packet on loopback`() = runTest {
        val responderSocket = DatagramSocket(0, InetAddress.getByName("127.0.0.1"))
        responderSocket.soTimeout = 2000
        val running = AtomicBoolean(true)
        val serverThread = Thread {
            val buf = ByteArray(1024)
            while (running.get()) {
                val pkt = DatagramPacket(buf, buf.size)
                try {
                    responderSocket.receive(pkt)
                    val reply = """{"product":"CAMPUS ONE","version":"0.7.0","api_port":8000,"institution_name":"Test Univ","lan_urls":["http://127.0.0.1:8000"]}"""
                        .toByteArray(Charsets.UTF_8)
                    responderSocket.send(DatagramPacket(reply, reply.size, pkt.address, pkt.port))
                } catch (_: Exception) {
                    break
                }
            }
        }
        serverThread.start()
        try {
            val servers = LanDiscoveryClient.discover(
                port = responderSocket.localPort,
                timeoutMs = 1000,
                targetHost = "127.0.0.1"
            )
            assertEquals(1, servers.size)
            assertEquals("Test Univ", servers[0].institutionName)
            assertEquals("http://127.0.0.1:8000", servers[0].primaryUrl)
        } finally {
            running.set(false)
            responderSocket.close()
            serverThread.join(1000)
        }
    }
}
