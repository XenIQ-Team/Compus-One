package com.campusone.android.core.network

import okhttp3.Interceptor
import okhttp3.Response

class ClientHeadersInterceptor(
    private val appVersion: String,
    private val deviceIdProvider: () -> String
) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request().newBuilder()
            .header("X-Client-Platform", "android")
            .header("X-Client-Version", appVersion)
            .header("X-Device-Id", deviceIdProvider())
            .build()
        return chain.proceed(request)
    }
}
