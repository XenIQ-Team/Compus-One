package com.campusone.android.core.sync

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.campusone.android.core.config.ServerConfigRepository
import com.campusone.android.core.network.CampusApiService
import com.campusone.android.core.network.NetworkConnectivityMonitor
import com.campusone.android.core.security.AuthSessionStore
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import javax.inject.Inject

data class MainSyncBannerUi(
    val isOnline: Boolean = true,
    val isServerReachable: Boolean = true,
    val serverUrl: String = "",
    val unreadNotifications: Int = 0,
    val unreadMessages: Int = 0
)

@HiltViewModel
class MainSyncViewModel @Inject constructor(
    private val campusApiService: CampusApiService,
    private val sessionStore: AuthSessionStore,
    private val outboxStore: OfflineOutboxStore,
    private val syncStateHolder: SyncStateHolder,
    connectivityMonitor: NetworkConnectivityMonitor,
    configRepository: ServerConfigRepository
) : ViewModel() {

    val syncBannerState: StateFlow<MainSyncBannerUi> = combine(
        connectivityMonitor.isOnline,
        configRepository.configFlow,
        syncStateHolder.state
    ) { online, cfg, snap ->
        MainSyncBannerUi(
            isOnline = online,
            isServerReachable = snap.isServerReachable,
            serverUrl = cfg.serverBaseUrl,
            unreadNotifications = snap.unreadNotifications,
            unreadMessages = snap.unreadMessages
        )
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), MainSyncBannerUi())

    init {
        viewModelScope.launch {
            while (isActive) {
                pollSyncOnce()
                delay(25_000L)
            }
        }
    }

    fun pollSyncOnce() {
        val uid = sessionStore.currentUser()?.id ?: return
        viewModelScope.launch {
            runCatching { campusApiService.getSyncStatus() }
                .onSuccess { status ->
                    syncStateHolder.markSyncSuccess(
                        unreadCount = status.unreadNotifications,
                        pendingCount = status.pendingRequestsCount,
                        unreadMessages = status.unreadMessages,
                        latestRequestUpdatedAt = status.latestRequestUpdatedAt,
                        latestNotificationAt = status.latestNotificationAt,
                        latestMessageAt = status.latestMessageAt
                    )
                    // Safely attempt idempotent outbox flush once backend is reachable
                    outboxStore.flushPending(uid, campusApiService)
                }
                .onFailure {
                    syncStateHolder.markServerUnreachable()
                }
        }
    }
}
