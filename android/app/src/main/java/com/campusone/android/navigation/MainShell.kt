package com.campusone.android.navigation

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.campusone.android.core.designsystem.CampusIcons
import com.campusone.android.core.designsystem.CampusOfflineBanner
import com.campusone.android.core.designsystem.CampusSeparator
import com.campusone.android.core.designsystem.CampusTheme
import com.campusone.android.core.sync.MainSyncViewModel
import com.campusone.android.feature.academics.TeacherCoursesScreen
import com.campusone.android.feature.dashboard.DashboardScreen
import com.campusone.android.feature.documents.DocumentsScreen
import com.campusone.android.feature.notifications.NotificationsScreen
import com.campusone.android.feature.profile.ProfileScreen
import com.campusone.android.feature.requests.RequestsScreen
import com.campusone.android.feature.services.ServicesScreen

private data class NavTabItem(
    val key: String,
    val label: String,
    val icon: ImageVector
)

@Composable
fun MainShell(
    role: String,
    onOpenAcademics: () -> Unit,
    onOpenNotifications: () -> Unit,
    onOpenSubmitRequest: (String) -> Unit,
    onOpenRequestDetail: (String) -> Unit,
    onOpenSettings: () -> Unit,
    syncViewModel: MainSyncViewModel = hiltViewModel()
) {
    val isTeacher = role == "teacher"
    val banner by syncViewModel.syncBannerState.collectAsStateWithLifecycle()
    val totalUnread = banner.unreadNotifications + banner.unreadMessages
    val alertsLabel = if (totalUnread > 0) "Alerts ($totalUnread)" else "Alerts"
    val tabs = if (isTeacher) {
        listOf(
            NavTabItem("home", "Home", CampusIcons.Home),
            NavTabItem("courses", "Courses", CampusIcons.Book),
            NavTabItem("requests", "Requests", CampusIcons.Document),
            NavTabItem("alerts", alertsLabel, CampusIcons.Bell),
            NavTabItem("profile", "Profile", CampusIcons.User)
        )
    } else {
        listOf(
            NavTabItem("home", "Home", CampusIcons.Home),
            NavTabItem("services", "Services", CampusIcons.Plus),
            NavTabItem("requests", "Requests", CampusIcons.Book),
            NavTabItem("docs", "Docs", CampusIcons.Document),
            NavTabItem("profile", "Profile", CampusIcons.User)
        )
    }

    var selectedTab by rememberSaveable(role) { mutableStateOf("home") }
    val colors = CampusTheme.colors

    Scaffold(
        containerColor = colors.background,
        bottomBar = {
            Column {
                CampusSeparator()
                NavigationBar(
                    containerColor = colors.background,
                    tonalElevation = 0.dp
                ) {
                    tabs.forEach { tab ->
                        NavigationBarItem(
                            selected = selectedTab == tab.key,
                            onClick = { selectedTab = tab.key },
                            icon = {
                                Icon(
                                    imageVector = tab.icon,
                                    contentDescription = tab.label,
                                    modifier = Modifier.size(20.dp)
                                )
                            },
                            label = { Text(tab.label) },
                            colors = NavigationBarItemDefaults.colors(
                                selectedIconColor = colors.primaryForeground,
                                selectedTextColor = colors.foreground,
                                indicatorColor = colors.primary,
                                unselectedIconColor = colors.mutedForeground,
                                unselectedTextColor = colors.mutedForeground
                            )
                        )
                    }
                }
            }
        }
    ) { innerPadding ->
        Column(modifier = Modifier.fillMaxSize().padding(innerPadding)) {
            if (!banner.isOnline || !banner.isServerReachable) {
                Box(modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp)) {
                    CampusOfflineBanner(
                        serverUrl = banner.serverUrl,
                        onRetry = syncViewModel::pollSyncOnce
                    )
                }
            }
            Box(modifier = Modifier.weight(1f).fillMaxSize()) {
                when (selectedTab) {
                    "home" -> DashboardScreen(
                        onOpenNotifications = {
                            if (isTeacher) selectedTab = "alerts" else onOpenNotifications()
                        },
                        onOpenAcademics = onOpenAcademics,
                        onOpenServices = { selectedTab = "services" },
                        onOpenRequests = { selectedTab = "requests" },
                        onOpenDocuments = { selectedTab = "docs" },
                        onOpenTeacherCourses = { selectedTab = "courses" }
                    )
                    "services" -> ServicesScreen(onSelectService = onOpenSubmitRequest)
                    "courses" -> TeacherCoursesScreen()
                    "requests" -> RequestsScreen(
                        onOpenRequestDetail = onOpenRequestDetail,
                        onOpenServices = { selectedTab = "services" }
                    )
                    "docs" -> DocumentsScreen(onOpenRequestDetail = onOpenRequestDetail)
                    "alerts" -> NotificationsScreen(onBack = null)
                    "profile" -> ProfileScreen(
                        onOpenSettings = onOpenSettings,
                        onOpenAcademics = if (!isTeacher) onOpenAcademics else null
                    )
                }
            }
        }
    }
}
