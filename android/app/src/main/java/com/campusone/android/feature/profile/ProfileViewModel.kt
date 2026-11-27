package com.campusone.android.feature.profile

import android.content.Context
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.campusone.android.core.common.DocumentViewerHelper
import com.campusone.android.core.common.NetworkErrorMapper
import com.campusone.android.core.common.UiState
import com.campusone.android.core.config.ServerConfigRepository
import com.campusone.android.core.config.ThemeMode
import com.campusone.android.core.network.AuthUserDto
import com.campusone.android.core.network.CampusApiService
import com.campusone.android.core.network.ChangePasswordRequestDto
import com.campusone.android.core.network.LogoutRequestDto
import com.campusone.android.core.network.ProfileUpdateRequestDto
import com.campusone.android.core.security.AuthSessionStore
import com.campusone.android.core.sync.OfflineOutboxStore
import com.campusone.android.core.sync.SyncStateHolder
import dagger.hilt.android.lifecycle.HiltViewModel
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class ProfileUiState(
    val profileState: UiState<AuthUserDto> = UiState.Loading,
    val phoneInput: String = "",
    val preferredTheme: String = "system",
    val isSaving: Boolean = false,
    val statusMessage: String? = null,
    val errorMessage: String? = null
)

@HiltViewModel
class ProfileViewModel @Inject constructor(
    @ApplicationContext private val appContext: Context,
    private val campusApiService: CampusApiService,
    private val sessionStore: AuthSessionStore,
    private val configRepository: ServerConfigRepository,
    private val outboxStore: OfflineOutboxStore,
    private val syncStateHolder: SyncStateHolder
) : ViewModel() {

    private val _uiState = MutableStateFlow(ProfileUiState())
    val uiState: StateFlow<ProfileUiState> = _uiState.asStateFlow()

    init {
        refresh()
    }

    fun refresh() {
        viewModelScope.launch {
            _uiState.update { it.copy(profileState = UiState.Loading, errorMessage = null) }
            runCatching { campusApiService.getProfile() }
                .onSuccess { user ->
                    sessionStore.updateUser(user)
                    _uiState.update {
                        it.copy(
                            profileState = UiState.Success(user),
                            phoneInput = user.phone.orEmpty(),
                            preferredTheme = user.preferredTheme
                        )
                    }
                }
                .onFailure { t ->
                    val cached = sessionStore.currentUser()
                    if (cached != null) {
                        _uiState.update {
                            it.copy(
                                profileState = UiState.Success(cached),
                                phoneInput = cached.phone.orEmpty(),
                                preferredTheme = cached.preferredTheme
                            )
                        }
                    } else {
                        val (code, msg) = NetworkErrorMapper.toMessage(t)
                        _uiState.update { it.copy(profileState = UiState.Error(msg, code)) }
                    }
                }
        }
    }

    fun onPhoneChanged(phone: String) {
        _uiState.update { it.copy(phoneInput = phone, statusMessage = null, errorMessage = null) }
    }

    fun saveProfile() {
        val s = _uiState.value
        viewModelScope.launch {
            _uiState.update { it.copy(isSaving = true, errorMessage = null, statusMessage = null) }
            runCatching {
                campusApiService.updateProfile(
                    ProfileUpdateRequestDto(
                        phone = s.phoneInput.trim().ifBlank { null },
                        preferredTheme = s.preferredTheme
                    )
                )
            }.onSuccess { updated ->
                sessionStore.updateUser(updated)
                _uiState.update {
                    it.copy(
                        isSaving = false,
                        profileState = UiState.Success(updated),
                        statusMessage = "Profile updated."
                    )
                }
            }.onFailure { t ->
                val (_, msg) = NetworkErrorMapper.toMessage(t)
                _uiState.update { it.copy(isSaving = false, errorMessage = msg) }
            }
        }
    }

    fun setThemePreference(mode: ThemeMode) {
        viewModelScope.launch {
            configRepository.saveThemeMode(mode)
            _uiState.update { it.copy(preferredTheme = mode.name.lowercase()) }
        }
    }

    fun changePassword(current: String, next: String, confirm: String, onSuccess: () -> Unit) {
        if (current.isBlank() || next.length < 8 || next != confirm) {
            _uiState.update { it.copy(errorMessage = "Enter current password and matching >= 8 character new passwords.") }
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(isSaving = true, errorMessage = null, statusMessage = null) }
            runCatching {
                campusApiService.changePassword(ChangePasswordRequestDto(current, next))
            }.onSuccess { msg ->
                val uid = sessionStore.currentUser()?.id
                if (!uid.isNullOrBlank()) {
                    outboxStore.clearForUser(uid)
                }
                syncStateHolder.clearAll()
                DocumentViewerHelper.clearCachedDocuments(appContext)
                _uiState.update { it.copy(isSaving = false, statusMessage = msg.message) }
                onSuccess()
                sessionStore.clearSession("Password updated. Please sign in with your new password.")
            }.onFailure { t ->
                val (_, msg) = NetworkErrorMapper.toMessage(t)
                _uiState.update { it.copy(isSaving = false, errorMessage = msg) }
            }
        }
    }

    fun logout() {
        viewModelScope.launch {
            val deviceId = configRepository.getOrCreateDeviceId()
            val rt = sessionStore.currentRefreshToken()
            val uid = sessionStore.currentUser()?.id
            runCatching { campusApiService.logout(LogoutRequestDto(refreshToken = rt, deviceId = deviceId)) }
            if (!uid.isNullOrBlank()) {
                outboxStore.clearForUser(uid)
            }
            syncStateHolder.clearAll()
            DocumentViewerHelper.clearCachedDocuments(appContext)
            sessionStore.clearSession()
        }
    }
}
