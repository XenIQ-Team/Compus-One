package com.campusone.android.feature.auth

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.campusone.android.core.designsystem.CampusBadge
import com.campusone.android.core.designsystem.CampusBadgeTone
import com.campusone.android.core.designsystem.CampusButton
import com.campusone.android.core.designsystem.CampusButtonVariant
import com.campusone.android.core.designsystem.CampusCard
import com.campusone.android.core.designsystem.CampusErrorCard
import com.campusone.android.core.designsystem.CampusField
import com.campusone.android.core.designsystem.CampusLoadingState
import com.campusone.android.core.designsystem.CampusPasswordField
import com.campusone.android.core.designsystem.CampusTheme
import com.campusone.android.core.designsystem.CampusTopBar

@Composable
fun RegisterScreen(
    onBack: () -> Unit,
    viewModel: AuthViewModel = hiltViewModel()
) {
    val state by viewModel.registerState.collectAsStateWithLifecycle()
    val colors = CampusTheme.colors

    Scaffold(
        containerColor = colors.background,
        topBar = {
            CampusTopBar(
                title = "Student Registration",
                subtitle = "Self-registration when permitted by your university",
                onBack = onBack
            )
        }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
                .padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            if (!state.errorMessage.isNullOrBlank()) {
                CampusErrorCard(message = state.errorMessage.orEmpty())
            }
            if (!state.createdMessage.isNullOrBlank()) {
                CampusCard(muted = true) {
                    CampusBadge("Registered", tone = CampusBadgeTone.SUCCESS)
                    Text(text = state.createdMessage.orEmpty(), color = colors.foreground)
                    CampusButton(
                        text = "Return to Sign In",
                        onClick = onBack,
                        variant = CampusButtonVariant.SOLID,
                        modifier = Modifier.fillMaxWidth()
                    )
                }
            }

            CampusCard {
                CampusField(
                    label = "Institutional Student ID",
                    value = state.institutionalId,
                    onValueChange = { viewModel.updateRegisterField(institutionalId = it) },
                    placeholder = "STU-2026-001"
                )
                CampusField(
                    label = "Full Name",
                    value = state.fullName,
                    onValueChange = { viewModel.updateRegisterField(fullName = it) },
                    placeholder = "Full Name"
                )
                CampusField(
                    label = "Email",
                    value = state.email,
                    onValueChange = { viewModel.updateRegisterField(email = it) },
                    placeholder = "student@campusone.local",
                    keyboardType = KeyboardType.Email
                )
                CampusField(
                    label = "Phone (Optional)",
                    value = state.phone,
                    onValueChange = { viewModel.updateRegisterField(phone = it) },
                    keyboardType = KeyboardType.Phone
                )
                CampusPasswordField(
                    label = "Password",
                    value = state.password,
                    onValueChange = { viewModel.updateRegisterField(password = it) },
                    placeholder = "Min 8 chars, mixed case + digit"
                )
                if (state.isSubmitting) {
                    CampusLoadingState("Submitting registration...")
                }
                CampusButton(
                    text = "Register Account",
                    onClick = viewModel::submitRegister,
                    variant = CampusButtonVariant.SOLID,
                    enabled = !state.isSubmitting,
                    modifier = Modifier.fillMaxWidth()
                )
            }
        }
    }
}
