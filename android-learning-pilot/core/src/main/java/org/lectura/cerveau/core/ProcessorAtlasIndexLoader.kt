package org.lectura.cerveau.core

import org.json.JSONObject
import java.io.File
import java.security.MessageDigest

/** Loads the bundled 100-card French processor index and builds local vectors on-device. */
object ProcessorAtlasIndexLoader {
    const val EXPECTED_CARDS = 100
    const val EXPECTED_ATLAS_SHA256 = "1b596971797c18a42cf3f40fdbe7c7aa2b183c56b6c332d685fb2f28f8abfe27"
    const val SOURCE_COMMIT = "657c75136f4415d654934968552e0cf03b4e551f"

    data class Loaded(val atlasSha256: String, val cards: List<AtlasCard>)

    fun load(indexFile: File, imageDirectory: File, embedder: LocalTextEmbedder): Loaded {
        val root = JSONObject(indexFile.readText(Charsets.UTF_8))
        require(root.getString("schema") == "lectura-processor-index-v1")
        require(root.getJSONObject("source").getString("commit") == SOURCE_COMMIT)
        val atlasHash = root.getString("content_sha256")
        require(atlasHash == EXPECTED_ATLAS_SHA256) { "Empreinte du corpus Atlas inattendue" }
        val rows = root.getJSONArray("cards")
        require(root.getInt("count") == EXPECTED_CARDS && rows.length() == EXPECTED_CARDS)
        val cards = ArrayList<AtlasCard>(rows.length())
        val ids = mutableSetOf<String>()
        for (i in 0 until rows.length()) {
            val row = rows.getJSONObject(i)
            val id = row.getString("id")
            require(ids.add(id) && id.matches(Regex("cpu-[0-9]{3}-[a-z0-9-]+")))
            val imageName = row.getString("image")
            require(imageName.matches(Regex("cpu-[0-9]{3}-[a-z0-9-]+\\.svg")))
            val image = File(imageDirectory, imageName)
            require(image.isFile && sha256(image) == row.getString("image_sha256")) { "Image Atlas invalide: $id" }
            val title = row.getString("title_fr")
            val description = row.getString("description_fr")
            val whenToUse = row.getString("when_to_use")
            require(title.isNotBlank() && description.isNotBlank() && whenToUse.isNotBlank())
            val triggers = row.getJSONArray("triggers").toStringList()
            val terms = row.getJSONArray("search_terms").toStringList()
            val pitfalls = row.getJSONArray("pitfalls").toStringList()
            val passage = buildString {
                append("Titre: ").append(title).append("\nDescription: ").append(description)
                append("\nQuand utiliser: ").append(whenToUse)
                if (triggers.isNotEmpty()) append("\nDéclencheurs: ").append(triggers.joinToString(" "))
                if (terms.isNotEmpty()) append("\nRecherche: ").append(terms.joinToString(" "))
                if (pitfalls.isNotEmpty()) append("\nPrécautions: ").append(pitfalls.joinToString(" "))
            }
            cards += AtlasCard(
                id = id, name = title, whatIsIt = description, whenToUse = whenToUse,
                imageRef = image.absolutePath, pitfalls = pitfalls,
                searchWords = (triggers + terms).distinct(), embedding = embedder.embed(passage, "passage")
            )
        }
        require(ids.size == EXPECTED_CARDS)
        return Loaded(atlasHash, cards)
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
