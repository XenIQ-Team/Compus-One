package com.campusone.android.feature.auth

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
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.campusone.android.core.common.UiState
import com.campusone.android.core.designsystem.CampusBadge
import com.campusone.android.core.designsystem.CampusBadgeTone
import com.campusone.android.core.designsystem.CampusButton
import com.campusone.android.core.designsystem.CampusButtonVariant
import com.campusone.android.core.designsystem.CampusCard
import com.campusone.android.core.designsystem.CampusErrorCard
import com.campusone.android.core.designsystem.CampusField
import com.campusone.android.core.designsystem.CampusLoadingState
import com.campusone.android.core.designsystem.CampusOfflineBanner
import com.campusone.android.core.designsystem.CampusPasswordField
import com.campusone.android.core.designsystem.CampusSeparator
import com.campusone.android.core.designsystem.CampusTheme

@Composable
fun LoginScreen(
    sessionExpiredMessage: String?,
    onOpenServerConfig: () -> Unit,
    onOpenRegister: () -> Unit,
    viewModel: AuthViewModel = hiltViewModel()
) {
    val state by viewModel.loginState.collectAsStateWithLifecycle()
    val online by viewModel.isNetworkOnline.collectAsStateWithLifecycle()
    val colors = CampusTheme.colors

    LaunchedEffect(sessionExpiredMessage) {
        viewModel.setSessionExpiredBanner(sessionExpiredMessage)
    }

    Scaffold(containerColor = colors.background) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
                .padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(
                    text = "CAMPUS ONE",
                    style = MaterialTheme.typography.titleLarge,
                    color = colors.foreground
                )
                Text(
                    text = "Sign in to access student & faculty services over the university LAN.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = colors.mutedForeground
                )
            }

            if (!online) {
                CampusOfflineBanner(serverUrl = state.serverUrl, onRetry = viewModel::refreshServerStatus)
            }

            if (!state.infoBanner.isNullOrBlank()) {
                CampusCard(muted = true) {
                    CampusBadge(text = "Session Notice", tone = CampusBadgeTone.WARNING)
                    Text(
                        text = state.infoBanner.orEmpty(),
                        style = MaterialTheme.typography.bodyMedium,
                        color = colors.foreground
                    )
                }
            }

            CampusCard(muted = true) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        Text("LAN Backend", style = MaterialTheme.typography.labelMedium, color = colors.mutedForeground)
                        Text(
                            text = state.serverUrl.ifBlank { "Not configured" },
                            style = MaterialTheme.typography.bodySmall,
                            color = colors.foreground
                        )
                    }
                    when (val hs = state.healthState) {
                        is UiState.Loading -> CampusBadge("Checking", tone = CampusBadgeTone.INFO)
                        is UiState.Success -> if (hs.data.environment == "demo") {
                            CampusBadge("Online · DEMO", tone = CampusBadgeTone.INFO)
                        } else {
                            CampusBadge("Online", tone = CampusBadgeTone.SUCCESS)
                        }
                        is UiState.Error -> CampusBadge("Offline", tone = CampusBadgeTone.DESTRUCTIVE)
                        UiState.Idle -> CampusBadge("Idle", tone = CampusBadgeTone.NEUTRAL)
                    }
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    CampusButton(
                        text = "Change Server",
                        onClick = onOpenServerConfig,
                        variant = CampusButtonVariant.OUTLINE,
                        modifier = Modifier.weight(1f)
                    )
                    CampusButton(
                        text = "Test Connection",
                        onClick = viewModel::refreshServerStatus,
                        variant = CampusButtonVariant.OUTLINE,
                        modifier = Modifier.weight(1f)
                    )
                }
            }

            if (!state.submitError.isNullOrBlank()) {
                CampusErrorCard(message = state.submitError.orEmpty())
            }

            CampusCard {
                Text(
                    text = "Credentials",
                    style = MaterialTheme.typography.titleMedium,
                    color = colors.foreground
                )
                CampusField(
                    label = "Email or Institutional ID",
                    value = state.identifier,
                    onValueChange = viewModel::onIdentifierChanged,
                    placeholder = "STU-101 or student@campusone.local",
                    error = state.identifierError,
                    keyboardType = KeyboardType.Email
                )
                CampusPasswordField(
                    label = "Password",
                    value = state.password,
                    onValueChange = viewModel::onPasswordChanged,
                    error = state.passwordError,
                    imeAction = ImeAction.Done,
                    onImeAction = viewModel::submitLogin
                )
                if (state.isSubmitting) {
                    CampusLoadingState("Authenticating...")
                }
                CampusButton(
                    text = "Sign In",
                    onClick = viewModel::submitLogin,
                    variant = CampusButtonVariant.SOLID,
                    enabled = !state.isSubmitting,
                    modifier = Modifier.fillMaxWidth()
                )
                if (state.isDemoEnvironment) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        CampusBadge(text = "Demo Access", tone = CampusBadgeTone.INFO)
                        Text(
                            text = "Isolated showcase account (${AuthViewModel.DEMO_STUDENT_IDENTIFIER})",
                            style = MaterialTheme.typography.bodySmall,
                            color = colors.mutedForeground
                        )
                    }
                    CampusButton(
                        text = "Continue as Demo Student",
                        onClick = viewModel::submitDemoStudentLogin,
                        variant = CampusButtonVariant.OUTLINE,
                        enabled = !state.isSubmitting,
                        modifier = Modifier.fillMaxWidth()
                    )
                } else {
                    val demoNote = when {
                        state.isProductionEnvironment ->
                            "Demo access is disabled when connected to a production backend."
                        state.healthState is UiState.Error ->
                            "Demo Login unavailable: backend environment could not be verified."
                        state.healthState is UiState.Loading || state.healthState is UiState.Idle ->
                            "Verifying backend environment before enabling demo access..."
                        else ->
                            "Demo Login requires an isolated demo backend (detected: ${state.detectedEnvironment ?: "unknown"})."
                    }
                    Text(
                        text = demoNote,
                        style = MaterialTheme.typography.bodySmall,
                        color = colors.mutedForeground
                    )
                }
                CampusSeparator()
                CampusButton(
                    text = "Student Self-Registration",
                    onClick = onOpenRegister,
                    variant = CampusButtonVariant.OUTLINE,
                    enabled = !state.isSubmitting,
                    modifier = Modifier.fillMaxWidth()
                )
            }
        }
    }
}
