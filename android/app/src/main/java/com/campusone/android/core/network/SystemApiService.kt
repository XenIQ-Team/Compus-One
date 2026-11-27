package com.campusone.android.core.network

import retrofit2.http.GET

interface SystemApiService {
    @GET("api/v1/system/health")
    suspend fun getHealth(): HealthResponseDto

    @GET("api/v1/system/info")
    suspend fun getInfo(): SystemInfoDto
}
