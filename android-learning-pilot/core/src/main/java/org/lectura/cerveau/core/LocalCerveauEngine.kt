package org.lectura.cerveau.core

import org.json.JSONArray
import java.security.MessageDigest

const val INDEX_FORMAT_V2 = "cerveau-atlas-index-v2"
const val CARD_REPRESENTATION = "titre_declencheurs_description"

data class CardProposal(val card: AtlasCard, val rank: Int)
data class ProposalResponse(
    val requestId: String,
    val status: String,
    val atlasSha256: String,
    val modelSha256: String,
    val tokenizerSha256: String,
    val tokenizerVersion: String,
    val indexFormat: String = INDEX_FORMAT_V2,
    val representation: String = CARD_REPRESENTATION,
    val proposals: List<CardProposal>,
    /** Always null: only Lectura's human action may select a hologram. */
    val selection: String? = null
)

/** Local orchestration. The caller supplies a validated Atlas pack and a native embedder. */
class LocalCerveauEngine(
    private val embedder: LocalTextEmbedder,
    private val ledger: LocalLearningStore,
    cards: List<AtlasCard>,
    val atlasSha256: String,
    private val tokenizerVersion: String,
    private val maxProposals: Int = 5
) {
    private val cards = cards.toList()
    private val cardsById = this.cards.associateBy { it.id }
    private val ranker = PersonalRanker(embedder.dimension)

    init {
        require(atlasSha256.matches(Regex("[a-f0-9]{64}")))
        require(embedder.modelSha256.matches(Regex("[a-f0-9]{64}")))
        require(embedder.tokenizerSha256.matches(Regex("[a-f0-9]{64}")))
        require(embedder.dimension == 384) { "Dimension attendue par l’index v2 : 384" }
        require(this.cards.isNotEmpty() && cardsById.size == this.cards.size)
        require(tokenizerVersion.isNotBlank())
        require(maxProposals in 1..20)
        rebuildFromLedger()
    }

    /** Same exact text/context/locale and component hashes return the saved displayed order. */
    @Synchronized
    fun propose(requestId: String, text: String, before: String, after: String, locale: String): ProposalResponse {
        require(requestId.isNotBlank() && text.isNotBlank())
        val key = requestKey(text, before, after, locale)
        val cached = ledger.cachedProposal(key, atlasSha256, embedder.modelSha256, embedder.tokenizerSha256)
        if (cached != null) {
            requestReceipts[requestId] = cached
            return response(requestId, cached)
        }

        val contextualText = buildString {
            if (before.isNotBlank()) append("Contexte précédent: ").append(before).append('\n')
            append("Phrase: ").append(text)
            if (after.isNotBlank()) append('\n').append("Contexte suivant: ").append(after)
        }
        val query = embedder.embed(contextualText, "query")
        val all = ranker.propose(query, cards, cards.size)
        val shown = all.proposals.take(maxProposals).map { it.card.id }
        ledger.cacheProposal(
            LocalLearningStore.ProposalReceipt(
                key, atlasSha256, embedder.modelSha256, embedder.tokenizerSha256,
                query, cards.map { it.id }, shown, all.silentPrediction
            )
        )
        // insert-or-ignore means a racing/duplicate call must return the canonical cached display.
        val canonical = ledger.cachedProposal(key, atlasSha256, embedder.modelSha256, embedder.tokenizerSha256)
            ?: error("Échec de mise en cache locale")
        requestReceipts[requestId] = canonical
        return response(requestId, canonical)
    }

    /** Call on explicit choose/none/unknown; `unknown` is persisted but does not train. */
    @Synchronized
    fun feedback(
        requestId: String,
        action: String,
        hologramId: String? = null,
        source: String = "suggestions",
        correctsEventId: Long? = null
    ): Long {
        require(action in setOf("choose", "none", "unknown"))
        val receipt = findReceipt(requestId)
        if (action == "choose") require(hologramId != null && hologramId in receipt.candidateIds) { "Choix inconnu de l’Atlas actif" }
        if (source == "search" && action == "choose") require(hologramId != null && hologramId in cardsById)
        val id = ledger.record(
            action, hologramId, source, receipt.queryVector,
            receipt.candidateIds, receipt.shownIds, atlasSha256,
            embedder.modelSha256, embedder.tokenizerSha256, correctsEventId
        )
        if (action != "unknown") rebuildFromLedger()
        requestReceipts.remove(requestId)
        return id
    }

    /** Full-Atlas literal search, not restricted to the model's top-N. */
    fun search(query: String): List<AtlasCard> = searchAtlas(query, cards, cards.size)

    @Synchronized
    fun correct(eventId: Long, action: String, hologramId: String?): Long {
        require(action in setOf("choose", "none", "unknown"))
        if (action == "choose") require(hologramId != null && hologramId in cardsById)
        val id = ledger.correct(eventId, action, hologramId)
        rebuildFromLedger()
        return id
    }

    private fun findReceipt(requestId: String): LocalLearningStore.ProposalReceipt {
        // Request IDs are opaque; derive the stable key from the local request map populated by propose.
        // A long-lived cache accessor below lets Lectura reissue the same request after process restart.
        return requestReceipts[requestId] ?: throw IllegalArgumentException("Rejouer la requête locale avant son feedback")
    }

    private val requestReceipts = mutableMapOf<String, LocalLearningStore.ProposalReceipt>()

    private fun response(requestId: String, receipt: LocalLearningStore.ProposalReceipt): ProposalResponse {
        val proposalRows = receipt.shownIds.mapIndexedNotNull { index, id -> cardsById[id]?.let { CardProposal(it, index + 1) } }
        return ProposalResponse(
            requestId, "ready", atlasSha256, embedder.modelSha256, embedder.tokenizerSha256,
            tokenizerVersion, proposals = proposalRows
        )
    }

    private fun rebuildFromLedger() {
        ranker.replay(ledger.activeTrainingExamples(cardsById, atlasSha256, embedder.modelSha256, embedder.tokenizerSha256))
    }

    private fun requestKey(text: String, before: String, after: String, locale: String): String {
        val canonical = JSONArray(listOf(text, before, after, locale, atlasSha256, embedder.modelSha256,
            embedder.tokenizerSha256, INDEX_FORMAT_V2, CARD_REPRESENTATION)).toString()
        return MessageDigest.getInstance("SHA-256").digest(canonical.toByteArray(Charsets.UTF_8))
            .joinToString("") { "%02x".format(it) }
    }
}
