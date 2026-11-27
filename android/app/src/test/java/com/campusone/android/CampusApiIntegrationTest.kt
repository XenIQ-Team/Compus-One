package com.campusone.android

import com.campusone.android.core.network.CampusApiService
import com.campusone.android.core.network.DynamicBaseUrlInterceptor
import com.campusone.android.core.network.LoginRequestDto
import com.campusone.android.core.network.RequestCancelDto
import com.campusone.android.core.network.RequestCreateDto
import com.campusone.android.core.network.RequestResubmitDto
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory

class CampusApiIntegrationTest {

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
    fun `parses dashboard, services schema, request creation, multipart upload, resubmit and notifications`() = runTest {
        val server = MockWebServer()
        server.start()
        try {
            val api = buildApi(server)

            // 1. Login
            server.enqueue(
                MockResponse().setResponseCode(200).setBody(
                    """
                    {
                      "access_token": "jwt-1",
                      "refresh_token": "ref-1",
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
            val login = api.login(LoginRequestDto("STU-101", "Pass123!", "dev-1"))
            assertEquals("student", login.user.role)

            // 2. Dashboard
            server.enqueue(
                MockResponse().setResponseCode(200).setBody(
                    """
                    {
                      "role": "student",
                      "students_total": 1,
                      "teachers_total": 0,
                      "admins_total": 0,
                      "courses_total": 3,
                      "pending_requests": 1,
                      "processed_requests": 2,
                      "total_requests": 3,
                      "unread_notifications": 4,
                      "online_clients": 0,
                      "requests_by_status": {"submitted": 1, "issued": 2},
                      "recent_activity": []
                    }
                    """.trimIndent()
                )
            )
            val dash = api.getDashboard()
            assertEquals(3, dash.coursesTotal)
            assertEquals(4, dash.unreadNotifications)

            // 3. Services with form_schema
            server.enqueue(
                MockResponse().setResponseCode(200).setBody(
                    """
                    [
                      {
                        "id": "svc-1",
                        "code": "CERT-ENR",
                        "title": "Certificate of Enrollment",
                        "category": "Certificates",
                        "description": "Official enrollment confirmation.",
                        "template_id": "tpl-1",
                        "template_title": "Enrollment Cert",
                        "form_schema": {"fields": ["reason"]},
                        "requires_teacher_endorsement": false,
                        "sla_hours": 48,
                        "is_active": true
                      }
                    ]
                    """.trimIndent()
                )
            )
            val svcs = api.listServices(activeOnly = true)
            assertEquals(1, svcs.size)
            assertTrue(svcs[0].formSchema.containsKey("fields"))

            // 4. Create request + upload multipart attachment + resubmit
            val detailJson = """
                {
                  "id": "req-1",
                  "reference_code": "REQ-20261127-ABC123",
                  "service_id": "svc-1",
                  "service_code": "CERT-ENR",
                  "service_title": "Certificate of Enrollment",
                  "student_id": "u1",
                  "student_name": "Alice Student",
                  "student_institutional_id": "STU-101",
                  "status": "submitted",
                  "priority": "high",
                  "payload": {"reason": "Visa"},
                  "submitted_at": "2026-11-27T01:00:00Z",
                  "updated_at": "2026-11-27T01:00:00Z",
                  "history": [],
                  "documents": []
                }
            """.trimIndent()
            server.enqueue(MockResponse().setResponseCode(201).setBody(detailJson))
            val created = api.createRequest(
                RequestCreateDto(
                    serviceId = "svc-1",
                    priority = "high",
                    payload = buildJsonObject { put("reason", "Visa") }
                )
            )
            assertEquals("REQ-20261127-ABC123", created.referenceCode)

            server.enqueue(
                MockResponse().setResponseCode(201).setBody(
                    """
                    {
                      "id": "doc-1",
                      "request_id": "req-1",
                      "owner_id": "u1",
                      "kind": "attachment",
                      "original_filename": "id.pdf",
                      "mime_type": "application/pdf",
                      "size_bytes": 42,
                      "sha256_hex": "deadbeef",
                      "verification_code": null,
                      "created_at": "2026-11-27T01:00:01Z"
                    }
                    """.trimIndent()
                )
            )
            val part = MultipartBody.Part.createFormData(
                "file",
                "id.pdf",
                "%PDF-1.4\n%%EOF".toByteArray().toRequestBody("application/pdf".toMediaType())
            )
            val uploaded = api.uploadAttachment("req-1", part)
            assertEquals("attachment", uploaded.kind)

            server.enqueue(MockResponse().setResponseCode(200).setBody(detailJson.replace("\"submitted\"", "\"in_review\"")))
            val resubmitted = api.resubmitRequest(
                "req-1",
                RequestResubmitDto(buildJsonObject { put("note", "Fixed") }, "Fixed")
            )
            assertEquals("in_review", resubmitted.status)

            // 5. Cancel request & public privacy-preserving verifyDocument
            server.enqueue(MockResponse().setResponseCode(200).setBody(detailJson.replace("\"submitted\"", "\"cancelled\"")))
            val cancelled = api.cancelRequest("req-1", RequestCancelDto("No longer needed"))
            assertEquals("cancelled", cancelled.status)

            server.enqueue(
                MockResponse().setResponseCode(200).setBody(
                    """
                    {
                      "valid": true,
                      "verification_code": "VER-1234567890AB",
                      "document_status": "authentic",
                      "institution_name": "CAMPUS ONE University",
                      "service_title": "Certificate of Enrollment",
                      "reference_code": "REQ-20261127-ABC123",
                      "sha256_prefix": "abcdef123456",
                      "issued_at": "2026-11-27T01:00:01Z",
                      "integrity_verified": true
                    }
                    """.trimIndent()
                )
            )
            val verified = api.verifyDocument("VER-1234567890AB")
            assertTrue(verified.valid)
            assertEquals("authentic", verified.documentStatus)
            assertTrue(verified.integrityVerified)

            // 6. Local CPU AI policy & service intelligent search
            server.enqueue(
                MockResponse().setResponseCode(200).setBody(
                    """
                    {
                      "query": "transcript",
                      "total": 1,
                      "latency_ms": 4.2,
                      "advisory_only": true,
                      "hits": [
                        {
                          "entity_type": "policy",
                          "entity_id": "pol-1",
                          "title": "Transcript SLA Policy",
                          "category": "Registrar Rules",
                          "score": 0.87,
                          "snippet": "Official transcripts are processed within 24 hours."
                        }
                      ]
                    }
                    """.trimIndent()
                )
            )
            val aiSearch = api.aiSearch("transcript", 8)
            assertTrue(aiSearch.advisoryOnly)
            assertEquals(1, aiSearch.total)
            assertEquals("policy", aiSearch.hits[0].entityType)
        } finally {
            server.shutdown()
        }
    }
}
