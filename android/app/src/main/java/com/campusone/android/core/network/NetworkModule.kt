package com.campusone.android.core.network

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.preferencesDataStore
import com.campusone.android.BuildConfig
import com.campusone.android.core.config.ServerConfigRepository
import com.campusone.android.core.security.AndroidKeystoreTokenCipher
import com.campusone.android.core.security.AuthSessionStore
import com.campusone.android.core.security.TokenCipher
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.util.concurrent.TimeUnit
import javax.inject.Named
import javax.inject.Singleton

private val Context.campusDataStore: DataStore<Preferences> by preferencesDataStore(name = "campus_one_prefs")

@Module
@InstallIn(SingletonComponent::class)
object NetworkModule {

    private const val PLACEHOLDER_BASE_URL = "http://campusone.invalid/"

    @Provides
    @Singleton
    fun provideDataStore(@ApplicationContext context: Context): DataStore<Preferences> =
        context.campusDataStore

    @Provides
    @Singleton
    fun provideTokenCipher(): TokenCipher = AndroidKeystoreTokenCipher()

    @Provides
    @Singleton
    fun provideJson(): Json = Json {
        ignoreUnknownKeys = true
        isLenient = false
        encodeDefaults = true
    }

    @Provides
    @Singleton
    fun provideLoggingInterceptor(): HttpLoggingInterceptor = HttpLoggingInterceptor().apply {
        redactHeader("Authorization")
        redactHeader("Cookie")
        redactHeader("Set-Cookie")
        level = if (BuildConfig.DEBUG) HttpLoggingInterceptor.Level.BASIC else HttpLoggingInterceptor.Level.NONE
    }

    @Provides
    @Singleton
    fun provideClientHeadersInterceptor(configRepository: ServerConfigRepository): ClientHeadersInterceptor =
        ClientHeadersInterceptor(
            appVersion = BuildConfig.VERSION_NAME,
            deviceIdProvider = { runBlocking { configRepository.getOrCreateDeviceId() } }
        )

    @Provides
    @Singleton
    fun provideDynamicBaseUrlInterceptor(configRepository: ServerConfigRepository): DynamicBaseUrlInterceptor =
        DynamicBaseUrlInterceptor {
            runBlocking { configRepository.getCurrentServerUrl() }
        }

    @Provides
    @Singleton
    @Named("refreshClient")
    fun provideRefreshOkHttpClient(
        dynamicBaseUrlInterceptor: DynamicBaseUrlInterceptor,
        clientHeadersInterceptor: ClientHeadersInterceptor,
        loggingInterceptor: HttpLoggingInterceptor
    ): OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(5, TimeUnit.SECONDS)
        .readTimeout(15, TimeUnit.SECONDS)
        .addInterceptor(dynamicBaseUrlInterceptor)
        .addInterceptor(clientHeadersInterceptor)
        .addInterceptor(loggingInterceptor)
        .build()

    @Provides
    @Singleton
    fun provideOkHttpClient(
        dynamicBaseUrlInterceptor: DynamicBaseUrlInterceptor,
        clientHeadersInterceptor: ClientHeadersInterceptor,
        loggingInterceptor: HttpLoggingInterceptor,
        sessionStore: AuthSessionStore,
        @Named("refreshClient") refreshClient: OkHttpClient,
        json: Json
    ): OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(5, TimeUnit.SECONDS)
        .readTimeout(20, TimeUnit.SECONDS)
        .addInterceptor(TransientRetryInterceptor())
        .addInterceptor(dynamicBaseUrlInterceptor)
        .addInterceptor(clientHeadersInterceptor)
        .addInterceptor(AuthTokenInterceptor(sessionStore))
        .authenticator(TokenRefreshAuthenticator(sessionStore, refreshClient, json))
        .addInterceptor(loggingInterceptor)
        .build()

    @Provides
    @Singleton
    fun provideRetrofit(okHttpClient: OkHttpClient, json: Json): Retrofit =
        Retrofit.Builder()
            .baseUrl(PLACEHOLDER_BASE_URL)
            .client(okHttpClient)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()

    @Provides
    @Singleton
    fun provideSystemApiService(retrofit: Retrofit): SystemApiService =
        retrofit.create(SystemApiService::class.java)

    @Provides
    @Singleton
    fun provideCampusApiService(retrofit: Retrofit): CampusApiService =
        retrofit.create(CampusApiService::class.java)
}
