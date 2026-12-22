package org.lectura.cerveau.core

import android.system.Os
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.security.MessageDigest
import kotlin.math.abs
import kotlin.math.sqrt

/** Loads all 650 French Atlas cards and builds local vectors on-device. */
object ProcessorAtlasIndexLoader {
    const val EXPECTED_CARDS = 650
    const val EXPECTED_DOMAINS = 10
    const val EXPECTED_ATLAS_SHA256 = "46350dec1b3bc283770d9c16c72d0852c07527ada32ff4efab0fb141fdc63526"
    const val EXPECTED_INDEX_FILE_SHA256 = "8174175cb90d4c5ae41e55ac5866df4baaf374529421a2f02c86593b272d9c0b"
    const val SOURCE_COMMIT = "7916078cd269935f45ae24f01568a7aee1b48257"

    data class Loaded(val atlasSha256: String, val cards: List<AtlasCard>)

    fun load(indexFile: File, bundleRoot: File, embedder: LocalTextEmbedder): Loaded {
        require(indexFile.isFile && sha256(indexFile) == EXPECTED_INDEX_FILE_SHA256) {
            "Fichier index Atlas absent ou empreinte invalide"
        }
        require(embedder.dimension == ProcessorMiniLmBundle.EMBEDDING_DIMENSION)
        require(embedder.modelSha256 == ProcessorMiniLmBundle.MODEL_SHA256)
        require(embedder.tokenizerSha256 == ProcessorMiniLmBundle.TOKENIZER_SHA256)
        val root = JSONObject(indexFile.readText(Charsets.UTF_8))
        require(root.getString("schema") == "lectura-atlas-index-v1")
        require(root.getJSONObject("source").getString("commit") == SOURCE_COMMIT)
        val atlasHash = root.getString("content_sha256")
        require(atlasHash == EXPECTED_ATLAS_SHA256) { "Empreinte du corpus Atlas inattendue" }
        val domains = root.getJSONArray("domains")
        require(domains.length() == EXPECTED_DOMAINS)
        val domainTitles = (0 until domains.length()).associate { i ->
            val domain = domains.getJSONObject(i)
            domain.getString("domain_id") to domain.getString("title_fr")
        }
        require(domainTitles.size == EXPECTED_DOMAINS)
        val rows = root.getJSONArray("cards")
        require(root.getInt("count") == EXPECTED_CARDS && rows.length() == EXPECTED_CARDS)
        val cards = ArrayList<AtlasCard>(rows.length())
        val ids = mutableSetOf<String>()
        val countsByDomain = mutableMapOf<String, Int>()
        val cacheFile = File(bundleRoot, "embeddings-$atlasHash-${embedder.modelSha256}-${embedder.tokenizerSha256}.bin")
        val cachedVectors = readEmbeddingCache(cacheFile, rows.length(), embedder.dimension)
        val generatedVectors = if (cachedVectors == null) ArrayList<FloatArray>(rows.length()) else null
        for (i in 0 until rows.length()) {
            val row = rows.getJSONObject(i)
            val id = row.getString("id")
            require(ids.add(id) && id.matches(Regex("[a-z]+-[0-9]{3}-[a-z0-9-]+")))
            val domainId = row.getString("domain_id")
            val domainTitle = domainTitles[domainId] ?: error("Domaine Atlas inconnu: $domainId")
            countsByDomain[domainId] = (countsByDomain[domainId] ?: 0) + 1
            val imageName = row.getString("image")
            require(imageName.matches(Regex("images/[a-z]+-[0-9]{3}-[a-z0-9-]+\\.svg")))
            val image = File(bundleRoot, imageName)
            require(image.isFile && sha256(image) == row.getString("image_sha256")) { "Image Atlas invalide: $id" }
            val title = row.getString("title_fr")
            val description = row.getString("description_fr")
            val whenToUse = row.getString("when_to_use")
            require(title.isNotBlank() && description.isNotBlank() && whenToUse.isNotBlank())
            val triggers = row.getJSONArray("triggers").toStringList()
            val terms = row.getJSONArray("search_terms").toStringList()
            val pitfalls = row.getJSONArray("pitfalls").toStringList()
            val passage = buildString {
                append("Domaine: ").append(domainTitle).append("\nTitre: ").append(title)
                append("\nDescription: ").append(description)
                append("\nQuand utiliser: ").append(whenToUse)
                if (triggers.isNotEmpty()) append("\nDéclencheurs: ").append(triggers.joinToString(" "))
                if (terms.isNotEmpty()) append("\nRecherche: ").append(terms.joinToString(" "))
                if (pitfalls.isNotEmpty()) append("\nPrécautions: ").append(pitfalls.joinToString(" "))
            }
            val embedding = cachedVectors?.get(i) ?: embedder.embed(passage, "passage")
            generatedVectors?.add(embedding)
            cards += AtlasCard(
                id = id, name = title, whatIsIt = description, whenToUse = whenToUse,
                imageRef = image.absolutePath, pitfalls = pitfalls,
                searchWords = (listOf(domainTitle) + triggers + terms).distinct(), embedding = embedding
            )
        }
        require(ids.size == EXPECTED_CARDS)
        val expectedByDomain = (0 until domains.length()).associate { i ->
            val domain = domains.getJSONObject(i)
            domain.getString("domain_id") to domain.getInt("count")
        }
        require(countsByDomain == expectedByDomain) { "Répartition des fiches par domaine invalide" }
        generatedVectors?.let { writeEmbeddingCache(cacheFile, atlasHash, embedder, it) }
        return Loaded(atlasHash, cards)
    }

    @Synchronized
    private fun readEmbeddingCache(file: File, count: Int, dimension: Int): List<FloatArray>? {
        if (!file.isFile) return null
        return runCatching {
            val magic = "LECTURA-EMB1".toByteArray(Charsets.US_ASCII)
            val headerSize = magic.size + 64 * 3 + Int.SIZE_BYTES * 2
            val expectedLength = headerSize.toLong() + count.toLong() * dimension * Float.SIZE_BYTES
            require(file.length() == expectedLength)
            val bytes = file.readBytes()
            val input = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN)
            val actualMagic = ByteArray(magic.size).also(input::get)
            require(actualMagic.contentEquals(magic))
            require(String(ByteArray(64).also(input::get), Charsets.US_ASCII) == EXPECTED_ATLAS_SHA256)
            require(String(ByteArray(64).also(input::get), Charsets.US_ASCII) == ProcessorMiniLmBundle.MODEL_SHA256)
            require(String(ByteArray(64).also(input::get), Charsets.US_ASCII) == ProcessorMiniLmBundle.TOKENIZER_SHA256)
            require(input.int == count && input.int == dimension)
            List(count) {
                FloatArray(dimension) { input.float }.also { vector -> require(isValidVector(vector)) }
            }
        }.getOrElse {
            file.delete()
            null
        }
    }

    @Synchronized
    private fun writeEmbeddingCache(file: File, atlasHash: String, embedder: LocalTextEmbedder, vectors: List<FloatArray>) {
        require(atlasHash == EXPECTED_ATLAS_SHA256)
        require(embedder.dimension == ProcessorMiniLmBundle.EMBEDDING_DIMENSION)
        require(vectors.size == EXPECTED_CARDS && vectors.all { it.size == embedder.dimension && isValidVector(it) })
        val magic = "LECTURA-EMB1".toByteArray(Charsets.US_ASCII)
        val bytes = ByteBuffer.allocate(magic.size + 64 * 3 + Int.SIZE_BYTES * 2 + vectors.size * embedder.dimension * Float.SIZE_BYTES)
            .order(ByteOrder.LITTLE_ENDIAN)
        bytes.put(magic)
        bytes.put(atlasHash.toByteArray(Charsets.US_ASCII))
        bytes.put(embedder.modelSha256.toByteArray(Charsets.US_ASCII))
        bytes.put(embedder.tokenizerSha256.toByteArray(Charsets.US_ASCII))
        bytes.putInt(vectors.size).putInt(embedder.dimension)
        vectors.forEach { vector -> vector.forEach(bytes::putFloat) }
        val temp = File.createTempFile("${file.name.take(24)}-", ".pending", file.parentFile)
        try {
            FileOutputStream(temp).use { output ->
                output.write(bytes.array())
                output.fd.sync()
            }
            Os.rename(temp.absolutePath, file.absolutePath)
        } finally {
            if (temp.exists()) temp.delete()
        }
    }

    private fun isValidVector(vector: FloatArray): Boolean {
        if (vector.size != ProcessorMiniLmBundle.EMBEDDING_DIMENSION || !vector.all(Float::isFinite)) return false
        val norm = sqrt(vector.sumOf { it.toDouble() * it.toDouble() })
        return abs(norm - 1.0) < 0.05
    }

    private fun org.json.JSONArray.toStringList(): List<String> =
        (0 until length()).map { getString(it) }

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
}
