package com.campusone.android.core.network

import okhttp3.Interceptor
import okhttp3.Response
import java.io.IOException

/**
 * Retries transient network errors and 502/503/504 responses strictly for safe/idempotent calls
 * (GET, HEAD, or requests carrying an Idempotency-Key header).
 */
class TransientRetryInterceptor(
    private val backoffMillis: LongArray = longArrayOf(300L, 700L)
) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request()
        val isSafeOrIdempotent = request.method.equals("GET", ignoreCase = true) ||
            request.method.equals("HEAD", ignoreCase = true) ||
            !request.header("Idempotency-Key").isNullOrBlank()

        if (!isSafeOrIdempotent) {
            return chain.proceed(request)
        }

        var lastException: IOException? = null
        for (attempt in 0..backoffMillis.size) {
            try {
                val response = chain.proceed(request)
                if (response.code !in TRANSIENT_STATUS_CODES || attempt == backoffMillis.size) {
                    return response
                }
                response.close()
            } catch (ioe: IOException) {
                lastException = ioe
                if (attempt == backoffMillis.size) {
                    throw ioe
                }
            }
            try {
                Thread.sleep(backoffMillis[attempt])
            } catch (_: InterruptedException) {
                Thread.currentThread().interrupt()
                throw lastException ?: IOException("Retry interrupted")
            }
        }
        throw lastException ?: IOException("Transient request retry exhausted")
    }

    companion object {
        private val TRANSIENT_STATUS_CODES = setOf(502, 503, 504)
    }
}
