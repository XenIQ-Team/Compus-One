package com.campusone.android

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

class DesignSystemAndManifestAuditTest {

    @Test
    fun `Android Theme and Components match canonical shared design tokens`() {
        val repoRoot = locateRepoRoot()
        val tokensText = File(repoRoot, "shared/design-tokens.json").readText()
        val tokensJson = Json.parseToJsonElement(tokensText).jsonObject

        val themeText = File(
            repoRoot,
            "android/app/src/main/java/com/campusone/android/core/designsystem/Theme.kt"
        ).readText()
        val componentsText = File(
            repoRoot,
            "android/app/src/main/java/com/campusone/android/core/designsystem/Components.kt"
        ).readText()

        // Verify key light & dark hex tokens from shared/design-tokens.json appear in Theme.kt
        val lightColors = tokensJson["colors"]!!.jsonObject["light"]!!.jsonObject
        val darkColors = tokensJson["colors"]!!.jsonObject["dark"]!!.jsonObject
        val desktopOnlyKeys = setOf("primary_hover", "destructive_subtle_hover", "overlay")

        lightColors.forEach { (key, value) ->
            if (key !in desktopOnlyKeys) {
                val hex = value.jsonPrimitive.content.removePrefix("#").uppercase()
                assertTrue("Light token $key (#$hex) missing in Theme.kt", themeText.contains("0xFF$hex"))
            }
        }
        darkColors.forEach { (key, value) ->
            if (key !in desktopOnlyKeys) {
                val hex = value.jsonPrimitive.content.removePrefix("#").uppercase()
                assertTrue("Dark token $key (#$hex) missing in Theme.kt", themeText.contains("0xFF$hex"))
            }
        }

        // Verify radii parity: sm=3.dp, md=6.dp, lg=9.dp and touch target 48.dp
        val radii = tokensJson["radii"]!!.jsonObject
        assertEquals("3", radii["sm"]!!.jsonPrimitive.content)
        assertEquals("6", radii["md"]!!.jsonPrimitive.content)
        assertEquals("9", radii["lg"]!!.jsonPrimitive.content)
        assertTrue(themeText.contains("RoundedCornerShape(3.dp)"))
        assertTrue(themeText.contains("RoundedCornerShape(6.dp)"))
        assertTrue(themeText.contains("RoundedCornerShape(9.dp)"))
        assertTrue(componentsText.contains("shape = RoundedCornerShape(9.dp)"))
        assertTrue(componentsText.contains("defaultMinSize(minHeight = 48.dp)"))
        assertTrue(componentsText.contains("fun CampusDialog("))

        val proguardText = File(repoRoot, "android/app/proguard-rules.pro").readText()
        assertTrue(proguardText.contains("com.campusone.android.**" + '$' + '$' + "serializer"))

        val featureFiles = File(repoRoot, "android/app/src/main/java/com/campusone/android/feature")
            .walkTopDown()
            .filter { it.isFile && it.extension == "kt" }
            .toList()
        assertTrue(featureFiles.isNotEmpty())
        for (f in featureFiles) {
            assertFalse("Raw AlertDialog found in ${f.name}", f.readText().contains("AlertDialog("))
        }
    }

    @Test
    fun `AndroidManifest declares launcher icon, allowBackup false and Android 12 dataExtractionRules`() {
        val repoRoot = locateRepoRoot()
        val manifest = File(repoRoot, "android/app/src/main/AndroidManifest.xml").readText()
        assertTrue(manifest.contains("""android:allowBackup="false""""))
        assertTrue(manifest.contains("""android:icon="@drawable/ic_launcher_campus""""))
        assertTrue(manifest.contains("""android:dataExtractionRules="@xml/data_extraction_rules""""))
        assertTrue(manifest.contains("""android:fullBackupContent="@xml/backup_rules""""))
        assertTrue(File(repoRoot, "android/app/src/main/res/drawable/ic_launcher_campus.xml").exists())
        assertTrue(File(repoRoot, "android/app/src/main/res/xml/data_extraction_rules.xml").exists())
        assertTrue(File(repoRoot, "android/app/src/main/res/xml/backup_rules.xml").exists())

        val releaseNetSec = File(repoRoot, "android/app/src/main/res/xml/network_security_config.xml").readText()
        assertTrue(releaseNetSec.contains("""cleartextTrafficPermitted="false""""))
        assertTrue(releaseNetSec.contains("""<certificates src="system" />"""))
        assertTrue(releaseNetSec.contains("""<certificates src="user" />"""))

        val debugNetSec = File(repoRoot, "android/app/src/debug/res/xml/network_security_config.xml").readText()
        assertTrue(debugNetSec.contains("""cleartextTrafficPermitted="true""""))

        val componentsText = File(
            repoRoot,
            "android/app/src/main/java/com/campusone/android/core/designsystem/Components.kt"
        ).readText()
        assertTrue(
            Regex("""fun CampusBadge\(\s*text: String,\s*modifier: Modifier = Modifier""")
                .containsMatchIn(componentsText)
        )
        assertTrue(
            Regex("""fun CampusErrorCard\(\s*message: String,\s*modifier: Modifier = Modifier""")
                .containsMatchIn(componentsText)
        )
        assertTrue(
            Regex("""fun CampusEmptyState\(\s*title: String,\s*description: String,\s*modifier: Modifier = Modifier""")
                .containsMatchIn(componentsText)
        )
    }

    private fun locateRepoRoot(): File {
        var dir: File? = File(System.getProperty("user.dir") ?: ".").absoluteFile
        while (dir != null) {
            if (File(dir, "shared/design-tokens.json").exists()) return dir
            dir = dir.parentFile
        }
        error("Unable to locate CAMPUS ONE repository root from ${System.getProperty("user.dir")}")
    }
}
