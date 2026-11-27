package com.campusone.android.feature.academics

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.campusone.android.core.common.NetworkErrorMapper
import com.campusone.android.core.common.UiState
import com.campusone.android.core.network.AnnouncementCreateDto
import com.campusone.android.core.network.CampusApiService
import com.campusone.android.core.network.CourseDto
import com.campusone.android.core.network.StudentRecordDto
import com.campusone.android.core.network.TeacherRecordDto
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class StudentAcademicsData(
    val record: StudentRecordDto,
    val courses: List<CourseDto>
)

data class TeacherAcademicsData(
    val record: TeacherRecordDto,
    val courses: List<CourseDto>,
    val scopedStudents: List<StudentRecordDto>
)

@HiltViewModel
class AcademicsViewModel @Inject constructor(
    private val campusApiService: CampusApiService
) : ViewModel() {

    private val _studentState = MutableStateFlow<UiState<StudentAcademicsData>>(UiState.Loading)
    val studentState: StateFlow<UiState<StudentAcademicsData>> = _studentState.asStateFlow()

    private val _teacherState = MutableStateFlow<UiState<TeacherAcademicsData>>(UiState.Loading)
    val teacherState: StateFlow<UiState<TeacherAcademicsData>> = _teacherState.asStateFlow()

    private val _publishStatus = MutableStateFlow<String?>(null)
    val publishStatus: StateFlow<String?> = _publishStatus.asStateFlow()

    fun loadStudentAcademics() {
        viewModelScope.launch {
            _studentState.value = UiState.Loading
            runCatching {
                val recDef = async { campusApiService.getMyStudentRecord() }
                val crsDef = async { campusApiService.listCourses() }
                StudentAcademicsData(recDef.await(), crsDef.await())
            }.onSuccess { data ->
                _studentState.value = UiState.Success(data)
            }.onFailure { t ->
                val (code, msg) = NetworkErrorMapper.toMessage(t)
                _studentState.value = UiState.Error(msg, code)
            }
        }
    }

    fun loadTeacherCourses() {
        viewModelScope.launch {
            _teacherState.value = UiState.Loading
            runCatching {
                val recDef = async { campusApiService.getMyTeacherRecord() }
                val crsDef = async { campusApiService.listCourses() }
                val stuDef = async { campusApiService.listScopedStudents() }
                TeacherAcademicsData(recDef.await(), crsDef.await(), stuDef.await())
            }.onSuccess { data ->
                _teacherState.value = UiState.Success(data)
            }.onFailure { t ->
                val (code, msg) = NetworkErrorMapper.toMessage(t)
                _teacherState.value = UiState.Error(msg, code)
            }
        }
    }

    fun publishCourseAnnouncement(courseId: String, title: String, body: String, onDone: () -> Unit) {
        if (title.trim().length < 2 || body.trim().length < 2) {
            _publishStatus.update { "Enter both title and announcement body." }
            return
        }
        viewModelScope.launch {
            runCatching {
                campusApiService.createAnnouncement(
                    AnnouncementCreateDto(
                        scopeType = "course",
                        scopeTargetId = courseId,
                        title = title.trim(),
                        body = body.trim()
                    )
                )
            }.onSuccess {
                _publishStatus.value = "Course announcement published."
                onDone()
            }.onFailure { t ->
                val (_, msg) = NetworkErrorMapper.toMessage(t)
                _publishStatus.value = msg
            }
        }
    }

    fun clearPublishStatus() {
        _publishStatus.value = null
    }
}
