package com.campusone.android.core.common

import android.content.Context
import android.content.Intent
import androidx.core.content.FileProvider
import okhttp3.ResponseBody
import java.io.File

object DocumentViewerHelper {
    private val ALLOWED_VIEWER_MIMES = setOf("application/pdf", "image/png", "image/jpeg")

    fun sanitizeLocalFilename(filename: String): String {
        val tail = filename.replace("\\", "/").substringAfterLast("/")
        val cleaned = tail.replace(Regex("[^A-Za-z0-9._-]"), "_").trim('.')
        return if (cleaned.isBlank()) "document.pdf" else cleaned.take(120)
    }

    fun resolveSafeCacheTarget(cacheDir: File, filename: String): File {
        val docsDir = File(cacheDir, "documents").apply { mkdirs() }
        val target = File(docsDir, sanitizeLocalFilename(filename))
        val docsCanon = docsDir.canonicalFile
        val targetCanon = target.canonicalFile
        require(targetCanon.parentFile == docsCanon) {
            "Document filename escapes isolated cache directory."
        }
        return target
    }

    fun clearCachedDocuments(context: Context): Int {
        val dir = File(context.cacheDir, "documents")
        if (!dir.exists()) return 0
        var deleted = 0
        dir.listFiles()?.forEach { f ->
            if (f.isFile && f.delete()) deleted++
        }
        return deleted
    }

    fun saveToCacheAndOpen(
        context: Context,
        body: ResponseBody,
        filename: String,
        mimeType: String
    ): Result<String> = runCatching {
        require(mimeType in ALLOWED_VIEWER_MIMES) {
            "Unsupported document MIME type: $mimeType"
        }
        val target = resolveSafeCacheTarget(context.cacheDir, filename)
        body.byteStream().use { input ->
            target.outputStream().use { output ->
                input.copyTo(output)
            }
        }
        val uri = FileProvider.getUriForFile(
            context,
            "${context.packageName}.fileprovider",
            target
        )
        val intent = Intent(Intent.ACTION_VIEW).apply {
            setDataAndType(uri, mimeType)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        context.startActivity(intent)
        target.name
    }
}
