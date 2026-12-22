package org.lectura.cerveau.core

import android.content.ContentValues
import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper
import org.json.JSONArray
import java.nio.ByteBuffer
import java.nio.ByteOrder

/** Private, on-device append-preserving feedback history. It never stores source text. */
class LocalLearningStore(context: Context) : SQLiteOpenHelper(context, "cerveau-learning-v1.db", null, 1) {
    data class ProposalReceipt(
        val requestKey: String, val atlasSha256: String, val modelSha256: String, val tokenizerSha256: String,
        val queryVector: FloatArray, val candidateIds: List<String>, val shownIds: List<String>, val silentPrediction: String
    )

    data class Event(
        val id: Long,
        val action: String,
        val chosenId: String?,
        val source: String,
        val queryVector: FloatArray?,
        val candidateIds: List<String>,
        val shownIds: List<String>,
        val atlasSha256: String,
        val modelSha256: String,
        val tokenizerSha256: String,
        val correctsEventId: Long?,
        val active: Boolean
    )

    override fun onCreate(db: SQLiteDatabase) {
        db.execSQL("""CREATE TABLE feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action TEXT NOT NULL,
            chosen_id TEXT,
            source TEXT NOT NULL,
            query_vector BLOB,
            candidate_ids TEXT NOT NULL,
            shown_ids TEXT NOT NULL,
            atlas_sha256 TEXT NOT NULL,
            model_sha256 TEXT NOT NULL,
            tokenizer_sha256 TEXT NOT NULL,
            corrects_event_id INTEGER,
            active INTEGER NOT NULL DEFAULT 1,
            created_at INTEGER NOT NULL
        )""".trimIndent())
        db.execSQL("CREATE INDEX feedback_active_idx ON feedback(active, id)")
        db.execSQL("""CREATE TABLE proposal_cache (
            request_key TEXT PRIMARY KEY,
            atlas_sha256 TEXT NOT NULL,
            model_sha256 TEXT NOT NULL,
            tokenizer_sha256 TEXT NOT NULL,
            query_vector BLOB NOT NULL,
            candidate_ids TEXT NOT NULL,
            shown_ids TEXT NOT NULL,
            silent_prediction TEXT NOT NULL,
            created_at INTEGER NOT NULL
        )""".trimIndent())
    }

    override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) {
        error("Migration obligatoire avant de changer le schéma de feedback")
    }

    @Synchronized
    fun record(
        action: String,
        chosenId: String?,
        source: String,
        queryVector: FloatArray?,
        candidateIds: List<String>,
        shownIds: List<String>,
        atlasSha256: String,
        modelSha256: String,
        tokenizerSha256: String,
        correctsEventId: Long? = null
    ): Long {
        require(action in setOf("choose", "none", "unknown"))
        require(source in setOf("suggestions", "search"))
        require((action == "choose") == (chosenId != null))
        require(action == "unknown" || queryVector != null)
        require(atlasSha256.matches(Regex("[a-f0-9]{64}")))
        require(modelSha256.matches(Regex("[a-f0-9]{64}")))
        require(tokenizerSha256.matches(Regex("[a-f0-9]{64}")))
        val db = writableDatabase
        db.beginTransaction()
        try {
            if (correctsEventId != null) {
                val old = db.update("feedback", ContentValues().apply { put("active", 0) }, "id = ? AND active = 1", arrayOf(correctsEventId.toString()))
                require(old == 1) { "Événement à corriger absent ou déjà remplacé" }
            }
            val values = ContentValues().apply {
                put("action", action); put("chosen_id", chosenId); put("source", source)
                if (queryVector == null) putNull("query_vector") else put("query_vector", floatsToBytes(queryVector))
                put("candidate_ids", JSONArray(candidateIds).toString()); put("shown_ids", JSONArray(shownIds).toString())
                put("atlas_sha256", atlasSha256); put("model_sha256", modelSha256); put("tokenizer_sha256", tokenizerSha256)
                if (correctsEventId == null) putNull("corrects_event_id") else put("corrects_event_id", correctsEventId)
                put("active", 1); put("created_at", System.currentTimeMillis())
            }
            val id = db.insertOrThrow("feedback", null, values)
            db.setTransactionSuccessful()
            return id
        } finally { db.endTransaction() }
    }

    @Synchronized
    fun cacheProposal(receipt: ProposalReceipt) {
        val values = ContentValues().apply {
            put("request_key", receipt.requestKey); put("atlas_sha256", receipt.atlasSha256)
            put("model_sha256", receipt.modelSha256); put("tokenizer_sha256", receipt.tokenizerSha256)
            put("query_vector", floatsToBytes(receipt.queryVector))
            put("candidate_ids", JSONArray(receipt.candidateIds).toString())
            put("shown_ids", JSONArray(receipt.shownIds).toString())
            put("silent_prediction", receipt.silentPrediction); put("created_at", System.currentTimeMillis())
        }
        writableDatabase.insertWithOnConflict("proposal_cache", null, values, SQLiteDatabase.CONFLICT_IGNORE)
    }

    @Synchronized
    fun cachedProposal(requestKey: String, atlasSha256: String, modelSha256: String, tokenizerSha256: String): ProposalReceipt? =
        readableDatabase.query(
            "proposal_cache", null,
            "request_key = ? AND atlas_sha256 = ? AND model_sha256 = ? AND tokenizer_sha256 = ?",
            arrayOf(requestKey, atlasSha256, modelSha256, tokenizerSha256), null, null, null, "1"
        ).use { c ->
            if (!c.moveToFirst()) return@use null
            ProposalReceipt(
                requestKey, atlasSha256, modelSha256, tokenizerSha256,
                bytesToFloats(c.getBlob(c.getColumnIndexOrThrow("query_vector"))),
                parseIds(c.getString(c.getColumnIndexOrThrow("candidate_ids"))),
                parseIds(c.getString(c.getColumnIndexOrThrow("shown_ids"))),
                c.getString(c.getColumnIndexOrThrow("silent_prediction"))
            )
        }

    @Synchronized
    fun history(): List<Event> = readEvents("1 = 1", emptyArray())

    @Synchronized
    fun correct(eventId: Long, action: String, chosenId: String?): Long {
        val old = history().firstOrNull { it.id == eventId && it.active }
            ?: throw IllegalArgumentException("Événement absent ou déjà corrigé")
        return record(
            action = action, chosenId = chosenId, source = old.source,
            queryVector = old.queryVector, candidateIds = old.candidateIds, shownIds = old.shownIds,
            atlasSha256 = old.atlasSha256, modelSha256 = old.modelSha256,
            tokenizerSha256 = old.tokenizerSha256, correctsEventId = eventId
        )
    }

    @Synchronized
    fun activeTrainingExamples(
        cardsById: Map<String, AtlasCard>, atlasSha256: String, modelSha256: String, tokenizerSha256: String
    ): List<TrainingExample> = readEvents(
        "active = 1 AND action IN ('choose', 'none') AND atlas_sha256 = ? AND model_sha256 = ? AND tokenizer_sha256 = ?",
        arrayOf(atlasSha256, modelSha256, tokenizerSha256)
    ).mapNotNull { event ->
            val query = event.queryVector ?: return@mapNotNull null
            val candidates = event.candidateIds.mapNotNull(cardsById::get)
            if (candidates.isEmpty()) return@mapNotNull null
            TrainingExample(query, candidates, event.chosenId)
        }

    private fun readEvents(selection: String, args: Array<String>): List<Event> {
        val rows = mutableListOf<Event>()
        readableDatabase.query("feedback", null, selection, args, null, null, "id ASC").use { c ->
            while (c.moveToNext()) {
                rows += Event(
                    id = c.getLong(c.getColumnIndexOrThrow("id")),
                    action = c.getString(c.getColumnIndexOrThrow("action")),
                    chosenId = c.getString(c.getColumnIndexOrThrow("chosen_id")),
                    source = c.getString(c.getColumnIndexOrThrow("source")),
                    queryVector = c.getBlob(c.getColumnIndexOrThrow("query_vector"))?.let(::bytesToFloats),
                    candidateIds = parseIds(c.getString(c.getColumnIndexOrThrow("candidate_ids"))),
                    shownIds = parseIds(c.getString(c.getColumnIndexOrThrow("shown_ids"))),
                    atlasSha256 = c.getString(c.getColumnIndexOrThrow("atlas_sha256")),
                    modelSha256 = c.getString(c.getColumnIndexOrThrow("model_sha256")),
                    tokenizerSha256 = c.getString(c.getColumnIndexOrThrow("tokenizer_sha256")),
                    correctsEventId = if (c.isNull(c.getColumnIndexOrThrow("corrects_event_id"))) null else c.getLong(c.getColumnIndexOrThrow("corrects_event_id")),
                    active = c.getInt(c.getColumnIndexOrThrow("active")) == 1
                )
            }
        }
        return rows
    }

    private fun parseIds(value: String): List<String> =
        runCatching { JSONArray(value).let { arr -> (0 until arr.length()).map(arr::getString) } }.getOrDefault(emptyList())

    private fun floatsToBytes(values: FloatArray): ByteArray =
        ByteBuffer.allocate(values.size * Float.SIZE_BYTES).order(ByteOrder.LITTLE_ENDIAN)
            .also { it.asFloatBuffer().put(values) }.array()

    private fun bytesToFloats(bytes: ByteArray): FloatArray {
        require(bytes.size % Float.SIZE_BYTES == 0) { "Vecteur stocké tronqué" }
        val input = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN).asFloatBuffer()
        return FloatArray(input.remaining()).also(input::get)
    }
}
