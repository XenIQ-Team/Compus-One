package com.campusone.android

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

class AndroidGuardrailTest {

    @Test
    fun `no WebView or HTML assets exist in Android client`() {
        val mainDir = locateMainSourceDir()
        assertTrue("Expected Android main source dir to exist at ${mainDir.absolutePath}", mainDir.exists())
        val forbidden = listOf("android.webkit.WebView", "WebViewClient", "evaluateJavascript", "ui-sdk/react")

        mainDir.walkTopDown()
            .filter { it.isFile && (it.extension == "kt" || it.extension == "java" || it.extension == "xml") }
            .forEach { file ->
                val text = file.readText()
                for (pattern in forbidden) {
                    assertFalse("Forbidden WebView/JS token '$pattern' in ${file.name}", text.contains(pattern))
                }
            }
    }

    @Test
    fun `server configuration never hardcodes localhost default`() {
        val mainDir = locateMainSourceDir()
        val repoFile = File(mainDir, "java/com/campusone/android/core/config/ServerConfigRepository.kt")
        val content = repoFile.readText()
        assertFalse(content.contains("127.0.0.1"))
        assertFalse(content.contains("http://localhost"))
    }

    private fun locateMainSourceDir(): File {
        val cwd = File(System.getProperty("user.dir") ?: ".")
        val direct = File(cwd, "src/main")
        if (direct.exists()) return direct
        return File(cwd, "app/src/main")
    }
}
