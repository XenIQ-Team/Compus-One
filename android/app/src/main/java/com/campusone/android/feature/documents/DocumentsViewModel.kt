package com.campusone.android.feature.documents

import android.content.Context
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.campusone.android.core.common.DocumentViewerHelper
import com.campusone.android.core.common.NetworkErrorMapper
import com.campusone.android.core.common.UiState
import com.campusone.android.core.network.CampusApiService
import com.campusone.android.core.network.DocumentDto
import com.campusone.android.core.network.DocumentVerificationDto
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class DocumentsUiState(
    val kindFilter: String? = null,
    val docsState: UiState<List<DocumentDto>> = UiState.Loading,
    val downloadMessage: String? = null,
    val downloadError: String? = null,
    val verifyCodeInput: String = "",
    val isVerifying: Boolean = false,
    val verificationResult: DocumentVerificationDto? = null,
    val verifyError: String? = null
)

@HiltViewModel
class DocumentsViewModel @Inject constructor(
    private val campusApiService: CampusApiService
) : ViewModel() {

    private val _uiState = MutableStateFlow(DocumentsUiState())
    val uiState: StateFlow<DocumentsUiState> = _uiState.asStateFlow()

    init {
        refresh()
    }

    fun selectKind(kind: String?) {
        _uiState.update { it.copy(kindFilter = kind) }
        refresh()
    }

    fun onVerifyCodeChanged(value: String) {
        _uiState.update { it.copy(verifyCodeInput = value, verifyError = null) }
    }

    fun verifyDocumentCode() {
        val code = _uiState.value.verifyCodeInput.trim()
        if (code.isBlank()) {
            _uiState.update { it.copy(verifyError = "Enter a verification code (e.g. VER-...).") }
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(isVerifying = true, verifyError = null, verificationResult = null) }
            runCatching { campusApiService.verifyDocument(code) }
                .onSuccess { res ->
                    _uiState.update { it.copy(isVerifying = false, verificationResult = res) }
                }
                .onFailure { err ->
                    val (_, msg) = NetworkErrorMapper.toMessage(err)
                    _uiState.update { it.copy(isVerifying = false, verifyError = msg) }
                }
        }
    }

    fun refresh() {
        val kind = _uiState.value.kindFilter
        viewModelScope.launch {
            _uiState.update { it.copy(docsState = UiState.Loading, downloadError = null) }
            runCatching { campusApiService.listDocuments(kind = kind) }
                .onSuccess { list -> _uiState.update { it.copy(docsState = UiState.Success(list)) } }
                .onFailure { t ->
                    val (code, msg) = NetworkErrorMapper.toMessage(t)
                    _uiState.update { it.copy(docsState = UiState.Error(msg, code)) }
                }
        }
    }

    fun openDocument(context: Context, doc: DocumentDto) {
        viewModelScope.launch {
            _uiState.update { it.copy(downloadError = null, downloadMessage = "Downloading ${doc.originalFilename}...") }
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
            }.onSuccess { saved ->
                _uiState.update { it.copy(downloadMessage = "Opened $saved.") }
            }.onFailure { err ->
                val (_, msg) = NetworkErrorMapper.toMessage(err)
                _uiState.update { it.copy(downloadMessage = null, downloadError = msg) }
            }
        }
    }
}