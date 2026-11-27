package com.campusone.android

import com.campusone.android.core.network.AnnouncementCreateDto
import com.campusone.android.core.network.CampusApiService
import com.campusone.android.core.network.DynamicBaseUrlInterceptor
import com.campusone.android.core.network.LoginRequestDto
import com.campusone.android.core.network.MessageReplyCreateDto
import com.campusone.android.core.network.MessageThreadCreateDto
import com.campusone.android.core.network.RequestCreateDto
import com.campusone.android.core.network.RequestTransitionDto
import com.campusone.android.core.sync.SyncStateHolder
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory

class FullIntegrationWorkflowTest {

    private val json = Json { ignoreUnknownKeys = true; encodeDefaults = true }

    private fun buildApi(server: MockWebServer): CampusApiService {
        val url = server.url("/").toString().trimEnd('/')
        val client = OkHttpClient.Builder()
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
    fun `Scenario A and D and E plus scoped threaded messaging work end-to-end`() = runTest {
        val server = MockWebServer()
        server.start()
        try {
            val api = buildApi(server)
            val syncHolder = SyncStateHolder()

            // Scenario A: Student logs in and submits request
            server.enqueue(
                MockResponse().setResponseCode(200).setBody(
                    """
                    {
                      "access_token": "stu-jwt",
                      "refresh_token": "stu-ref",
                      "token_type": "bearer",
                      "expires_in": 900,
                      "user": {
                        "id": "stu-1",
                        "institutional_id": "STU-101",
                        "email": "stu101@campusone.local",
                        "full_name": "Alice Student",
                        "role": "student",
                        "status": "active"
                      }
                    }
                    """.trimIndent()
                )
            )
            val stuAuth = api.login(LoginRequestDto("STU-101", "Pass123!", "android-e2e-1"))
            assertEquals("student", stuAuth.user.role)

            server.enqueue(
                MockResponse().setResponseCode(201).setBody(
                    """
                    {
                      "id": "req-100",
                      "reference_code": "REQ-20261127-100001",
                      "service_id": "svc-1",
                      "service_code": "CERT-ENR",
                      "service_title": "Certificate of Enrollment",
                      "student_id": "stu-1",
                      "student_name": "Alice Student",
                      "student_institutional_id": "STU-101",
                      "status": "submitted",
                      "priority": "high",
                      "payload": {"reason": "Visa"},
                      "submitted_at": "2026-11-27T11:00:00Z",
                      "updated_at": "2026-11-27T11:00:00Z",
                      "history": [],
                      "documents": []
                    }
                    """.trimIndent()
                )
            )
            val created = api.createRequest(
                RequestCreateDto(
                    serviceId = "svc-1",
                    priority = "high",
                    payload = buildJsonObject { put("reason", "Visa") }
                ),
                idempotencyKey = "idem-scen-a-1"
            )
            assertEquals("submitted", created.status)

            // Scoped Messaging: Contacts -> Create Thread -> List -> Reply -> Mark Read
            server.enqueue(
                MockResponse().setResponseCode(200).setBody(
                    """
                    [
                      {
                        "id": "adm-1",
                        "institutional_id": "ADM-001",
                        "full_name": "Registrar Admin",
                        "role": "admin",
                        "email": "admin@campusone.local"
                      }
                    ]
                    """.trimIndent()
                )
            )
            val contacts = api.listMessageContacts()
            assertEquals(1, contacts.size)
            assertEquals("admin", contacts[0].role)

            server.enqueue(
                MockResponse().setResponseCode(201).setBody(
                    """
                    {
                      "thread_id": "thr-1",
                      "request_id": "req-100",
                      "request_reference_code": "REQ-20261127-100001",
                      "counterpart_id": "adm-1",
                      "counterpart_name": "Registrar Admin",
                      "counterpart_role": "admin",
                      "messages": [
                        {
                          "id": "msg-1",
                          "thread_id": "thr-1",
                          "request_id": "req-100",
                          "sender_id": "stu-1",
                          "sender_name": "Alice Student",
                          "sender_role": "student",
                          "recipient_id": "adm-1",
                          "recipient_name": "Registrar Admin",
                          "recipient_role": "admin",
                          "body": "Please confirm processing timeline.",
                          "created_at": "2026-11-27T11:01:00Z",
                          "read_at": null
                        }
                      ]
                    }
                    """.trimIndent()
                )
            )
            val thread = api.createMessageThread(
                MessageThreadCreateDto(recipientId = "adm-1", body = "Please confirm processing timeline.", requestId = "req-100")
            )
            assertEquals("thr-1", thread.threadId)
            assertEquals(1, thread.messages.size)

            server.enqueue(
                MockResponse().setResponseCode(200).setBody(
                    """
                    [
                      {
                        "thread_id": "thr-1",
                        "request_id": "req-100",
                        "request_reference_code": "REQ-20261127-100001",
                        "counterpart_id": "adm-1",
                        "counterpart_name": "Registrar Admin",
                        "counterpart_role": "admin",
                        "last_message_body": "Approved and issued.",
                        "last_message_at": "2026-11-27T11:02:00Z",
                        "unread_count": 1,
                        "message_count": 2
                      }
                    ]
                    """.trimIndent()
                )
            )
            val threads = api.listMessageThreads()
            assertEquals(1, threads[0].unreadCount)

            server.enqueue(
                MockResponse().setResponseCode(201).setBody(
                    """
                    {
                      "id": "msg-2",
                      "thread_id": "thr-1",
                      "request_id": "req-100",
                      "sender_id": "stu-1",
                      "sender_name": "Alice Student",
                      "sender_role": "student",
                      "recipient_id": "adm-1",
                      "recipient_name": "Registrar Admin",
                      "recipient_role": "admin",
                      "body": "Thank you!",
                      "created_at": "2026-11-27T11:03:00Z",
                      "read_at": null
                    }
                    """.trimIndent()
                )
            )
            val reply = api.replyMessageThread("thr-1", MessageReplyCreateDto("Thank you!"))
            assertEquals("Thank you!", reply.body)

            server.enqueue(
                MockResponse().setResponseCode(200).setBody(
                    """{"thread_id": "thr-1", "marked_count": 1}"""
                )
            )
            val readResp = api.markMessageThreadRead("thr-1")
            assertEquals(1, readResp.markedCount)

            // Scenario D: Student sync status -> notifications -> PDF download
            server.enqueue(
                MockResponse().setResponseCode(200).setBody(
                    """
                    {
                      "server_time": "2026-11-27T11:04:00Z",
                      "unread_notifications": 2,
                      "unread_messages": 1,
                      "latest_notification_at": "2026-11-27T11:04:00Z",
                      "latest_message_at": "2026-11-27T11:02:00Z",
                      "latest_request_updated_at": "2026-11-27T11:02:00Z",
                      "pending_requests_count": 0,
                      "schema_revision": "0005_security_hardening"
                    }
                    """.trimIndent()
                )
            )
            val sync = api.getSyncStatus()
            syncHolder.markSyncSuccess(
                unreadCount = sync.unreadNotifications,
                pendingCount = sync.pendingRequestsCount,
                unreadMessages = sync.unreadMessages,
                latestRequestUpdatedAt = sync.latestRequestUpdatedAt,
                latestNotificationAt = sync.latestNotificationAt,
                latestMessageAt = sync.latestMessageAt
            )
            assertEquals(1, syncHolder.state.value.unreadMessages)
            assertEquals("2026-11-27T11:02:00Z", syncHolder.state.value.latestRequestUpdatedAt)

            server.enqueue(
                MockResponse().setResponseCode(200).setBody("%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF")
            )
            val dl = api.downloadDocument("doc-official-1")
            assertTrue(dl.isSuccessful)
            val bytes = dl.body()!!.bytes()
            assertTrue(String(bytes).startsWith("%PDF-"))

            // Scenario E: Teacher endorses scoped request & posts course announcement
            server.enqueue(
                MockResponse().setResponseCode(200).setBody(
                    """
                    {
                      "id": "req-100",
                      "reference_code": "REQ-20261127-100001",
                      "service_id": "svc-1",
                      "service_code": "CERT-ENR",
                      "service_title": "Certificate of Enrollment",
                      "student_id": "stu-1",
                      "student_name": "Alice Student",
                      "student_institutional_id": "STU-101",
                      "status": "in_review",
                      "priority": "high",
                      "payload": {"reason": "Visa"},
                      "submitted_at": "2026-11-27T11:00:00Z",
                      "updated_at": "2026-11-27T11:05:00Z",
                      "history": [],
                      "documents": []
                    }
                    """.trimIndent()
                )
            )
            val endorsed = api.transitionRequest("req-100", RequestTransitionDto("in_review", "Course attendance verified"))
            assertEquals("in_review", endorsed.status)

            server.enqueue(
                MockResponse().setResponseCode(201).setBody(
                    """
                    {
                      "id": "ann-1",
                      "author_id": "tch-1",
                      "author_name": "Prof. Ada",
                      "scope_type": "course",
                      "scope_target_id": "crs-1",
                      "title": "Lab Schedule Updated",
                      "body": "Friday lab moves to Room 204.",
                      "is_pinned": false,
                      "is_read": false,
                      "published_at": "2026-11-27T11:06:00Z"
                    }
                    """.trimIndent()
                )
            )
            val ann = api.createAnnouncement(
                AnnouncementCreateDto(
                    scopeType = "course",
                    scopeTargetId = "crs-1",
                    title = "Lab Schedule Updated",
                    body = "Friday lab moves to Room 204."
                )
            )
            assertEquals("course", ann.scopeType)
        } finally {
            server.shutdown()
        }
    }
}
