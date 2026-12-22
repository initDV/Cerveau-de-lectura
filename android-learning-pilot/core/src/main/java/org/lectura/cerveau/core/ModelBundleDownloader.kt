package org.lectura.cerveau.core

import android.content.Context
import android.system.Os
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import java.util.UUID

/** Pinned files; create the list only after a user explicitly asks to download. */
data class PinnedArtifact(val name: String, val httpsUrl: String, val sha256: String, val maxBytes: Long)
data class DownloadedBundle(val files: Map<String, File>, val sha256ByName: Map<String, String>)

/** Explicit, verified HTTPS download into private app storage; inference never uses the network. */
object ModelBundleDownloader {
    fun downloadOnDemand(
        context: Context,
        artifacts: List<PinnedArtifact>,
        onProgress: (String, Long, Long?) -> Unit = { _, _, _ -> }
    ): DownloadedBundle {
        require(artifacts.isNotEmpty())
        require(artifacts.map { it.name }.toSet().size == artifacts.size)
        artifacts.forEach {
            require(it.name.matches(Regex("[A-Za-z0-9._-]{1,100}")))
            require(it.httpsUrl.startsWith("https://"))
            require(it.sha256.matches(Regex("[a-fA-F0-9]{64}")))
            require(it.maxBytes > 0)
        }
        val base = File(context.filesDir, "cereau-models").apply { mkdirs() }
        require(base.isDirectory)
        val bundleId = sha256(artifacts.sortedBy { it.name }.joinToString("\n") { "${it.name}:${it.sha256.lowercase()}" })
        val installedDir = File(base, "bundle-$bundleId")
        if (artifacts.all { a -> File(installedDir, a.name).isFile && sha256(File(installedDir, a.name)) == a.sha256.lowercase() }) {
            return result(artifacts, installedDir)
        }

        val staging = File(base, ".pending-${UUID.randomUUID()}").apply { mkdirs() }
        try {
            for (artifact in artifacts) downloadOne(artifact, File(staging, artifact.name), onProgress)
            require(artifacts.all { a -> sha256(File(staging, a.name)) == a.sha256.lowercase() })
            if (installedDir.exists()) require(installedDir.deleteRecursively())
            // Same-filesystem directory rename publishes the whole verified bundle at once.
            Os.rename(staging.absolutePath, installedDir.absolutePath)
            return result(artifacts, installedDir)
        } finally {
            if (staging.exists()) staging.deleteRecursively()
        }
    }

    private fun downloadOne(artifact: PinnedArtifact, destination: File, onProgress: (String, Long, Long?) -> Unit) {
        val connection = connectHttps(URL(artifact.httpsUrl))
        try {
            require(connection.responseCode in 200..299) { "Téléchargement HTTP ${connection.responseCode}" }
            val length = connection.getHeaderField("Content-Length")?.toLongOrNull()?.takeIf { it >= 0 }
            require(length == null || length <= artifact.maxBytes) { "Artefact trop volumineux" }
            connection.inputStream.use { input ->
                destination.outputStream().buffered().use { output ->
                    val buffer = ByteArray(64 * 1024)
                    var received = 0L
                    while (true) {
                        val count = input.read(buffer)
                        if (count < 0) break
                        received += count
                        require(received <= artifact.maxBytes) { "Limite de taille dépassée" }
                        output.write(buffer, 0, count)
                        onProgress(artifact.name, received, length)
                    }
                }
            }
            require(sha256(destination) == artifact.sha256.lowercase()) { "SHA-256 incorrect pour ${artifact.name}" }
        } finally { connection.disconnect() }
    }

    private fun connectHttps(start: URL): HttpURLConnection {
        var current = start
        repeat(6) { attempt ->
            require(current.protocol.equals("https", ignoreCase = true)) { "Redirection non HTTPS refusée" }
            val connection = (current.openConnection() as HttpURLConnection).apply {
                connectTimeout = 20_000
                readTimeout = 60_000
                instanceFollowRedirects = false
                requestMethod = "GET"
            }
            connection.connect()
            if (connection.responseCode !in 300..399) return connection
            val location = connection.getHeaderField("Location")
            connection.disconnect()
            require(attempt < 5 && !location.isNullOrBlank()) { "Trop de redirections" }
            current = URL(current, location)
        }
        error("Redirection non résolue")
    }

    private fun result(artifacts: List<PinnedArtifact>, directory: File): DownloadedBundle = DownloadedBundle(
        artifacts.associate { it.name to File(directory, it.name) },
        artifacts.associate { it.name to it.sha256.lowercase() }
    )

    private fun sha256(file: File): String {
        val digest = MessageDigest.getInstance("SHA-256")
        file.inputStream().buffered().use { input ->
            val buffer = ByteArray(64 * 1024)
            while (true) {
                val count = input.read(buffer)
                if (count < 0) break
                digest.update(buffer, 0, count)
            }
        }
        return digest.digest().joinToString("") { "%02x".format(it) }
    }

    private fun sha256(text: String): String = MessageDigest.getInstance("SHA-256")
        .digest(text.toByteArray(Charsets.UTF_8)).joinToString("") { "%02x".format(it) }
}
