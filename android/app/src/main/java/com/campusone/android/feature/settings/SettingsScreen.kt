package com.campusone.android.feature.settings

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.campusone.android.BuildConfig
import com.campusone.android.core.common.NetworkErrorMapper
import com.campusone.android.core.common.UiState
import com.campusone.android.core.config.AppServerConfig
import com.campusone.android.core.config.ServerConfigRepository
import com.campusone.android.core.config.ThemeMode
import com.campusone.android.core.designsystem.CampusBadge
import com.campusone.android.core.designsystem.CampusBadgeTone
import com.campusone.android.core.designsystem.CampusButton
import com.campusone.android.core.designsystem.CampusButtonVariant
import com.campusone.android.core.designsystem.CampusCard
import com.campusone.android.core.designsystem.CampusKeyValueRow
import com.campusone.android.core.designsystem.CampusSeparator
import com.campusone.android.core.designsystem.CampusTheme
import com.campusone.android.core.designsystem.CampusTopBar
import com.campusone.android.core.network.HealthResponseDto
import com.campusone.android.core.network.SystemApiService
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import javax.inject.Inject

@HiltViewModel
class SettingsViewModel @Inject constructor(
    private val configRepository: ServerConfigRepository,
    private val systemApiService: SystemApiService
) : ViewModel() {
    val configFlow = configRepository.configFlow

    private val _probeState = MutableStateFlow<UiState<HealthResponseDto>>(UiState.Idle)
    val probeState: StateFlow<UiState<HealthResponseDto>> = _probeState.asStateFlow()

    suspend fun setThemeMode(mode: ThemeMode) {
        configRepository.saveThemeMode(mode)
    }

    fun verifyServerNow() {
        viewModelScope.launch {
            _probeState.value = UiState.Loading
            runCatching { systemApiService.getHealth() }
                .onSuccess { _probeState.value = UiState.Success(it) }
                .onFailure { t ->
                    val (code, msg) = NetworkErrorMapper.toMessage(t)
                    _probeState.value = UiState.Error(msg, code)
                }
        }
    }
}

@Composable
fun SettingsScreen(
    onBack: () -> Unit,
    onChangeServer: () -> Unit,
    viewModel: SettingsViewModel = hiltViewModel()
) {
    val config by viewModel.configFlow.collectAsStateWithLifecycle(initialValue = AppServerConfig())
    val probe by viewModel.probeState.collectAsStateWithLifecycle()
    val scope = rememberCoroutineScope()
    val colors = CampusTheme.colors

    Scaffold(
        containerColor = colors.background,
        topBar = {
            CampusTopBar(title = "Settings", subtitle = "Appearance & LAN server configuration", onBack = onBack)
        }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            CampusCard {
                Text("Appearance (ui-sdk Theme)", style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    ThemeMode.entries.forEach { mode ->
                        CampusButton(
                            text = mode.name.lowercase().replaceFirstChar { it.uppercase() },
                            onClick = { scope.launch { viewModel.setThemeMode(mode) } },
                            variant = if (config.themeMode == mode) CampusButtonVariant.SOLID else CampusButtonVariant.OUTLINE,
                            modifier = Modifier.weight(1f)
                        )
                    }
                }
            }

            CampusCard {
                Text("University LAN Connection", style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                CampusSeparator()
                CampusKeyValueRow("Server URL", config.serverBaseUrl.ifBlank { "Not configured" })
                CampusKeyValueRow("Device ID", config.deviceId.take(16).ifBlank { "Generated on login" })
                CampusKeyValueRow("App Version", BuildConfig.VERSION_NAME)

                when (val p = probe) {
                    is UiState.Loading -> CampusBadge("Checking LAN health...", tone = CampusBadgeTone.INFO)
                    is UiState.Success -> if (p.data.environment == "demo") {
                        CampusBadge("Reachable (${p.data.version} · DEMO)", tone = CampusBadgeTone.INFO)
                    } else {
                        CampusBadge("Reachable (${p.data.version})", tone = CampusBadgeTone.SUCCESS)
                    }
                    is UiState.Error -> CampusBadge("Unreachable: ${p.code}", tone = CampusBadgeTone.DESTRUCTIVE)
                    UiState.Idle -> Unit
                }

                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    CampusButton(
                        text = "Verify Connection",
                        onClick = viewModel::verifyServerNow,
                        variant = CampusButtonVariant.OUTLINE,
                        modifier = Modifier.weight(1f)
                    )
                    CampusButton(
                        text = "Change Server",
                        onClick = onChangeServer,
                        variant = CampusButtonVariant.SOLID,
                        modifier = Modifier.weight(1f)
                    )
                }
            }
        }
    }
}
