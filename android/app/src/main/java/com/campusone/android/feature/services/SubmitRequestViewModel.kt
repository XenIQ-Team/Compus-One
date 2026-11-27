package com.campusone.android.feature.services

import android.content.Context
import android.net.Uri
import android.provider.OpenableColumns
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.campusone.android.core.common.NetworkErrorMapper
import com.campusone.android.core.common.UiState
import com.campusone.android.core.network.AdministrativeServiceDto
import com.campusone.android.core.network.CampusApiService
import com.campusone.android.core.network.CourseDto
import com.campusone.android.core.network.RequestCreateDto
import com.campusone.android.core.network.RequestDetailDto
import com.campusone.android.core.security.AuthSessionStore
import com.campusone.android.core.sync.OfflineOutboxStore
import com.campusone.android.core.sync.QueuedRequestDraft
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody
import java.time.Instant
import java.util.UUID
import javax.inject.Inject

data class PendingAttachment(
    val uri: Uri,
    val displayName: String,
    val mimeType: String,
    val bytes: ByteArray
)

data class SubmitResult(
    val request: RequestDetailDto,
    val uploadedCount: Int,
    val uploadWarnings: List<String>
)

data class SubmitRequestUiState(
    val loadState: UiState<Pair<AdministrativeServiceDto, List<CourseDto>>> = UiState.Loading,
    val priority: String = "normal",
    val selectedCourseId: String? = null,
    val reason: String = "",
    val fieldValues: Map<String, String> = emptyMap(),
    val attachments: List<PendingAttachment> = emptyList(),
    val attachmentError: String? = null,
    val pendingIdempotencyKey: String = UUID.randomUUID().toString(),
    val isSubmitting: Boolean = false,
    val submitError: String? = null,
    val canQueueOffline: Boolean = false,
    val queuedOfflineMessage: String? = null,
    val confirmed: SubmitResult? = null
)

@HiltViewModel
class SubmitRequestViewModel @Inject constructor(
    private val campusApiService: CampusApiService,
    private val outboxStore: OfflineOutboxStore,
    private val sessionStore: AuthSessionStore
) : ViewModel() {

    private val _uiState = MutableStateFlow(SubmitRequestUiState())
    val uiState: StateFlow<SubmitRequestUiState> = _uiState.asStateFlow()

    fun loadService(serviceId: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(loadState = UiState.Loading) }
            runCatching {
                val svcsDef = async { campusApiService.listServices(activeOnly = true) }
                val coursesDef = async { runCatching { campusApiService.listCourses() }.getOrDefault(emptyList()) }
                val svc = svcsDef.await().firstOrNull { it.id == serviceId }
                    ?: error("Requested administrative service is no longer active.")
                svc to coursesDef.await()
            }.onSuccess { pair ->
                _uiState.update { it.copy(loadState = UiState.Success(pair)) }
            }.onFailure { t ->
                val (code, msg) = NetworkErrorMapper.toMessage(t)
                _uiState.update { it.copy(loadState = UiState.Error(msg, code)) }
            }
        }
    }

    fun setPriority(priority: String) {
        _uiState.update { it.copy(priority = priority) }
    }

    fun setCourseId(courseId: String?) {
        _uiState.update { it.copy(selectedCourseId = courseId) }
    }

    fun setReason(reason: String) {
        _uiState.update { it.copy(reason = reason, submitError = null, canQueueOffline = false) }
    }

    fun setFieldValue(key: String, value: String) {
        _uiState.update {
            it.copy(fieldValues = it.fieldValues + (key to value), submitError = null, canQueueOffline = false)
        }
    }

    fun addAttachmentFromUri(context: Context, uri: Uri) {
        runCatching {
            val resolver = context.contentResolver
            val mime = resolver.getType(uri) ?: "application/pdf"
            var name = "attachment.pdf"
            resolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
                if (c.moveToFirst()) {
                    val idx = c.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                    if (idx >= 0) name = c.getString(idx) ?: name
                }
            }
            val bytes = resolver.openInputStream(uri)?.use { it.readBytes() }
                ?: error("Unable to read selected file.")
            require(bytes.size <= 10 * 1024 * 1024) { "File '$name' exceeds the 10 MB limit." }
            PendingAttachment(uri = uri, displayName = name, mimeType = mime, bytes = bytes)
        }.onSuccess { att ->
            _uiState.update {
                it.copy(attachments = it.attachments + att, attachmentError = null)
            }
        }.onFailure { err ->
            _uiState.update { it.copy(attachmentError = err.message ?: "Unable to attach file.") }
        }
    }

    fun removeAttachment(index: Int) {
        _uiState.update {
            it.copy(attachments = it.attachments.filterIndexed { i, _ -> i != index })
        }
    }

    fun extractRequiredFields(service: AdministrativeServiceDto): List<String> {
        val raw = service.formSchema["fields"] as? JsonArray ?: return emptyList()
        return raw.mapNotNull { (it as? JsonPrimitive)?.content }.filter { it.isNotBlank() }
    }

    fun submit(service: AdministrativeServiceDto) {
        val s = _uiState.value
        val reqFields = extractRequiredFields(service)
        val missing = reqFields.firstOrNull { field ->
            val v = if (field == "reason") s.reason else s.fieldValues[field].orEmpty()
            v.isBlank()
        }
        if (missing != null) {
            _uiState.update { it.copy(submitError = "Please complete required field: $missing.") }
            return
        }
        if (reqFields.isEmpty() && s.reason.isBlank()) {
            _uiState.update { it.copy(submitError = "Please enter the request purpose / details.") }
            return
        }

        val payloadJson = buildJsonObject {
            if (s.reason.isNotBlank()) put("reason", s.reason.trim())
            s.fieldValues.forEach { (k, v) ->
                if (v.isNotBlank()) put(k, v.trim())
            }
        }
        val idemKey = s.pendingIdempotencyKey

        viewModelScope.launch {
            _uiState.update { it.copy(isSubmitting = true, submitError = null, canQueueOffline = false) }
            runCatching {
                val created = campusApiService.createRequest(
                    request = RequestCreateDto(
                        serviceId = service.id,
                        courseId = s.selectedCourseId,
                        priority = s.priority,
                        payload = payloadJson
                    ),
                    idempotencyKey = idemKey
                )
                var uploaded = 0
                val warnings = mutableListOf<String>()
                for (att in s.attachments) {
                    val part = MultipartBody.Part.createFormData(
                        "file",
                        att.displayName,
                        att.bytes.toRequestBody(att.mimeType.toMediaTypeOrNull())
                    )
                    runCatching { campusApiService.uploadAttachment(created.id, part) }
                        .onSuccess { uploaded++ }
                        .onFailure { err ->
                            val (_, msg) = NetworkErrorMapper.toMessage(err)
                            warnings.add("${att.displayName}: $msg")
                        }
                }
                val finalDetail = runCatching { campusApiService.getRequestDetail(created.id) }.getOrDefault(created)
                SubmitResult(request = finalDetail, uploadedCount = uploaded, uploadWarnings = warnings)
            }.onSuccess { res ->
                _uiState.update {
                    it.copy(
                        isSubmitting = false,
                        confirmed = res,
                        pendingIdempotencyKey = UUID.randomUUID().toString()
                    )
                }
            }.onFailure { t ->
                val (code, msg) = NetworkErrorMapper.toMessage(t)
                val queueable = code in setOf("CONNECTION_FAILED", "TIMEOUT")
                _uiState.update {
                    it.copy(
                        isSubmitting = false,
                        submitError = "$msg (Request NOT delivered to server.)",
                        canQueueOffline = queueable
                    )
                }
            }
        }
    }

    fun queueOfflineDraft(service: AdministrativeServiceDto) {
        val s = _uiState.value
        val uid = sessionStore.currentUser()?.id.orEmpty()
        if (uid.isBlank()) {
            _uiState.update { it.copy(submitError = "Active signed-in session required to queue offline.") }
            return
        }
        val payloadJson = buildJsonObject {
            if (s.reason.isNotBlank()) put("reason", s.reason.trim())
            s.fieldValues.forEach { (k, v) ->
                if (v.isNotBlank()) put(k, v.trim())
            }
        }.toString()

        viewModelScope.launch {
            outboxStore.enqueue(
                QueuedRequestDraft(
                    idempotencyKey = s.pendingIdempotencyKey,
                    userId = uid,
                    serviceId = service.id,
                    serviceTitle = service.title,
                    courseId = s.selectedCourseId,
                    priority = s.priority,
                    payloadJson = payloadJson,
                    queuedAtIso = Instant.now().toString()
                )
            )
            _uiState.update {
                it.copy(
                    canQueueOffline = false,
                    submitError = null,
                    pendingIdempotencyKey = UUID.randomUUID().toString(),
                    queuedOfflineMessage = "Saved locally to Offline Outbox (NOT YET SUBMITTED). Open Requests -> Sync Outbox when back on university LAN."
                )
            }
        }
    }
}
