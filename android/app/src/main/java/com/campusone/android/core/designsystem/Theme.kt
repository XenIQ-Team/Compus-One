package com.campusone.android.core.designsystem

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Immutable
data class CampusOneColors(
    val background: Color,
    val foreground: Color,
    val muted: Color,
    val mutedForeground: Color,
    val border: Color,
    val inputBorder: Color,
    val primary: Color,
    val primaryForeground: Color,
    val destructive: Color,
    val destructiveSubtleBg: Color,
    val destructiveSubtleBorder: Color,
    val ring: Color,
    val ringBorder: Color,
    val success: Color,
    val warning: Color,
    val info: Color
)

private val LightCampusColors = CampusOneColors(
    background = Color(0xFFFFFFFF),
    foreground = Color(0xFF0A0A0A),
    muted = Color(0xFFF4F4F4),
    mutedForeground = Color(0xFF6B6B6B),
    border = Color(0xFFE4E4E4),
    inputBorder = Color(0xFF8C8C8C),
    primary = Color(0xFF0A0A0A),
    primaryForeground = Color(0xFFFFFFFF),
    destructive = Color(0xFFD60020),
    destructiveSubtleBg = Color(0xFFFDF0F2),
    destructiveSubtleBorder = Color(0xFFF4B3BC),
    ring = Color(0xFFE2E2E2),
    ringBorder = Color(0xFF717171),
    success = Color(0xFF007928),
    warning = Color(0xFFA55E00),
    info = Color(0xFF0061BE)
)

private val DarkCampusColors = CampusOneColors(
    background = Color(0xFF0A0A0A),
    foreground = Color(0xFFFAFAFA),
    muted = Color(0xFF1C1C1C),
    mutedForeground = Color(0xFFA0A0A0),
    border = Color(0xFF2A2A2A),
    inputBorder = Color(0xFF696969),
    primary = Color(0xFFFAFAFA),
    primaryForeground = Color(0xFF0A0A0A),
    destructive = Color(0xFFFF6B6B),
    destructiveSubtleBg = Color(0xFF241414),
    destructiveSubtleBorder = Color(0xFF632828),
    ring = Color(0xFF363636),
    ringBorder = Color(0xFF868686),
    success = Color(0xFF55BE6A),
    warning = Color(0xFFEAAA36),
    info = Color(0xFF52A6F8)
)

val LocalCampusColors = staticCompositionLocalOf { LightCampusColors }

private val CampusTypography = Typography(
    titleLarge = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.SemiBold,
        fontSize = 20.sp,
        lineHeight = 28.sp
    ),
    titleMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.SemiBold,
        fontSize = 16.sp,
        lineHeight = 22.sp
    ),
    bodyMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Normal,
        fontSize = 14.sp,
        lineHeight = 20.sp
    ),
    labelMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Medium,
        fontSize = 12.sp,
        lineHeight = 16.sp
    ),
    bodySmall = TextStyle(
        fontFamily = FontFamily.Monospace,
        fontWeight = FontWeight.Normal,
        fontSize = 12.sp,
        lineHeight = 16.sp,
        fontFeatureSettings = "tnum"
    )
)

private val CampusShapes = Shapes(
    small = RoundedCornerShape(3.dp),
    medium = RoundedCornerShape(6.dp),
    large = RoundedCornerShape(9.dp)
)

@Composable
fun CampusOneTheme(
    darkTheme: Boolean,
    content: @Composable () -> Unit
) {
    val campusColors = if (darkTheme) DarkCampusColors else LightCampusColors
    val materialScheme = if (darkTheme) {
        darkColorScheme(
            primary = campusColors.primary,
            onPrimary = campusColors.primaryForeground,
            background = campusColors.background,
            onBackground = campusColors.foreground,
            surface = campusColors.background,
            onSurface = campusColors.foreground,
            surfaceVariant = campusColors.muted,
            onSurfaceVariant = campusColors.mutedForeground,
            outline = campusColors.border,
            error = campusColors.destructive
        )
    } else {
        lightColorScheme(
            primary = campusColors.primary,
            onPrimary = campusColors.primaryForeground,
            background = campusColors.background,
            onBackground = campusColors.foreground,
            surface = campusColors.background,
            onSurface = campusColors.foreground,
            surfaceVariant = campusColors.muted,
            onSurfaceVariant = campusColors.mutedForeground,
            outline = campusColors.border,
            error = campusColors.destructive
        )
    }

    CompositionLocalProvider(LocalCampusColors provides campusColors) {
        MaterialTheme(
            colorScheme = materialScheme,
            typography = CampusTypography,
            shapes = CampusShapes,
            content = content
        )
    }
}

object CampusTheme {
    val colors: CampusOneColors
        @Composable get() = LocalCampusColors.current
}
