package com.campusone.android.core.sync

import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import com.campusone.android.core.network.CampusApiService
import com.campusone.android.core.network.RequestCreateDto
import com.campusone.android.core.security.TokenCipher
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import kotlinx.serialization.Serializable
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import javax.inject.Inject
import javax.inject.Singleton

@Serializable
data class QueuedRequestDraft(
    val idempotencyKey: String,
    val userId: String,
    val serviceId: String,
    val serviceTitle: String,
    val courseId: String? = null,
    val priority: String = "normal",
    val payloadJson: String,
    val queuedAtIso: String,
    val lastError: String? = null
)

data class OutboxFlushResult(
    val syncedCount: Int,
    val remainingCount: Int,
    val lastError: String? = null
)

@Singleton
class OfflineOutboxStore @Inject constructor(
    private val dataStore: DataStore<Preferences>,
    private val cipher: TokenCipher,
    private val json: Json
) {
    private val legacyOutboxKey = stringPreferencesKey("offline_request_outbox_json")
    private val encryptedOutboxKey = stringPreferencesKey("offline_request_outbox_enc")

    val allDraftsFlow: Flow<List<QueuedRequestDraft>> = dataStore.data.map { prefs ->
        decodeEncrypted(prefs[encryptedOutboxKey])
    }

    fun draftsForUser(userId: String): Flow<List<QueuedRequestDraft>> =
        allDraftsFlow.map { list -> list.filter { it.userId == userId } }

    suspend fun enqueue(draft: QueuedRequestDraft) {
        dataStore.edit { prefs ->
            val current = decodeEncrypted(prefs[encryptedOutboxKey]).toMutableList()
            if (current.none { it.idempotencyKey == draft.idempotencyKey }) {
                current.add(draft)
                prefs[encryptedOutboxKey] = cipher.encrypt(
                    json.encodeToString(ListSerializer(QueuedRequestDraft.serializer()), current)
                )
            }
            prefs.remove(legacyOutboxKey)
        }
    }

    suspend fun remove(idempotencyKey: String) {
        dataStore.edit { prefs ->
            val updated = decodeEncrypted(prefs[encryptedOutboxKey]).filterNot { it.idempotencyKey == idempotencyKey }
            prefs[encryptedOutboxKey] = cipher.encrypt(
                json.encodeToString(ListSerializer(QueuedRequestDraft.serializer()), updated)
            )
            prefs.remove(legacyOutboxKey)
        }
    }

    suspend fun clearForUser(userId: String) {
        dataStore.edit { prefs ->
            val updated = decodeEncrypted(prefs[encryptedOutboxKey]).filterNot { it.userId == userId }
            prefs[encryptedOutboxKey] = cipher.encrypt(
                json.encodeToString(ListSerializer(QueuedRequestDraft.serializer()), updated)
            )
            prefs.remove(legacyOutboxKey)
        }
    }

    suspend fun listForUser(userId: String): List<QueuedRequestDraft> =
        draftsForUser(userId).first()

    suspend fun flushPending(userId: String, apiService: CampusApiService): OutboxFlushResult {
        val pending = listForUser(userId)
        if (pending.isEmpty()) return OutboxFlushResult(syncedCount = 0, remainingCount = 0)

        var synced = 0
        var lastErr: String? = null
        for (draft in pending) {
            val res = runCatching {
                val payloadObj = json.decodeFromString(JsonObject.serializer(), draft.payloadJson)
                apiService.createRequest(
                    request = RequestCreateDto(
                        serviceId = draft.serviceId,
                        courseId = draft.courseId,
                        priority = draft.priority,
                        payload = payloadObj
                    ),
                    idempotencyKey = draft.idempotencyKey
                )
            }
            res.onSuccess {
                remove(draft.idempotencyKey)
                synced++
            }.onFailure { err ->
                lastErr = err.message ?: "Failed to sync queued request."
            }
        }
        val remaining = listForUser(userId).size
        return OutboxFlushResult(syncedCount = synced, remainingCount = remaining, lastError = lastErr)
    }

    private fun decodeEncrypted(rawEncrypted: String?): List<QueuedRequestDraft> {
        if (rawEncrypted.isNullOrBlank()) return emptyList()
        return runCatching {
            val plain = cipher.decrypt(rawEncrypted)
            json.decodeFromString(ListSerializer(QueuedRequestDraft.serializer()), plain)
        }.getOrDefault(emptyList())
    }
}
