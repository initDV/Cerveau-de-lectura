package org.lectura.cerveau.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Test

class PersonalRankerTest {
    private val query = floatArrayOf(1f, 0f, 0f)
    private val cards = listOf(
        card("A", floatArrayOf(0.8f, 0f, 0f)),
        card("B", floatArrayOf(0.7f, 0f, 0f)),
        card("C", floatArrayOf(0.2f, 0f, 0f))
    )

    @Test fun baselineIsUnchangedUntilHumanFeedback() {
        val ranker = PersonalRanker(dimension = 3)
        val result = ranker.propose(query, cards)
        assertEquals("A", result.proposals.first().card.id)
        assertEquals("A", result.silentPrediction)
    }

    @Test fun explicitChoiceChangesRankingAndUnknownCanBeNoOp() {
        val ranker = PersonalRanker(dimension = 3)
        val before = ranker.snapshot().mapValues { it.value.toList() }
        ranker.unknown(query, cards)
        assertEquals(before, ranker.snapshot().mapValues { it.value.toList() })
        ranker.learn(query, cards, "B")
        assertEquals("B", ranker.propose(query, cards).silentPrediction)
        assertNotEquals("A", ranker.propose(query, cards).proposals.first().card.id)
    }

    @Test fun noneIsLearnableAndReplayIsDeterministic() {
        val rows = listOf(
            TrainingExample(query, cards, null),
            TrainingExample(query, cards, null)
        )
        val first = PersonalRanker(dimension = 3).apply { replay(rows) }
        val second = PersonalRanker(dimension = 3).apply { replay(rows) }
        assertEquals("none", first.propose(query, cards).silentPrediction)
        assertEquals(first.snapshot().mapValues { it.value.toList() }, second.snapshot().mapValues { it.value.toList() })
    }

    @Test fun searchCoversMetadataWordsAndIsStable() {
        val withTerms = cards[0].copy(searchWords = listOf("mot-recherche"), pitfalls = listOf("piège"))
        assertEquals("A", searchAtlas("mot-recherche", listOf(withTerms)).single().id)
        assertEquals("A", searchAtlas("piège", listOf(withTerms)).single().id)
    }

    private fun card(id: String, vector: FloatArray) = AtlasCard(
        id = id, name = "Nom $id", whatIsIt = "Définition", whenToUse = "Exemple",
        imageRef = "images/$id.svg", embedding = vector
    )
}
