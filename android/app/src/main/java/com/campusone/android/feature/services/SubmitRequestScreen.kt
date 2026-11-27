package com.campusone.android.feature.services

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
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
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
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
import com.campusone.android.core.designsystem.CampusFilterChip
import com.campusone.android.core.designsystem.CampusKeyValueRow
import com.campusone.android.core.designsystem.CampusLoadingState
import com.campusone.android.core.designsystem.CampusSeparator
import com.campusone.android.core.designsystem.CampusTextArea
import com.campusone.android.core.designsystem.CampusTheme
import com.campusone.android.core.designsystem.CampusTopBar

@Composable
fun SubmitRequestScreen(
    serviceId: String,
    onBack: () -> Unit,
    onViewRequestDetail: (String) -> Unit,
    viewModel: SubmitRequestViewModel = hiltViewModel()
) {
    val ui by viewModel.uiState.collectAsStateWithLifecycle()
    val colors = CampusTheme.colors
    val context = LocalContext.current

    LaunchedEffect(serviceId) { viewModel.loadService(serviceId) }

    val filePicker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument()
    ) { uri ->
        if (uri != null) {
            viewModel.addAttachmentFromUri(context, uri)
        }
    }

    Scaffold(
        containerColor = colors.background,
        topBar = {
            CampusTopBar(
                title = "New Request",
                subtitle = "Review service requirements & submit",
                onBack = onBack
            )
        }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            val confirmed = ui.confirmed
            if (confirmed != null) {
                CampusCard {
                    CampusBadge("Request Submitted", tone = CampusBadgeTone.SUCCESS)
                    Text(
                        text = confirmed.request.referenceCode,
                        style = MaterialTheme.typography.titleLarge,
                        color = colors.foreground
                    )
                    Text(
                        text = "${confirmed.request.serviceTitle} submitted successfully. Uploaded ${confirmed.uploadedCount} attachment(s).",
                        style = MaterialTheme.typography.bodyMedium,
                        color = colors.mutedForeground
                    )
                    if (confirmed.uploadWarnings.isNotEmpty()) {
                        CampusErrorCard(message = confirmed.uploadWarnings.joinToString("\n"))
                    }
                    CampusButton(
                        text = "Track Request Status",
                        onClick = { onViewRequestDetail(confirmed.request.id) },
                        variant = CampusButtonVariant.SOLID,
                        modifier = Modifier.fillMaxWidth()
                    )
                    CampusButton(
                        text = "Back to Services",
                        onClick = onBack,
                        variant = CampusButtonVariant.OUTLINE,
                        modifier = Modifier.fillMaxWidth()
                    )
                }
                return@Column
            }

            when (val res = ui.loadState) {
                is UiState.Loading -> CampusLoadingState("Loading service requirements...")
                is UiState.Error -> CampusErrorCard("${res.code}: ${res.message}", onRetry = { viewModel.loadService(serviceId) })
                is UiState.Success -> {
                    val (svc, courses) = res.data
                    val reqFields = viewModel.extractRequiredFields(svc)

                    CampusCard(muted = true) {
                        Text(svc.title, style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                        Text(
                            text = svc.description.ifBlank { "Official administrative request (${svc.code})." },
                            style = MaterialTheme.typography.bodyMedium,
                            color = colors.mutedForeground
                        )
                        CampusSeparator()
                        CampusKeyValueRow("Service Code", svc.code)
                        CampusKeyValueRow("Expected SLA", "${svc.slaHours} hours")
                        CampusKeyValueRow(
                            "Teacher Endorsement",
                            if (svc.requiresTeacherEndorsement) "Required" else "Not required",
                            monospace = false
                        )
                        if (reqFields.isNotEmpty()) {
                            CampusKeyValueRow("Required Fields", reqFields.joinToString(", "), monospace = false)
                        }
                    }

                    if (!ui.queuedOfflineMessage.isNullOrBlank()) {
                        CampusCard(muted = true) {
                            CampusBadge(text = "QUEUED OFFLINE · NOT SUBMITTED", tone = CampusBadgeTone.WARNING)
                            Text(ui.queuedOfflineMessage.orEmpty(), style = MaterialTheme.typography.bodyMedium, color = colors.foreground)
                            CampusButton(
                                text = "Back to Services",
                                onClick = onBack,
                                variant = CampusButtonVariant.OUTLINE,
                                modifier = Modifier.fillMaxWidth()
                            )
                        }
                    }

                    if (!ui.submitError.isNullOrBlank()) {
                        CampusErrorCard(ui.submitError.orEmpty())
                        if (ui.canQueueOffline) {
                            CampusButton(
                                text = "Save to Offline Outbox (Not Yet Submitted)",
                                onClick = { viewModel.queueOfflineDraft(svc) },
                                variant = CampusButtonVariant.OUTLINE,
                                modifier = Modifier.fillMaxWidth()
                            )
                        }
                    }

                    CampusCard {
                        Text("Request Details", style = MaterialTheme.typography.titleMedium, color = colors.foreground)

                        Text("Priority", style = MaterialTheme.typography.labelMedium, color = colors.foreground)
                        Row(
                            modifier = Modifier.horizontalScroll(rememberScrollState()),
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            listOf("normal", "high", "urgent", "low").forEach { pr ->
                                CampusFilterChip(
                                    text = pr.replaceFirstChar { it.uppercase() },
                                    selected = ui.priority == pr,
                                    onClick = { viewModel.setPriority(pr) }
                                )
                            }
                        }

                        if (courses.isNotEmpty()) {
                            Text("Related Course (Optional)", style = MaterialTheme.typography.labelMedium, color = colors.foreground)
                            Row(
                                modifier = Modifier.horizontalScroll(rememberScrollState()),
                                horizontalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                CampusFilterChip(
                                    text = "None",
                                    selected = ui.selectedCourseId == null,
                                    onClick = { viewModel.setCourseId(null) }
                                )
                                courses.forEach { c ->
                                    CampusFilterChip(
                                        text = c.code,
                                        selected = ui.selectedCourseId == c.id,
                                        onClick = { viewModel.setCourseId(c.id) }
                                    )
                                }
                            }
                        }

                        CampusTextArea(
                            label = if ("reason" in reqFields) "Purpose / Reason *" else "Purpose / Details *",
                            value = ui.reason,
                            onValueChange = viewModel::setReason,
                            placeholder = "Explain the purpose of this document request..."
                        )

                        reqFields.filter { it != "reason" }.forEach { field ->
                            CampusField(
                                label = "${field.replace('_', ' ').replaceFirstChar { it.uppercase() }} *",
                                value = ui.fieldValues[field].orEmpty(),
                                onValueChange = { viewModel.setFieldValue(field, it) },
                                placeholder = "Enter $field"
                            )
                        }

                        CampusSeparator()
                        Text("Supporting Attachments (PDF, PNG, JPEG <= 10 MB)", style = MaterialTheme.typography.labelMedium, color = colors.foreground)
                        if (!ui.attachmentError.isNullOrBlank()) {
                            Text(ui.attachmentError.orEmpty(), style = MaterialTheme.typography.labelMedium, color = colors.destructive)
                        }
                        ui.attachments.forEachIndexed { idx, att ->
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Text(
                                    text = "${att.displayName} (${att.bytes.size / 1024} KB)",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = colors.foreground,
                                    modifier = Modifier.weight(1f)
                                )
                                CampusButton("Remove", onClick = { viewModel.removeAttachment(idx) })
                            }
                        }
                        CampusButton(
                            text = "Attach File (PDF / Image)",
                            onClick = { filePicker.launch(arrayOf("application/pdf", "image/png", "image/jpeg")) },
                            variant = CampusButtonVariant.OUTLINE,
                            modifier = Modifier.fillMaxWidth()
                        )

                        if (ui.isSubmitting) {
                            CampusLoadingState("Submitting request & uploading attachments...")
                        }
                        CampusButton(
                            text = "Submit Request",
                            onClick = { viewModel.submit(svc) },
                            variant = CampusButtonVariant.SOLID,
                            enabled = !ui.isSubmitting,
                            modifier = Modifier.fillMaxWidth()
                        )
                    }
                }
                UiState.Idle -> Unit
            }
        }
    }
}
