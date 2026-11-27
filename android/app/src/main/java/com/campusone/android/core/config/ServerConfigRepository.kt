package com.campusone.android.core.config

import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import java.util.UUID
import javax.inject.Inject
import javax.inject.Singleton

enum class ThemeMode {
    SYSTEM, LIGHT, DARK
}

data class AppServerConfig(
    val serverBaseUrl: String = "",
    val themeMode: ThemeMode = ThemeMode.SYSTEM,
    val deviceId: String = ""
)

@Singleton
class ServerConfigRepository @Inject constructor(
    private val dataStore: DataStore<Preferences>
) {
    private object Keys {
        val SERVER_URL = stringPreferencesKey("server_base_url")
        val THEME_MODE = stringPreferencesKey("theme_mode")
        val DEVICE_ID = stringPreferencesKey("device_id")
    }

    val configFlow: Flow<AppServerConfig> = dataStore.data.map { prefs ->
        val rawTheme = prefs[Keys.THEME_MODE] ?: ThemeMode.SYSTEM.name
        val theme = runCatching { ThemeMode.valueOf(rawTheme) }.getOrDefault(ThemeMode.SYSTEM)
        AppServerConfig(
            serverBaseUrl = prefs[Keys.SERVER_URL].orEmpty(),
            themeMode = theme,
            deviceId = prefs[Keys.DEVICE_ID].orEmpty()
        )
    }

    suspend fun getCurrentServerUrl(): String =
        dataStore.data.map { it[Keys.SERVER_URL].orEmpty() }.first()

    suspend fun getOrCreateDeviceId(): String {
        val existing = dataStore.data.map { it[Keys.DEVICE_ID].orEmpty() }.first()
        if (existing.isNotBlank()) return existing
        val created = UUID.randomUUID().toString()
        dataStore.edit { it[Keys.DEVICE_ID] = created }
        return created
    }

    suspend fun saveServerUrl(normalizedUrl: String) {
        dataStore.edit { prefs ->
            prefs[Keys.SERVER_URL] = normalizedUrl.trimEnd('/')
        }
    }

    suspend fun saveThemeMode(mode: ThemeMode) {
        dataStore.edit { prefs ->
            prefs[Keys.THEME_MODE] = mode.name
        }
    }
}
