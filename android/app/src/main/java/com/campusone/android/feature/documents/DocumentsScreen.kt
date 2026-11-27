package com.campusone.android.feature.documents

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
import com.campusone.android.core.designsystem.CampusEmptyState
import com.campusone.android.core.designsystem.CampusErrorCard
import com.campusone.android.core.designsystem.CampusField
import com.campusone.android.core.designsystem.CampusFilterChip
import com.campusone.android.core.designsystem.CampusKeyValueRow
import com.campusone.android.core.designsystem.CampusLoadingState
import com.campusone.android.core.designsystem.CampusSeparator
import com.campusone.android.core.designsystem.CampusTheme
import com.campusone.android.core.designsystem.CampusTopBar

@Composable
fun DocumentsScreen(
    onOpenRequestDetail: (String) -> Unit,
    viewModel: DocumentsViewModel = hiltViewModel()
) {
    val ui by viewModel.uiState.collectAsStateWithLifecycle()
    val colors = CampusTheme.colors
    val context = LocalContext.current

    Column(modifier = Modifier.fillMaxSize()) {
        CampusTopBar(
            title = "Official Documents",
            subtitle = "Approved institutional PDFs, attachments & code verification",
            trailing = { CampusButton("Refresh", onClick = viewModel::refresh) }
        )

        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            // Public privacy-preserving LAN verification card
            CampusCard(muted = true) {
                Text("Verify Official Document", style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                CampusField(
                    label = "Verification Code",
                    value = ui.verifyCodeInput,
                    onValueChange = viewModel::onVerifyCodeChanged,
                    placeholder = "VER-XXXXXXXXXXXX",
                    error = ui.verifyError
                )
                CampusButton(
                    text = if (ui.isVerifying) "Verifying..." else "Verify Authenticity",
                    onClick = viewModel::verifyDocumentCode,
                    variant = CampusButtonVariant.SOLID,
                    enabled = !ui.isVerifying,
                    modifier = Modifier.fillMaxWidth()
                )
                ui.verificationResult?.let { ver ->
                    CampusSeparator()
                    val tone = when {
                        ver.valid -> CampusBadgeTone.SUCCESS
                        ver.documentStatus in setOf("revoked", "tampered") -> CampusBadgeTone.DESTRUCTIVE
                        else -> CampusBadgeTone.WARNING
                    }
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text(ver.verificationCode, style = MaterialTheme.typography.bodySmall, color = colors.mutedForeground)
                        CampusBadge(text = ver.documentStatus.uppercase(), tone = tone)
                    }
                    if (!ver.institutionName.isNullOrBlank()) {
                        CampusKeyValueRow("Institution", ver.institutionName, monospace = false)
                    }
                    if (!ver.serviceTitle.isNullOrBlank()) {
                        CampusKeyValueRow("Service", ver.serviceTitle, monospace = false)
                    }
                    if (!ver.referenceCode.isNullOrBlank()) {
                        CampusKeyValueRow("Reference", ver.referenceCode)
                    }
                    if (!ver.sha256Prefix.isNullOrBlank()) {
                        CampusKeyValueRow("SHA-256 Prefix", ver.sha256Prefix)
                    }
                    CampusKeyValueRow("Vault Integrity", if (ver.integrityVerified) "VERIFIED" else "UNVERIFIED")
                }
            }

            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                CampusFilterChip("All", ui.kindFilter == null, onClick = { viewModel.selectKind(null) })
                CampusFilterChip("Issued PDFs", ui.kindFilter == "official_pdf", onClick = { viewModel.selectKind("official_pdf") })
                CampusFilterChip("Attachments", ui.kindFilter == "attachment", onClick = { viewModel.selectKind("attachment") })
            }

            if (!ui.downloadError.isNullOrBlank()) {
                CampusErrorCard(ui.downloadError.orEmpty())
            }
            if (!ui.downloadMessage.isNullOrBlank()) {
                CampusCard(muted = true) {
                    Text(ui.downloadMessage.orEmpty(), style = MaterialTheme.typography.bodyMedium, color = colors.foreground)
                }
            }

            when (val res = ui.docsState) {
                is UiState.Loading -> CampusLoadingState("Loading authorized documents...")
                is UiState.Error -> CampusErrorCard("${res.code}: ${res.message}", onRetry = viewModel::refresh)
                is UiState.Success -> {
                    if (res.data.isEmpty()) {
                        CampusEmptyState(
                            title = "No documents available",
                            description = "Officially issued PDFs and supporting attachments will appear here once uploaded or approved."
                        )
                    } else {
                        res.data.forEach { doc ->
                            val isOfficial = doc.kind == "official_pdf"
                            CampusCard {
                                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                    CampusBadge(
                                        text = if (isOfficial) "OFFICIAL PDF" else "ATTACHMENT",
                                        tone = if (isOfficial) CampusBadgeTone.SUCCESS else CampusBadgeTone.NEUTRAL
                                    )
                                    Text(
                                        text = "${(doc.sizeBytes / 1024).coerceAtLeast(1)} KB",
                                        style = MaterialTheme.typography.bodySmall,
                                        color = colors.mutedForeground
                                    )
                                }
                                Text(doc.originalFilename, style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                                if (!doc.verificationCode.isNullOrBlank()) {
                                    Text(
                                        text = "Verification Code: ${doc.verificationCode}",
                                        style = MaterialTheme.typography.bodySmall,
                                        color = colors.success
                                    )
                                }
                                Text(
                                    text = "Issued: ${doc.createdAt.take(16).replace("T", " ")}",
                                    style = MaterialTheme.typography.labelMedium,
                                    color = colors.mutedForeground
                                )
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    CampusButton(
                                        text = "Download & Open",
                                        onClick = { viewModel.openDocument(context, doc) },
                                        variant = if (isOfficial) CampusButtonVariant.SOLID else CampusButtonVariant.OUTLINE,
                                        modifier = Modifier.weight(1f)
                                    )
                                    if (!doc.requestId.isNullOrBlank()) {
                                        CampusButton(
                                            text = "View Request",
                                            onClick = { onOpenRequestDetail(doc.requestId) },
                                            variant = CampusButtonVariant.OUTLINE,
                                            modifier = Modifier.weight(1f)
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
}