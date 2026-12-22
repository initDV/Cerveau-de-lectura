package org.lectura.cerveau.core

import java.text.Normalizer
/** Implemented by Lectura's verified, device-compatible text encoder; never a remote service. */
interface LocalTextEmbedder {
    val modelSha256: String
    val tokenizerSha256: String
    val dimension: Int
    fun embed(text: String, role: String): FloatArray
}

/** Atlas data is supplied by Lectura's already-installed, locally verified Atlas pack. */
data class AtlasCard(
    val id: String,
    val name: String,
    val whatIsIt: String,
    val whenToUse: String,
    val imageRef: String,
    val pitfalls: List<String> = emptyList(),
    val searchWords: List<String> = emptyList(),
    val embedding: FloatArray
)

data class RankedCard(val card: AtlasCard, val baseScore: Float, val learnedScore: Float)
data class ProposalSet(
    val proposals: List<RankedCard>,
    /** Internal-only model outcome; the UI must never present this as a chosen card. */
    val silentPrediction: String
)

/**
 * Deterministic user-local pairwise perceptron. The text encoder stays frozen.
 * Scores start as exact encoder cosine scores; feedback adds a small learned linear
 * preference over the same 384-dimensional query vector for each card.
 */
class PersonalRanker(
    private val dimension: Int = 384,
    private val learningRate: Float = 0.25f
) {
    private val cardWeights = mutableMapOf<String, FloatArray>()
    private val cardBias = mutableMapOf<String, Float>()
    private val noneWeights = FloatArray(dimension)
    private var noneBias = 0f

    init {
        require(dimension > 0)
        require(learningRate > 0f)
    }

    fun propose(query: FloatArray, cards: List<AtlasCard>, limit: Int = 5): ProposalSet {
        validate(query, cards)
        require(limit > 0)
        val ranked = cards.map { card ->
            val base = dot(query, card.embedding)
            val learned = base + (cardWeights[card.id]?.let { dot(query, it) } ?: 0f) + (cardBias[card.id] ?: 0f)
            RankedCard(card, base, learned)
        }.sortedWith(compareByDescending<RankedCard> { it.learnedScore }.thenBy { it.card.id })
        val noneScore = dot(query, noneWeights) + noneBias
        val silent = if (noneScore > (ranked.firstOrNull()?.learnedScore ?: Float.NEGATIVE_INFINITY)) "none"
        else ranked.firstOrNull()?.card?.id ?: "none"
        return ProposalSet(ranked.take(limit), silent)
    }

    /** Explicit skip: validate the current input but leave every learned parameter unchanged. */
    fun unknown(query: FloatArray, cards: List<AtlasCard>) {
        validate(query, cards)
    }

    /** Human labels only; `selectedId == null` means the explicit `none` label. */
    fun learn(query: FloatArray, cards: List<AtlasCard>, selectedId: String?) {
        validate(query, cards)
        require(selectedId == null || cards.any { it.id == selectedId }) { "Choix absent de l’Atlas courant" }
        val current = propose(query, cards, cards.size)
        val predicted = current.silentPrediction
        val target = selectedId ?: "none"
        if (predicted == target) return
        if (target == "none") {
            update(noneWeights, query, learningRate)
            noneBias += learningRate
        } else {
            val targetWeights = cardWeights.getOrPut(target) { FloatArray(dimension) }
            update(targetWeights, query, learningRate)
            cardBias[target] = (cardBias[target] ?: 0f) + learningRate
        }
        if (predicted == "none") {
            update(noneWeights, query, -learningRate)
            noneBias -= learningRate
        } else {
            val predictedWeights = cardWeights.getOrPut(predicted) { FloatArray(dimension) }
            update(predictedWeights, query, -learningRate)
            cardBias[predicted] = (cardBias[predicted] ?: 0f) - learningRate
        }
    }

    /** Rebuilds deterministically from the current (uncorrected) human labels. */
    fun replay(rows: List<TrainingExample>) {
        cardWeights.clear(); cardBias.clear(); noneWeights.fill(0f); noneBias = 0f
        rows.forEach { row -> learn(row.query, row.candidates, row.selectedId) }
    }

    fun snapshot(): Map<String, FloatArray> = cardWeights.mapValues { it.value.copyOf() } + ("__none__" to noneWeights.copyOf())

    private fun validate(query: FloatArray, cards: List<AtlasCard>) {
        require(query.size == dimension && query.all { it.isFinite() }) { "Vecteur de requête invalide" }
        require(cards.map { it.id }.toSet().size == cards.size) { "IDs Atlas dupliqués" }
        require(cards.all { card -> card.embedding.size == dimension && card.embedding.all { it.isFinite() } }) { "Vecteur Atlas invalide" }
    }

    private fun update(weights: FloatArray, x: FloatArray, amount: Float) {
        for (i in weights.indices) weights[i] += amount * x[i]
    }

    private fun dot(a: FloatArray, b: FloatArray): Float {
        var result = 0f
        for (i in a.indices) result += a[i] * b[i]
        return result
    }
}

data class TrainingExample(val query: FloatArray, val candidates: List<AtlasCard>, val selectedId: String?)

/** Normalize user text for literal search; this is a separate fallback, never a model verdict. */
fun searchAtlas(query: String, cards: List<AtlasCard>, limit: Int = cards.size): List<AtlasCard> {
    fun tokens(value: String): List<String> = Normalizer.normalize(value.lowercase(), Normalizer.Form.NFD)
        .replace(Regex("\\p{M}+"), "")
        .split(Regex("[^\\p{L}\\p{N}]+"))
        .filter { it.isNotBlank() }
    val terms = tokens(query).toSet()
    if (terms.isEmpty()) return emptyList()
    return cards.map { card ->
        val fields = listOf(card.name, card.whatIsIt, card.whenToUse) + card.searchWords + card.pitfalls
        val tokens = fields.flatMap(::tokens).toSet()
        card to terms.count { it in tokens }
    }.filter { it.second > 0 }.sortedWith(compareByDescending<Pair<AtlasCard, Int>> { it.second }.thenBy { it.first.id })
        .take(limit).map { it.first }
}
