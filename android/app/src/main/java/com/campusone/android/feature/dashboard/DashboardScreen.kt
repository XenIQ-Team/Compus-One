package com.campusone.android.feature.dashboard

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
import androidx.compose.ui.Alignment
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
import com.campusone.android.core.designsystem.CampusLoadingState
import com.campusone.android.core.designsystem.CampusMetricCard
import com.campusone.android.core.designsystem.CampusOfflineBanner
import com.campusone.android.core.designsystem.CampusSeparator
import com.campusone.android.core.designsystem.CampusTheme
import com.campusone.android.core.designsystem.CampusTopBar

@Composable
fun DashboardScreen(
    onOpenNotifications: () -> Unit,
    onOpenAcademics: () -> Unit,
    onOpenServices: () -> Unit,
    onOpenRequests: () -> Unit,
    onOpenDocuments: () -> Unit,
    onOpenTeacherCourses: () -> Unit,
    viewModel: DashboardViewModel = hiltViewModel()
) {
    val ui by viewModel.uiState.collectAsStateWithLifecycle()
    val online by viewModel.isOnline.collectAsStateWithLifecycle()
    val colors = CampusTheme.colors

    Column(modifier = Modifier.fillMaxSize()) {
        CampusTopBar(
            title = "CAMPUS ONE",
            subtitle = when (val s = ui.state) {
                is UiState.Success -> "${s.data.user.fullName} · ${s.data.user.institutionalId}"
                else -> ui.serverUrl
            },
            trailing = {
                val unread = (ui.state as? UiState.Success)?.data?.stats?.unreadNotifications ?: 0
                CampusButton(
                    text = "Alerts ($unread)",
                    onClick = onOpenNotifications,
                    variant = CampusButtonVariant.OUTLINE
                )
            }
        )

        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            if (!online) {
                CampusOfflineBanner(serverUrl = ui.serverUrl, onRetry = viewModel::refresh)
            }

            when (val res = ui.state) {
                is UiState.Loading -> CampusLoadingState("Loading dashboard metrics...")
                is UiState.Error -> CampusErrorCard(
                    message = "${res.code}: ${res.message}",
                    onRetry = viewModel::refresh
                )
                is UiState.Success -> {
                    val data = res.data
                    val isTeacher = data.user.role == "teacher"
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        CampusBadge(
                            text = if (isTeacher) "Faculty Workspace" else "Student Portal",
                            tone = CampusBadgeTone.INFO
                        )
                        CampusBadge(
                            text = if (data.health?.status == "ok") "LAN Connected" else "Check LAN",
                            tone = if (data.health?.status == "ok") CampusBadgeTone.SUCCESS else CampusBadgeTone.WARNING
                        )
                    }

                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        CampusMetricCard(
                            label = if (isTeacher) "Assigned Courses" else "Enrolled Courses",
                            value = data.stats.coursesTotal.toString(),
                            modifier = Modifier.weight(1f)
                        )
                        CampusMetricCard(
                            label = "Pending Requests",
                            value = data.stats.pendingRequests.toString(),
                            modifier = Modifier.weight(1f)
                        )
                    }

                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        CampusMetricCard(
                            label = "Processed Requests",
                            value = data.stats.processedRequests.toString(),
                            modifier = Modifier.weight(1f)
                        )
                        CampusMetricCard(
                            label = "Unread Alerts",
                            value = data.stats.unreadNotifications.toString(),
                            modifier = Modifier.weight(1f)
                        )
                    }

                    CampusCard {
                        Text("Quick Actions", style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                        if (isTeacher) {
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                CampusButton(
                                    text = "Courses & Roster",
                                    onClick = onOpenTeacherCourses,
                                    variant = CampusButtonVariant.SOLID,
                                    modifier = Modifier.weight(1f)
                                )
                                CampusButton(
                                    text = "Course Requests",
                                    onClick = onOpenRequests,
                                    variant = CampusButtonVariant.OUTLINE,
                                    modifier = Modifier.weight(1f)
                                )
                            }
                            CampusButton(
                                text = "Alerts, Announcements & Messages",
                                onClick = onOpenNotifications,
                                variant = CampusButtonVariant.OUTLINE,
                                modifier = Modifier.fillMaxWidth()
                            )
                        } else {
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                CampusButton(
                                    text = "Request Document",
                                    onClick = onOpenServices,
                                    variant = CampusButtonVariant.SOLID,
                                    modifier = Modifier.weight(1f)
                                )
                                CampusButton(
                                    text = "My Academics",
                                    onClick = onOpenAcademics,
                                    variant = CampusButtonVariant.OUTLINE,
                                    modifier = Modifier.weight(1f)
                                )
                            }
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                CampusButton(
                                    text = "Issued PDFs",
                                    onClick = onOpenDocuments,
                                    variant = CampusButtonVariant.OUTLINE,
                                    modifier = Modifier.weight(1f)
                                )
                                CampusButton(
                                    text = "Alerts & Messages",
                                    onClick = onOpenNotifications,
                                    variant = CampusButtonVariant.OUTLINE,
                                    modifier = Modifier.weight(1f)
                                )
                            }
                        }
                    }

                    CampusCard {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text("Recent Announcements", style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                            CampusButton("View All", onClick = onOpenNotifications)
                        }
                        CampusSeparator()
                        if (data.announcements.isEmpty()) {
                            Text(
                                text = "No announcements published yet.",
                                style = MaterialTheme.typography.bodyMedium,
                                color = colors.mutedForeground
                            )
                        } else {
                            data.announcements.take(3).forEach { ann ->
                                Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                    Text(
                                        text = if (ann.isPinned) "[Pinned] ${ann.title}" else ann.title,
                                        style = MaterialTheme.typography.bodyMedium,
                                        color = colors.foreground
                                    )
                                    Text(
                                        text = ann.body.take(120),
                                        style = MaterialTheme.typography.labelMedium,
                                        color = colors.mutedForeground
                                    )
                                }
                            }
                        }
                    }

                    CampusCard {
                        Text("Recent Request Activity", style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                        CampusSeparator()
                        if (data.stats.recentActivity.isEmpty()) {
                            CampusEmptyState(
                                title = "No recent activity",
                                description = "Status updates on your paperwork requests will appear here."
                            )
                        } else {
                            data.stats.recentActivity.take(5).forEach { act ->
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween
                                ) {
                                    Text(
                                        text = act.action,
                                        style = MaterialTheme.typography.bodyMedium,
                                        color = colors.foreground,
                                        modifier = Modifier.weight(1f)
                                    )
                                    Text(
                                        text = act.createdAt.take(16).replace("T", " "),
                                        style = MaterialTheme.typography.bodySmall,
                                        color = colors.mutedForeground
                                    )
                                }
                            }
                        }
                    }

                    CampusButton(
                        text = "Refresh Dashboard",
                        onClick = viewModel::refresh,
                        variant = CampusButtonVariant.OUTLINE,
                        modifier = Modifier.fillMaxWidth()
                    )
                }
                UiState.Idle -> Unit
            }
        }
    }
}
