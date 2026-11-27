package com.campusone.android.feature.requests

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.campusone.android.core.common.NetworkErrorMapper
import com.campusone.android.core.common.UiState
import com.campusone.android.core.network.CampusApiService
import com.campusone.android.core.network.RequestDto
import com.campusone.android.core.security.AuthSessionStore
import com.campusone.android.core.sync.OfflineOutboxStore
import com.campusone.android.core.sync.QueuedRequestDraft
import com.campusone.android.core.sync.SyncStateHolder
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.drop
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class RequestsUiState(
    val selectedStatus: String? = null,
    val isTeacher: Boolean = false,
    val listState: UiState<List<RequestDto>> = UiState.Loading,
    val pendingDrafts: List<QueuedRequestDraft> = emptyList(),
    val isSyncingOutbox: Boolean = false,
    val syncFeedback: String? = null,
    val syncError: String? = null,
    val showingCachedSnapshot: Boolean = false,
    val cachedAtIso: String? = null
)

@HiltViewModel
class RequestsViewModel @Inject constructor(
    private val campusApiService: CampusApiService,
    private val sessionStore: AuthSessionStore,
    private val outboxStore: OfflineOutboxStore,
    private val syncStateHolder: SyncStateHolder
) : ViewModel() {

    private val _uiState = MutableStateFlow(RequestsUiState(isTeacher = sessionStore.currentUser()?.role == "teacher"))
    val uiState: StateFlow<RequestsUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            val uid = sessionStore.currentUser()?.id.orEmpty()
            if (uid.isNotBlank()) {
                outboxStore.draftsForUser(uid).collect { drafts ->
                    _uiState.update { it.copy(pendingDrafts = drafts) }
                }
            }
        }
        viewModelScope.launch {
            syncStateHolder.state
                .map { it.latestRequestUpdatedAt }
                .distinctUntilChanged()
                .drop(1)
                .collect { updatedAt ->
                    if (!updatedAt.isNullOrBlank()) {
                        refresh()
                    }
                }
        }
        refresh()
    }

    fun selectStatus(status: String?) {
        _uiState.update { it.copy(selectedStatus = status) }
        refresh()
    }

    fun syncOutbox() {
        val uid = sessionStore.currentUser()?.id.orEmpty()
        if (uid.isBlank()) return
        viewModelScope.launch {
            _uiState.update { it.copy(isSyncingOutbox = true, syncError = null, syncFeedback = null) }
            val result = outboxStore.flushPending(uid, campusApiService)
            _uiState.update {
                it.copy(
                    isSyncingOutbox = false,
                    syncFeedback = if (result.syncedCount > 0) "Synced ${result.syncedCount} queued request(s)." else null,
                    syncError = result.lastError
                )
            }
            if (result.syncedCount > 0) {
                refresh()
            }
        }
    }

    fun refresh() {
        val statusFilter = _uiState.value.selectedStatus
        viewModelScope.launch {
            _uiState.update {
                it.copy(
                    isTeacher = sessionStore.currentUser()?.role == "teacher",
                    listState = UiState.Loading,
                    showingCachedSnapshot = false
                )
            }
            runCatching { campusApiService.listRequests(status = statusFilter, page = 1, pageSize = 50).items }
                .onSuccess { items ->
                    if (statusFilter == null) {
                        syncStateHolder.updateCachedRequests(items)
                    }
                    _uiState.update {
                        it.copy(
                            listState = UiState.Success(items),
                            showingCachedSnapshot = false,
                            cachedAtIso = null
                        )
                    }
                }
                .onFailure { t ->
                    val (code, msg) = NetworkErrorMapper.toMessage(t)
                    val cached = syncStateHolder.state.value.cachedRequests
                    val filteredCached = if (statusFilter == null) cached else cached.filter { it.status == statusFilter }
                    if (code in setOf("CONNECTION_FAILED", "TIMEOUT") && cached.isNotEmpty()) {
                        syncStateHolder.markServerUnreachable()
                        _uiState.update {
                            it.copy(
                                listState = UiState.Success(filteredCached),
                                showingCachedSnapshot = true,
                                cachedAtIso = syncStateHolder.state.value.cachedRequestsAtIso,
                                syncError = "$msg Showing read-only cached view."
                            )
                        }
                    } else {
                        _uiState.update { it.copy(listState = UiState.Error(msg, code)) }
                    }
                }
        }
    }
}
