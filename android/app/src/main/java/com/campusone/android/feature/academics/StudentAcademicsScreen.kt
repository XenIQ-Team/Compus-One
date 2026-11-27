package com.campusone.android.feature.academics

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
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.campusone.android.core.common.UiState
import com.campusone.android.core.designsystem.CampusBadge
import com.campusone.android.core.designsystem.CampusButton
import com.campusone.android.core.designsystem.CampusCard
import com.campusone.android.core.designsystem.CampusEmptyState
import com.campusone.android.core.designsystem.CampusErrorCard
import com.campusone.android.core.designsystem.CampusKeyValueRow
import com.campusone.android.core.designsystem.CampusLoadingState
import com.campusone.android.core.designsystem.CampusSeparator
import com.campusone.android.core.designsystem.CampusTheme
import com.campusone.android.core.designsystem.CampusTopBar
import com.campusone.android.core.designsystem.statusTone

@Composable
fun StudentAcademicsScreen(
    onBack: () -> Unit,
    viewModel: AcademicsViewModel = hiltViewModel()
) {
    val state by viewModel.studentState.collectAsStateWithLifecycle()
    val colors = CampusTheme.colors

    LaunchedEffect(Unit) { viewModel.loadStudentAcademics() }

    Scaffold(
        containerColor = colors.background,
        topBar = {
            CampusTopBar(
                title = "Academic Information",
                subtitle = "Enrollment status, program, and registered courses",
                onBack = onBack,
                trailing = { CampusButton("Refresh", onClick = viewModel::loadStudentAcademics) }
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
            when (val res = state) {
                is UiState.Loading -> CampusLoadingState("Loading academic record...")
                is UiState.Error -> CampusErrorCard("${res.code}: ${res.message}", onRetry = viewModel::loadStudentAcademics)
                is UiState.Success -> {
                    val rec = res.data.record
                    CampusCard {
                        Text("Student Academic Profile", style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                        CampusSeparator()
                        CampusKeyValueRow("Student Number", rec.studentNumber ?: "Unassigned")
                        CampusKeyValueRow("Program", rec.programName ?: "Unassigned", monospace = false)
                        CampusKeyValueRow("Department", rec.departmentName ?: "—", monospace = false)
                        CampusKeyValueRow("Admission Year", rec.admissionYear?.toString() ?: "—")
                        CampusKeyValueRow("Standing", rec.academicStanding ?: "—")
                    }

                    Text("Enrolled Courses (${res.data.courses.size})", style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                    if (res.data.courses.isEmpty() && rec.enrollments.isEmpty()) {
                        CampusEmptyState(
                            title = "No course enrollments yet",
                            description = "Your course registrations will appear here once assigned."
                        )
                    } else {
                        val enrByCourse = rec.enrollments.associateBy { it.courseId }
                        res.data.courses.forEach { course ->
                            val enr = enrByCourse[course.id]
                            CampusCard {
                                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                    Text(course.code, style = MaterialTheme.typography.bodySmall, color = colors.mutedForeground)
                                    CampusBadge(
                                        text = (enr?.status ?: "enrolled").uppercase(),
                                        tone = statusTone(enr?.status ?: "enrolled")
                                    )
                                }
                                Text(course.title, style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                                Text("${course.credits} credits", style = MaterialTheme.typography.labelMedium, color = colors.mutedForeground)
                            }
                        }
                    }
                }
                UiState.Idle -> Unit
            }
        }
    }
}
