package com.campusone.android

import com.campusone.android.core.network.CampusApiService
import com.campusone.android.core.network.DynamicBaseUrlInterceptor
import com.campusone.android.core.network.LoginRequestDto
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

class DemoDatasetCompatibilityTest {

    private val json = Json { ignoreUnknownKeys = true; encodeDefaults = true }

    private fun <T> buildService(server: MockWebServer, clazz: Class<T>): T {
        val url = server.url("/").toString().trimEnd('/')
        val client = OkHttpClient.Builder()
            .addInterceptor(DynamicBaseUrlInterceptor { url })
            .build()
        return Retrofit.Builder()
            .baseUrl("https://campusone.invalid/")
            .client(client)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()
            .create(clazz)
    }

    @Test
    fun `Android Retrofit DTOs decode demo environment health login courses requests documents and AI search`() = runTest {
        val server = MockWebServer()
        server.start()
        try {
            val sysApi = buildService(server, SystemApiService::class.java)
            val appApi = buildService(server, CampusApiService::class.java)

            // 1. Health & Info report explicit demo environment
            server.enqueue(
                MockResponse().setResponseCode(200).setBody(
                    """
                    {
                      "status": "ok",
                      "service": "campus-one-backend",
                      "version": "1.0.0",
                      "environment": "demo",
                      "uptime_seconds": 12.4,
                      "database": {
                        "ok": true,
                        "journal_mode": "wal",
                        "foreign_keys": true,
                        "sqlite_version": "3.45.1",
                        "schema_revision": "0005_security_hardening",
                        "tables_count": 33
                      }
                    }
                    """.trimIndent()
                )
            )
            val health = sysApi.getHealth()
            assertEquals("demo", health.environment)
            assertTrue(health.database.ok)

            // 2. Demo Student STU-DEMO-01 login & dashboard
            server.enqueue(
                MockResponse().setResponseCode(200).setBody(
                    """
                    {
                      "access_token": "demo-jwt",
                      "refresh_token": "demo-refresh",
                      "token_type": "bearer",
                      "expires_in": 900,
                      "user": {
                        "id": "u-stu-1",
                        "institutional_id": "STU-DEMO-01",
                        "email": "amina.khelifi@northbridge-demo.edu",
                        "full_name": "Amina Khelifi",
                        "role": "student",
                        "status": "active",
                        "must_change_password": false,
                        "preferred_theme": "light"
                      }
                    }
                    """.trimIndent()
                )
            )
            val login = appApi.login(LoginRequestDto("STU-DEMO-01", "DemoStudent!2026", "android-demo-1"))
            assertEquals("STU-DEMO-01", login.user.institutionalId)
            assertEquals("student", login.user.role)

            // 3. Student record & course schedule timetable
            server.enqueue(
                MockResponse().setResponseCode(200).setBody(
                    """
                    {
                      "user": {
                        "id": "u-stu-1",
                        "institutional_id": "STU-DEMO-01",
                        "email": "amina.khelifi@northbridge-demo.edu",
                        "full_name": "Amina Khelifi",
                        "role": "student",
                        "status": "active"
                      },
                      "student_number": "NIT-2024-0101",
                      "program_name": "B.Sc. in Computer Science",
                      "department_name": "Computer Science & Software Engineering",
                      "admission_year": 2024,
                      "academic_standing": "honors",
                      "enrollments": []
                    }
                    """.trimIndent()
                )
            )
            server.enqueue(
                MockResponse().setResponseCode(200).setBody(
                    """
                    [
                      {
                        "id": "c-cs301",
                        "department_id": "d-cs",
                        "term_id": "t-fall",
                        "code": "CS-301",
                        "title": "Distributed Systems & LAN Architecture",
                        "credits": 4,
                        "schedule": {"days": ["Mon", "Wed"], "time": "09:00-10:30", "room": "ENG-204"}
                      }
                    ]
                    """.trimIndent()
                )
            )
            val studentRec = appApi.getMyStudentRecord()
            assertEquals("NIT-2024-0101", studentRec.studentNumber)
            val courses = appApi.listCourses()
            assertEquals("CS-301", courses.first().code)
            assertTrue(courses.first().schedule.containsKey("room"))

            // 4. Request Detail w/ official PDF & Local AI Search
            server.enqueue(
                MockResponse().setResponseCode(200).setBody(
                    """
                    {
                      "id": "req-demo-1",
                      "reference_code": "REQ-DEMO-2026-001",
                      "service_id": "svc-1",
                      "service_code": "CERT-ENROLL",
                      "service_title": "Enrollment Verification Certificate",
                      "student_id": "u-stu-1",
                      "student_name": "Amina Khelifi",
                      "student_institutional_id": "STU-DEMO-01",
                      "status": "issued",
                      "priority": "high",
                      "payload": {"purpose": "National Housing Stipend Renewal"},
                      "submitted_at": "2026-11-15T10:00:00Z",
                      "updated_at": "2026-11-17T10:00:00Z",
                      "history": [],
                      "documents": [
                        {
                          "id": "doc-demo-1",
                          "request_id": "req-demo-1",
                          "owner_id": "u-stu-1",
                          "kind": "official_pdf",
                          "original_filename": "REQ-DEMO-2026-001.pdf",
                          "mime_type": "application/pdf",
                          "size_bytes": 4120,
                          "sha256_hex": "abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789",
                          "verification_code": "VER-DEMO-0001",
                          "created_at": "2026-11-17T10:00:00Z"
                        }
                      ]
                    }
                    """.trimIndent()
                )
            )
            val detail = appApi.getRequestDetail("req-demo-1")
            assertEquals("issued", detail.status)
            assertEquals("VER-DEMO-0001", detail.documents.first().verificationCode)

            server.enqueue(
                MockResponse().setResponseCode(200).setBody(
                    """
                    {
                      "query": "internship endorsement",
                      "total": 1,
                      "latency_ms": 14.2,
                      "advisory_only": true,
                      "hits": [
                        {
                          "entity_type": "policy",
                          "entity_id": "pol-1",
                          "title": "Industrial Co-op Internship Endorsement Guidelines",
                          "category": "internship",
                          "score": 0.89,
                          "snippet": "Technical internship placements require..."
                        }
                      ]
                    }
                    """.trimIndent()
                )
            )
            val ai = appApi.aiSearch("internship endorsement")
            assertEquals(1, ai.total)
            assertTrue(ai.advisoryOnly)
        } finally {
            server.shutdown()
        }
    }
}
