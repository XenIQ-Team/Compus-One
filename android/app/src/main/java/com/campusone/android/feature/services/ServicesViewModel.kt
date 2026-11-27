package com.campusone.android.feature.services

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.campusone.android.core.common.NetworkErrorMapper
import com.campusone.android.core.common.UiState
import com.campusone.android.core.network.AdministrativeServiceDto
import com.campusone.android.core.network.AiSearchResponseDto
import com.campusone.android.core.network.CampusApiService
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class ServicesUiState(
    val searchQuery: String = "",
    val servicesState: UiState<List<AdministrativeServiceDto>> = UiState.Loading,
    val aiQuery: String = "",
    val isAiSearching: Boolean = false,
    val aiResult: AiSearchResponseDto? = null,
    val aiError: String? = null
)

@HiltViewModel
class ServicesViewModel @Inject constructor(
    private val campusApiService: CampusApiService
) : ViewModel() {

    private val _uiState = MutableStateFlow(ServicesUiState())
    val uiState: StateFlow<ServicesUiState> = _uiState.asStateFlow()

    init {
        refresh()
    }

    fun onSearchChanged(query: String) {
        _uiState.update { it.copy(searchQuery = query) }
    }

    fun onAiQueryChanged(query: String) {
        _uiState.update { it.copy(aiQuery = query, aiError = null) }
    }

    fun runAiSearch() {
        val q = _uiState.value.aiQuery.trim()
        if (q.length < 2) {
            _uiState.update { it.copy(aiError = "Enter at least 2 characters to search policies & services.") }
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(isAiSearching = true, aiError = null) }
            runCatching { campusApiService.aiSearch(query = q, limit = 8) }
                .onSuccess { res ->
                    _uiState.update { it.copy(isAiSearching = false, aiResult = res) }
                }
                .onFailure { t ->
                    val (_, msg) = NetworkErrorMapper.toMessage(t)
                    _uiState.update { it.copy(isAiSearching = false, aiError = msg) }
                }
        }
    }

    fun refresh() {
        viewModelScope.launch {
            _uiState.update { it.copy(servicesState = UiState.Loading) }
            runCatching { campusApiService.listServices(activeOnly = true) }
                .onSuccess { list -> _uiState.update { it.copy(servicesState = UiState.Success(list)) } }
                .onFailure { t ->
                    val (code, msg) = NetworkErrorMapper.toMessage(t)
                    _uiState.update { it.copy(servicesState = UiState.Error(msg, code)) }
                }
        }
    }
}