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
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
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
import com.campusone.android.core.designsystem.CampusField
import com.campusone.android.core.designsystem.CampusKeyValueRow
import com.campusone.android.core.designsystem.CampusLoadingState
import com.campusone.android.core.designsystem.CampusSeparator
import com.campusone.android.core.designsystem.CampusTextArea
import com.campusone.android.core.designsystem.CampusTheme
import com.campusone.android.core.designsystem.CampusTopBar

@Composable
fun TeacherCoursesScreen(
    viewModel: AcademicsViewModel = hiltViewModel()
) {
    val state by viewModel.teacherState.collectAsStateWithLifecycle()
    val publishMsg by viewModel.publishStatus.collectAsStateWithLifecycle()
    val colors = CampusTheme.colors

    var announceCourseId by remember { mutableStateOf<String?>(null) }
    var announceCourseCode by remember { mutableStateOf("") }
    var annTitle by remember { mutableStateOf("") }
    var annBody by remember { mutableStateOf("") }

    LaunchedEffect(Unit) { viewModel.loadTeacherCourses() }

    Column(modifier = Modifier.fillMaxSize()) {
        CampusTopBar(
            title = "Assigned Courses",
            subtitle = "Teaching load, enrolled roster & course announcements",
            trailing = { CampusButton("Refresh", onClick = viewModel::loadTeacherCourses) }
        )

        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            if (!publishMsg.isNullOrBlank()) {
                CampusCard(muted = true) {
                    Text(publishMsg.orEmpty(), color = colors.foreground)
                    CampusButton("Dismiss", onClick = viewModel::clearPublishStatus)
                }
            }

            when (val res = state) {
                is UiState.Loading -> CampusLoadingState("Loading teaching assignments...")
                is UiState.Error -> CampusErrorCard("${res.code}: ${res.message}", onRetry = viewModel::loadTeacherCourses)
                is UiState.Success -> {
                    val rec = res.data.record
                    CampusCard {
                        Text("Faculty Profile", style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                        CampusSeparator()
                        CampusKeyValueRow("Employee No.", rec.employeeNumber ?: "—")
                        CampusKeyValueRow("Department", rec.departmentName ?: "—", monospace = false)
                        CampusKeyValueRow("Rank", rec.academicRank ?: "—")
                        CampusKeyValueRow("Office", rec.officeLocation ?: "—", monospace = false)
                    }

                    Text("My Courses (${res.data.courses.size})", style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                    if (res.data.courses.isEmpty()) {
                        CampusEmptyState(
                            title = "No assigned courses",
                            description = "Courses assigned to you by administration will appear here."
                        )
                    } else {
                        res.data.courses.forEach { c ->
                            CampusCard {
                                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                    Text(c.code, style = MaterialTheme.typography.bodySmall, color = colors.mutedForeground)
                                    CampusBadge("${c.credits} cr", tone = CampusBadgeTone.NEUTRAL)
                                }
                                Text(c.title, style = MaterialTheme.typography.titleMedium, color = colors.foreground)
                                CampusButton(
                                    text = "Publish Course Announcement",
                                    onClick = {
                                        announceCourseId = c.id
                                        announceCourseCode = c.code
                                        annTitle = ""
                                        annBody = ""
                                    },
                                    variant = CampusButtonVariant.OUTLINE,
                                    modifier = Modifier.fillMaxWidth()
                                )
                            }
                        }
                    }

                    Text(
                        text = "Enrolled Students in My Courses (${res.data.scopedStudents.size})",
                        style = MaterialTheme.typography.titleMedium,
                        color = colors.foreground
                    )
                    if (res.data.scopedStudents.isEmpty()) {
                        CampusEmptyState(
                            title = "No enrolled students",
                            description = "Students enrolled in your courses appear here."
                        )
                    } else {
                        res.data.scopedStudents.forEach { stu ->
                            CampusCard(muted = true) {
                                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                    Text(stu.user.fullName, style = MaterialTheme.typography.bodyMedium, color = colors.foreground)
                                    Text(stu.user.institutionalId, style = MaterialTheme.typography.bodySmall, color = colors.mutedForeground)
                                }
                                Text(
                                    text = stu.programName ?: stu.user.email,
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

    if (announceCourseId != null) {
        CampusDialog(
            onDismissRequest = { announceCourseId = null },
            title = "Announce to $announceCourseCode",
            confirmButton = {
                CampusButton(
                    text = "Publish",
                    onClick = {
                        viewModel.publishCourseAnnouncement(announceCourseId!!, annTitle, annBody) {
                            announceCourseId = null
                        }
                    },
                    variant = CampusButtonVariant.SOLID
                )
            },
            dismissButton = {
                CampusButton(text = "Cancel", onClick = { announceCourseId = null })
            }
        ) {
            CampusField(
                label = "Title",
                value = annTitle,
                onValueChange = { annTitle = it },
                placeholder = "Lab / Exam Update"
            )
            CampusTextArea(
                label = "Message",
                value = annBody,
                onValueChange = { annBody = it },
                placeholder = "Write announcement for enrolled students..."
            )
        }
    }
}
