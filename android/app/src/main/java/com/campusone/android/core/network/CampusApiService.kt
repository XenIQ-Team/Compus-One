package com.campusone.android.core.network

import okhttp3.MultipartBody
import okhttp3.ResponseBody
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.Headers
import retrofit2.http.Multipart
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.Part
import retrofit2.http.Path
import retrofit2.http.Query
import retrofit2.http.Streaming

interface CampusApiService {

    // --- Authentication & Profile ---
    @Headers("${AuthTokenInterceptor.HEADER_SKIP_AUTH}: true")
    @POST("api/v1/auth/login")
    suspend fun login(@Body request: LoginRequestDto): TokenPairDto

    @Headers("${AuthTokenInterceptor.HEADER_SKIP_AUTH}: true")
    @POST("api/v1/auth/register")
    suspend fun register(@Body request: RegisterRequestDto): UserOutDto

    @POST("api/v1/auth/logout")
    suspend fun logout(@Body request: LogoutRequestDto): MessageResponseDto

    @POST("api/v1/auth/heartbeat")
    suspend fun heartbeat(@Body request: HeartbeatRequestDto): MessageResponseDto

    @POST("api/v1/auth/change-password")
    suspend fun changePassword(@Body request: ChangePasswordRequestDto): MessageResponseDto

    @GET("api/v1/profile")
    suspend fun getProfile(): AuthUserDto

    @PATCH("api/v1/profile")
    suspend fun updateProfile(@Body request: ProfileUpdateRequestDto): AuthUserDto

    // --- Dashboard ---
    @GET("api/v1/reports/dashboard")
    suspend fun getDashboard(): DashboardStatsDto

    // --- Academic Records ---
    @GET("api/v1/students/me")
    suspend fun getMyStudentRecord(): StudentRecordDto

    @GET("api/v1/teachers/me")
    suspend fun getMyTeacherRecord(): TeacherRecordDto

    @GET("api/v1/students")
    suspend fun listScopedStudents(): List<StudentRecordDto>

    @GET("api/v1/academics/courses")
    suspend fun listCourses(): List<CourseDto>

    // --- Services, Requests, Transitions & Documents ---
    @GET("api/v1/services")
    suspend fun listServices(@Query("active_only") activeOnly: Boolean = true): List<AdministrativeServiceDto>

    @GET("api/v1/requests")
    suspend fun listRequests(
        @Query("status") status: String? = null,
        @Query("page") page: Int = 1,
        @Query("page_size") pageSize: Int = 50
    ): PaginatedResponseDto<RequestDto>

    @POST("api/v1/requests")
    suspend fun createRequest(
        @Body request: RequestCreateDto,
        @Header("Idempotency-Key") idempotencyKey: String? = null
    ): RequestDetailDto

    @GET("api/v1/sync/status")
    suspend fun getSyncStatus(): SyncStatusDto

    @GET("api/v1/requests/{requestId}")
    suspend fun getRequestDetail(@Path("requestId") requestId: String): RequestDetailDto

    @POST("api/v1/requests/{requestId}/transition")
    suspend fun transitionRequest(
        @Path("requestId") requestId: String,
        @Body payload: RequestTransitionDto
    ): RequestDetailDto

    @POST("api/v1/requests/{requestId}/resubmit")
    suspend fun resubmitRequest(
        @Path("requestId") requestId: String,
        @Body payload: RequestResubmitDto
    ): RequestDetailDto

    @POST("api/v1/requests/{requestId}/cancel")
    suspend fun cancelRequest(
        @Path("requestId") requestId: String,
        @Body payload: RequestCancelDto
    ): RequestDetailDto

    @Multipart
    @POST("api/v1/requests/{requestId}/attachments")
    suspend fun uploadAttachment(
        @Path("requestId") requestId: String,
        @Part file: MultipartBody.Part
    ): DocumentDto

    @GET("api/v1/documents")
    suspend fun listDocuments(
        @Query("request_id") requestId: String? = null,
        @Query("kind") kind: String? = null
    ): List<DocumentDto>

    @Streaming
    @GET("api/v1/documents/{documentId}/download")
    suspend fun downloadDocument(@Path("documentId") documentId: String): Response<ResponseBody>

    @Headers("${AuthTokenInterceptor.HEADER_SKIP_AUTH}: true")
    @GET("api/v1/documents/verify/{verificationCode}")
    suspend fun verifyDocument(@Path("verificationCode") verificationCode: String): DocumentVerificationDto

    @GET("api/v1/ai/search")
    suspend fun aiSearch(
        @Query("q") query: String,
        @Query("limit") limit: Int = 8
    ): AiSearchResponseDto

    // --- Notifications & Announcements ---
    @GET("api/v1/notifications")
    suspend fun listNotifications(
        @Query("unread_only") unreadOnly: Boolean = false,
        @Query("limit") limit: Int = 50
    ): NotificationListDto

    @POST("api/v1/notifications/{notificationId}/read")
    suspend fun markNotificationRead(@Path("notificationId") notificationId: String): NotificationDto

    @POST("api/v1/notifications/read-all")
    suspend fun markAllNotificationsRead(): MessageResponseDto

    @GET("api/v1/announcements")
    suspend fun listAnnouncements(@Query("limit") limit: Int = 50): List<AnnouncementDto>

    @POST("api/v1/announcements")
    suspend fun createAnnouncement(@Body payload: AnnouncementCreateDto): AnnouncementDto

    @POST("api/v1/announcements/{announcementId}/read")
    suspend fun markAnnouncementRead(@Path("announcementId") announcementId: String): MessageResponseDto

    // --- Scoped Threaded Messaging (M12) ---
    @GET("api/v1/messages/contacts")
    suspend fun listMessageContacts(): List<MessageContactDto>

    @GET("api/v1/messages/threads")
    suspend fun listMessageThreads(@Query("limit") limit: Int = 50): List<MessageThreadSummaryDto>

    @POST("api/v1/messages/threads")
    suspend fun createMessageThread(@Body payload: MessageThreadCreateDto): MessageThreadDetailDto

    @GET("api/v1/messages/threads/{threadId}")
    suspend fun getMessageThread(@Path("threadId") threadId: String): MessageThreadDetailDto

    @POST("api/v1/messages/threads/{threadId}/reply")
    suspend fun replyMessageThread(
        @Path("threadId") threadId: String,
        @Body payload: MessageReplyCreateDto
    ): MessageDto

    @POST("api/v1/messages/threads/{threadId}/read")
    suspend fun markMessageThreadRead(@Path("threadId") threadId: String): MessageReadResponseDto
}
