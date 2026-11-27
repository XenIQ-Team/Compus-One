package com.campusone.android.core.network

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress

@Serializable
data class LanDiscoveryPayload(
    val product: String = "",
    val version: String = "",
    @SerialName("api_port") val apiPort: Int = 8000,
    @SerialName("institution_name") val institutionName: String = "CAMPUS ONE University",
    @SerialName("lan_urls") val lanUrls: List<String> = emptyList()
)

data class DiscoveredLanServer(
    val product: String,
    val version: String,
    val apiPort: Int,
    val institutionName: String,
    val lanUrls: List<String>,
    val primaryUrl: String,
    val sourceIp: String
)

object LanDiscoveryClient {

    private val json = Json { ignoreUnknownKeys = true }

    suspend fun discover(
        port: Int = 41234,
        timeoutMs: Int = 1200,
        targetHost: String = "255.255.255.255"
    ): List<DiscoveredLanServer> = withContext(Dispatchers.IO) {
        val results = mutableListOf<DiscoveredLanServer>()
        val seenUrls = mutableSetOf<String>()
        val socket = DatagramSocket()
        try {
            socket.broadcast = true
            socket.soTimeout = 300
            val probeBytes = """{"campusone_discover":1}""".toByteArray(Charsets.UTF_8)
            val targetAddr = InetAddress.getByName(targetHost)
            socket.send(DatagramPacket(probeBytes, probeBytes.size, targetAddr, port))

            val deadline = System.currentTimeMillis() + timeoutMs.coerceAtLeast(250)
            val buffer = ByteArray(4096)
            while (System.currentTimeMillis() < deadline) {
                val packet = DatagramPacket(buffer, buffer.size)
                val received = runCatching { socket.receive(packet); true }.getOrDefault(false)
                if (!received) continue

                val body = String(packet.data, 0, packet.length, Charsets.UTF_8)
                val payload = runCatching { json.decodeFromString(LanDiscoveryPayload.serializer(), body) }.getOrNull()
                    ?: continue
                if (payload.product != "CAMPUS ONE") continue

                val srcIp = packet.address?.hostAddress.orEmpty()
                val primary = payload.lanUrls.firstOrNull { it.isNotBlank() }
                    ?: "http://$srcIp:${payload.apiPort}"
                if (seenUrls.add(primary)) {
                    results.add(
                        DiscoveredLanServer(
                            product = payload.product,
                            version = payload.version,
                            apiPort = payload.apiPort,
                            institutionName = payload.institutionName,
                            lanUrls = payload.lanUrls.ifEmpty { listOf(primary) },
                            primaryUrl = primary,
                            sourceIp = srcIp
                        )
                    )
                }
            }
        } finally {
            runCatching { socket.close() }
        }
        results
    }
}
