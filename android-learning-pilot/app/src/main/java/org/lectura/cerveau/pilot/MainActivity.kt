package org.lectura.cerveau.pilot

import android.app.Activity
import android.app.AlertDialog
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.os.Bundle
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import kotlin.math.max

private data class ChoiceEvent(val id: Int, val caseId: Int, val label: Int, val active: Boolean, val firstShown: Int, val secondShown: Int)

/** Tiny, deterministic, on-device online multiclass perceptron used only by this pilot. */
private class TinyLearner {
    private val weights = Array(3) { DoubleArray(4) }
    private fun features(caseId: Int): DoubleArray = DoubleArray(4) { i -> if (i == 0) 1.0 else if (i == caseId + 1) 1.0 else 0.0 }
    fun scores(caseId: Int): DoubleArray = DoubleArray(3) { c ->
        weights[c].indices.sumOf { i -> weights[c][i] * features(caseId)[i] }
    }
    fun predict(caseId: Int): Int = scores(caseId).indices.maxBy { scores(caseId)[it] }
    fun train(caseId: Int, target: Int) {
        val x = features(caseId)
        val predicted = predict(caseId)
        if (predicted == target) return
        for (i in x.indices) {
            weights[target][i] += x[i]
            weights[predicted][i] -= x[i]
        }
    }
    fun replay(events: List<ChoiceEvent>) {
        for (row in weights) row.fill(0.0)
        events.filter { it.active && it.label in 0..2 }.forEach { train(it.caseId, it.label) }
    }
}

class MainActivity : Activity() {
    private val labels = listOf("Hologramme fictif A", "Hologramme fictif B", "Aucun")
    private val prefs by lazy { getSharedPreferences("pilot_local", Context.MODE_PRIVATE) }
    private val events = mutableListOf<ChoiceEvent>()
    private val learner = TinyLearner()
    private var caseId = 0
    private var unknownCount = 0
    private lateinit var content: LinearLayout
    private lateinit var summary: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        WindowCompat.setDecorFitsSystemWindows(window, false)
        loadState()
        learner.replay(events)
        val scroll = ScrollView(this)
        content = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(28, 24, 28, 24) }
        ViewCompat.setOnApplyWindowInsetsListener(scroll) { view, insets ->
            val bars = insets.getInsets(WindowInsetsCompat.Type.systemBars())
            view.setPadding(0, bars.top, 0, bars.bottom)
            insets
        }
        scroll.addView(content)
        setContentView(scroll)
        refresh()
    }

    private fun refresh() {
        content.removeAllViews()
        content.addView(TextView(this).apply {
            text = "Essai local du modèle apprenant\n\nDémonstrateur synthétique uniquement. Aucun texte utilisateur, Atlas, internet ou service tiers. Les hologrammes A/B sont fictifs."
            textSize = 20f
        })
        content.addView(TextView(this).apply {
            text = "\nCas synthétique S-%02d (code, pas une phrase)\nPrédiction cachée en situation réelle — affichée ici uniquement pour le test : %s".format(caseId + 1, labels[learner.predict(caseId)])
            textSize = 17f
        })
        val ranked = listOf(0, 1).sortedByDescending { learner.scores(caseId)[it] }
        content.addView(TextView(this).apply {
            text = "\nOrdre simulé des propositions : ${labels[ranked[0]]}, puis ${labels[ranked[1]]}. Choisissez librement le résultat attendu pour ce cas :"
            textSize = 16f
        })
        addButton("Choisir ${labels[0]}") { recordChoice(0) }
        addButton("Choisir ${labels[1]}") { recordChoice(1) }
        addButton("Aucun hologramme ne convient") { recordChoice(2) }
        addButton("Je ne sais pas (ne pas apprendre)") { unknownCount++; saveState(); refresh() }
        addButton("Répéter ce même cas") { refresh() }
        addButton("Cas synthétique suivant") { caseId = (caseId + 1) % 3; saveState(); refresh() }
        addButton("Corriger un choix précédent") { showCorrectionDialog() }
        addButton("Copier le résultat du test") { copyReport() }
        addButton("Réinitialiser l’essai") {
            AlertDialog.Builder(this).setMessage("Effacer les choix et le modèle de test de cet appareil ?")
                .setNegativeButton("Annuler", null).setPositiveButton("Effacer") { _, _ ->
                    events.clear(); unknownCount = 0; caseId = 0; learner.replay(events); saveState(); refresh()
                }.show()
        }
        val active = events.filter { it.active && it.label in 0..1 }
        val hits = active.count { row -> row.label in listOf(0, 1) }
        val first = active.count { row -> row.firstShown == row.label }
        summary = TextView(this).apply {
            text = "\nÉtat local : ${events.count { it.active }} choix actifs; ${active.count { it.label == 2 }} « Aucun »; $unknownCount « Je ne sais pas » (non appris).\nChoix d’hologramme présent dans la liste : $hits/${active.size}; choix en première position après apprentissage : $first/${active.size}. Mesures indicatives du jouet, pas une validation du modèle Lectura."
            textSize = 14f
        }
        content.addView(summary)
        content.addView(TextView(this).apply {
            text = "\nTest suggéré : sur S-01, choisissez B; répétez S-01 et observez si l’ordre change. Essayez ‘Je ne sais pas’, quittez puis rouvrez l’app, et vérifiez que l’état persiste. Corrigez ensuite un choix et copiez le rapport."
            textSize = 14f
        })
    }

    private fun addButton(title: String, action: () -> Unit) {
        content.addView(Button(this).apply { text = title; setOnClickListener { action() } })
    }

    private fun recordChoice(label: Int) {
        val id = (events.maxOfOrNull { it.id } ?: 0) + 1
        val order = listOf(0, 1).sortedByDescending { learner.scores(caseId)[it] }
        events += ChoiceEvent(id, caseId, label, true, order[0], order[1])
        learner.replay(events)
        saveState()
        refresh()
    }

    private fun showCorrectionDialog() {
        val active = events.filter { it.active && it.label in 0..2 }
        if (active.isEmpty()) {
            AlertDialog.Builder(this).setMessage("Aucun choix à corriger.").setPositiveButton("OK", null).show(); return
        }
        val rows = active.map { "#${it.id} · S-${it.caseId + 1} · ${labels[it.label]}" }.toTypedArray()
        AlertDialog.Builder(this).setTitle("Choisir le choix à corriger").setItems(rows) { _, index ->
            val old = active[index]
            AlertDialog.Builder(this).setTitle("Remplacer le choix #${old.id}").setItems(labels.toTypedArray()) { _, newLabel ->
                val pos = events.indexOfFirst { it.id == old.id }
                if (pos >= 0) events[pos] = events[pos].copy(active = false)
                val newId = (events.maxOfOrNull { it.id } ?: 0) + 1
                events += ChoiceEvent(newId, old.caseId, newLabel, true, old.firstShown, old.secondShown)
                learner.replay(events)
                saveState(); refresh()
            }.show()
        }.setNegativeButton("Annuler", null).show()
    }

    private fun copyReport() {
        val active = events.filter { it.active && it.label in 0..1 }
        val hits = active.size // both synthetic holograms are always in the two-item list
        val first = active.count { row -> row.firstShown == row.label }
        val report = """Cerveau Android learning pilot
App: 0.1.0; modèle: perceptron multiclasses en ligne, features synthétiques one-hot; stockage: SharedPreferences local
Appareil: ${android.os.Build.MANUFACTURER} ${android.os.Build.MODEL}; Android ${android.os.Build.VERSION.RELEASE} (API ${android.os.Build.VERSION.SDK_INT})
Réseau: l'application ne déclare pas de permission INTERNET; mode avion à confirmer par le testeur
Choix actifs: ${events.count { it.active }}; hologrammes: ${active.size}; Aucun: ${events.count { it.active && it.label == 2 }}; Je ne sais pas: $unknownCount
Hologramme présent dans propositions: $hits/${active.size}; en première position après apprentissage: $first/${active.size}
Choix corrigés: ${events.count { !it.active }}; le modèle actuel est rejoué à partir des choix actifs.
Données: cas S-01..S-03 générés; aucune phrase personnelle enregistrée.
Résultat: à compléter par le testeur (apprentissage répété, redémarrage, correction, mode avion)."""
        val clipboard = getSystemService(CLIPBOARD_SERVICE) as ClipboardManager
        clipboard.setPrimaryClip(ClipData.newPlainText("Rapport essai Cerveau", report))
        AlertDialog.Builder(this).setMessage("Résultat copié. Collez-le pour me le transmettre.").setPositiveButton("OK", null).show()
    }

    private fun saveState() {
        val serialized = events.joinToString("\n") { "${it.id},${it.caseId},${it.label},${it.active},${it.firstShown},${it.secondShown}" }
        prefs.edit().putString("events", serialized).putInt("unknown", unknownCount).putInt("case", caseId).apply()
    }

    private fun loadState() {
        events.clear()
        prefs.getString("events", "").orEmpty().lineSequence().filter { it.isNotBlank() }.forEach { line ->
            val p = line.split(',')
            if (p.size == 6) runCatching { events += ChoiceEvent(p[0].toInt(), p[1].toInt(), p[2].toInt(), p[3].toBoolean(), p[4].toInt(), p[5].toInt()) }
        }
        unknownCount = max(0, prefs.getInt("unknown", 0))
        caseId = prefs.getInt("case", 0).coerceIn(0, 2)
    }
}
