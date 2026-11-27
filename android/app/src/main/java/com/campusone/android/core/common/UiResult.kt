package com.campusone.android.core.common

import com.campusone.android.core.network.ServerNotConfiguredException
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import retrofit2.HttpException
import java.io.IOException

sealed interface UiState<out T> {
    data object Idle : UiState<Nothing>
    data object Loading : UiState<Nothing>
    data class Success<T>(val data: T) : UiState<T>
    data class Error(val message: String, val code: String = "ERROR") : UiState<Nothing>
}

@Serializable
private data class ApiErrorEnvelopeDto(
    val error: ApiErrorBodyDto? = null
)

@Serializable
private data class ApiErrorBodyDto(
    val code: String = "API_ERROR",
    val message: String = "Request failed."
)

object NetworkErrorMapper {
    private val json = Json { ignoreUnknownKeys = true }

    fun toMessage(throwable: Throwable): Pair<String, String> = when (throwable) {
        is ServerNotConfiguredException ->
            "SERVER_NOT_CONFIGURED" to "No campus server URL is configured. Enter your university LAN server address."
        is HttpException -> {
            val raw = throwable.response()?.errorBody()?.string()
            val parsed = runCatching {
                raw?.let { json.decodeFromString<ApiErrorEnvelopeDto>(it).error }
            }.getOrNull()
            if (parsed != null) {
                parsed.code to parsed.message
            } else {
                "HTTP_${throwable.code()}" to "Server returned HTTP ${throwable.code()}."
            }
        }
        is IOException ->
            "NETWORK_UNREACHABLE" to (throwable.message ?: "Unable to reach the campus server on the LAN.")
        else ->
            "UNEXPECTED_ERROR" to (throwable.message ?: "An unexpected error occurred.")
    }
}
