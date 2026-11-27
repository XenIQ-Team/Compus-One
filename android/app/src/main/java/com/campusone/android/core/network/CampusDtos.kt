package com.campusone.android.core.network

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject

@Serializable
data class MessageResponseDto(
    val message: String
)

@Serializable
data class PaginatedResponseDto<T>(
    val items: List<T> = emptyList(),
    val page: Int = 1,
    @SerialName("page_size") val pageSize: Int = 25,
    val total: Int = 0,
    @SerialName("total_pages") val totalPages: Int = 0
)

// --- Auth & Profile ---
@Serializable
data class LoginRequestDto(
    val identifier: String,
    val password: String,
    @SerialName("device_id") val deviceId: String,
    val platform: String = "android",
    @SerialName("app_version") val appVersion: String = "1.0.0"
)

@Serializable
data class RegisterRequestDto(
    @SerialName("institutional_id") val institutionalId: String,
    val email: String,
    @SerialName("full_name") val fullName: String,
    val password: String,
    val phone: String? = null
)

@Serializable
data class RefreshRequestDto(
    @SerialName("refresh_token") val refreshToken: String
)

@Serializable
data class LogoutRequestDto(
    @SerialName("refresh_token") val refreshToken: String? = null,
    @SerialName("device_id") val deviceId: String? = null
)

@Serializable
data class HeartbeatRequestDto(
    @SerialName("device_id") val deviceId: String,
    val platform: String = "android",
    @SerialName("app_version") val appVersion: String = "1.0.0"
)

@Serializable
data class ChangePasswordRequestDto(
    @SerialName("current_password") val currentPassword: String,
    @SerialName("new_password") val newPassword: String
)

@Serializable
data class ProfileUpdateRequestDto(
    val phone: String? = null,
    @SerialName("preferred_theme") val preferredTheme: String? = null
)

@Serializable
data class AuthUserDto(
    val id: String,
    @SerialName("institutional_id") val institutionalId: String,
    val email: String,
    @SerialName("full_name") val fullName: String,
    val role: String,
    val status: String,
    @SerialName("must_change_password") val mustChangePassword: Boolean = false,
    val phone: String? = null,
    @SerialName("preferred_theme") val preferredTheme: String = "system",
    val permissions: List<String> = emptyList(),
    @SerialName("last_login_at") val lastLoginAt: String? = null
)

@Serializable
data class TokenPairDto(
    @SerialName("access_token") val accessToken: String,
    @SerialName("refresh_token") val refreshToken: String,
    @SerialName("token_type") val tokenType: String = "bearer",
    @SerialName("expires_in") val expiresIn: Int = 900,
    val user: AuthUserDto
)

// --- Dashboard ---
@Serializable
data class ActivityItemDto(
    val id: String,
    @SerialName("actor_name") val actorName: String? = null,
    val action: String,
    @SerialName("resource_type") val resourceType: String,
    @SerialName("resource_id") val resourceId: String? = null,
    @SerialName("created_at") val createdAt: String
)

@Serializable
data class DashboardStatsDto(
    val role: String,
    @SerialName("students_total") val studentsTotal: Int = 0,
    @SerialName("teachers_total") val teachersTotal: Int = 0,
    @SerialName("admins_total") val adminsTotal: Int = 0,
    @SerialName("courses_total") val coursesTotal: Int = 0,
    @SerialName("pending_requests") val pendingRequests: Int = 0,
    @SerialName("processed_requests") val processedRequests: Int = 0,
    @SerialName("total_requests") val totalRequests: Int = 0,
    @SerialName("unread_notifications") val unreadNotifications: Int = 0,
    @SerialName("online_clients") val onlineClients: Int = 0,
    @SerialName("requests_by_status") val requestsByStatus: Map<String, Int> = emptyMap(),
    @SerialName("recent_activity") val recentActivity: List<ActivityItemDto> = emptyList()
)

// --- Academic & Role Records ---
@Serializable
data class UserOutDto(
    val id: String,
    @SerialName("institutional_id") val institutionalId: String,
    val email: String,
    @SerialName("full_name") val fullName: String,
    val role: String,
    val status: String,
    val phone: String? = null
)

@Serializable
data class EnrollmentSummaryDto(
    @SerialName("enrollment_id") val enrollmentId: String = "",
    @SerialName("course_id") val courseId: String = "",
    @SerialName("course_code") val courseCode: String = "",
    @SerialName("course_title") val courseTitle: String = "",
    val status: String = ""
)

@Serializable
data class StudentRecordDto(
    val user: UserOutDto,
    @SerialName("student_number") val studentNumber: String? = null,
    @SerialName("program_id") val programId: String? = null,
    @SerialName("program_name") val programName: String? = null,
    @SerialName("department_id") val departmentId: String? = null,
    @SerialName("department_name") val departmentName: String? = null,
    @SerialName("admission_year") val admissionYear: Int? = null,
    @SerialName("academic_standing") val academicStanding: String? = null,
    val enrollments: List<EnrollmentSummaryDto> = emptyList()
)

@Serializable
data class TeacherAssignmentSummaryDto(
    @SerialName("assignment_id") val assignmentId: String = "",
    @SerialName("course_id") val courseId: String = "",
    @SerialName("course_code") val courseCode: String = "",
    @SerialName("course_title") val courseTitle: String = "",
    @SerialName("assignment_role") val assignmentRole: String = ""
)

@Serializable
data class TeacherRecordDto(
    val user: UserOutDto,
    @SerialName("employee_number") val employeeNumber: String? = null,
    @SerialName("department_id") val departmentId: String? = null,
    @SerialName("department_name") val departmentName: String? = null,
    @SerialName("academic_rank") val academicRank: String? = null,
    @SerialName("office_location") val officeLocation: String? = null,
    val assignments: List<TeacherAssignmentSummaryDto> = emptyList()
)

@Serializable
data class CourseDto(
    val id: String,
    @SerialName("department_id") val departmentId: String,
    @SerialName("term_id") val termId: String,
    val code: String,
    val title: String,
    val credits: Int,
    val schedule: JsonObject = JsonObject(emptyMap())
)

// --- Paperwork Services, Requests & Documents ---
@Serializable
data class AdministrativeServiceDto(
    val id: String,
    val code: String,
    val title: String,
    val category: String,
    val description: String = "",
    @SerialName("template_id") val templateId: String,
    @SerialName("template_title") val templateTitle: String = "",
    @SerialName("form_schema") val formSchema: JsonObject = JsonObject(emptyMap()),
    @SerialName("requires_teacher_endorsement") val requiresTeacherEndorsement: Boolean = false,
    @SerialName("sla_hours") val slaHours: Int = 72,
    @SerialName("is_active") val isActive: Boolean = true
)

@Serializable
data class RequestCreateDto(
    @SerialName("service_id") val serviceId: String,
    @SerialName("course_id") val courseId: String? = null,
    @SerialName("assigned_teacher_id") val assignedTeacherId: String? = null,
    val priority: String = "normal",
    val payload: JsonObject = JsonObject(emptyMap())
)

@Serializable
data class RequestTransitionDto(
    @SerialName("to_status") val toStatus: String,
    val rationale: String = "",
    @SerialName("expected_updated_at") val expectedUpdatedAt: String? = null
)

@Serializable
data class RequestResubmitDto(
    val payload: JsonObject = JsonObject(emptyMap()),
    val rationale: String = ""
)

@Serializable
data class RequestHistoryDto(
    val id: String,
    @SerialName("from_status") val fromStatus: String? = null,
    @SerialName("to_status") val toStatus: String,
    @SerialName("actor_id") val actorId: String? = null,
    @SerialName("actor_name") val actorName: String? = null,
    val rationale: String = "",
    @SerialName("created_at") val createdAt: String
)

@Serializable
data class DocumentDto(
    val id: String,
    @SerialName("request_id") val requestId: String? = null,
    @SerialName("owner_id") val ownerId: String,
    val kind: String,
    @SerialName("original_filename") val originalFilename: String,
    @SerialName("mime_type") val mimeType: String,
    @SerialName("size_bytes") val sizeBytes: Long,
    @SerialName("sha256_hex") val sha256Hex: String,
    @SerialName("verification_code") val verificationCode: String? = null,
    @SerialName("created_at") val createdAt: String
)

@Serializable
data class RequestDto(
    val id: String,
    @SerialName("reference_code") val referenceCode: String,
    @SerialName("service_id") val serviceId: String,
    @SerialName("service_code") val serviceCode: String = "",
    @SerialName("service_title") val serviceTitle: String = "",
    @SerialName("student_id") val studentId: String,
    @SerialName("student_name") val studentName: String = "",
    @SerialName("student_institutional_id") val studentInstitutionalId: String = "",
    @SerialName("course_id") val courseId: String? = null,
    @SerialName("course_code") val courseCode: String? = null,
    @SerialName("assigned_teacher_id") val assignedTeacherId: String? = null,
    @SerialName("assigned_teacher_name") val assignedTeacherName: String? = null,
    val status: String,
    val priority: String,
    val payload: Map<String, JsonElement> = emptyMap(),
    @SerialName("submitted_at") val submittedAt: String,
    @SerialName("updated_at") val updatedAt: String
)

@Serializable
data class RequestDetailDto(
    val id: String,
    @SerialName("reference_code") val referenceCode: String,
    @SerialName("service_id") val serviceId: String,
    @SerialName("service_code") val serviceCode: String = "",
    @SerialName("service_title") val serviceTitle: String = "",
    @SerialName("student_id") val studentId: String,
    @SerialName("student_name") val studentName: String = "",
    @SerialName("student_institutional_id") val studentInstitutionalId: String = "",
    @SerialName("course_id") val courseId: String? = null,
    @SerialName("course_code") val courseCode: String? = null,
    @SerialName("assigned_teacher_id") val assignedTeacherId: String? = null,
    @SerialName("assigned_teacher_name") val assignedTeacherName: String? = null,
    val status: String,
    val priority: String,
    val payload: Map<String, JsonElement> = emptyMap(),
    @SerialName("submitted_at") val submittedAt: String,
    @SerialName("updated_at") val updatedAt: String,
    val history: List<RequestHistoryDto> = emptyList(),
    val documents: List<DocumentDto> = emptyList()
)

@Serializable
data class RequestCancelDto(
    val reason: String,
    @SerialName("expected_updated_at") val expectedUpdatedAt: String? = null
)

@Serializable
data class SyncStatusDto(
    @SerialName("server_time") val serverTime: String,
    @SerialName("unread_notifications") val unreadNotifications: Int = 0,
    @SerialName("unread_messages") val unreadMessages: Int = 0,
    @SerialName("latest_notification_at") val latestNotificationAt: String? = null,
    @SerialName("latest_message_at") val latestMessageAt: String? = null,
    @SerialName("latest_request_updated_at") val latestRequestUpdatedAt: String? = null,
    @SerialName("latest_announcement_at") val latestAnnouncementAt: String? = null,
    @SerialName("pending_requests_count") val pendingRequestsCount: Int = 0,
    @SerialName("schema_revision") val schemaRevision: String? = null
)

@Serializable
data class DocumentVerificationDto(
    val valid: Boolean,
    @SerialName("verification_code") val verificationCode: String,
    @SerialName("document_status") val documentStatus: String = "not_found",
    @SerialName("institution_name") val institutionName: String? = null,
    @SerialName("service_title") val serviceTitle: String? = null,
    @SerialName("reference_code") val referenceCode: String? = null,
    @SerialName("sha256_prefix") val sha256Prefix: String? = null,
    @SerialName("issued_at") val issuedAt: String? = null,
    @SerialName("integrity_verified") val integrityVerified: Boolean = false
)

@Serializable
data class AiSearchHitDto(
    @SerialName("entity_type") val entityType: String,
    @SerialName("entity_id") val entityId: String,
    val title: String,
    val category: String,
    val score: Double,
    val snippet: String
)

@Serializable
data class AiSearchResponseDto(
    val query: String,
    val total: Int = 0,
    @SerialName("latency_ms") val latencyMs: Double = 0.0,
    @SerialName("advisory_only") val advisoryOnly: Boolean = true,
    val hits: List<AiSearchHitDto> = emptyList()
)

// --- Notifications & Announcements ---
@Serializable
data class NotificationDto(
    val id: String,
    @SerialName("user_id") val userId: String,
    val kind: String,
    val title: String,
    val body: String = "",
    @SerialName("entity_type") val entityType: String? = null,
    @SerialName("entity_id") val entityId: String? = null,
    @SerialName("is_read") val isRead: Boolean = false,
    @SerialName("created_at") val createdAt: String
)

@Serializable
data class NotificationListDto(
    val items: List<NotificationDto> = emptyList(),
    @SerialName("unread_count") val unreadCount: Int = 0
)

@Serializable
data class AnnouncementCreateDto(
    @SerialName("scope_type") val scopeType: String = "course",
    @SerialName("scope_target_id") val scopeTargetId: String,
    val title: String,
    val body: String,
    @SerialName("is_pinned") val isPinned: Boolean = false,
    @SerialName("notify_audience") val notifyAudience: Boolean = true
)

@Serializable
data class AnnouncementDto(
    val id: String,
    @SerialName("author_id") val authorId: String? = null,
    @SerialName("author_name") val authorName: String? = null,
    @SerialName("scope_type") val scopeType: String,
    @SerialName("scope_target_id") val scopeTargetId: String? = null,
    val title: String,
    val body: String,
    @SerialName("is_pinned") val isPinned: Boolean = false,
    @SerialName("is_read") val isRead: Boolean = false,
    @SerialName("published_at") val publishedAt: String
)

// --- Scoped Threaded Messaging (M12) ---
@Serializable
data class MessageContactDto(
    val id: String,
    @SerialName("institutional_id") val institutionalId: String,
    @SerialName("full_name") val fullName: String,
    val role: String,
    val email: String
)

@Serializable
data class MessageDto(
    val id: String,
    @SerialName("thread_id") val threadId: String,
    @SerialName("request_id") val requestId: String? = null,
    @SerialName("sender_id") val senderId: String,
    @SerialName("sender_name") val senderName: String = "",
    @SerialName("sender_role") val senderRole: String = "",
    @SerialName("recipient_id") val recipientId: String? = null,
    @SerialName("recipient_name") val recipientName: String? = null,
    @SerialName("recipient_role") val recipientRole: String? = null,
    val body: String,
    @SerialName("created_at") val createdAt: String,
    @SerialName("read_at") val readAt: String? = null
)

@Serializable
data class MessageThreadSummaryDto(
    @SerialName("thread_id") val threadId: String,
    @SerialName("request_id") val requestId: String? = null,
    @SerialName("request_reference_code") val requestReferenceCode: String? = null,
    @SerialName("counterpart_id") val counterpartId: String? = null,
    @SerialName("counterpart_name") val counterpartName: String = "",
    @SerialName("counterpart_role") val counterpartRole: String = "",
    @SerialName("last_message_body") val lastMessageBody: String = "",
    @SerialName("last_message_at") val lastMessageAt: String,
    @SerialName("unread_count") val unreadCount: Int = 0,
    @SerialName("message_count") val messageCount: Int = 0
)

@Serializable
data class MessageThreadDetailDto(
    @SerialName("thread_id") val threadId: String,
    @SerialName("request_id") val requestId: String? = null,
    @SerialName("request_reference_code") val requestReferenceCode: String? = null,
    @SerialName("counterpart_id") val counterpartId: String? = null,
    @SerialName("counterpart_name") val counterpartName: String = "",
    @SerialName("counterpart_role") val counterpartRole: String = "",
    val messages: List<MessageDto> = emptyList()
)

@Serializable
data class MessageThreadCreateDto(
    @SerialName("recipient_id") val recipientId: String,
    val body: String,
    @SerialName("request_id") val requestId: String? = null
)

@Serializable
data class MessageReplyCreateDto(
    val body: String
)

@Serializable
data class MessageReadResponseDto(
    @SerialName("thread_id") val threadId: String,
    @SerialName("marked_count") val markedCount: Int = 0
)
