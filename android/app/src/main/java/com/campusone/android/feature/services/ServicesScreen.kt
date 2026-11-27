package com.campusone.android.feature.services

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.campusone.android.core.common.UiState
import com.campusone.android.core.designsystem.CampusBadge
import com.campusone.android.core.designsystem.CampusBadgeTone
import com.campusone.android.core.designsystem.CampusButton
import com.campusone.android.core.designsystem.CampusButtonVariant
import com.campusone.android.core.designsystem.CampusCard
import com.campusone.android.core.designsystem.CampusEmptyState
import com.campusone.android.core.designsystem.CampusErrorCard
import com.campusone.android.core.designsystem.CampusField
import com.campusone.android.core.designsystem.CampusLoadingState
import com.campusone.android.core.designsystem.CampusSeparator
import com.campusone.android.core.designsystem.CampusTheme
import com.campusone.android.core.designsystem.CampusTopBar

@Composable
fun ServicesScreen(
    onSelectService: (String) -> Unit,
    viewModel: ServicesViewModel = hiltViewModel()
) {
    val ui by viewModel.uiState.collectAsStateWithLifecycle()
    val colors = CampusTheme.colors

    Column(modifier = Modifier.fillMaxSize()) {
        CampusTopBar(
            title = "Document Services",
            subtitle = "Browse administrative services, requirements & local AI policy search",
            trailing = { CampusButton("Refresh", onClick = viewModel::refresh) }
        )

        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            // Local CPU TF-IDF Policy & Service Search (Read-only Advisory Assistance)
            CampusCard(muted = true) {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(
                        text = "Ask / Search Policies & Services",
                        style = MaterialTheme.typography.titleMedium,
                        color = colors.foreground
                    )
                    CampusBadge(text = "LOCAL AI", tone = CampusBadgeTone.INFO)
                }
                CampusField(
                    label = "Question or Topic",
                    value = ui.aiQuery,
                    onValueChange = viewModel::onAiQueryChanged,
                    placeholder = "e.g. transcript SLA, cancellation rule, visa certificate...",
                    error = ui.aiError
                )
                CampusButton(
                    text = if (ui.isAiSearching) "Searching..." else "Search Policies & Services",
                    onClick = viewModel::runAiSearch,
                    variant = CampusButtonVariant.OUTLINE,
                    enabled = !ui.isAiSearching,
                    modifier = Modifier.fillMaxWidth()
                )
                ui.aiResult?.let { res ->
                    CampusSeparator()
                    if (res.hits.isEmpty()) {
                        Text(
                            text = "No matching policies or services found for '${res.query}'.",
                            style = MaterialTheme.typography.bodySmall,
                            color = colors.mutedForeground
                        )
                    } else {
                        res.hits.forEach { hit ->
                            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                    Text(
                                        text = hit.title,
                                        style = MaterialTheme.typography.bodyMedium,
                                        color = colors.foreground,
                                        modifier = Modifier.weight(1f)
                                    )
                                    CampusBadge(
                                        text = "${(hit.score * 100).toInt()}% · ${hit.entityType.uppercase()}",
                                        tone = CampusBadgeTone.NEUTRAL
                                    )
                                }
                                Text(
                                    text = hit.snippet,
                                    style = MaterialTheme.typography.bodySmall,
                                    color = colors.mutedForeground
                                )
                            }
                        }
                    }
                }
            }

            CampusField(
                label = "Filter Catalog",
                value = ui.searchQuery,
                onValueChange = viewModel::onSearchChanged,
                placeholder = "Certificate, transcript, attestation..."
            )

            when (val res = ui.servicesState) {
                is UiState.Loading -> CampusLoadingState("Loading document service catalog...")
                is UiState.Error -> CampusErrorCard("${res.code}: ${res.message}", onRetry = viewModel::refresh)
                is UiState.Success -> {
                    val q = ui.searchQuery.trim().lowercase()
                    val filtered = res.data.filter {
                        q.isEmpty() ||
                            it.title.lowercase().contains(q) ||
                            it.code.lowercase().contains(q) ||
                            it.category.lowercase().contains(q)
                    }
                    if (filtered.isEmpty()) {
                        CampusEmptyState(
                            title = "No matching services",
                            description = "No active administrative services match your search."
                        )
                    } else {
                        filtered.forEach { svc ->
                            CampusCard {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween
                                ) {
                                    CampusBadge(text = svc.category, tone = CampusBadgeTone.NEUTRAL)
                                    CampusBadge(text = "SLA ${svc.slaHours}h", tone = CampusBadgeTone.INFO)
                                }
                                Text(text = svc.title, style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                                Text(
                                    text = svc.description.ifBlank { "Standard institutional service (${svc.code})." },
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = colors.mutedForeground
                                )
                                if (svc.requiresTeacherEndorsement) {
                                    CampusBadge(text = "Requires Teacher Endorsement", tone = CampusBadgeTone.WARNING)
                                }
                                CampusButton(
                                    text = "Start Request",
                                    onClick = { onSelectService(svc.id) },
                                    variant = CampusButtonVariant.SOLID,
                                    modifier = Modifier.fillMaxWidth()
                                )
                            }
                        }
                    }
                }
                UiState.Idle -> Unit
            }
        }
    }
}