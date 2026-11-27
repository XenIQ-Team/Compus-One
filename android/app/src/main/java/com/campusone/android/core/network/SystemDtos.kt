package com.campusone.android.core.network

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class DatabaseHealthDto(
    val ok: Boolean,
    @SerialName("journal_mode") val journalMode: String,
    @SerialName("foreign_keys") val foreignKeys: Boolean,
    @SerialName("sqlite_version") val sqliteVersion: String,
    @SerialName("schema_revision") val schemaRevision: String? = null,
    @SerialName("tables_count") val tablesCount: Int = 0
)

@Serializable
data class HealthResponseDto(
    val status: String,
    val service: String,
    val version: String,
    val environment: String,
    @SerialName("uptime_seconds") val uptimeSeconds: Double,
    val database: DatabaseHealthDto
)

@Serializable
data class CapabilitiesDto(
    @SerialName("pdf_engine") val pdfEngine: Boolean,
    @SerialName("local_ai_cpu") val localAiCpu: Boolean,
    @SerialName("fts5_search") val fts5Search: Boolean
)

@Serializable
data class SystemInfoDto(
    val product: String,
    @SerialName("api_version") val apiVersion: String,
    val version: String,
    val environment: String,
    @SerialName("setup_completed") val setupCompleted: Boolean = false,
    val capabilities: CapabilitiesDto
)
