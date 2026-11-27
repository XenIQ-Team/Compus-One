package com.campusone.android.feature.auth

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.campusone.android.BuildConfig
import com.campusone.android.core.common.NetworkErrorMapper
import com.campusone.android.core.common.UiState
import com.campusone.android.core.config.ServerConfigRepository
import com.campusone.android.core.network.CampusApiService
import com.campusone.android.core.network.HealthResponseDto
import com.campusone.android.core.network.HeartbeatRequestDto
import com.campusone.android.core.network.LoginRequestDto
import com.campusone.android.core.network.LogoutRequestDto
import com.campusone.android.core.network.NetworkConnectivityMonitor
import com.campusone.android.core.network.RegisterRequestDto
import com.campusone.android.core.network.SystemApiService
import com.campusone.android.core.security.AuthSessionStore
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class LoginUiState(
    val serverUrl: String = "",
    val healthState: UiState<HealthResponseDto> = UiState.Idle,
    val identifier: String = "",
    val password: String = "",
    val identifierError: String? = null,
    val passwordError: String? = null,
    val isSubmitting: Boolean = false,
    val submitError: String? = null,
    val infoBanner: String? = null
) {
    val detectedEnvironment: String?
        get() = (healthState as? UiState.Success)?.data?.environment?.lowercase()

    val isDemoEnvironment: Boolean
        get() = detectedEnvironment == AuthViewModel.DEMO_ENVIRONMENT

    val isProductionEnvironment: Boolean
        get() = detectedEnvironment == "production"
}

data class RegisterUiState(
    val institutionalId: String = "",
    val fullName: String = "",
    val email: String = "",
    val phone: String = "",
    val password: String = "",
    val isSubmitting: Boolean = false,
    val errorMessage: String? = null,
    val createdMessage: String? = null
)

@HiltViewModel
class AuthViewModel internal constructor(
    private val configRepository: ServerConfigRepository,
    private val systemApiService: SystemApiService,
    private val campusApiService: CampusApiService,
    private val sessionStore: AuthSessionStore,
    val isNetworkOnline: StateFlow<Boolean>,
    autoRefreshOnInit: Boolean = true
) : ViewModel() {

    @Inject
    constructor(
        configRepository: ServerConfigRepository,
        systemApiService: SystemApiService,
        campusApiService: CampusApiService,
        sessionStore: AuthSessionStore,
        connectivityMonitor: NetworkConnectivityMonitor
    ) : this(
        configRepository = configRepository,
        systemApiService = systemApiService,
        campusApiService = campusApiService,
        sessionStore = sessionStore,
        isNetworkOnline = connectivityMonitor.isOnline,
        autoRefreshOnInit = true
    )

    companion object {
        const val DEMO_ENVIRONMENT = "demo"
        const val DEMO_STUDENT_IDENTIFIER = "STU-DEMO-01"
        const val DEMO_STUDENT_PASSWORD = "DemoStudent!2026"
    }

    private val _loginState = MutableStateFlow(LoginUiState())
    val loginState: StateFlow<LoginUiState> = _loginState.asStateFlow()

    private val _registerState = MutableStateFlow(RegisterUiState())
    val registerState: StateFlow<RegisterUiState> = _registerState.asStateFlow()

    init {
        if (autoRefreshOnInit) {
            refreshServerStatus()
        }
    }

    fun refreshServerStatus() {
        viewModelScope.launch {
            val url = configRepository.configFlow.first().serverBaseUrl
            _loginState.update { it.copy(serverUrl = url, healthState = UiState.Loading) }
            runCatching { systemApiService.getHealth() }
                .onSuccess { h -> _loginState.update { it.copy(healthState = UiState.Success(h)) } }
                .onFailure { t ->
                    val (code, msg) = NetworkErrorMapper.toMessage(t)
                    _loginState.update { it.copy(healthState = UiState.Error(msg, code)) }
                }
        }
    }

    fun setSessionExpiredBanner(message: String?) {
        if (!message.isNullOrBlank()) {
            _loginState.update { it.copy(infoBanner = message) }
        }
    }

    fun onIdentifierChanged(v: String) {
        _loginState.update { it.copy(identifier = v, identifierError = null, submitError = null) }
    }

    fun onPasswordChanged(v: String) {
        _loginState.update { it.copy(password = v, passwordError = null, submitError = null) }
    }

    fun submitLogin() {
        val s = _loginState.value
        if (s.isSubmitting) return
        val ident = s.identifier.trim()
        val pw = s.password
        var valid = true
        if (ident.isBlank()) {
            _loginState.update { it.copy(identifierError = "Enter your email or institutional ID.") }
            valid = false
        }
        if (pw.isBlank()) {
            _loginState.update { it.copy(passwordError = "Enter your password.") }
            valid = false
        }
        if (!valid) return

        viewModelScope.launch {
            _loginState.update { it.copy(isSubmitting = true, submitError = null, infoBanner = null) }
            executeLogin(ident, pw)
        }
    }

    fun submitDemoStudentLogin() {
        if (_loginState.value.isSubmitting) return
        viewModelScope.launch {
            _loginState.update {
                it.copy(
                    isSubmitting = true,
                    identifierError = null,
                    passwordError = null,
                    submitError = null,
                    infoBanner = null
                )
            }
            val url = configRepository.configFlow.first().serverBaseUrl
            val verifiedHealth = runCatching { systemApiService.getHealth() }
            val health = verifiedHealth.getOrNull()
            if (health == null) {
                val err = verifiedHealth.exceptionOrNull()
                val (code, msg) = NetworkErrorMapper.toMessage(err ?: IllegalStateException("Backend unavailable"))
                _loginState.update {
                    it.copy(
                        serverUrl = url,
                        healthState = UiState.Error(msg, code),
                        isSubmitting = false,
                        submitError = "Demo Login unavailable: could not verify demo backend ($msg)."
                    )
                }
                return@launch
            }
            _loginState.update { it.copy(serverUrl = url, healthState = UiState.Success(health)) }
            if (health.environment.lowercase() != DEMO_ENVIRONMENT) {
                _loginState.update {
                    it.copy(
                        isSubmitting = false,
                        submitError = "Demo Login is disabled for '${health.environment}' backends. Connect to an isolated CAMPUS ONE demo server."
                    )
                }
                return@launch
            }
            _loginState.update {
                it.copy(
                    identifier = DEMO_STUDENT_IDENTIFIER,
                    password = ""
                )
            }
            executeLogin(DEMO_STUDENT_IDENTIFIER, DEMO_STUDENT_PASSWORD)
        }
    }

    private suspend fun executeLogin(ident: String, pw: String) {
        val deviceId = configRepository.getOrCreateDeviceId()
        runCatching {
            campusApiService.login(
                LoginRequestDto(
                    identifier = ident,
                    password = pw,
                    deviceId = deviceId,
                    platform = "android",
                    appVersion = BuildConfig.VERSION_NAME
                )
            )
        }.onSuccess { tokenPair ->
            if (tokenPair.user.role !in setOf("student", "teacher")) {
                // Persist temporarily so logout revokes server session cleanly, then clear.
                sessionStore.saveSession(tokenPair)
                runCatching {
                    campusApiService.logout(LogoutRequestDto(tokenPair.refreshToken, deviceId))
                }
                sessionStore.clearSession()
                _loginState.update {
                    it.copy(
                        isSubmitting = false,
                        submitError = "Administrator accounts must use the CAMPUS ONE Desktop console."
                    )
                }
                return@onSuccess
            }
            sessionStore.saveSession(tokenPair)
            runCatching {
                campusApiService.heartbeat(
                    HeartbeatRequestDto(
                        deviceId = deviceId,
                        platform = "android",
                        appVersion = BuildConfig.VERSION_NAME
                    )
                )
            }
            _loginState.update { it.copy(isSubmitting = false, password = "") }
        }.onFailure { throwable ->
            val (_, msg) = NetworkErrorMapper.toMessage(throwable)
            _loginState.update { it.copy(isSubmitting = false, submitError = msg) }
        }
    }

    // --- Self-registration ---
    fun updateRegisterField(
        institutionalId: String? = null,
        fullName: String? = null,
        email: String? = null,
        phone: String? = null,
        password: String? = null
    ) {
        _registerState.update {
            it.copy(
                institutionalId = institutionalId ?: it.institutionalId,
                fullName = fullName ?: it.fullName,
                email = email ?: it.email,
                phone = phone ?: it.phone,
                password = password ?: it.password,
                errorMessage = null
            )
        }
    }

    fun submitRegister() {
        val r = _registerState.value
        if (r.institutionalId.trim().length < 2 ||
            r.fullName.trim().length < 2 ||
            !r.email.contains("@") ||
            r.password.length < 8
        ) {
            _registerState.update {
                it.copy(errorMessage = "Complete all required fields with a valid email and >= 8 char password.")
            }
            return
        }
        viewModelScope.launch {
            _registerState.update { it.copy(isSubmitting = true, errorMessage = null, createdMessage = null) }
            runCatching {
                campusApiService.register(
                    RegisterRequestDto(
                        institutionalId = r.institutionalId.trim(),
                        email = r.email.trim(),
                        fullName = r.fullName.trim(),
                        password = r.password,
                        phone = r.phone.trim().ifBlank { null }
                    )
                )
            }.onSuccess { user ->
                _registerState.update {
                    it.copy(
                        isSubmitting = false,
                        password = "",
                        createdMessage = "Account created for ${user.fullName} (status: ${user.status})."
                    )
                }
            }.onFailure { throwable ->
                val (_, msg) = NetworkErrorMapper.toMessage(throwable)
                _registerState.update { it.copy(isSubmitting = false, errorMessage = msg) }
            }
        }
    }
}
