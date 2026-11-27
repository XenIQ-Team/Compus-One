package com.campusone.android

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.campusone.android.core.config.ServerConfigRepository
import com.campusone.android.core.config.ThemeMode
import com.campusone.android.core.designsystem.CampusOneTheme
import com.campusone.android.core.security.AuthSessionStore
import com.campusone.android.navigation.AppNavHost
import dagger.hilt.android.AndroidEntryPoint
import javax.inject.Inject

@AndroidEntryPoint
class MainActivity : ComponentActivity() {

    @Inject
    lateinit var configRepository: ServerConfigRepository

    @Inject
    lateinit var sessionStore: AuthSessionStore

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            val config by configRepository.configFlow.collectAsStateWithLifecycle(initialValue = null)
            val sessionState by sessionStore.sessionState.collectAsStateWithLifecycle()
            val darkTheme = when (config?.themeMode ?: ThemeMode.SYSTEM) {
                ThemeMode.SYSTEM -> isSystemInDarkTheme()
                ThemeMode.LIGHT -> false
                ThemeMode.DARK -> true
            }
            CampusOneTheme(darkTheme = darkTheme) {
                if (config != null) {
                    AppNavHost(
                        initialServerConfigured = config!!.serverBaseUrl.isNotBlank(),
                        sessionState = sessionState,
                        sessionStore = sessionStore
                    )
                }
            }
        }
    }
}
