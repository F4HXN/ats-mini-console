package fr.f4hxn.atsconsole

import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** Modification des mémoires : rien n'est écrit dans le poste avant « Écrire dans le poste ». */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun Editeur(m: Modele) {
    val th = LocalTheme.current; val ctx = LocalContext.current
    val b = m.brouillon ?: return
    val etat by m.poste.etat.collectAsState(); val occupe by m.poste.occupe.collectAsState()
    var fiche by remember { mutableStateOf<Pair<Int?, Memoire>?>(null) }
    var quitter by remember { mutableStateOf(false) }; var ecrire by remember { mutableStateOf(false) }; var trier by remember { mutableStateOf(false) }; var relire by remember { mutableStateOf(false) }
    val fermer = { if (m.change()) quitter = true else m.brouillon = null }
    val libre = occupe.isEmpty()
    val exporter = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("text/csv")) { u ->
        if (u != null) m.dire(try { ctx.contentResolver.openOutputStream(u, "wt")!!.use { it.write(ecrireCsv(b).toByteArray()) }; "Fichier enregistré" } catch (e: Exception) { "Enregistrement impossible : ${e.message}" })
    }
    val importer = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { u ->
        if (u != null) try { m.brouillon = lireCsv(ctx.contentResolver.openInputStream(u)!!.use { it.readBytes().decodeToString() }); m.dire("Liste importée : à vérifier, puis à écrire") }
                       catch (e: Exception) { m.compteRendu = Pair(false, "Fichier non importé, ${e.message}") }
    }
    BackHandler { fermer() }

    Column(Modifier.fillMaxSize().padding(12.dp), Arrangement.spacedBy(9.dp)) {
        Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text("Modifier les mémoires", color = Texte, fontSize = 20.sp, fontWeight = FontWeight.Bold)
                Text(if (occupe.isNotEmpty()) m.message.ifEmpty { "$occupe…" } else if (m.change()) "Changements non écrits dans le poste" else m.message.ifEmpty { "${b.size} mémoires, identiques au poste" },
                    color = if (m.change()) Jaune else th.doux, fontSize = 13.sp)
            }
            Bouton("Fermer", actif = occupe != "Écriture des mémoires") { fermer() }
        }
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Bouton("Ajouter", actif = libre && b.size < MEMOIRES_MAX) {
                fiche = Pair(null, etat?.let { Memoire(it.bande, it.hz, it.mode, "") } ?: Memoire("VHF", 100_000_000, "FM", ""))
            }
            Bouton("Trier", actif = libre && b.isNotEmpty()) { trier = true }
            Bouton("Importer", actif = libre) { importer.launch("*/*") }
            Bouton("Exporter", actif = b.isNotEmpty()) { exporter.launch("ats-mini-memoires.csv") }
            Bouton("Relire", actif = libre && etat != null) { if (m.change()) relire = true else m.relire() }
            Bouton("Écrire dans le poste", actif = libre && etat != null && m.change(), principal = true) { ecrire = true }
        }
        LazyColumn(Modifier.weight(1f).widthIn(max = 720.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
            items(b.toSortedMap().toList(), { it.first }) { (n, x) -> LigneMemoire(n, x, false, m.origine[n] != x) { if (libre) fiche = Pair(n, x) } }
        }
    }
    fiche?.let { (n, x) -> Fiche(b, n, x, { m.brouillon = it; fiche = null }) { fiche = null } }
    if (quitter) Confirmer("Quitter sans écrire ?", "Tes changements seront perdus. Le poste reste comme avant.", "Quitter", { quitter = false }) { m.brouillon = null }
    if (relire) Confirmer("Relire le poste ?", "Tes changements non écrits seront perdus.", "Relire", { relire = false }) { m.relire() }
    if (trier) Confirmer("Trier par fréquence ?", "Les mémoires seront renumérotées à partir de 1. Rien n'est écrit dans le poste pour l'instant.", "Trier", { trier = false }) {
        m.brouillon = b.values.sortedBy { it.hz }.mapIndexed { i, x -> i + 1 to x }.toMap()
    }
    if (ecrire) {
        val o = m.origine
        val aj = b.keys.count { it !in o }; val su = o.keys.count { it !in b }; val mo = b.keys.count { it in o && o[it] != b[it] }
        Confirmer("Écrire dans le poste ?", "$mo modifiée(s), $aj ajoutée(s), $su supprimée(s). Une copie des mémoires d'avant est gardée, puis tout est relu et comparé.", "Écrire", { ecrire = false }) { m.ecrire() }
    }
    m.compteRendu?.let { (ok, t) -> Boite(if (ok) "C'est écrit" else "Attention", { m.compteRendu = null }, { Bouton("Fermer") { m.compteRendu = null } }) { Text(t, color = Texte, fontSize = 15.sp) } }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Choix(titre: String, valeurs: List<String>, choisie: String, f: (String) -> Unit) {
    val th = LocalTheme.current
    Text(titre, color = th.doux, fontSize = 13.sp, modifier = Modifier.padding(top = 10.dp, bottom = 4.dp))
    FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        for (v in valeurs) Text(v, color = if (v == choisie) Encre else Texte, fontSize = 14.sp, fontWeight = FontWeight.SemiBold,
            modifier = Modifier.clip(RoundedCornerShape(9.dp)).background(if (v == choisie) Jaune else Color.Black.copy(alpha = .45f)).border(1.dp, th.bord, RoundedCornerShape(9.dp)).clickable { f(v) }.padding(horizontal = 12.dp, vertical = 9.dp))
    }
}

/** Une mémoire. Le numéro peut changer : une place déjà prise est échangée. */
@Composable
private fun Fiche(b: Map<Int, Memoire>, n0: Int?, x: Memoire, valider: (Map<Int, Memoire>) -> Unit, fermer: () -> Unit) {
    val th = LocalTheme.current
    var num by remember { mutableStateOf((n0 ?: (1..MEMOIRES_MAX).first { it !in b }).toString()) }
    var nom by remember { mutableStateOf(x.nom) }; var freq by remember { mutableStateOf(texteHz(x.hz, x.mode)) }
    var mode by remember { mutableStateOf(x.mode) }; var bande by remember { mutableStateOf(x.bande) }
    val hz = lireHz(freq, mode); val n = num.toIntOrNull()
    val possibles = if (hz == null) emptyList() else BANDES.filter { hz in it.min..it.max && (it.nom == "VHF") == (mode == "FM") }.map { it.nom }.distinct()
    LaunchedEffect(possibles) { if (bande !in possibles && hz != null) bandePour(hz, mode)?.let { bande = it } }
    val m = Memoire(bande, hz ?: 0, mode, nom.trim())
    val err = when { n == null || n !in 1..MEMOIRES_MAX -> "Numéro de 1 à $MEMOIRES_MAX"; hz == null -> "Fréquence illisible"; else -> erreurMemoire(m)?.replaceFirstChar { it.uppercase() } }
    val echange = n != null && n != n0 && n in b
    Boite(if (n0 == null) "Nouvelle mémoire" else "Mémoire $n0", fermer, {
        if (n0 != null) Bouton("Supprimer") { valider(b - n0) }
        Bouton("Annuler", f = fermer)
        Bouton("Valider", actif = err == null && !(echange && n0 == null), principal = true) {
            val r = b.toMutableMap()
            if (n0 != null) { r.remove(n0); if (echange) r[n0] = b.getValue(n!!) }
            r[n!!] = m; valider(r)
        }
    }) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Column(Modifier.width(76.dp)) { Text("Numéro", color = th.doux, fontSize = 13.sp); Champ(num, { num = it.filter(Char::isDigit).take(2) }, clavier = KeyboardType.Number) }
            Column(Modifier.weight(1f)) { Text("Nom ($NOM_MAX au plus)", color = th.doux, fontSize = 13.sp); Champ(nom, { nom = it.take(NOM_MAX) }, Modifier.fillMaxWidth()) }
        }
        Spacer(Modifier.height(8.dp))
        Text(if (mode == "FM") "Fréquence en MHz" else "Fréquence en kHz", color = th.doux, fontSize = 13.sp)
        Champ(freq, { freq = it }, Modifier.fillMaxWidth(), clavier = KeyboardType.Decimal)
        Choix("Mode", MODES, mode) { mode = it }
        if (possibles.isNotEmpty()) Choix("Bande", possibles, bande) { bande = it }
        val t = err ?: if (echange) (if (n0 == null) "Le numéro $n est déjà pris" else "Le numéro $n est pris : les deux mémoires seront échangées") else null
        if (t != null) Text(t, color = if (err != null || n0 == null) Rouge else Jaune, fontSize = 14.sp, modifier = Modifier.padding(top = 10.dp))
    }
}
