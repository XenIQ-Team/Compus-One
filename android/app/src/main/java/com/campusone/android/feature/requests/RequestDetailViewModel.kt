package com.campusone.android.feature.requests

import android.content.Context
import android.net.Uri
import android.provider.OpenableColumns
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.campusone.android.core.common.DocumentViewerHelper
import com.campusone.android.core.common.NetworkErrorMapper
import com.campusone.android.core.common.UiState
import com.campusone.android.core.network.CampusApiService
import com.campusone.android.core.network.DocumentDto
import com.campusone.android.core.network.RequestCancelDto
import com.campusone.android.core.network.RequestDetailDto
import com.campusone.android.core.network.RequestResubmitDto
import com.campusone.android.core.network.RequestTransitionDto
import com.campusone.android.core.security.AuthSessionStore
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody
import javax.inject.Inject

data class RequestDetailUiState(
    val userRole: String = "",
    val detailState: UiState<RequestDetailDto> = UiState.Loading,
    val actionNote: String = "",
    val showCancelCard: Boolean = false,
    val cancelReason: String = "",
    val isActing: Boolean = false,
    val actionError: String? = null,
    val actionSuccess: String? = null
)

@HiltViewModel
class RequestDetailViewModel @Inject constructor(
    private val campusApiService: CampusApiService,
    private val sessionStore: AuthSessionStore
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        RequestDetailUiState(userRole = sessionStore.currentUser()?.role.orEmpty())
    )
    val uiState: StateFlow<RequestDetailUiState> = _uiState.asStateFlow()

    fun load(requestId: String) {
        viewModelScope.launch {
            _uiState.update {
                it.copy(
                    userRole = sessionStore.currentUser()?.role.orEmpty(),
                    detailState = UiState.Loading,
                    actionError = null
                )
            }
            runCatching { campusApiService.getRequestDetail(requestId) }
                .onSuccess { detail -> _uiState.update { it.copy(detailState = UiState.Success(detail)) } }
                .onFailure { t ->
                    val (code, msg) = NetworkErrorMapper.toMessage(t)
                    _uiState.update { it.copy(detailState = UiState.Error(msg, code)) }
                }
        }
    }

    fun onNoteChanged(note: String) {
        _uiState.update { it.copy(actionNote = note, actionError = null) }
    }

    fun toggleCancelCard(show: Boolean) {
        _uiState.update { it.copy(showCancelCard = show, actionError = null) }
    }

    fun onCancelReasonChanged(reason: String) {
        _uiState.update { it.copy(cancelReason = reason, actionError = null) }
    }

    fun cancelRequest(requestId: String) {
        val reason = _uiState.value.cancelReason.trim()
        if (reason.length < 2) {
            _uiState.update { it.copy(actionError = "Enter a brief cancellation reason (at least 2 characters).") }
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(isActing = true, actionError = null, actionSuccess = null) }
            val currentUpdatedAt = (_uiState.value.detailState as? UiState.Success)?.data?.updatedAt
            runCatching {
                campusApiService.cancelRequest(
                    requestId,
                    RequestCancelDto(reason = reason, expectedUpdatedAt = currentUpdatedAt)
                )
            }.onSuccess { updated ->
                _uiState.update {
                    it.copy(
                        isActing = false,
                        showCancelCard = false,
                        cancelReason = "",
                        detailState = UiState.Success(updated),
                        actionSuccess = "Request cancelled."
                    )
                }
            }.onFailure { t ->
                val (_, msg) = NetworkErrorMapper.toMessage(t)
                _uiState.update { it.copy(isActing = false, actionError = msg) }
            }
        }
    }

    fun uploadAttachment(context: Context, requestId: String, uri: Uri) {
        viewModelScope.launch {
            _uiState.update { it.copy(isActing = true, actionError = null, actionSuccess = null) }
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
                    ?: error("Cannot read file.")
                val part = MultipartBody.Part.createFormData(
                    "file",
                    name,
                    bytes.toRequestBody(mime.toMediaTypeOrNull())
                )
                campusApiService.uploadAttachment(requestId, part)
                campusApiService.getRequestDetail(requestId)
            }.onSuccess { updated ->
                _uiState.update {
                    it.copy(
                        isActing = false,
                        detailState = UiState.Success(updated),
                        actionSuccess = "Attachment uploaded."
                    )
                }
            }.onFailure { t ->
                val (_, msg) = NetworkErrorMapper.toMessage(t)
                _uiState.update { it.copy(isActing = false, actionError = msg) }
            }
        }
    }

    fun resubmit(requestId: String) {
        val note = _uiState.value.actionNote.trim()
        if (note.isBlank()) {
            _uiState.update { it.copy(actionError = "Enter an update note before resubmitting.") }
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(isActing = true, actionError = null, actionSuccess = null) }
            runCatching {
                val payload = buildJsonObject { put("resubmission_note", note) }
                campusApiService.resubmitRequest(requestId, RequestResubmitDto(payload = payload, rationale = note))
            }.onSuccess { updated ->
                _uiState.update {
                    it.copy(
                        isActing = false,
                        actionNote = "",
                        detailState = UiState.Success(updated),
                        actionSuccess = "Request resubmitted for review."
                    )
                }
            }.onFailure { t ->
                val (_, msg) = NetworkErrorMapper.toMessage(t)
                _uiState.update { it.copy(isActing = false, actionError = msg) }
            }
        }
    }

    fun teacherTransition(requestId: String, toStatus: String) {
        val note = _uiState.value.actionNote.trim()
        if (toStatus == "action_required" && note.isBlank()) {
            _uiState.update { it.copy(actionError = "Rationale is required when returning a request.") }
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(isActing = true, actionError = null, actionSuccess = null) }
            val currentUpdatedAt = (_uiState.value.detailState as? UiState.Success)?.data?.updatedAt
            runCatching {
                campusApiService.transitionRequest(
                    requestId,
                    RequestTransitionDto(
                        toStatus = toStatus,
                        rationale = note,
                        expectedUpdatedAt = currentUpdatedAt
                    )
                )
            }.onSuccess { updated ->
                _uiState.update {
                    it.copy(
                        isActing = false,
                        actionNote = "",
                        detailState = UiState.Success(updated),
                        actionSuccess = "Request updated to '$toStatus'."
                    )
                }
            }.onFailure { t ->
                val (_, msg) = NetworkErrorMapper.toMessage(t)
                _uiState.update { it.copy(isActing = false, actionError = msg) }
            }
        }
    }

    fun openDocument(context: Context, doc: DocumentDto) {
        viewModelScope.launch {
            _uiState.update { it.copy(isActing = true, actionError = null) }
            runCatching {
                val resp = campusApiService.downloadDocument(doc.id)
                if (!resp.isSuccessful || resp.body() == null) {
                    error("Download failed (HTTP ${resp.code()}).")
                }
                DocumentViewerHelper.saveToCacheAndOpen(
                    context = context,
                    body = resp.body()!!,
                    filename = doc.originalFilename,
                    mimeType = doc.mimeType
                ).getOrThrow()
            }.onSuccess { savedName ->
                _uiState.update {
                    it.copy(isActing = false, actionSuccess = "Opened $savedName.")
                }
            }.onFailure { err ->
                val (_, msg) = NetworkErrorMapper.toMessage(err)
                _uiState.update { it.copy(isActing = false, actionError = msg) }
            }
        }
    }
}
