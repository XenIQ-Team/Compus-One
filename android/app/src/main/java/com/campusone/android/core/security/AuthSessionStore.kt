package com.campusone.android.core.security

import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import com.campusone.android.core.network.AuthUserDto
import com.campusone.android.core.network.TokenPairDto
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicReference
import javax.inject.Inject
import javax.inject.Singleton

sealed interface AuthSessionState {
    data object Loading : AuthSessionState
    data object Unauthenticated : AuthSessionState
    data class Authenticated(
        val user: AuthUserDto,
        val accessToken: String,
        val refreshToken: String
    ) : AuthSessionState
}

@Singleton
class AuthSessionStore @Inject constructor(
    private val dataStore: DataStore<Preferences>,
    private val cipher: TokenCipher,
    private val json: Json
) {
    private object Keys {
        val ACCESS_ENC = stringPreferencesKey("auth_access_enc")
        val REFRESH_ENC = stringPreferencesKey("auth_refresh_enc")
        val USER_JSON_ENC = stringPreferencesKey("auth_user_enc")
    }

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val mutex = Mutex()
    private val mutated = AtomicBoolean(false)
    private val _sessionState = MutableStateFlow<AuthSessionState>(AuthSessionState.Loading)
    val sessionState: StateFlow<AuthSessionState> = _sessionState.asStateFlow()

    private val _sessionExpiredEvents = MutableSharedFlow<String>(extraBufferCapacity = 4)
    val sessionExpiredEvents: SharedFlow<String> = _sessionExpiredEvents.asSharedFlow()

    private val accessRef = AtomicReference<String?>(null)
    private val refreshRef = AtomicReference<String?>(null)

    init {
        scope.launch { hydrateFromStore() }
    }

    private suspend fun hydrateFromStore() {
        mutex.withLock {
            if (mutated.get()) return
            val prefs = runCatching { dataStore.data.first() }.getOrNull()
            if (mutated.get()) return
            val encAccess = prefs?.get(Keys.ACCESS_ENC)
            val encRefresh = prefs?.get(Keys.REFRESH_ENC)
            val encUser = prefs?.get(Keys.USER_JSON_ENC)
            if (encAccess.isNullOrBlank() || encRefresh.isNullOrBlank() || encUser.isNullOrBlank()) {
                accessRef.set(null)
                refreshRef.set(null)
                _sessionState.value = AuthSessionState.Unauthenticated
                return
            }

            val restored = runCatching {
                val access = cipher.decrypt(encAccess)
                val refresh = cipher.decrypt(encRefresh)
                val user = json.decodeFromString<AuthUserDto>(cipher.decrypt(encUser))
                AuthSessionState.Authenticated(user = user, accessToken = access, refreshToken = refresh)
            }.getOrNull()

            if (restored == null) {
                clearInternal(notifyReason = null)
            } else {
                accessRef.set(restored.accessToken)
                refreshRef.set(restored.refreshToken)
                _sessionState.value = restored
            }
        }
    }

    fun currentAccessToken(): String? = accessRef.get()

    fun currentRefreshToken(): String? = refreshRef.get()

    fun currentUser(): AuthUserDto? = (_sessionState.value as? AuthSessionState.Authenticated)?.user

    suspend fun saveSession(tokenPair: TokenPairDto) {
        mutated.set(true)
        mutex.withLock {
            accessRef.set(tokenPair.accessToken)
            refreshRef.set(tokenPair.refreshToken)
            _sessionState.value = AuthSessionState.Authenticated(
                user = tokenPair.user,
                accessToken = tokenPair.accessToken,
                refreshToken = tokenPair.refreshToken
            )
            val encAccess = cipher.encrypt(tokenPair.accessToken)
            val encRefresh = cipher.encrypt(tokenPair.refreshToken)
            val encUser = cipher.encrypt(json.encodeToString(tokenPair.user))
            dataStore.edit { prefs ->
                prefs[Keys.ACCESS_ENC] = encAccess
                prefs[Keys.REFRESH_ENC] = encRefresh
                prefs[Keys.USER_JSON_ENC] = encUser
            }
        }
    }

    suspend fun updateUser(user: AuthUserDto) {
        mutex.withLock {
            val cur = _sessionState.value as? AuthSessionState.Authenticated ?: return
            _sessionState.value = cur.copy(user = user)
            val encUser = cipher.encrypt(json.encodeToString(user))
            dataStore.edit { prefs ->
                prefs[Keys.USER_JSON_ENC] = encUser
            }
        }
    }

    suspend fun clearSession(expiredMessage: String? = null) {
        mutated.set(true)
        mutex.withLock {
            clearInternal(expiredMessage)
        }
    }

    private suspend fun clearInternal(notifyReason: String?) {
        accessRef.set(null)
        refreshRef.set(null)
        _sessionState.value = AuthSessionState.Unauthenticated
        runCatching {
            dataStore.edit { prefs ->
                prefs.remove(Keys.ACCESS_ENC)
                prefs.remove(Keys.REFRESH_ENC)
                prefs.remove(Keys.USER_JSON_ENC)
            }
        }
        if (!notifyReason.isNullOrBlank()) {
            _sessionExpiredEvents.tryEmit(notifyReason)
        }
    }
}
