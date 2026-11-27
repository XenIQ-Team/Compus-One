package com.campusone.android.feature.requests

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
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
import com.campusone.android.core.designsystem.CampusKeyValueRow
import com.campusone.android.core.designsystem.CampusLoadingState
import com.campusone.android.core.designsystem.CampusSeparator
import com.campusone.android.core.designsystem.CampusTextArea
import com.campusone.android.core.designsystem.CampusTheme
import com.campusone.android.core.designsystem.CampusTopBar
import com.campusone.android.core.designsystem.statusTone

@Composable
fun RequestDetailScreen(
    requestId: String,
    onBack: () -> Unit,
    viewModel: RequestDetailViewModel = hiltViewModel()
) {
    val ui by viewModel.uiState.collectAsStateWithLifecycle()
    val colors = CampusTheme.colors
    val context = LocalContext.current

    LaunchedEffect(requestId) { viewModel.load(requestId) }

    val filePicker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument()
    ) { uri ->
        if (uri != null) viewModel.uploadAttachment(context, requestId, uri)
    }

    Scaffold(
        containerColor = colors.background,
        topBar = {
            CampusTopBar(
                title = "Request Detail",
                subtitle = "Processing history & documents",
                onBack = onBack,
                trailing = { CampusButton("Refresh", onClick = { viewModel.load(requestId) }) }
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
            if (!ui.actionError.isNullOrBlank()) {
                CampusErrorCard(ui.actionError.orEmpty())
            }
            if (!ui.actionSuccess.isNullOrBlank()) {
                CampusCard(muted = true) {
                    CampusBadge("Updated", tone = CampusBadgeTone.SUCCESS)
                    Text(ui.actionSuccess.orEmpty(), color = colors.foreground)
                }
            }

            when (val res = ui.detailState) {
                is UiState.Loading -> CampusLoadingState("Loading request details...")
                is UiState.Error -> CampusErrorCard("${res.code}: ${res.message}", onRetry = { viewModel.load(requestId) })
                is UiState.Success -> {
                    val req = res.data
                    val isStudent = ui.userRole == "student"
                    val isTeacher = ui.userRole == "teacher"

                    CampusCard {
                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                            Text(req.referenceCode, style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                            CampusBadge(req.status.uppercase(), tone = statusTone(req.status))
                        }
                        Text(req.serviceTitle, style = MaterialTheme.typography.bodyMedium, color = colors.foreground)
                        CampusSeparator()
                        CampusKeyValueRow("Student", "${req.studentName} (${req.studentInstitutionalId})", monospace = false)
                        if (!req.courseCode.isNullOrBlank()) {
                            CampusKeyValueRow("Course", req.courseCode)
                        }
                        CampusKeyValueRow("Priority", req.priority.uppercase())
                        CampusKeyValueRow("Submitted", req.submittedAt.take(16).replace("T", " "))
                        if (req.payload.isNotEmpty()) {
                            CampusSeparator()
                            Text("Submitted Details", style = MaterialTheme.typography.labelMedium, color = colors.mutedForeground)
                            req.payload.forEach { (k, v) ->
                                CampusKeyValueRow(k, v.toString().trim('"'), monospace = false)
                            }
                        }
                    }

                    // Documents (official PDFs + attachments)
                    CampusCard {
                        Text("Documents (${req.documents.size})", style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                        CampusSeparator()
                        if (req.documents.isEmpty()) {
                            Text("No attachments or issued documents yet.", style = MaterialTheme.typography.bodyMedium, color = colors.mutedForeground)
                        } else {
                            req.documents.forEach { doc ->
                                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                        Text(doc.originalFilename, style = MaterialTheme.typography.bodyMedium, color = colors.foreground, modifier = Modifier.weight(1f))
                                        CampusBadge(
                                            text = if (doc.kind == "official_pdf") "OFFICIAL PDF" else "ATTACHMENT",
                                            tone = if (doc.kind == "official_pdf") CampusBadgeTone.SUCCESS else CampusBadgeTone.NEUTRAL
                                        )
                                    }
                                    if (!doc.verificationCode.isNullOrBlank()) {
                                        Text("Verification: ${doc.verificationCode}", style = MaterialTheme.typography.bodySmall, color = colors.mutedForeground)
                                    }
                                    CampusButton(
                                        text = "Download & Open",
                                        onClick = { viewModel.openDocument(context, doc) },
                                        variant = if (doc.kind == "official_pdf") CampusButtonVariant.SOLID else CampusButtonVariant.OUTLINE,
                                        enabled = !ui.isActing,
                                        modifier = Modifier.fillMaxWidth()
                                    )
                                }
                            }
                        }
                        if (isStudent && req.status in setOf("submitted", "in_review", "action_required")) {
                            CampusSeparator()
                            CampusButton(
                                text = "Attach Supporting File",
                                onClick = { filePicker.launch(arrayOf("application/pdf", "image/png", "image/jpeg")) },
                                variant = CampusButtonVariant.OUTLINE,
                                enabled = !ui.isActing,
                                modifier = Modifier.fillMaxWidth()
                            )
                        }
                    }

                    // Student Resubmit on action_required
                    if (isStudent && req.status == "action_required") {
                        CampusCard {
                            CampusBadge("Action Required", tone = CampusBadgeTone.WARNING)
                            Text("Resubmit Request", style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                            CampusTextArea(
                                label = "Updated Information / Clarification *",
                                value = ui.actionNote,
                                onValueChange = viewModel::onNoteChanged,
                                placeholder = "Provide requested clarification before resubmitting..."
                            )
                            CampusButton(
                                text = "Resubmit for Review",
                                onClick = { viewModel.resubmit(req.id) },
                                variant = CampusButtonVariant.SOLID,
                                enabled = !ui.isActing,
                                modifier = Modifier.fillMaxWidth()
                            )
                        }
                    }

                    // Teacher Scoped Endorsement / Return
                    if (isTeacher && req.status in setOf("submitted", "action_required")) {
                        CampusCard {
                            CampusBadge("Faculty Action", tone = CampusBadgeTone.INFO)
                            Text("Endorse or Return Request", style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                            CampusTextArea(
                                label = "Faculty Notes / Rationale",
                                value = ui.actionNote,
                                onValueChange = viewModel::onNoteChanged,
                                placeholder = "Optional for endorsement; required to return for action..."
                            )
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                CampusButton(
                                    text = "Endorse",
                                    onClick = { viewModel.teacherTransition(req.id, "in_review") },
                                    variant = CampusButtonVariant.SOLID,
                                    enabled = !ui.isActing,
                                    modifier = Modifier.weight(1f)
                                )
                                CampusButton(
                                    text = "Return",
                                    onClick = { viewModel.teacherTransition(req.id, "action_required") },
                                    variant = CampusButtonVariant.OUTLINE,
                                    enabled = !ui.isActing,
                                    modifier = Modifier.weight(1f)
                                )
                            }
                        }
                    }

                    // Student Cancel Request (when pre-issued; enforced server-side by policy)
                    if (isStudent && req.status in setOf("submitted", "in_review", "action_required", "approved")) {
                        CampusCard {
                            if (!ui.showCancelCard) {
                                CampusButton(
                                    text = "Cancel Request",
                                    onClick = { viewModel.toggleCancelCard(true) },
                                    variant = CampusButtonVariant.DESTRUCTIVE,
                                    enabled = !ui.isActing,
                                    modifier = Modifier.fillMaxWidth()
                                )
                            } else {
                                CampusBadge("Cancel Request", tone = CampusBadgeTone.DESTRUCTIVE)
                                Text(
                                    text = "Cancelling withdraws this request permanently (when allowed by institutional policy).",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = colors.mutedForeground
                                )
                                CampusTextArea(
                                    label = "Cancellation Reason *",
                                    value = ui.cancelReason,
                                    onValueChange = viewModel::onCancelReasonChanged,
                                    placeholder = "Explain why you are cancelling this request..."
                                )
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    CampusButton(
                                        text = "Keep Request",
                                        onClick = { viewModel.toggleCancelCard(false) },
                                        variant = CampusButtonVariant.OUTLINE,
                                        enabled = !ui.isActing,
                                        modifier = Modifier.weight(1f)
                                    )
                                    CampusButton(
                                        text = "Confirm Cancel",
                                        onClick = { viewModel.cancelRequest(req.id) },
                                        variant = CampusButtonVariant.DESTRUCTIVE,
                                        enabled = !ui.isActing,
                                        modifier = Modifier.weight(1f)
                                    )
                                }
                            }
                        }
                    }

                    // Timeline
                    CampusCard {
                        Text("Status History", style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                        CampusSeparator()
                        req.history.forEach { h ->
                            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                    Text(
                                        text = "${h.fromStatus ?: "new"} -> ${h.toStatus}",
                                        style = MaterialTheme.typography.bodyMedium,
                                        color = colors.foreground
                                    )
                                    Text(
                                        text = h.createdAt.take(16).replace("T", " "),
                                        style = MaterialTheme.typography.bodySmall,
                                        color = colors.mutedForeground
                                    )
                                }
                                Text(
                                    text = "${h.actorName ?: "System"}: ${h.rationale}",
                                    style = MaterialTheme.typography.labelMedium,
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
