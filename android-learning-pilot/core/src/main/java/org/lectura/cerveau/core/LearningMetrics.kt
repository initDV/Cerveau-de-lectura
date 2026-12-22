package org.lectura.cerveau.core

data class LearningMetrics(
    val hologramChoices: Int,
    val chosenInInitialProposals: Int,
    val chosenFirst: Int,
    val noneChoices: Int,
    val unknownChoices: Int
) {
    val inProposalRate: Double? get() = if (hologramChoices == 0) null else chosenInInitialProposals.toDouble() / hologramChoices
    val firstRate: Double? get() = if (hologramChoices == 0) null else chosenFirst.toDouble() / hologramChoices
}

fun calculateMetrics(events: List<LocalLearningStore.Event>): LearningMetrics {
    val active = events.filter { it.active }
    val hologramEvents = active.filter { it.action == "choose" && it.chosenId != null }
    return LearningMetrics(
        hologramChoices = hologramEvents.size,
        chosenInInitialProposals = hologramEvents.count { it.chosenId in it.shownIds },
        chosenFirst = hologramEvents.count { it.shownIds.firstOrNull() == it.chosenId },
        noneChoices = active.count { it.action == "none" },
        unknownChoices = active.count { it.action == "unknown" }
    )
}
