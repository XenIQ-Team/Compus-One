package com.campusone.android.feature.requests

import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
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
import com.campusone.android.core.designsystem.CampusFilterChip
import com.campusone.android.core.designsystem.CampusLoadingState
import com.campusone.android.core.designsystem.CampusTheme
import com.campusone.android.core.designsystem.CampusTopBar
import com.campusone.android.core.designsystem.statusTone

@Composable
fun RequestsScreen(
    onOpenRequestDetail: (String) -> Unit,
    onOpenServices: () -> Unit,
    viewModel: RequestsViewModel = hiltViewModel()
) {
    val ui by viewModel.uiState.collectAsStateWithLifecycle()
    val colors = CampusTheme.colors

    val statuses = listOf(
        null to "All",
        "submitted" to "Submitted",
        "in_review" to "In Review",
        "action_required" to "Action Req.",
        "approved" to "Approved",
        "issued" to "Issued",
        "completed" to "Completed",
        "rejected" to "Rejected",
        "cancelled" to "Cancelled"
    )

    Column(modifier = Modifier.fillMaxSize()) {
        CampusTopBar(
            title = if (ui.isTeacher) "Course Requests" else "My Requests",
            subtitle = if (ui.isTeacher) "Review & endorse scoped student requests" else "Track status & access issued documents",
            trailing = { CampusButton("Refresh", onClick = viewModel::refresh) }
        )

        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            if (ui.pendingDrafts.isNotEmpty()) {
                CampusCard(muted = true) {
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text(
                            text = "Offline Outbox (${ui.pendingDrafts.size} Not Yet Submitted)",
                            style = MaterialTheme.typography.titleMedium,
                            color = colors.foreground
                        )
                        CampusBadge(text = "PENDING SYNC", tone = CampusBadgeTone.WARNING)
                    }
                    ui.pendingDrafts.forEach { d ->
                        Text(
                            text = "• ${d.serviceTitle} (${d.priority}) — queued ${d.queuedAtIso.take(16).replace("T", " ")}",
                            style = MaterialTheme.typography.bodySmall,
                            color = colors.mutedForeground
                        )
                    }
                    CampusButton(
                        text = if (ui.isSyncingOutbox) "Syncing Outbox..." else "Sync Outbox Now",
                        onClick = viewModel::syncOutbox,
                        variant = CampusButtonVariant.SOLID,
                        enabled = !ui.isSyncingOutbox,
                        modifier = Modifier.fillMaxWidth()
                    )
                }
            }

            if (!ui.syncFeedback.isNullOrBlank()) {
                CampusCard(muted = true) {
                    Text(ui.syncFeedback.orEmpty(), style = MaterialTheme.typography.bodyMedium, color = colors.success)
                }
            }

            if (ui.showingCachedSnapshot || !ui.syncError.isNullOrBlank()) {
                CampusCard(muted = true) {
                    CampusBadge(
                        text = if (ui.showingCachedSnapshot) "READ-ONLY CACHED SNAPSHOT" else "SYNC NOTICE",
                        tone = CampusBadgeTone.WARNING
                    )
                    Text(
                        text = ui.syncError.orEmpty(),
                        style = MaterialTheme.typography.bodySmall,
                        color = colors.mutedForeground
                    )
                }
            }

            Row(
                modifier = Modifier.horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                statuses.forEach { (key, label) ->
                    CampusFilterChip(
                        text = label,
                        selected = ui.selectedStatus == key,
                        onClick = { viewModel.selectStatus(key) }
                    )
                }
            }

            when (val res = ui.listState) {
                is UiState.Loading -> CampusLoadingState("Loading request history...")
                is UiState.Error -> CampusErrorCard("${res.code}: ${res.message}", onRetry = viewModel::refresh)
                is UiState.Success -> {
                    if (res.data.isEmpty()) {
                        CampusEmptyState(
                            title = "No requests found",
                            description = if (ui.isTeacher) {
                                "No student requests are currently assigned to you or your courses."
                            } else {
                                "You have not submitted any document requests matching this filter."
                            },
                            actionText = if (ui.isTeacher) null else "Browse Document Services",
                            onAction = if (ui.isTeacher) null else onOpenServices
                        )
                    } else {
                        res.data.forEach { req ->
                            CampusCard(modifier = Modifier.clickable { onOpenRequestDetail(req.id) }) {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween
                                ) {
                                    Text(req.referenceCode, style = MaterialTheme.typography.bodySmall, color = colors.mutedForeground)
                                    CampusBadge(text = req.status.uppercase(), tone = statusTone(req.status))
                                }
                                Text(req.serviceTitle, style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                                Text(
                                    text = buildString {
                                        if (ui.isTeacher) append("${req.studentName} (${req.studentInstitutionalId}) · ")
                                        if (!req.courseCode.isNullOrBlank()) append("${req.courseCode} · ")
                                        append("Priority: ${req.priority}")
                                    },
                                    style = MaterialTheme.typography.labelMedium,
                                    color = colors.mutedForeground
                                )
                                Text(
                                    text = "Submitted: ${req.submittedAt.take(16).replace("T", " ")}",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = colors.mutedForeground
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
