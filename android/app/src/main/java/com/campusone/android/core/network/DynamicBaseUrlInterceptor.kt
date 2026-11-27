package com.campusone.android.core.network

import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.Interceptor
import okhttp3.Response
import java.io.IOException

class ServerNotConfiguredException : IOException("Campus LAN server URL is not configured.")

class DynamicBaseUrlInterceptor(
    private val baseUrlProvider: () -> String
) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): Response {
        val original = chain.request()
        val configured = baseUrlProvider().trim().trimEnd('/')
        if (configured.isEmpty()) {
            throw ServerNotConfiguredException()
        }

        val targetBase = configured.toHttpUrlOrNull()
            ?: throw IOException("Invalid configured server URL: $configured")

        val rebuiltUrl = original.url.newBuilder()
            .scheme(targetBase.scheme)
            .host(targetBase.host)
            .port(targetBase.port)
            .build()

        return chain.proceed(
            original.newBuilder()
                .url(rebuiltUrl)
                .build()
        )
    }
}
