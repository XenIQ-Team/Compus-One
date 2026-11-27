package com.campusone.android.core.config

import okhttp3.HttpUrl.Companion.toHttpUrlOrNull

data class UrlValidationResult(
    val isValid: Boolean,
    val normalizedUrl: String = "",
    val errorMessage: String? = null,
    val warningMessage: String? = null,
    val isHttps: Boolean = false
)

object ServerUrlValidator {
    fun validate(rawInput: String): UrlValidationResult {
        val trimmed = rawInput.trim().trimEnd('/')
        if (trimmed.isEmpty()) {
            return UrlValidationResult(
                isValid = false,
                errorMessage = "Enter your university LAN server URL (e.g. http://192.168.1.50:8000)."
            )
        }
        if (trimmed.any { it.isWhitespace() || it.code < 0x20 || it.code == 0x7F }) {
            return UrlValidationResult(
                isValid = false,
                errorMessage = "URL cannot contain spaces or control characters."
            )
        }
        val parsed = trimmed.toHttpUrlOrNull()
            ?: return UrlValidationResult(
                isValid = false,
                errorMessage = "URL must start with http:// or https:// and include a valid host or IP."
            )
        if (parsed.username.isNotEmpty() || parsed.password.isNotEmpty()) {
            return UrlValidationResult(
                isValid = false,
                errorMessage = "Embedded credentials inside server URL are not allowed."
            )
        }
        if (!parsed.query.isNullOrEmpty() || !parsed.fragment.isNullOrEmpty()) {
            return UrlValidationResult(
                isValid = false,
                errorMessage = "Server base URL cannot contain query parameters or fragments."
            )
        }

        val host = parsed.host.lowercase()
        val warning = when {
            host == "localhost" || host == "127.0.0.1" ->
                "On an Android phone, localhost refers to the phone itself. Use your server's LAN IP address."
            parsed.scheme == "http" && !isPrivateLanHost(host) ->
                "Warning: cleartext HTTP to a non-private host exposes credentials. Prefer HTTPS or an isolated LAN IP."
            else -> null
        }

        val normalized = "${parsed.scheme}://${parsed.host}:${parsed.port}"
        return UrlValidationResult(
            isValid = true,
            normalizedUrl = normalized,
            warningMessage = warning,
            isHttps = parsed.scheme.equals("https", ignoreCase = true)
        )
    }

    private fun isPrivateLanHost(host: String): Boolean {
        if (host.endsWith(".local")) return true
        if (host.startsWith("10.") || host.startsWith("192.168.")) return true
        val parts = host.split(".")
        if (parts.size == 4 && parts[0] == "172") {
            val second = parts[1].toIntOrNull() ?: return false
            return second in 16..31
        }
        return false
    }
}
