package com.campusone.android.core.sync

import com.campusone.android.core.network.AdministrativeServiceDto
import com.campusone.android.core.network.RequestDto
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import java.time.Instant
import javax.inject.Inject
import javax.inject.Singleton

data class SyncSnapshotState(
    val isServerReachable: Boolean = true,
    val lastSyncedIso: String? = null,
    val unreadNotifications: Int = 0,
    val unreadMessages: Int = 0,
    val pendingRequestsCount: Int = 0,
    val latestRequestUpdatedAt: String? = null,
    val latestNotificationAt: String? = null,
    val latestMessageAt: String? = null,
    val cachedRequests: List<RequestDto> = emptyList(),
    val cachedRequestsAtIso: String? = null,
    val cachedServices: List<AdministrativeServiceDto> = emptyList()
)

/**
 * Ephemeral in-memory synchronization state & read cache (never authoritative; cleared cleanly on logout).
 */
@Singleton
class SyncStateHolder @Inject constructor() {

    private val _state = MutableStateFlow(SyncSnapshotState())
    val state: StateFlow<SyncSnapshotState> = _state.asStateFlow()

    fun markSyncSuccess(
        unreadCount: Int,
        pendingCount: Int,
        unreadMessages: Int = 0,
        latestRequestUpdatedAt: String? = null,
        latestNotificationAt: String? = null,
        latestMessageAt: String? = null
    ) {
        _state.update {
            it.copy(
                isServerReachable = true,
                lastSyncedIso = Instant.now().toString(),
                unreadNotifications = unreadCount,
                unreadMessages = unreadMessages,
                pendingRequestsCount = pendingCount,
                latestRequestUpdatedAt = latestRequestUpdatedAt ?: it.latestRequestUpdatedAt,
                latestNotificationAt = latestNotificationAt ?: it.latestNotificationAt,
                latestMessageAt = latestMessageAt ?: it.latestMessageAt
            )
        }
    }

    fun markServerUnreachable() {
        _state.update { it.copy(isServerReachable = false) }
    }

    fun updateCachedRequests(items: List<RequestDto>) {
        _state.update {
            it.copy(
                isServerReachable = true,
                cachedRequests = items,
                cachedRequestsAtIso = Instant.now().toString()
            )
        }
    }

    fun updateCachedServices(items: List<AdministrativeServiceDto>) {
        _state.update { it.copy(cachedServices = items) }
    }

    fun clearAll() {
        _state.value = SyncSnapshotState()
    }
}
