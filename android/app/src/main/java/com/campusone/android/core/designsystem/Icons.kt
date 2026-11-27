package com.campusone.android.core.designsystem

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.path
import androidx.compose.ui.unit.dp

/**
 * Native ImageVector translations of canonical 24x24 ui-sdk SVG paths.
 */
object CampusIcons {

    private fun vector24(name: String, block: ImageVector.Builder.() -> Unit): ImageVector =
        ImageVector.Builder(
            name = name,
            defaultWidth = 24.dp,
            defaultHeight = 24.dp,
            viewportWidth = 24f,
            viewportHeight = 24f
        ).apply(block).build()

    val Check: ImageVector by lazy {
        vector24("Check") {
            path(stroke = SolidColor(Color.Black), strokeLineWidth = 2f, strokeLineCap = StrokeCap.Square) {
                moveTo(20f, 6f); lineTo(9f, 17f); lineTo(4f, 12f)
            }
        }
    }

    val ChevronDown: ImageVector by lazy {
        vector24("ChevronDown") {
            path(stroke = SolidColor(Color.Black), strokeLineWidth = 2f, strokeLineCap = StrokeCap.Square) {
                moveTo(6f, 9f); lineTo(12f, 15f); lineTo(18f, 9f)
            }
        }
    }

    val Close: ImageVector by lazy {
        vector24("Close") {
            path(stroke = SolidColor(Color.Black), strokeLineWidth = 2f, strokeLineCap = StrokeCap.Square) {
                moveTo(18f, 6f); lineTo(6f, 18f); moveTo(6f, 6f); lineTo(18f, 18f)
            }
        }
    }

    val Plus: ImageVector by lazy {
        vector24("Plus") {
            path(stroke = SolidColor(Color.Black), strokeLineWidth = 2f, strokeLineCap = StrokeCap.Square) {
                moveTo(12f, 5f); lineTo(12f, 19f); moveTo(5f, 12f); lineTo(19f, 12f)
            }
        }
    }

    val ArrowBack: ImageVector by lazy {
        vector24("ArrowBack") {
            path(stroke = SolidColor(Color.Black), strokeLineWidth = 2f, strokeLineCap = StrokeCap.Square) {
                moveTo(19f, 12f); lineTo(5f, 12f); moveTo(12f, 19f); lineTo(5f, 12f); lineTo(12f, 5f)
            }
        }
    }

    val Eye: ImageVector by lazy {
        vector24("Eye") {
            path(
                stroke = SolidColor(Color.Black),
                strokeLineWidth = 1.8f,
                strokeLineCap = StrokeCap.Round,
                strokeLineJoin = StrokeJoin.Round
            ) {
                moveTo(2f, 12f)
                reflectiveCurveTo(5.5f, 6f, 12f, 6f)
                reflectiveCurveTo(22f, 12f, 22f, 12f)
                reflectiveCurveTo(18.5f, 18f, 12f, 18f)
                reflectiveCurveTo(2f, 12f, 2f, 12f)
            }
            path(stroke = SolidColor(Color.Black), strokeLineWidth = 1.8f) {
                moveTo(12f, 10f); lineTo(12.01f, 10f)
            }
        }
    }

    val EyeOff: ImageVector by lazy {
        vector24("EyeOff") {
            path(
                stroke = SolidColor(Color.Black),
                strokeLineWidth = 1.8f,
                strokeLineCap = StrokeCap.Round
            ) {
                moveTo(3f, 3f); lineTo(21f, 21f)
                moveTo(4f, 12f); reflectiveCurveTo(7f, 7f, 12f, 7f)
                moveTo(20f, 12f); reflectiveCurveTo(17f, 17f, 12f, 17f)
            }
        }
    }

    val Home: ImageVector by lazy {
        vector24("Home") {
            path(stroke = SolidColor(Color.Black), strokeLineWidth = 1.8f, strokeLineJoin = StrokeJoin.Round) {
                moveTo(3f, 10.5f); lineTo(12f, 3f); lineTo(21f, 10.5f)
                lineTo(21f, 20f); lineTo(15f, 20f); lineTo(15f, 14f)
                lineTo(9f, 14f); lineTo(9f, 20f); lineTo(3f, 20f); close()
            }
        }
    }

    val Document: ImageVector by lazy {
        vector24("Document") {
            path(stroke = SolidColor(Color.Black), strokeLineWidth = 1.8f, strokeLineJoin = StrokeJoin.Round) {
                moveTo(6f, 3f); lineTo(14f, 3f); lineTo(19f, 8f); lineTo(19f, 21f); lineTo(6f, 21f); close()
                moveTo(14f, 3f); lineTo(14f, 8f); lineTo(19f, 8f)
            }
        }
    }

    val Bell: ImageVector by lazy {
        vector24("Bell") {
            path(stroke = SolidColor(Color.Black), strokeLineWidth = 1.8f, strokeLineJoin = StrokeJoin.Round) {
                moveTo(18f, 8f)
                curveTo(18f, 4.7f, 15.3f, 2f, 12f, 2f)
                curveTo(8.7f, 2f, 6f, 4.7f, 6f, 8f)
                lineTo(6f, 15f); lineTo(4f, 17f); lineTo(20f, 17f); lineTo(18f, 15f); close()
                moveTo(10f, 20f); lineTo(14f, 20f)
            }
        }
    }

    val User: ImageVector by lazy {
        vector24("User") {
            path(stroke = SolidColor(Color.Black), strokeLineWidth = 1.8f, strokeLineCap = StrokeCap.Round) {
                moveTo(12f, 11f)
                curveTo(14.2f, 11f, 16f, 9.2f, 16f, 7f)
                curveTo(16f, 4.8f, 14.2f, 3f, 12f, 3f)
                curveTo(9.8f, 3f, 8f, 4.8f, 8f, 7f)
                curveTo(8f, 9.2f, 9.8f, 11f, 12f, 11f)
                moveTo(4f, 20f)
                curveTo(4f, 16.5f, 7.6f, 14f, 12f, 14f)
                curveTo(16.4f, 14f, 20f, 16.5f, 20f, 20f)
            }
        }
    }

    val Refresh: ImageVector by lazy {
        vector24("Refresh") {
            path(stroke = SolidColor(Color.Black), strokeLineWidth = 1.8f, strokeLineCap = StrokeCap.Round) {
                moveTo(20f, 12f)
                curveTo(20f, 16.4f, 16.4f, 20f, 12f, 20f)
                curveTo(7.6f, 20f, 4f, 16.4f, 4f, 12f)
                curveTo(4f, 7.6f, 7.6f, 4f, 12f, 4f)
                curveTo(14.8f, 4f, 17.3f, 5.4f, 18.8f, 7.6f)
                moveTo(19f, 3f); lineTo(19f, 8f); lineTo(14f, 8f)
            }
        }
    }

    val Book: ImageVector by lazy {
        vector24("Book") {
            path(stroke = SolidColor(Color.Black), strokeLineWidth = 1.8f, strokeLineJoin = StrokeJoin.Round) {
                moveTo(4f, 4f); lineTo(11f, 4f); lineTo(12f, 6f); lineTo(12f, 20f); lineTo(4f, 20f); close()
                moveTo(20f, 4f); lineTo(13f, 4f); lineTo(12f, 6f); lineTo(12f, 20f); lineTo(20f, 20f); close()
            }
        }
    }
}
