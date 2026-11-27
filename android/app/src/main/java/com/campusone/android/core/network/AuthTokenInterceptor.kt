package com.campusone.android.core.network

import com.campusone.android.core.security.AuthSessionStore
import okhttp3.Interceptor
import okhttp3.Response

class AuthTokenInterceptor(
    private val sessionStore: AuthSessionStore
) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val original = chain.request()
        val skipAuth = original.header(HEADER_SKIP_AUTH) == "true"
        val builder = original.newBuilder().removeHeader(HEADER_SKIP_AUTH)
        if (!skipAuth && original.header("Authorization").isNullOrBlank()) {
            val token = sessionStore.currentAccessToken()
            if (!token.isNullOrBlank()) {
                builder.header("Authorization", "Bearer $token")
            }
        }
        return chain.proceed(builder.build())
    }

    companion object {
        const val HEADER_SKIP_AUTH = "X-Skip-Auth"
    }
}
