package com.campusone.android.feature.serverconfig

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.campusone.android.core.common.NetworkErrorMapper
import com.campusone.android.core.common.UiState
import com.campusone.android.core.config.ServerConfigRepository
import com.campusone.android.core.config.ServerUrlValidator
import com.campusone.android.core.network.DiscoveredLanServer
import com.campusone.android.core.network.HealthResponseDto
import com.campusone.android.core.network.LanDiscoveryClient
import com.campusone.android.core.network.SystemApiService
import com.campusone.android.core.security.AuthSessionStore
import com.campusone.android.core.sync.OfflineOutboxStore
import com.campusone.android.core.sync.SyncStateHolder
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class ServerConfigUiState(
    val urlInput: String = "",
    val fieldError: String? = null,
    val localhostWarning: String? = null,
    val isScanningLan: Boolean = false,
    val discoveredServers: List<DiscoveredLanServer> = emptyList(),
    val scanNote: String? = null,
    val connectionState: UiState<HealthResponseDto> = UiState.Idle
)

@HiltViewModel
class ServerConfigViewModel @Inject constructor(
    private val configRepository: ServerConfigRepository,
    private val systemApiService: SystemApiService,
    private val sessionStore: AuthSessionStore,
    private val outboxStore: OfflineOutboxStore,
    private val syncStateHolder: SyncStateHolder
) : ViewModel() {

    private val _uiState = MutableStateFlow(ServerConfigUiState())
    val uiState: StateFlow<ServerConfigUiState> = _uiState.asStateFlow()

    @Volatile
    private var userEditedUrl = false

    init {
        viewModelScope.launch {
            val saved = configRepository.configFlow.first().serverBaseUrl
            if (saved.isNotBlank()) {
                val validation = ServerUrlValidator.validate(saved)
                _uiState.update { cur ->
                    if (userEditedUrl || cur.urlInput.isNotBlank()) cur
                    else cur.copy(
                        urlInput = saved,
                        fieldError = null,
                        localhostWarning = validation.warningMessage
                    )
                }
            }
        }
    }

    fun onUrlChanged(newValue: String) {
        userEditedUrl = true
        val validation = ServerUrlValidator.validate(newValue)
        _uiState.update {
            it.copy(
                urlInput = newValue,
                fieldError = null,
                localhostWarning = validation.warningMessage
            )
        }
    }

    fun scanLan() {
        viewModelScope.launch {
            _uiState.update { it.copy(isScanningLan = true, scanNote = null) }
            runCatching { LanDiscoveryClient.discover() }
                .onSuccess { list ->
                    _uiState.update {
                        it.copy(
                            isScanningLan = false,
                            discoveredServers = list,
                            scanNote = if (list.isEmpty()) {
                                "No CAMPUS ONE servers responded on UDP 41234. Enter the IP shown in Desktop Server Control Center."
                            } else {
                                "Found ${list.size} CAMPUS ONE server(s) on LAN. Tap one below to fill URL."
                            }
                        )
                    }
                }
                .onFailure { err ->
                    _uiState.update {
                        it.copy(
                            isScanningLan = false,
                            scanNote = "LAN scan unavailable: ${err.message ?: "UDP blocked"}."
                        )
                    }
                }
        }
    }

    fun testAndSaveConnection(onSuccess: () -> Unit) {
        val validation = ServerUrlValidator.validate(_uiState.value.urlInput)
        if (!validation.isValid) {
            _uiState.update { it.copy(fieldError = validation.errorMessage) }
            return
        }

        viewModelScope.launch {
            _uiState.update {
                it.copy(
                    fieldError = null,
                    localhostWarning = validation.warningMessage,
                    connectionState = UiState.Loading
                )
            }
            val previousUrl = configRepository.getCurrentServerUrl()
            configRepository.saveServerUrl(validation.normalizedUrl)
            runCatching {
                systemApiService.getHealth()
            }.onSuccess { health ->
                if (previousUrl.isNotBlank() && previousUrl != validation.normalizedUrl) {
                    val uid = sessionStore.currentUser()?.id
                    if (!uid.isNullOrBlank()) {
                        outboxStore.clearForUser(uid)
                    }
                    syncStateHolder.clearAll()
                    sessionStore.clearSession("Server URL changed; please sign in on the new server.")
                }
                _uiState.update { it.copy(connectionState = UiState.Success(health)) }
                onSuccess()
            }.onFailure { throwable ->
                configRepository.saveServerUrl(previousUrl)
                val (code, msg) = NetworkErrorMapper.toMessage(throwable)
                _uiState.update { it.copy(connectionState = UiState.Error(msg, code)) }
            }
        }
    }
}
