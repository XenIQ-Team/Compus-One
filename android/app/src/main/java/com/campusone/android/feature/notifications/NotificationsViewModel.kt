package com.campusone.android.feature.notifications

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.campusone.android.core.common.NetworkErrorMapper
import com.campusone.android.core.common.UiState
import com.campusone.android.core.network.AnnouncementDto
import com.campusone.android.core.network.CampusApiService
import com.campusone.android.core.network.MessageContactDto
import com.campusone.android.core.network.MessageReplyCreateDto
import com.campusone.android.core.network.MessageThreadCreateDto
import com.campusone.android.core.network.MessageThreadDetailDto
import com.campusone.android.core.network.MessageThreadSummaryDto
import com.campusone.android.core.network.NotificationDto
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class NotificationsPayload(
    val notifications: List<NotificationDto>,
    val unreadCount: Int,
    val announcements: List<AnnouncementDto>,
    val threads: List<MessageThreadSummaryDto> = emptyList(),
    val contacts: List<MessageContactDto> = emptyList()
)

data class NotificationsUiState(
    val selectedTab: Int = 0,
    val dataState: UiState<NotificationsPayload> = UiState.Loading,
    val activeThread: UiState<MessageThreadDetailDto>? = null,
    val isSendingMessage: Boolean = false,
    val banner: String? = null,
    val actionError: String? = null
)

@HiltViewModel
class NotificationsViewModel @Inject constructor(
    private val campusApiService: CampusApiService
) : ViewModel() {

    private val _uiState = MutableStateFlow(NotificationsUiState())
    val uiState: StateFlow<NotificationsUiState> = _uiState.asStateFlow()

    init {
        refresh()
    }

    fun selectTab(tab: Int) {
        _uiState.update { it.copy(selectedTab = tab, actionError = null) }
    }

    fun clearBanner() {
        _uiState.update { it.copy(banner = null, actionError = null) }
    }

    fun refresh() {
        viewModelScope.launch {
            _uiState.update { it.copy(dataState = UiState.Loading, actionError = null) }
            runCatching {
                val nDef = async { campusApiService.listNotifications(limit = 50) }
                val aDef = async { campusApiService.listAnnouncements(limit = 50) }
                val tDef = async { runCatching { campusApiService.listMessageThreads(limit = 50) }.getOrDefault(emptyList()) }
                val cDef = async { runCatching { campusApiService.listMessageContacts() }.getOrDefault(emptyList()) }
                val nList = nDef.await()
                NotificationsPayload(
                    notifications = nList.items,
                    unreadCount = nList.unreadCount,
                    announcements = aDef.await(),
                    threads = tDef.await(),
                    contacts = cDef.await()
                )
            }.onSuccess { payload ->
                _uiState.update { it.copy(dataState = UiState.Success(payload)) }
            }.onFailure { t ->
                val (code, msg) = NetworkErrorMapper.toMessage(t)
                _uiState.update { it.copy(dataState = UiState.Error(msg, code)) }
            }
        }
    }

    fun markNotificationRead(id: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(actionError = null) }
            runCatching { campusApiService.markNotificationRead(id) }
                .onSuccess { refresh() }
                .onFailure { t ->
                    val (_, msg) = NetworkErrorMapper.toMessage(t)
                    _uiState.update { it.copy(actionError = msg) }
                }
        }
    }

    fun markAllRead() {
        viewModelScope.launch {
            _uiState.update { it.copy(actionError = null) }
            runCatching { campusApiService.markAllNotificationsRead() }
                .onSuccess { msg ->
                    _uiState.update { it.copy(banner = msg.message) }
                    refresh()
                }
                .onFailure { t ->
                    val (_, msg) = NetworkErrorMapper.toMessage(t)
                    _uiState.update { it.copy(actionError = msg) }
                }
        }
    }

    fun markAnnouncementRead(id: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(actionError = null) }
            runCatching { campusApiService.markAnnouncementRead(id) }
                .onSuccess { refresh() }
                .onFailure { t ->
                    val (_, msg) = NetworkErrorMapper.toMessage(t)
                    _uiState.update { it.copy(actionError = msg) }
                }
        }
    }

    fun openThread(threadId: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(activeThread = UiState.Loading, actionError = null) }
            runCatching {
                val detail = campusApiService.getMessageThread(threadId)
                runCatching { campusApiService.markMessageThreadRead(threadId) }
                detail
            }.onSuccess { detail ->
                _uiState.update { it.copy(activeThread = UiState.Success(detail)) }
                refresh()
            }.onFailure { t ->
                val (code, msg) = NetworkErrorMapper.toMessage(t)
                _uiState.update { it.copy(activeThread = UiState.Error(msg, code)) }
            }
        }
    }

    fun closeThread() {
        _uiState.update { it.copy(activeThread = null) }
    }

    fun createThread(recipientId: String, body: String, onDone: () -> Unit) {
        val trimmed = body.trim()
        if (recipientId.isBlank() || trimmed.isBlank()) {
            _uiState.update { it.copy(actionError = "Select a recipient and enter a message.") }
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(isSendingMessage = true, actionError = null) }
            runCatching {
                campusApiService.createMessageThread(
                    MessageThreadCreateDto(recipientId = recipientId, body = trimmed)
                )
            }.onSuccess { created ->
                _uiState.update {
                    it.copy(
                        isSendingMessage = false,
                        activeThread = UiState.Success(created),
                        banner = "Message sent to ${created.counterpartName}."
                    )
                }
                onDone()
                refresh()
            }.onFailure { t ->
                val (_, msg) = NetworkErrorMapper.toMessage(t)
                _uiState.update { it.copy(isSendingMessage = false, actionError = msg) }
            }
        }
    }

    fun sendReply(threadId: String, body: String, onDone: () -> Unit) {
        val trimmed = body.trim()
        if (trimmed.isBlank()) {
            _uiState.update { it.copy(actionError = "Enter a reply message.") }
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(isSendingMessage = true, actionError = null) }
            runCatching {
                campusApiService.replyMessageThread(threadId, MessageReplyCreateDto(trimmed))
                campusApiService.getMessageThread(threadId)
            }.onSuccess { updated ->
                _uiState.update {
                    it.copy(
                        isSendingMessage = false,
                        activeThread = UiState.Success(updated),
                        banner = "Reply sent."
                    )
                }
                onDone()
                refresh()
            }.onFailure { t ->
                val (_, msg) = NetworkErrorMapper.toMessage(t)
                _uiState.update { it.copy(isSendingMessage = false, actionError = msg) }
            }
        }
    }
}
