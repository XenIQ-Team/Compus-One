package com.campusone.android.navigation

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.campusone.android.core.designsystem.CampusLoadingState
import com.campusone.android.core.security.AuthSessionState
import com.campusone.android.core.security.AuthSessionStore
import com.campusone.android.feature.academics.StudentAcademicsScreen
import com.campusone.android.feature.auth.LoginScreen
import com.campusone.android.feature.auth.RegisterScreen
import com.campusone.android.feature.notifications.NotificationsScreen
import com.campusone.android.feature.requests.RequestDetailScreen
import com.campusone.android.feature.serverconfig.ServerConfigScreen
import com.campusone.android.feature.services.SubmitRequestScreen
import com.campusone.android.feature.settings.SettingsScreen

object CampusRoutes {
    const val SERVER_CONFIG = "server_config"
    const val LOGIN = "login"
    const val REGISTER = "register"
    const val MAIN = "main"
    const val ACADEMICS = "academics"
    const val NOTIFICATIONS = "notifications"
    const val SUBMIT_REQUEST = "submit_request/{serviceId}"
    const val REQUEST_DETAIL = "request_detail/{requestId}"
    const val SETTINGS = "settings"

    fun submitRequest(serviceId: String) = "submit_request/$serviceId"
    fun requestDetail(requestId: String) = "request_detail/$requestId"
}

@Composable
fun AppNavHost(
    initialServerConfigured: Boolean,
    sessionState: AuthSessionState,
    sessionStore: AuthSessionStore
) {
    if (sessionState is AuthSessionState.Loading) {
        Box(
            modifier = Modifier.fillMaxSize().padding(24.dp),
            contentAlignment = Alignment.Center
        ) {
            CampusLoadingState("Restoring encrypted session...")
        }
        return
    }

    val navController = rememberNavController()
    var expiredMessage by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(sessionStore) {
        sessionStore.sessionExpiredEvents.collect { msg ->
            expiredMessage = msg
        }
    }

    val startDestination = when {
        !initialServerConfigured -> CampusRoutes.SERVER_CONFIG
        sessionState is AuthSessionState.Authenticated -> CampusRoutes.MAIN
        else -> CampusRoutes.LOGIN
    }

    // Automatically react to sign-in / sign-out / 401 session revocation
    LaunchedEffect(sessionState, initialServerConfigured) {
        if (!initialServerConfigured) return@LaunchedEffect
        when (sessionState) {
            is AuthSessionState.Authenticated -> {
                expiredMessage = null
                navController.navigate(CampusRoutes.MAIN) {
                    popUpTo(0) { inclusive = true }
                }
            }
            AuthSessionState.Unauthenticated -> {
                val cur = navController.currentBackStackEntry?.destination?.route
                if (cur != CampusRoutes.SERVER_CONFIG && cur != CampusRoutes.REGISTER && cur != CampusRoutes.LOGIN) {
                    navController.navigate(CampusRoutes.LOGIN) {
                        popUpTo(0) { inclusive = true }
                    }
                }
            }
            AuthSessionState.Loading -> Unit
        }
    }

    NavHost(
        navController = navController,
        startDestination = startDestination
    ) {
        composable(CampusRoutes.SERVER_CONFIG) {
            ServerConfigScreen(
                onConnectedAndSaved = {
                    val next = if (sessionState is AuthSessionState.Authenticated) {
                        CampusRoutes.MAIN
                    } else {
                        CampusRoutes.LOGIN
                    }
                    navController.navigate(next) {
                        popUpTo(CampusRoutes.SERVER_CONFIG) { inclusive = true }
                    }
                }
            )
        }
        composable(CampusRoutes.LOGIN) {
            LoginScreen(
                sessionExpiredMessage = expiredMessage,
                onOpenServerConfig = { navController.navigate(CampusRoutes.SERVER_CONFIG) },
                onOpenRegister = { navController.navigate(CampusRoutes.REGISTER) }
            )
        }
        composable(CampusRoutes.REGISTER) {
            RegisterScreen(onBack = { navController.popBackStack() })
        }
        composable(CampusRoutes.MAIN) {
            val role = (sessionState as? AuthSessionState.Authenticated)?.user?.role ?: "student"
            MainShell(
                role = role,
                onOpenAcademics = { navController.navigate(CampusRoutes.ACADEMICS) },
                onOpenNotifications = { navController.navigate(CampusRoutes.NOTIFICATIONS) },
                onOpenSubmitRequest = { serviceId -> navController.navigate(CampusRoutes.submitRequest(serviceId)) },
                onOpenRequestDetail = { requestId -> navController.navigate(CampusRoutes.requestDetail(requestId)) },
                onOpenSettings = { navController.navigate(CampusRoutes.SETTINGS) }
            )
        }
        composable(CampusRoutes.ACADEMICS) {
            StudentAcademicsScreen(onBack = { navController.popBackStack() })
        }
        composable(CampusRoutes.NOTIFICATIONS) {
            NotificationsScreen(onBack = { navController.popBackStack() })
        }
        composable(
            route = CampusRoutes.SUBMIT_REQUEST,
            arguments = listOf(navArgument("serviceId") { type = NavType.StringType })
        ) { backStack ->
            val serviceId = backStack.arguments?.getString("serviceId").orEmpty()
            SubmitRequestScreen(
                serviceId = serviceId,
                onBack = { navController.popBackStack() },
                onViewRequestDetail = { reqId ->
                    navController.navigate(CampusRoutes.requestDetail(reqId)) {
                        popUpTo(CampusRoutes.MAIN)
                    }
                }
            )
        }
        composable(
            route = CampusRoutes.REQUEST_DETAIL,
            arguments = listOf(navArgument("requestId") { type = NavType.StringType })
        ) { backStack ->
            val requestId = backStack.arguments?.getString("requestId").orEmpty()
            RequestDetailScreen(
                requestId = requestId,
                onBack = { navController.popBackStack() }
            )
        }
        composable(CampusRoutes.SETTINGS) {
            SettingsScreen(
                onBack = { navController.popBackStack() },
                onChangeServer = { navController.navigate(CampusRoutes.SERVER_CONFIG) }
            )
        }
    }
}
