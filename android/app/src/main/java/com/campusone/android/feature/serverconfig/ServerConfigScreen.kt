package com.campusone.android.feature.serverconfig

import androidx.compose.foundation.clickable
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
import androidx.compose.ui.Modifier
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
import com.campusone.android.core.designsystem.CampusTheme

@Composable
fun ServerConfigScreen(
    onConnectedAndSaved: () -> Unit,
    viewModel: ServerConfigViewModel = hiltViewModel()
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val colors = CampusTheme.colors

    Scaffold(containerColor = colors.background) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
                .padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            CampusBadge(text = "University LAN Setup", tone = CampusBadgeTone.INFO)
            Text(
                text = "Connect to CAMPUS ONE",
                style = MaterialTheme.typography.titleLarge,
                color = colors.foreground
            )
            Text(
                text = "Scan your university Wi-Fi / LAN or enter the server address shown in Desktop Server Control Center.",
                style = MaterialTheme.typography.bodyMedium,
                color = colors.mutedForeground
            )

            CampusCard {
                CampusField(
                    label = "Campus Server URL",
                    value = state.urlInput,
                    onValueChange = viewModel::onUrlChanged,
                    placeholder = "https://192.168.1.50:8000",
                    description = "Must be reachable over university Wi-Fi / LAN (release APKs enforce HTTPS with installed campus CA).",
                    error = state.fieldError,
                    warning = state.localhostWarning,
                    keyboardType = KeyboardType.Uri
                )

                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    CampusButton(
                        text = if (state.isScanningLan) "Scanning..." else "Scan University LAN",
                        onClick = viewModel::scanLan,
                        variant = CampusButtonVariant.OUTLINE,
                        enabled = !state.isScanningLan,
                        modifier = Modifier.weight(1f)
                    )
                    CampusButton(
                        text = "Test & Save",
                        onClick = { viewModel.testAndSaveConnection(onConnectedAndSaved) },
                        variant = CampusButtonVariant.SOLID,
                        enabled = state.connectionState !is UiState.Loading,
                        modifier = Modifier.weight(1f)
                    )
                }

                if (!state.scanNote.isNullOrBlank()) {
                    Text(
                        text = state.scanNote.orEmpty(),
                        style = MaterialTheme.typography.bodySmall,
                        color = colors.mutedForeground
                    )
                }

                state.discoveredServers.forEach { srv ->
                    CampusCard(
                        muted = true,
                        modifier = Modifier.clickable { viewModel.onUrlChanged(srv.primaryUrl) }
                    ) {
                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                            Text(srv.institutionName, style = MaterialTheme.typography.bodyMedium, color = colors.foreground)
                            CampusBadge(text = "v${srv.version}", tone = CampusBadgeTone.INFO)
                        }
                        Text(srv.primaryUrl, style = MaterialTheme.typography.bodySmall, color = colors.mutedForeground)
                    }
                }
            }

            when (val conn = state.connectionState) {
                is UiState.Loading -> CampusLoadingState("Probing /api/v1/system/health...")
                is UiState.Error -> CampusErrorCard(message = "${conn.code}: ${conn.message}")
                is UiState.Success -> {
                    CampusCard {
                        CampusBadge(text = "Connected", tone = CampusBadgeTone.SUCCESS)
                        Text(
                            text = "${conn.data.service} v${conn.data.version} (SQLite ${conn.data.database.journalMode.uppercase()})",
                            style = MaterialTheme.typography.bodyMedium,
                            color = colors.foreground
                        )
                    }
                }
                UiState.Idle -> Unit
            }
        }
    }
}
