package com.campusone.android.feature.notifications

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
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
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
import com.campusone.android.core.designsystem.CampusDialog
import com.campusone.android.core.designsystem.CampusEmptyState
import com.campusone.android.core.designsystem.CampusErrorCard
import com.campusone.android.core.designsystem.CampusFilterChip
import com.campusone.android.core.designsystem.CampusLoadingState
import com.campusone.android.core.designsystem.CampusSeparator
import com.campusone.android.core.designsystem.CampusTextArea
import com.campusone.android.core.designsystem.CampusTheme
import com.campusone.android.core.designsystem.CampusTopBar

@Composable
fun NotificationsScreen(
    onBack: (() -> Unit)? = null,
    viewModel: NotificationsViewModel = hiltViewModel()
) {
    val ui by viewModel.uiState.collectAsStateWithLifecycle()
    val colors = CampusTheme.colors

    var showComposeDialog by remember { mutableStateOf(false) }
    var selectedRecipientId by remember { mutableStateOf("") }
    var newMessageBody by remember { mutableStateOf("") }
    var replyBody by remember { mutableStateOf("") }

    Scaffold(
        containerColor = colors.background,
        topBar = {
            CampusTopBar(
                title = "Alerts, Notices & Messages",
                subtitle = "Live notifications, announcements & institutional messaging",
                onBack = onBack,
                trailing = { CampusButton("Refresh", onClick = viewModel::refresh) }
            )
        }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Row(
                modifier = Modifier.horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                val unread = (ui.dataState as? UiState.Success)?.data?.unreadCount ?: 0
                val unreadMsgs = (ui.dataState as? UiState.Success)?.data?.threads?.sumOf { it.unreadCount } ?: 0
                CampusFilterChip("Notifications ($unread)", ui.selectedTab == 0, onClick = { viewModel.selectTab(0) })
                CampusFilterChip("Announcements", ui.selectedTab == 1, onClick = { viewModel.selectTab(1) })
                CampusFilterChip("Messages ($unreadMsgs)", ui.selectedTab == 2, onClick = { viewModel.selectTab(2) })
            }

            if (!ui.actionError.isNullOrBlank()) {
                CampusErrorCard(ui.actionError.orEmpty())
            }

            if (!ui.banner.isNullOrBlank()) {
                CampusCard(muted = true) {
                    Text(ui.banner.orEmpty(), color = colors.foreground)
                }
            }

            when (val res = ui.dataState) {
                is UiState.Loading -> CampusLoadingState("Loading communications...")
                is UiState.Error -> CampusErrorCard("${res.code}: ${res.message}", onRetry = viewModel::refresh)
                is UiState.Success -> {
                    when (ui.selectedTab) {
                        0 -> {
                            val list = res.data.notifications
                            if (res.data.unreadCount > 0) {
                                CampusButton(
                                    text = "Mark All Read",
                                    onClick = viewModel::markAllRead,
                                    variant = CampusButtonVariant.SOLID,
                                    modifier = Modifier.fillMaxWidth()
                                )
                            }
                            if (list.isEmpty()) {
                                CampusEmptyState(
                                    title = "Inbox empty",
                                    description = "Updates on your requests, announcements, and messages appear here."
                                )
                            } else {
                                list.forEach { n ->
                                    CampusCard(muted = n.isRead) {
                                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                            CampusBadge(
                                                text = if (n.isRead) "READ" else "UNREAD",
                                                tone = if (n.isRead) CampusBadgeTone.NEUTRAL else CampusBadgeTone.INFO
                                            )
                                            Text(n.createdAt.take(16).replace("T", " "), style = MaterialTheme.typography.bodySmall, color = colors.mutedForeground)
                                        }
                                        Text(n.title, style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                                        if (n.body.isNotBlank()) {
                                            Text(n.body, style = MaterialTheme.typography.bodyMedium, color = colors.mutedForeground)
                                        }
                                        if (!n.isRead) {
                                            CampusButton("Mark Read", onClick = { viewModel.markNotificationRead(n.id) })
                                        }
                                    }
                                }
                            }
                        }

                        1 -> {
                            val anns = res.data.announcements
                            if (anns.isEmpty()) {
                                CampusEmptyState(
                                    title = "No announcements",
                                    description = "Institutional and course announcements will appear here."
                                )
                            } else {
                                anns.forEach { a ->
                                    CampusCard(muted = a.isRead) {
                                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                            CampusBadge(
                                                text = if (a.isPinned) "PINNED · ${a.scopeType.uppercase()}" else a.scopeType.uppercase(),
                                                tone = if (a.isPinned) CampusBadgeTone.INFO else CampusBadgeTone.NEUTRAL
                                            )
                                            Text(a.publishedAt.take(10), style = MaterialTheme.typography.bodySmall, color = colors.mutedForeground)
                                        }
                                        Text(a.title, style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                                        Text(a.body, style = MaterialTheme.typography.bodyMedium, color = colors.mutedForeground)
                                        Text("By ${a.authorName ?: "Administration"}", style = MaterialTheme.typography.labelMedium, color = colors.mutedForeground)
                                        if (!a.isRead) {
                                            CampusButton("Mark Read", onClick = { viewModel.markAnnouncementRead(a.id) })
                                        }
                                    }
                                }
                            }
                        }

                        else -> {
                            CampusButton(
                                text = "New Institutional Message",
                                onClick = {
                                    selectedRecipientId = res.data.contacts.firstOrNull()?.id.orEmpty()
                                    newMessageBody = ""
                                    showComposeDialog = true
                                },
                                variant = CampusButtonVariant.SOLID,
                                enabled = res.data.contacts.isNotEmpty(),
                                modifier = Modifier.fillMaxWidth()
                            )

                            when (val threadState = ui.activeThread) {
                                is UiState.Loading -> CampusLoadingState("Loading conversation...")
                                is UiState.Error -> CampusErrorCard("${threadState.code}: ${threadState.message}")
                                is UiState.Success -> {
                                    val detail = threadState.data
                                    CampusCard {
                                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                            Text(
                                                text = "${detail.counterpartName} (${detail.counterpartRole})",
                                                style = MaterialTheme.typography.titleMedium,
                                                color = colors.foreground,
                                                modifier = Modifier.weight(1f)
                                            )
                                            CampusButton("Close", onClick = viewModel::closeThread)
                                        }
                                        CampusSeparator()
                                        detail.messages.forEach { m ->
                                            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                                    Text(m.senderName, style = MaterialTheme.typography.labelMedium, color = colors.foreground)
                                                    Text(m.createdAt.take(16).replace("T", " "), style = MaterialTheme.typography.bodySmall, color = colors.mutedForeground)
                                                }
                                                Text(m.body, style = MaterialTheme.typography.bodyMedium, color = colors.mutedForeground)
                                            }
                                        }
                                        CampusSeparator()
                                        CampusTextArea(
                                            label = "Reply",
                                            value = replyBody,
                                            onValueChange = { replyBody = it },
                                            placeholder = "Write a reply..."
                                        )
                                        CampusButton(
                                            text = if (ui.isSendingMessage) "Sending..." else "Send Reply",
                                            onClick = {
                                                viewModel.sendReply(detail.threadId, replyBody) { replyBody = "" }
                                            },
                                            variant = CampusButtonVariant.SOLID,
                                            enabled = !ui.isSendingMessage,
                                            modifier = Modifier.fillMaxWidth()
                                        )
                                    }
                                }
                                else -> Unit
                            }

                            val threads = res.data.threads
                            if (threads.isEmpty()) {
                                CampusEmptyState(
                                    title = "No messages yet",
                                    description = if (res.data.contacts.isEmpty()) {
                                        "Authorized contacts appear here once active staff or course instructors exist."
                                    } else {
                                        "Tap 'New Institutional Message' above to start a scoped thread."
                                    }
                                )
                            } else {
                                threads.forEach { t ->
                                    CampusCard(modifier = Modifier.clickable { viewModel.openThread(t.threadId) }) {
                                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                            Text(t.counterpartName, style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                                            if (t.unreadCount > 0) {
                                                CampusBadge("${t.unreadCount} NEW", tone = CampusBadgeTone.INFO)
                                            } else {
                                                CampusBadge(t.counterpartRole.uppercase(), tone = CampusBadgeTone.NEUTRAL)
                                            }
                                        }
                                        if (!t.requestReferenceCode.isNullOrBlank()) {
                                            Text("Request: ${t.requestReferenceCode}", style = MaterialTheme.typography.labelMedium, color = colors.mutedForeground)
                                        }
                                        Text(t.lastMessageBody.take(120), style = MaterialTheme.typography.bodyMedium, color = colors.mutedForeground)
                                        Text(
                                            text = "${t.messageCount} message(s) · ${t.lastMessageAt.take(16).replace("T", " ")}",
                                            style = MaterialTheme.typography.bodySmall,
                                            color = colors.mutedForeground
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
                UiState.Idle -> Unit
            }
        }
    }

    if (showComposeDialog) {
        val contacts = (ui.dataState as? UiState.Success)?.data?.contacts.orEmpty()
        CampusDialog(
            onDismissRequest = { showComposeDialog = false },
            title = "New Message",
            confirmButton = {
                CampusButton(
                    text = if (ui.isSendingMessage) "Sending..." else "Send",
                    onClick = {
                        viewModel.createThread(selectedRecipientId, newMessageBody) {
                            showComposeDialog = false
                            newMessageBody = ""
                        }
                    },
                    variant = CampusButtonVariant.SOLID,
                    enabled = !ui.isSendingMessage
                )
            },
            dismissButton = {
                CampusButton("Cancel", onClick = { showComposeDialog = false })
            }
        ) {
            Text("Select Recipient", style = MaterialTheme.typography.labelMedium, color = colors.foreground)
            Row(
                modifier = Modifier.horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                contacts.forEach { c ->
                    CampusFilterChip(
                        text = "${c.fullName} (${c.role})",
                        selected = selectedRecipientId == c.id,
                        onClick = { selectedRecipientId = c.id }
                    )
                }
            }
            CampusTextArea(
                label = "Message",
                value = newMessageBody,
                onValueChange = { newMessageBody = it },
                placeholder = "Write your message to staff or enrolled participant..."
            )
        }
    }
}
