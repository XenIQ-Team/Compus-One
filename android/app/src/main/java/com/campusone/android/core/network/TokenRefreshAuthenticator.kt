package com.campusone.android.core.network

import com.campusone.android.core.security.AuthSessionStore
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import okhttp3.Authenticator
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response
import okhttp3.Route

class TokenRefreshAuthenticator(
    private val sessionStore: AuthSessionStore,
    private val refreshClient: OkHttpClient,
    private val json: Json
) : Authenticator {

    private val lock = Any()

    override fun authenticate(route: Route?, response: Response): Request? {
        if (responseCount(response) >= 2) {
            return null
        }
        val path = response.request.url.encodedPath
        if (path.endsWith("/auth/login") || path.endsWith("/auth/refresh") || path.endsWith("/auth/register")) {
            return null
        }

        val failedToken = response.request.header("Authorization")?.removePrefix("Bearer ")?.trim()
        synchronized(lock) {
            val latestToken = sessionStore.currentAccessToken()
            if (!latestToken.isNullOrBlank() && latestToken != failedToken) {
                return response.request.newBuilder()
                    .header("Authorization", "Bearer $latestToken")
                    .build()
            }

            val refreshToken = sessionStore.currentRefreshToken()
            if (refreshToken.isNullOrBlank()) {
                runBlocking { sessionStore.clearSession("Your session has expired. Please sign in again.") }
                return null
            }

            val body = json.encodeToString(RefreshRequestDto(refreshToken))
                .toRequestBody("application/json".toMediaType())
            val refreshReq = Request.Builder()
                .url("http://campusone.invalid/api/v1/auth/refresh")
                .post(body)
                .build()

            val refreshResp = runCatching { refreshClient.newCall(refreshReq).execute() }.getOrNull()
            if (refreshResp == null) {
                return null
            }

            refreshResp.use { resp ->
                if (!resp.isSuccessful) {
                    runBlocking {
                        sessionStore.clearSession("Your session has expired. Please sign in again.")
                    }
                    return null
                }
                val rawBody = resp.body?.string().orEmpty()
                val tokenPair = runCatching { json.decodeFromString<TokenPairDto>(rawBody) }.getOrNull()
                if (tokenPair == null) {
                    runBlocking {
                        sessionStore.clearSession("Invalid refresh response. Please sign in again.")
                    }
                    return null
                }
                runBlocking { sessionStore.saveSession(tokenPair) }
                return response.request.newBuilder()
                    .header("Authorization", "Bearer ${tokenPair.accessToken}")
                    .build()
            }
        }
    }

    private fun responseCount(response: Response): Int {
        var count = 1
        var prior = response.priorResponse
        while (prior != null) {
            count++
            prior = prior.priorResponse
        }
        return count
    }
}
