package com.campusone.android.feature.profile

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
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
import com.campusone.android.core.designsystem.CampusDialog
import com.campusone.android.core.designsystem.CampusErrorCard
import com.campusone.android.core.designsystem.CampusField
import com.campusone.android.core.designsystem.CampusKeyValueRow
import com.campusone.android.core.designsystem.CampusLoadingState
import com.campusone.android.core.designsystem.CampusPasswordField
import com.campusone.android.core.designsystem.CampusSeparator
import com.campusone.android.core.designsystem.CampusTheme
import com.campusone.android.core.designsystem.CampusTopBar

@Composable
fun ProfileScreen(
    onOpenSettings: () -> Unit,
    onOpenAcademics: (() -> Unit)? = null,
    viewModel: ProfileViewModel = hiltViewModel()
) {
    val ui by viewModel.uiState.collectAsStateWithLifecycle()
    val colors = CampusTheme.colors

    var showPwDialog by remember { mutableStateOf(false) }
    var curPw by remember { mutableStateOf("") }
    var newPw by remember { mutableStateOf("") }
    var cfmPw by remember { mutableStateOf("") }

    Column(modifier = Modifier.fillMaxSize()) {
        CampusTopBar(
            title = "Profile & Account",
            subtitle = "Personal information, password & app settings",
            trailing = { CampusButton("Refresh", onClick = viewModel::refresh) }
        )

        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            if (!ui.errorMessage.isNullOrBlank()) {
                CampusErrorCard(ui.errorMessage.orEmpty())
            }
            if (!ui.statusMessage.isNullOrBlank()) {
                CampusCard(muted = true) {
                    CampusBadge("Success", tone = CampusBadgeTone.SUCCESS)
                    Text(ui.statusMessage.orEmpty(), color = colors.foreground)
                }
            }

            when (val res = ui.profileState) {
                is UiState.Loading -> CampusLoadingState("Loading profile...")
                is UiState.Error -> CampusErrorCard("${res.code}: ${res.message}", onRetry = viewModel::refresh)
                is UiState.Success -> {
                    val u = res.data
                    CampusCard {
                        Text(u.fullName, style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                        CampusBadge(text = u.role.uppercase(), tone = CampusBadgeTone.INFO)
                        CampusSeparator()
                        CampusKeyValueRow("Institutional ID", u.institutionalId)
                        CampusKeyValueRow("Email", u.email, monospace = false)
                        CampusKeyValueRow("Account Status", u.status)
                    }

                    if (onOpenAcademics != null && u.role == "student") {
                        CampusButton(
                            text = "View Academic Record & Enrolled Courses",
                            onClick = onOpenAcademics,
                            variant = CampusButtonVariant.OUTLINE,
                            modifier = Modifier.fillMaxWidth()
                        )
                    }

                    CampusCard {
                        Text("Contact Preferences", style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                        CampusField(
                            label = "Phone Number",
                            value = ui.phoneInput,
                            onValueChange = viewModel::onPhoneChanged,
                            placeholder = "+1 555 0100",
                            keyboardType = KeyboardType.Phone
                        )
                        CampusButton(
                            text = "Save Profile",
                            onClick = viewModel::saveProfile,
                            variant = CampusButtonVariant.SOLID,
                            enabled = !ui.isSaving,
                            modifier = Modifier.fillMaxWidth()
                        )
                    }

                    CampusCard {
                        CampusButton(
                            text = "Change Password",
                            onClick = {
                                curPw = ""; newPw = ""; cfmPw = ""
                                showPwDialog = true
                            },
                            variant = CampusButtonVariant.OUTLINE,
                            modifier = Modifier.fillMaxWidth()
                        )
                        CampusButton(
                            text = "App & LAN Settings",
                            onClick = onOpenSettings,
                            variant = CampusButtonVariant.OUTLINE,
                            modifier = Modifier.fillMaxWidth()
                        )
                        CampusSeparator()
                        CampusButton(
                            text = "Sign Out",
                            onClick = viewModel::logout,
                            variant = CampusButtonVariant.DESTRUCTIVE,
                            modifier = Modifier.fillMaxWidth()
                        )
                    }
                }
                UiState.Idle -> Unit
            }
        }
    }

    if (showPwDialog) {
        CampusDialog(
            onDismissRequest = { showPwDialog = false },
            title = "Change Password",
            confirmButton = {
                CampusButton(
                    text = "Update",
                    onClick = {
                        viewModel.changePassword(curPw, newPw, cfmPw) {
                            showPwDialog = false
                        }
                    },
                    variant = CampusButtonVariant.SOLID
                )
            },
            dismissButton = {
                CampusButton("Cancel", onClick = { showPwDialog = false })
            }
        ) {
            CampusPasswordField("Current Password", curPw, { curPw = it })
            CampusPasswordField("New Password", newPw, { newPw = it })
            CampusPasswordField("Confirm New Password", cfmPw, { cfmPw = it })
        }
    }
}
