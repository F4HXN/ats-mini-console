package fr.f4hxn.atsconsole

import kotlin.math.roundToLong

/** Protocole « Ad hoc » du firmware 2.48 : bandes, ligne d'état, mémoires. Sans Android, essayé par ProtocoleTest. */
const val NOM_MAX = 9
const val MEMOIRES_MAX = 99
val CYCLE_MODES = listOf("LSB", "USB", "AM")          // hors FM
val MODES = listOf("FM", "AM", "LSB", "USB")

class Bande(val nom: String, val min: Long, val max: Long)

/** Dans l'ordre du firmware (Menu.cpp) : le poste ne connaît que « bande suivante / précédente ». */
val BANDES = listOf(
    Bande("VHF", 64000000, 108000000), Bande("ALL", 150000, 30000000), Bande("11M", 25600000, 26100000),
    Bande("13M", 21500000, 21900000), Bande("15M", 18900000, 19100000), Bande("16M", 17400000, 18100000),
    Bande("19M", 15100000, 15900000), Bande("22M", 13500000, 13900000), Bande("25M", 11000000, 13000000),
    Bande("31M", 9000000, 11000000), Bande("41M", 7000000, 9000000), Bande("49M", 5000000, 7000000),
    Bande("60M", 4000000, 5100000), Bande("75M", 3500000, 4000000), Bande("90M", 3000000, 3500000),
    Bande("MW3", 1700000, 3500000), Bande("MW2", 495000, 1701000), Bande("MW1", 150000, 1800000),
    Bande("160M", 1800000, 2000000), Bande("80M", 3500000, 4000000), Bande("40M", 7000000, 7300000),
    Bande("30M", 10000000, 10200000), Bande("20M", 14000000, 14400000), Bande("17M", 18000000, 18200000),
    Bande("15M", 21000000, 21500000), Bande("12M", 24800000, 25000000), Bande("10M", 28000000, 29700000),
    Bande("CB", 25000000, 28000000))
val NOMS_BANDES = BANDES.map { it.nom }.distinct()

/** « 15M » existe deux fois (radiodiffusion et radioamateur) : la fréquence départage. */
fun rangBande(nom: String, hz: Long): Int {
    val rangs = BANDES.indices.filter { BANDES[it].nom == nom }
    return rangs.firstOrNull { hz in BANDES[it].min..BANDES[it].max } ?: rangs.firstOrNull() ?: -1
}

/** Ordre des touches Bande − et Bande + : la fréquence monte toujours. Dans le poste, les bandes de radiodiffusion sont
 *  rangées en descendant et les bandes amateur en montant. MW1 → 11M, ALL, VHF, 160M → 12M, CB, 10M. */
val BANDES_MONTANTES = (17 downTo 0) + (18..25) + listOf(27, 26)

/** Bande voisine en montant (1) ou en descendant (-1) : rang visé, commandes pour y aller au plus court. */
fun versBande(actuel: Int, sens: Int): Pair<Int, String> {
    val n = BANDES.size
    val cible = BANDES_MONTANTES[Math.floorMod(BANDES_MONTANTES.indexOf(actuel) + sens, n)]
    val avance = Math.floorMod(cible - actuel, n)
    return cible to if (avance <= n / 2) "B".repeat(avance) else "b".repeat(n - avance)
}

/** Bande proposée pour une fréquence : la plus étroite, radioamateur d'abord en BLU. */
fun bandePour(hz: Long, mode: String): String? {
    if (mode == "FM") return if (hz in BANDES[0].min..BANDES[0].max) "VHF" else null
    val blu = mode == "LSB" || mode == "USB"
    return BANDES.indices.filter { it > 0 && hz in BANDES[it].min..BANDES[it].max }
        .minWithOrNull(compareBy({ if (blu) it < 18 else it >= 18 }, { BANDES[it].max - BANDES[it].min }))?.let { BANDES[it].nom }
}

data class Memoire(val bande: String, val hz: Long, val mode: String, val nom: String)

/** Mêmes règles que le firmware ; null si la mémoire est valable. */
fun erreurMemoire(m: Memoire): String? = when {
    m.bande !in NOMS_BANDES -> "bande inconnue"
    m.mode !in MODES -> "mode inconnu"
    BANDES.none { it.nom == m.bande && m.hz in it.min..it.max } -> "fréquence hors de la bande ${m.bande}"
    (m.mode == "FM") != (m.bande == "VHF") -> "la FM va avec la bande VHF, et elle seule"
    m.nom.length > NOM_MAX -> "nom trop long ($NOM_MAX caractères au plus)"
    m.nom.any { it !in ' '..'~' } -> "nom sans accent ni caractère spécial"
    else -> null
}

/** Ligne d'état : version,fréq,BFO,cal,bande,mode,pas,filtre,agc,volume,rssi,snr,capa,tension,séquence. */
class Etat(val version: Int, freq: Long, bfo: Int, val cal: Int, val bande: String, val mode: String, val pas: String,
           val filtre: String, val agc: Int, val volume: Int, val rssi: Int, val snr: Int, val tension: Double) {
    val hz: Long = if (mode == "FM") freq * 10_000 else freq * 1000 + if (mode == "LSB" || mode == "USB") bfo else 0

    companion object {
        fun lire(ligne: String): Etat? {
            val c = ligne.trim().split(",")
            if (c.size != 15) return null
            return try {
                Etat(c[0].toInt(), c[1].toLong(), c[2].toInt(), c[3].toInt(), c[4], c[5], c[6], c[7], c[8].toInt(), c[9].toInt(),
                     c[10].toInt(), c[11].toInt(), c[13].toDouble())
            } catch (_: NumberFormatException) { null }
        }
    }
}

/** « #NN,BANDE,Hz,MODE[,nom] » */
fun lireMemoire(ligne: String): Pair<Int, Memoire>? {
    if (!ligne.startsWith("#")) return null
    val c = ligne.drop(1).split(",", limit = 5)
    if (c.size < 4) return null
    return Pair(c[0].toIntOrNull() ?: return null, Memoire(c[1], c[2].toLongOrNull() ?: return null, c[3], c.getOrElse(4) { "" }))
}

fun texteFrequence(hz: Long, mode: String): String =
    when (mode) {
        "FM" -> "%d.%02d".format(java.util.Locale.ROOT, hz / 1_000_000, hz % 1_000_000 / 10_000)
        "LSB", "USB" -> "%d.%02d".format(java.util.Locale.ROOT, hz / 1000, hz % 1000 / 10)
        else -> "${hz / 1000}"
    }

/** Hz → texte à modifier : MHz en FM, kHz sinon, sans perdre un seul hertz. */
fun texteHz(hz: Long, mode: String): String {
    val u = if (mode == "FM") 1_000_000L else 1000L
    val d = (hz % u).toString().padStart(if (mode == "FM") 6 else 3, '0').trimEnd('0')
    return "${hz / u}" + if (d.isEmpty()) "" else ",$d"
}

fun lireHz(texte: String, mode: String): Long? =
    texte.filterNot { it.isWhitespace() || it == '\u202f' }.replace(',', '.').toDoubleOrNull()
        ?.takeIf { it.isFinite() && it in 0.0..1e9 }?.let { (it * if (mode == "FM") 1_000_000 else 1000).roundToLong() }

/** Fréquence tapée → où aller : garde la bande en cours si elle convient. Lève IllegalArgumentException avec l'explication. */
fun destination(texte: String, e: Etat): Memoire {
    var mode = e.mode
    var hz = lireHz(texte, mode)
    if (hz != null && mode == "FM" && hz > 108_000_000) { mode = "AM"; hz = lireHz(texte, "AM") }        // kHz tapés en FM
    else if (hz != null && mode != "FM" && hz in 64_000..108_000) { mode = "FM"; hz *= 1000 }             // MHz tapés hors FM
    require(hz != null && hz > 0) { "Fréquence illisible" }
    val reste = erreurMemoire(Memoire(e.bande, hz, mode, "")) == null && rangBande(e.bande, hz) == rangBande(e.bande, e.hz)
    val bande = if (reste) e.bande else bandePour(hz, mode)
    require(bande != null) { "Fréquence hors des bandes du poste" }
    return Memoire(bande, hz, mode, "")
}

fun ecrireCsv(m: Map<Int, Memoire>): String = "# Mémoires ATS Mini : numéro,bande,Hz,mode,nom\n" +
    m.toSortedMap().entries.joinToString("") { (n, x) ->
        val nom = if (x.nom.any { it == ',' || it == '"' }) "\"" + x.nom.replace("\"", "\"\"") + "\"" else x.nom
        "$n,${x.bande},${x.hz},${x.mode},$nom\n"
    }

/** Lève IllegalArgumentException avec le numéro de ligne si le fichier n'est pas bon : jamais de lecture partielle. */
fun lireCsv(texte: String): Map<Int, Memoire> {
    val r = sortedMapOf<Int, Memoire>()
    texte.removePrefix("\uFEFF").lines().forEachIndexed { i, l ->
        if (l.isBlank() || l.trimStart().startsWith("#")) return@forEachIndexed
        val c = l.split(",", limit = 5)
        val n = c[0].trim().toIntOrNull(); val hz = c.getOrNull(2)?.trim()?.toLongOrNull()
        require(n != null && hz != null && c.size >= 4) { "ligne ${i + 1} illisible" }
        var nom = c.getOrElse(4) { "" }.trim()
        if (nom.length >= 2 && nom.startsWith('"') && nom.endsWith('"')) nom = nom.substring(1, nom.length - 1).replace("\"\"", "\"")
        val m = Memoire(c[1].trim(), hz, c[3].trim(), nom)
        val err = erreurMemoire(m) ?: if (n !in 1..MEMOIRES_MAX || n in r) "numéro invalide ou en double" else null
        require(err == null) { "ligne ${i + 1} : $err" }
        r[n] = m
    }
    return r
}
