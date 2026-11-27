package com.campusone.android.feature.dashboard

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.campusone.android.core.common.NetworkErrorMapper
import com.campusone.android.core.common.UiState
import com.campusone.android.core.config.ServerConfigRepository
import com.campusone.android.core.network.AnnouncementDto
import com.campusone.android.core.network.AuthUserDto
import com.campusone.android.core.network.CampusApiService
import com.campusone.android.core.network.DashboardStatsDto
import com.campusone.android.core.network.HealthResponseDto
import com.campusone.android.core.network.NetworkConnectivityMonitor
import com.campusone.android.core.network.SystemApiService
import com.campusone.android.core.security.AuthSessionStore
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class DashboardPayload(
    val user: AuthUserDto,
    val stats: DashboardStatsDto,
    val announcements: List<AnnouncementDto>,
    val health: HealthResponseDto?
)

data class DashboardUiState(
    val serverUrl: String = "",
    val state: UiState<DashboardPayload> = UiState.Loading
)

@HiltViewModel
class DashboardViewModel @Inject constructor(
    private val configRepository: ServerConfigRepository,
    private val sessionStore: AuthSessionStore,
    private val campusApiService: CampusApiService,
    private val systemApiService: SystemApiService,
    connectivityMonitor: NetworkConnectivityMonitor
) : ViewModel() {

    val isOnline: StateFlow<Boolean> = connectivityMonitor.isOnline

    private val _uiState = MutableStateFlow(DashboardUiState())
    val uiState: StateFlow<DashboardUiState> = _uiState.asStateFlow()

    init {
        refresh()
    }

    fun refresh() {
        viewModelScope.launch {
            val url = configRepository.configFlow.first().serverBaseUrl
            _uiState.update { it.copy(serverUrl = url, state = UiState.Loading) }
            val user = sessionStore.currentUser()
            if (user == null) {
                _uiState.update { it.copy(state = UiState.Error("Not authenticated.", "UNAUTHORIZED")) }
                return@launch
            }
            runCatching {
                val statsDef = async { campusApiService.getDashboard() }
                val annsDef = async { campusApiService.listAnnouncements(limit = 5) }
                val healthDef = async { runCatching { systemApiService.getHealth() }.getOrNull() }
                DashboardPayload(
                    user = user,
                    stats = statsDef.await(),
                    announcements = annsDef.await(),
                    health = healthDef.await()
                )
            }.onSuccess { payload ->
                _uiState.update { it.copy(state = UiState.Success(payload)) }
            }.onFailure { throwable ->
                val (code, msg) = NetworkErrorMapper.toMessage(throwable)
                _uiState.update { it.copy(state = UiState.Error(msg, code)) }
            }
        }
    }
}
