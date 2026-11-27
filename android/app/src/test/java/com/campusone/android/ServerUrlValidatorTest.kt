package com.campusone.android

import com.campusone.android.core.config.ServerUrlValidator
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ServerUrlValidatorTest {

    @Test
    fun `empty and malformed urls are rejected`() {
        assertFalse(ServerUrlValidator.validate("").isValid)
        assertFalse(ServerUrlValidator.validate("192.168.1.50:8000").isValid)
        assertFalse(ServerUrlValidator.validate("ftp://192.168.1.50:8000").isValid)
    }

    @Test
    fun `valid lan url normalizes without warning`() {
        val result = ServerUrlValidator.validate("http://192.168.10.42:8000/")
        assertTrue(result.isValid)
        assertFalse(result.isHttps)
        assertEquals("http://192.168.10.42:8000", result.normalizedUrl)
        assertNull(result.warningMessage)

        val httpsLan = ServerUrlValidator.validate("https://192.168.10.42:8443/")
        assertTrue(httpsLan.isValid)
        assertTrue(httpsLan.isHttps)
        assertEquals("https://192.168.10.42:8443", httpsLan.normalizedUrl)
        assertNull(httpsLan.warningMessage)
    }

    @Test
    fun `localhost triggers explicit mobile warning`() {
        val result = ServerUrlValidator.validate("http://127.0.0.1:8000")
        assertTrue(result.isValid)
        assertNotNull(result.warningMessage)
    }

    @Test
    fun `embedded credentials query strings and spaces are rejected and public http warns`() {
        assertFalse(ServerUrlValidator.validate("http://user:pass@192.168.1.50:8000").isValid)
        assertFalse(ServerUrlValidator.validate("http://192.168.1.50:8000?token=abc").isValid)
        assertFalse(ServerUrlValidator.validate("http://192.168.1.50:8000/bad path").isValid)

        val publicHttp = ServerUrlValidator.validate("http://campus.example.edu:8000")
        assertTrue(publicHttp.isValid)
        assertNotNull(publicHttp.warningMessage)

        val publicHttps = ServerUrlValidator.validate("https://campus.example.edu:8443")
        assertTrue(publicHttps.isValid)
        assertNull(publicHttps.warningMessage)
    }
}
