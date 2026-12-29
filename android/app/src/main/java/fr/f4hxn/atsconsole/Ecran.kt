package fr.f4hxn.atsconsole

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.onClick
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.TimeZone
import kotlin.math.roundToInt

@Composable
fun Bouton(texte: String, modifier: Modifier = Modifier, actif: Boolean = true, principal: Boolean = false, f: () -> Unit) {
    val th = LocalTheme.current
    Box(modifier.alpha(if (actif) 1f else .45f).clip(RoundedCornerShape(10.dp)).background(if (principal) Jaune else Color.Black.copy(alpha = .55f))
        .border(1.dp, if (principal) Jaune else th.bord, RoundedCornerShape(10.dp)).clickable(actif, role = Role.Button, onClick = f)
        .heightIn(min = 44.dp).padding(horizontal = 14.dp, vertical = 8.dp), contentAlignment = Alignment.Center) {
        Text(texte, color = if (principal) Encre else Texte, fontSize = 14.sp, fontWeight = FontWeight.SemiBold, maxLines = 1)
    }
}

@Composable
fun Champ(valeur: String, change: (String) -> Unit, modifier: Modifier = Modifier, indice: String = "", clavier: KeyboardType = KeyboardType.Text, fini: () -> Unit = {}) {
    val th = LocalTheme.current
    BasicTextField(valeur, change, modifier, singleLine = true, textStyle = TextStyle(Texte, 16.sp), cursorBrush = SolidColor(Jaune),
        keyboardOptions = KeyboardOptions(keyboardType = clavier, imeAction = ImeAction.Done), keyboardActions = KeyboardActions(onDone = { fini() })) { champ ->
        Box(Modifier.clip(RoundedCornerShape(10.dp)).background(Color.Black.copy(alpha = .5f)).border(1.dp, th.bord, RoundedCornerShape(10.dp))
            .heightIn(min = 44.dp).padding(horizontal = 12.dp), contentAlignment = Alignment.CenterStart) {
            if (valeur.isEmpty()) Text(indice, color = th.doux.copy(alpha = .7f), fontSize = 14.sp, maxLines = 1)
            champ()
        }
    }
}

@Composable
fun Boite(titre: String, fermer: () -> Unit, boutons: @Composable RowScope.() -> Unit, contenu: @Composable ColumnScope.() -> Unit) {
    val th = LocalTheme.current
    androidx.compose.ui.window.Dialog(fermer) {
        Column(Modifier.widthIn(max = 520.dp).clip(RoundedCornerShape(18.dp)).background(th.sombre).border(1.dp, th.trait, RoundedCornerShape(18.dp)).padding(18.dp)) {
            Text(titre, color = Texte, fontSize = 19.sp, fontWeight = FontWeight.Bold)
            Spacer(Modifier.height(12.dp))
            Column(Modifier.weight(1f, false).verticalScroll(rememberScrollState()), content = contenu)
            Spacer(Modifier.height(16.dp))
            Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(10.dp, Alignment.End), content = boutons)
        }
    }
}

@Composable
fun Confirmer(titre: String, texte: String, oui: String, fermer: () -> Unit, f: () -> Unit) =
    Boite(titre, fermer, { Bouton("Annuler", f = fermer); Bouton(oui, principal = true) { fermer(); f() } }) { Text(texte, color = Texte, fontSize = 15.sp) }

private fun Modifier.panneau(th: Theme, r: Dp = 16.dp) = clip(RoundedCornerShape(r)).background(Color.Black.copy(alpha = .45f)).border(1.dp, th.bord, RoundedCornerShape(r))

/** Touche à appui répété quand on la garde enfoncée. */
@Composable
private fun Touche(texte: String, repete: Boolean, modifier: Modifier, forme: RoundedCornerShape = RoundedCornerShape(11.dp), f: () -> Unit) {
    val th = LocalTheme.current; val fa by rememberUpdatedState(f); val fil = rememberCoroutineScope()
    var appui by remember { mutableStateOf(false) }
    Box(modifier.clip(forme)
        .background(if (appui) SolidColor(Jaune) else Brush.verticalGradient(listOf(Color(0xFF20272C), Color(0xFF0B0E10))))
        .border(1.dp, th.trait, forme)
        .semantics { role = Role.Button; onClick { fa(); true } }
        .pointerInput(repete) {
            detectTapGestures(onPress = {
                appui = true
                val rep = if (repete) fil.launch { delay(450); while (true) { fa(); delay(120) } } else null
                val t0 = System.currentTimeMillis()
                val ok = tryAwaitRelease()
                rep?.cancel(); appui = false
                if (ok && (rep == null || System.currentTimeMillis() - t0 < 450)) fa()
            })
        }, contentAlignment = Alignment.Center) {
        Text(texte, color = if (appui) Encre else Texte, fontSize = 14.sp, fontWeight = FontWeight.SemiBold, maxLines = 1, textAlign = TextAlign.Center)
    }
}

@Composable
fun Ecran(m: Modele) {
    val th = remember(m.couleur) { Theme(m.couleur) }
    CompositionLocalProvider(LocalTheme provides th) {
        MaterialTheme(darkColorScheme(primary = Jaune, onPrimary = Encre, surface = th.sombre, onSurface = Texte)) {
            BoxWithConstraints(Modifier.fillMaxSize().background(Brush.linearGradient(0f to th.haut, .55f to th.milieu, 1f to th.bas))
                .safeDrawingPadding().padding(10.dp)) {
                val large = maxWidth >= 840.dp && maxHeight >= 480.dp
                var ordre by remember { mutableStateOf(false) }
                var liste by remember { mutableStateOf(false) }
                if (large) Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    ListeMemoires(m, Modifier.width(290.dp).fillMaxHeight()) {}
                    Console(m, Modifier.weight(1f).fillMaxHeight(), true, ordre, { ordre = it }) {}
                } else {
                    Console(m, Modifier.fillMaxSize(), false, ordre, { ordre = it }) { liste = true }
                    if (liste) {
                        BackHandler { liste = false }
                        Box(Modifier.fillMaxSize().clip(RoundedCornerShape(16.dp)).background(th.milieu)) { ListeMemoires(m, Modifier.fillMaxSize()) { liste = false } }
                    }
                }
                if (m.brouillon != null) Box(Modifier.fillMaxSize().clip(RoundedCornerShape(16.dp)).background(th.milieu)) { Editeur(m) }
            }
            if (m.choisir) ChoixPoste(m)
        }
    }
}

// ---------------------------------------------------------------- liste des mémoires
@Composable
private fun ListeMemoires(m: Modele, modifier: Modifier, choisie: () -> Unit) {
    val th = LocalTheme.current
    val mem by m.poste.memoires.collectAsState(); val etat by m.poste.etat.collectAsState(); val occupe by m.poste.occupe.collectAsState()
    var filtre by remember { mutableStateOf("") }
    val active = m.active(etat)
    Column(modifier.panneau(th).padding(12.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text("Mémoires", color = Texte, fontSize = 21.sp, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
            Text(mem?.size?.toString() ?: "", color = th.doux, fontSize = 13.sp)
        }
        Spacer(Modifier.height(8.dp))
        Champ(filtre, { filtre = it }, Modifier.fillMaxWidth(), "Chercher une mémoire")
        Spacer(Modifier.height(8.dp))
        val c = filtre.trim().lowercase().replace(',', '.')
        val lignes = remember(mem, c) { mem.orEmpty().toSortedMap().entries.filter { (n, x) ->
            c.isEmpty() || c in "$n ${x.nom} ${x.bande} ${x.mode} ${texteFrequence(x.hz, x.mode)}".lowercase() }.map { it.key to it.value } }
        LazyColumn(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(5.dp)) {
            items(lignes, { it.first }) { (n, x) -> LigneMemoire(n, x, n == active) { m.rappeler(n); choisie() } }
        }
        if (mem == null) Text(if (etat == null) "Aucun poste relié" else "Lecture…", color = th.doux, fontSize = 14.sp, modifier = Modifier.padding(6.dp))
        Spacer(Modifier.height(8.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Bouton("Modifier…", Modifier.weight(1f), mem != null && etat != null && occupe.isEmpty()) { m.modifier() }
            Bouton("Relire", actif = etat != null && occupe.isEmpty()) { m.relire() }
        }
    }
}

@Composable
fun LigneMemoire(n: Int, x: Memoire, active: Boolean, modifie: Boolean = false, f: () -> Unit) {
    val th = LocalTheme.current
    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp)).background(if (active) Jaune.copy(alpha = .12f) else Color.White.copy(alpha = .05f))
        .then(if (active) Modifier.border(1.3.dp, Jaune, RoundedCornerShape(10.dp)) else Modifier).clickable(onClick = f).heightIn(min = 48.dp)
        .padding(horizontal = 10.dp, vertical = 5.dp), verticalAlignment = Alignment.CenterVertically) {
        Text("%02d".format(n), color = if (modifie) Jaune else th.doux, fontSize = 12.sp, modifier = Modifier.width(26.dp))
        Column(Modifier.weight(1f)) {
            Text(x.nom.ifEmpty { "Sans nom" }, color = Texte, fontSize = 15.sp, fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Text("${x.bande} · ${x.mode}", color = th.doux, fontSize = 12.sp, maxLines = 1)
        }
        Text(texteFrequence(x.hz, x.mode), color = Jaune, fontSize = 15.sp, fontWeight = FontWeight.Bold, maxLines = 1)
    }
}

// ---------------------------------------------------------------- console
@Composable
private fun Console(m: Modele, modifier: Modifier, large: Boolean, ordre: Boolean, mettreOrdre: (Boolean) -> Unit, memoires: () -> Unit) {
    val th = LocalTheme.current
    val etat by m.poste.etat.collectAsState()
    var saisie by remember { mutableStateOf(false) }; var pris by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(ordre) { pris = null }
    if (ordre) BackHandler { mettreOrdre(false) }

    @Composable fun paire(cle: String, mod: Modifier) {
        val t = TOUCHES.getValue(cle)
        val occupe by m.poste.occupe.collectAsState()
        val arret = cle == "recherche" && occupe == "Recherche"
        Box(mod) {
            Row(Modifier.fillMaxSize(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Touche(if (arret) "Arrêter" else t.moins, t.repete, Modifier.weight(1f).fillMaxHeight()) { m.touche(t, false) }
                Touche(if (arret) "Arrêter" else t.plus, t.repete, Modifier.weight(1f).fillMaxHeight()) { m.touche(t, true) }
            }
            if (ordre) Box(Modifier.matchParentSize().clip(RoundedCornerShape(11.dp)).background(Jaune.copy(alpha = if (pris == cle) .45f else .12f))
                .border(1.5.dp, Jaune, RoundedCornerShape(11.dp)).clickable { pris = when (val p = pris) { null -> cle; cle -> null; else -> { m.echanger(p, cle); null } } })
        }
    }
    val molette: @Composable (Modifier) -> Unit = { mod -> Molette(mod, { m.poste.envoyer(if (it > 0) "R" else "r") }) { m.poste.envoyer("e") } }
    @Composable fun rond(t: String, c: String) = Touche(t, true, Modifier.size(50.dp), CircleShape) { m.poste.envoyer(c) }

    if (large) Column(modifier, verticalArrangement = Arrangement.spacedBy(9.dp)) {
        Entete(m, true, ordre, mettreOrdre, memoires)
        Vitre(m, etat, true, Modifier.fillMaxWidth().weight(.8f, true).heightIn(max = 200.dp)) { saisie = true }
        Bandeau(m, ordre)
        Row(Modifier.weight(2f), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) { m.ordre.take(6).forEach { paire(it, Modifier.fillMaxWidth().weight(1f)) } }
            Row(Modifier.weight(1.5f).fillMaxHeight(), Arrangement.spacedBy(6.dp, Alignment.CenterHorizontally), Alignment.CenterVertically) {
                rond("←", "r"); Box(Modifier.weight(1f).fillMaxHeight(), Alignment.Center) { molette(Modifier) }; rond("→", "R")
            }
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) { m.ordre.drop(6).forEach { paire(it, Modifier.fillMaxWidth().weight(1f)) } }
        }
        LigneEtat(etat)
    } else BoxWithConstraints(modifier) {
        val couche = maxWidth > maxHeight                    // téléphone couché : molette à droite, le reste défile à gauche
        val roue: @Composable (Modifier) -> Unit = { mod ->
            Row(mod, Arrangement.spacedBy(6.dp, Alignment.CenterHorizontally), Alignment.CenterVertically) { rond("←", "r"); molette(Modifier.weight(1f, false).widthIn(max = 260.dp)); rond("→", "R") }
        }
        val corps: @Composable ColumnScope.() -> Unit = {
            Entete(m, false, ordre, mettreOrdre, memoires)
            Vitre(m, etat, false, Modifier.fillMaxWidth()) { saisie = true }
            Bandeau(m, ordre)
            if (!couche) roue(Modifier.fillMaxWidth())
            m.ordre.chunked(2).forEach { l -> Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) { l.forEach { paire(it, Modifier.weight(1f).height(48.dp)) } } }
            LigneEtat(etat)
        }
        if (couche) Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Column(Modifier.weight(1.5f).verticalScroll(rememberScrollState()), Arrangement.spacedBy(9.dp), content = corps)
            Box(Modifier.weight(1f).fillMaxHeight(), Alignment.Center) { roue(Modifier) }
        } else Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()), Arrangement.spacedBy(9.dp), content = corps)
    }
    if (saisie) etat?.let { Saisie(m, it) { saisie = false } } ?: run { saisie = false }
}

@Composable
private fun Entete(m: Modele, large: Boolean, ordre: Boolean, mettreOrdre: (Boolean) -> Unit, memoires: () -> Unit) {
    val th = LocalTheme.current
    val liaison by m.poste.liaison.collectAsState()
    var menu by remember { mutableStateOf(false) }; var couleurs by remember { mutableStateOf(false) }; var aide by remember { mutableStateOf(false) }
    val texte = when {
        m.source == null -> if (m.cherche) "Recherche des postes…" else "Aucun poste trouvé : touche ici"
        liaison.first == Liaison.Ok -> if (m.cherche) "Recherche…" else "Connecté"
        else -> liaison.second.ifEmpty { "Touche ici pour relier" }
    }
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
            Row(Modifier.weight(1f).panneau(th, 10.dp).clickable { m.choisir = true; if (liaison.first != Liaison.Ok) m.chercher() }.heightIn(min = 48.dp).padding(horizontal = 12.dp, vertical = 5.dp),
                verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(12.dp).clip(CircleShape).background(when (liaison.first) { Liaison.Ok -> Vert; Liaison.Attente -> Jaune; else -> if (m.cherche) Jaune else Rouge }))
                Spacer(Modifier.width(10.dp))
                Column(Modifier.weight(1f)) {
                    Text(m.source?.nom ?: "ATS Mini Console", color = Texte, fontSize = 15.sp, fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    Text(texte, color = th.doux, fontSize = 12.sp, maxLines = 3, lineHeight = 14.sp)
                }
                Text("▾", color = th.doux, fontSize = 16.sp)
            }
            if (!large) Bouton("Mémoires", f = memoires)
            IconePleinEcran(m)
            if (ordre) Bouton("Terminé", principal = true) { mettreOrdre(false) }
            else Box {
                Bouton("☰") { menu = true }
                DropdownMenu(menu, { menu = false }, containerColor = th.sombre, border = BorderStroke(1.dp, th.trait)) {
                    @Composable fun ligne(t: String, f: () -> Unit) = DropdownMenuItem({ Text(t, color = Texte, fontSize = 15.sp) }, { menu = false; f() })
                    ligne("Couleur de fond") { couleurs = true }
                    ligne("Ordre des touches") { mettreOrdre(true) }
                    ligne("Aide") { aide = true }
                }
            }
        }
        if (ordre) Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) { Bouton("Remettre l'ordre d'origine") { m.ordreDefaut() } }
    }
    if (couleurs) Couleurs(m) { couleurs = false }
    if (aide) Aide { aide = false }
}

/** Quatre coins : vers l'extérieur pour passer en plein écran, vers l'intérieur pour en sortir. */
@Composable
private fun IconePleinEcran(m: Modele) {
    val th = LocalTheme.current; val plein = m.pleinEcran
    Box(Modifier.size(46.dp).clip(RoundedCornerShape(10.dp)).background(Color.Black.copy(alpha = .55f)).border(1.dp, th.bord, RoundedCornerShape(10.dp))
        .clickable(onClickLabel = if (plein) "Quitter le plein écran" else "Plein écran", role = Role.Button) { m.basculerPleinEcran() }
        .semantics { contentDescription = if (plein) "Quitter le plein écran" else "Plein écran" }, Alignment.Center) {
        Canvas(Modifier.size(20.dp)) {
            val l = size.width * .36f; val e = 2.2.dp.toPx(); val w = size.width
            for (x in listOf(0f, w)) for (y in listOf(0f, w)) {
                val sx = if (x == 0f) 1 else -1; val sy = if (y == 0f) 1 else -1
                val c = if (plein) Offset(x + sx * l, y + sy * l) else Offset(x, y); val d = if (plein) -1 else 1
                drawLine(Texte, c, c + Offset(d * sx * l, 0f), e, StrokeCap.Round); drawLine(Texte, c, c + Offset(0f, d * sy * l), e, StrokeCap.Round)
            }
        }
    }
}

@Composable
private fun Vitre(m: Modele, e: Etat?, large: Boolean, modifier: Modifier, saisir: () -> Unit) {
    val th = LocalTheme.current
    val mem by m.poste.memoires.collectAsState(); val index by Eibi.index.collectAsState()
    var minute by remember { mutableIntStateOf(Eibi.minutesUtc()) }
    LaunchedEffect(Unit) { while (true) { delay(10_000); minute = Eibi.minutesUtc() } }
    val active = m.active(e)
    val station = remember(e?.hz, e?.mode, active, mem, minute, index) {
        if (e == null) "" else listOfNotNull(mem?.get(active)?.nom?.ifEmpty { null },
            if (e.mode == "FM") null else Eibi.station(e.hz / 1000.0, minute, index)?.let { it.nom + if (it.lng.isBlank()) "" else " (${Eibi.langue(it.lng)})" }).joinToString("  ·  ")
    }
    @Composable fun freq(mod: Modifier, h: Modifier) = Column(mod, horizontalAlignment = Alignment.CenterHorizontally) {
        Box(h.fillMaxWidth().clip(RoundedCornerShape(12.dp)).background(Color(0xFF05090B)).border(1.dp, th.trait, RoundedCornerShape(12.dp))
            .clickable(e != null, "Saisir une fréquence", onClick = saisir).padding(horizontal = 10.dp, vertical = 6.dp)) {
            Afficheur(e?.let { texteFrequence(it.hz, it.mode) } ?: "-----", Modifier.fillMaxSize())
        }
        Text(station.ifEmpty { " " }, color = Texte, fontSize = 14.sp, fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(top = 4.dp))
    }
    val s = e?.let { (9 + (it.rssi - 34) / 6.0).roundToInt().coerceAtLeast(1) } ?: 0
    val signal = if (e == null) "Signal" else (if (e.rssi <= 34) "S$s" else "S9+${e.rssi - 34}") + "  (${e.rssi} dBµV)"
    @Composable fun metres(mod: Modifier) = Column(mod, Arrangement.spacedBy(8.dp)) {
        Metre(signal, e?.let { (it.rssi + 14) / 108f } ?: 0f, listOf(0f to "S1", 24 / 108f to "S5", 48 / 108f to "S9", 68 / 108f to "+20", 88 / 108f to "+40", 1f to "+60"), 48 / 108f, Modifier.fillMaxWidth())
        Metre(if (e == null) "SNR" else "SNR ${e.snr} dB", (e?.snr ?: 0) / 50f, (0..5).map { it / 5f to "${it * 10}" }, 1f, Modifier.fillMaxWidth())
    }
    val fond = modifier.clip(RoundedCornerShape(18.dp)).background(Brush.verticalGradient(listOf(Color(0xFF0A0E11), Color(0xFF020405)))).border(1.dp, th.trait, RoundedCornerShape(18.dp))
    val unite = if (e == null) "" else if (e.mode == "FM") "MHz" else "kHz"
    if (large) Row(fond.padding(horizontal = 18.dp, vertical = 10.dp), Arrangement.spacedBy(16.dp), Alignment.CenterVertically) {
        freq(Modifier.weight(3f).fillMaxHeight(), Modifier.weight(1f))
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Text(e?.bande ?: "—", color = Texte, fontSize = 22.sp, fontWeight = FontWeight.Bold)
            Text(e?.mode ?: "—", color = Jaune, fontSize = 17.sp, fontWeight = FontWeight.Bold)
            Text(unite, color = th.doux, fontSize = 12.sp)
        }
        metres(Modifier.weight(2f))
    } else Column(fond.padding(12.dp), Arrangement.spacedBy(6.dp)) {
        freq(Modifier.fillMaxWidth(), Modifier.height(92.dp))
        Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(14.dp, Alignment.CenterHorizontally)) {
            Text(e?.bande ?: "—", color = Texte, fontSize = 18.sp, fontWeight = FontWeight.Bold)
            Text(e?.mode ?: "—", color = Jaune, fontSize = 18.sp, fontWeight = FontWeight.Bold)
            Text(unite, color = th.doux, fontSize = 14.sp, modifier = Modifier.align(Alignment.CenterVertically))
        }
        metres(Modifier.fillMaxWidth())
    }
}

@Composable
private fun Bandeau(m: Modele, ordre: Boolean) {
    val th = LocalTheme.current
    var heure by remember { mutableStateOf("") }
    LaunchedEffect(Unit) {
        val l = SimpleDateFormat("HH:mm:ss", Locale.FRANCE); val u = SimpleDateFormat("HH:mm", Locale.FRANCE).apply { timeZone = TimeZone.getTimeZone("UTC") }
        while (true) { val d = Date(); heure = "${l.format(d)}   ·   ${u.format(d)} UTC"; delay(1000 - System.currentTimeMillis() % 1000) }
    }
    Box(Modifier.fillMaxWidth().panneau(th, 12.dp).padding(8.dp), Alignment.Center) {
        Text(if (ordre) "Touche une paire, puis celle avec qui l'échanger" else m.message.ifEmpty { heure }, color = Texte, fontSize = 14.sp, fontWeight = FontWeight.SemiBold, textAlign = TextAlign.Center)
    }
}

@Composable
private fun LigneEtat(e: Etat?) {
    val th = LocalTheme.current
    val pile = e?.let { if (it.tension >= 4.35) "USB %.2f V".format(Locale.FRANCE, it.tension) else "Batterie ${((it.tension - 3.3) / .9 * 100).roundToInt().coerceIn(0, 100)} %" }
    Text(if (e == null) "Aucun poste relié" else listOf("Pas ${e.pas}", "Filtre ${e.filtre}", "Vol ${e.volume}", if (e.agc == 0) "AGC auto" else "Att ${e.agc}",
        "Cal " + if (e.mode == "LSB" || e.mode == "USB") "${e.cal} Hz" else "—", pile, "Firmware %d.%02d".format(e.version / 100, e.version % 100)).joinToString("  |  "),
        color = Texte, fontSize = 12.sp, textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth().panneau(th, 12.dp).padding(8.dp))
}

// ---------------------------------------------------------------- boîtes
@Composable
private fun Saisie(m: Modele, e: Etat, fermer: () -> Unit) {
    var t by remember { mutableStateOf("") }; var err by remember { mutableStateOf("") }; val foyer = remember { FocusRequester() }
    LaunchedEffect(Unit) { delay(100); foyer.requestFocus() }
    fun aller() = try { m.poste.aller(destination(t, e)); fermer() } catch (x: IllegalArgumentException) { err = x.message ?: "" }
    Boite("Fréquence", fermer, { Bouton("Annuler", f = fermer); Bouton("Accorder", actif = t.isNotBlank(), principal = true) { aller() } }) {
        Text(if (e.mode == "FM") "En MHz (103,5), ou en kHz pour les ondes courtes (6070)" else "En kHz (7074 ou 14074,5), ou en MHz pour la FM (103,5)", color = LocalTheme.current.doux, fontSize = 14.sp)
        Spacer(Modifier.height(10.dp))
        Champ(t, { t = it; err = "" }, Modifier.fillMaxWidth().focusRequester(foyer), clavier = KeyboardType.Decimal) { aller() }
        if (err.isNotEmpty()) Text(err, color = Rouge, fontSize = 14.sp, modifier = Modifier.padding(top = 8.dp))
    }
}

@Composable
private fun ChoixPoste(m: Modele) {
    var adresse by remember { mutableStateOf("") }; var err by remember { mutableStateOf("") }; val th = LocalTheme.current
    val fermer = { m.choisir = false }
    fun saisir() { err = m.saisirAdresse(adresse) ?: "" }
    Boite("Choix du poste", fermer, { Bouton("Rechercher", actif = !m.cherche) { m.chercher() }; Bouton("Fermer", f = fermer) }) {
        val l = (m.trouves + listOfNotNull(m.source)).distinctBy { it.genre + it.cible }
        for (s in l) Row(Modifier.fillMaxWidth().padding(bottom = 6.dp).clip(RoundedCornerShape(10.dp)).background(if (s == m.source) Jaune.copy(alpha = .12f) else Color.White.copy(alpha = .06f))
            .clickable { m.prendre(s) }.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(s.nom, color = Texte, fontSize = 16.sp, fontWeight = FontWeight.Bold)
                Text(when (s.genre) { "usb" -> "Câble USB"; "ble" -> "Bluetooth"; else -> "Wi-Fi · ${s.cible}" }, color = th.doux, fontSize = 13.sp)
            }
            if (s == m.source) Text("choisi", color = Jaune, fontSize = 13.sp)
        }
        if (m.cherche) Row(verticalAlignment = Alignment.CenterVertically) {
            CircularProgressIndicator(Modifier.size(20.dp), color = Jaune, strokeWidth = 2.dp); Text("  Recherche en Wi-Fi, en Bluetooth et en USB…", color = Texte, fontSize = 14.sp)
        } else if (l.isEmpty()) Text("Aucun poste trouvé. Il doit être allumé, tout près, avec Bluetooth sur « Ad hoc » ; ou sur le même Wi-Fi, avec TCP Mode sur « Ad hoc » ; ou branché en USB, avec USB Mode sur « Ad hoc ».", color = Texte, fontSize = 14.sp)
        Spacer(Modifier.height(14.dp))
        Text("Ou saisir l'adresse affichée sur le poste :", color = th.doux, fontSize = 13.sp)
        Spacer(Modifier.height(6.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Champ(adresse, { adresse = it; err = "" }, Modifier.weight(1f), "192.168.…", KeyboardType.Uri) { saisir() }
            Bouton("Relier", actif = adresse.isNotBlank()) { saisir() }
        }
        if (err.isNotEmpty()) Text(err, color = Rouge, fontSize = 14.sp)
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Couleurs(m: Modele, fermer: () -> Unit) {
    val avant = remember { m.couleur }
    var hsv by remember { mutableStateOf(FloatArray(3).also { android.graphics.Color.colorToHSV(avant.toInt(), it) }) }
    fun choisir(c: Long) { m.colorer(c, false); hsv = FloatArray(3).also { android.graphics.Color.colorToHSV(c.toInt(), it) } }
    val annuler = { m.colorer(avant, false); fermer() }
    Boite("Couleur de fond", annuler, { Bouton("Annuler", f = annuler); Bouton("Garder", principal = true) { m.colorer(m.couleur); fermer() } }) {
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            for ((nom, c) in COULEURS) Row(Modifier.clip(RoundedCornerShape(10.dp)).background(Color.Black.copy(alpha = .4f))
                .border(1.5.dp, if (m.couleur == c) Jaune else LocalTheme.current.bord, RoundedCornerShape(10.dp)).clickable { choisir(c) }.padding(horizontal = 11.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(20.dp).clip(CircleShape).background(Color(c)).border(1.dp, Color(0xFFD5DDE2), CircleShape)); Text("  $nom", color = Texte, fontSize = 14.sp)
            }
        }
        Spacer(Modifier.height(12.dp))
        for ((i, nom, mx) in listOf(Triple(0, "Teinte", 359f), Triple(1, "Vivacité", 1f), Triple(2, "Clarté", 1f))) Row(verticalAlignment = Alignment.CenterVertically) {
            Text(nom, color = Texte, fontSize = 14.sp, modifier = Modifier.width(72.dp))
            Slider(hsv[i], { v -> hsv = hsv.copyOf().also { it[i] = v }; m.colorer(android.graphics.Color.HSVToColor(hsv).toLong() and 0xFFFFFFFF, false) }, valueRange = 0f..mx)
        }
    }
}

@Composable
private fun Aide(fermer: () -> Unit) = Boite("Aide", fermer, { Bouton("Fermer", f = fermer) }) {
    @Composable fun t(s: String) = Text(s, color = Jaune, fontSize = 16.sp, fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 10.dp, bottom = 4.dp))
    @Composable fun p(s: String) = Text(s, color = Texte, fontSize = 14.sp, lineHeight = 20.sp, modifier = Modifier.padding(bottom = 6.dp))
    t("Relier le poste")
    p("En Wi-Fi : le poste et cet appareil doivent être sur le même réseau. Sur le poste : Settings → Wi-Fi → AP+Connect ou Connect, puis Settings → TCP Mode → Ad hoc. Un seul appareil à la fois peut piloter le poste en Wi-Fi : cette appli rend la liaison quand tu la quittes.")
    p("En Bluetooth : marche partout, même dehors sans Wi-Fi. Sur le poste : Settings → Bluetooth → Ad hoc. Ici : touche le nom du poste en haut, puis Rechercher, et choisis la ligne « Bluetooth ». Le poste n'accepte qu'un appareil à la fois : ferme les autres applis qui le pilotent.")
    p("Par USB : relie le poste à cet appareil avec un câble USB-C (adaptateur OTG s'il le faut). Sur le poste : Settings → USB Mode → Ad hoc. Android demande une autorisation la première fois.")
    t("Écouter la FM (VHF, 64 à 108 MHz)")
    p("Le plus rapide : touche l'afficheur, puis tape la fréquence en MHz, par exemple 103,5. Le poste passe tout seul sur la bande VHF, en FM.")
    p("Avec les touches : Bande + ou Bande − jusqu'à ce que VHF s'affiche, puis Cherche + pour aller à la station suivante. Pour la molette, choisis un pas de 100k avec Pas.")
    p("Déplie l'antenne du poste. Le son sort du poste : règle-le avec Vol. S'il reste muet, touche Son. Pour garder la station : « Modifier… », ajoute-la, puis « Écrire dans le poste ».")
    t("Piloter")
    p("Molette : tourne du doigt pour changer la fréquence ; un toucher vaut le bouton du poste. Touche l'afficheur pour taper une fréquence.")
    p("Cherche avance jusqu'à la station suivante ; un nouvel appui arrête.")
    t("Mémoires")
    p("Un toucher accorde le poste. « Modifier… » ouvre la liste ; rien n'est changé dans le poste avant « Écrire dans le poste ».")
    t("Son")
    p("Le son sort seulement du poste.")
    t("Firmware du poste")
    p("L'appli est essayée avec le firmware 2.48. Sa version est affichée en bas de l'écran.")
    p("• 2.42 à 2.47 : devrait marcher, en Wi-Fi et en USB ; pas essayé.\n• 2.39 à 2.41 : Wi-Fi possible, mais sans les noms des mémoires ; pas essayé.\n• Avant 2.39 : pas de pilotage en Wi-Fi, il faut mettre le poste à jour.")
    p("Mise à jour : à partir de la 2.40, en Wi-Fi par Settings → Update FW sur le poste (il installe une version plus récente que la 2.48, pas encore essayée ici). Avant la 2.40, avec le câble USB.")
}
