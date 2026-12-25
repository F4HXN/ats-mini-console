package fr.f4hxn.atsconsole

import android.content.Context
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.withContext
import java.io.File
import java.net.HttpURLConnection
import java.net.URL

/**
 * Identification des stations OC/PO d'après la base EiBi (horaires mondiaux des émissions).
 * Le fichier « courant.csv » est pris sur la copie de rtl-sdr.fr/eibi, mis en cache dans
 * l'appli et rafraîchi tous les 10 jours. Source des données : http://www.eibispace.de
 */
object Eibi {
    /** Une émission : plage horaire UTC (minutes), nom, langue, cible. */
    data class Emission(val deb: Int, val fin: Int, val nom: String, val lng: String, val cible: String)

    /** Station trouvée : nom, langue, cible, et nombre d'autres stations sur la même fréquence à cette heure. */
    data class Station(val nom: String, val lng: String, val cible: String, val autres: Int)

    private const val ADRESSE = "https://rtl-sdr.fr/eibi/courant.csv"
    private const val MAX_AGE_MS = 10L * 86_400_000L

    /** Index : kHz entier -> émissions. Vide tant que la base n'est pas chargée. */
    val index = MutableStateFlow<Map<Int, List<Emission>>>(emptyMap())

    /** Quelques codes de langue EiBi vers un libellé lisible (les autres restent tels quels). */
    private val langues = mapOf(
        "E" to "anglais", "F" to "français", "G" to "allemand", "S" to "espagnol", "A" to "arabe",
        "C" to "chinois", "R" to "russe", "I" to "italien", "P" to "portugais", "D" to "néerlandais",
        "TU" to "turc", "V" to "vietnamien", "Q" to "persan", "HI" to "hindi", "J" to "japonais",
        "K" to "coréen", "U" to "ourdou", "PO" to "polonais", "SW" to "swahili", "GR" to "grec",
    )

    fun langue(code: String): String = langues[code] ?: code

    /** Télécharge si besoin (copie de rtl-sdr.fr) puis lit la base dans un fil d'E/S. À appeler au démarrage. */
    suspend fun charger(ctx: Context) = withContext(Dispatchers.IO) {
        val f = File(ctx.filesDir, "eibi.csv")
        val frais = f.exists() && f.length() > 10_000 && System.currentTimeMillis() - f.lastModified() < MAX_AGE_MS
        if (!frais) telecharger(f)
        if (f.exists()) index.value = lire(f)
    }

    private fun telecharger(dest: File) {
        try {
            val c = (URL(ADRESSE).openConnection() as HttpURLConnection).apply {
                connectTimeout = 15_000; readTimeout = 20_000
                setRequestProperty("User-Agent", "ats-mini-console")
            }
            try {
                if (c.responseCode != 200) return
                val octets = c.inputStream.use { it.readBytes() }
                if (octets.size > 10_000) {
                    val tmp = File(dest.parentFile, "eibi.tmp")
                    tmp.writeBytes(octets)
                    tmp.renameTo(dest)
                }
            } finally { c.disconnect() }
        } catch (_: Exception) { /* hors ligne : on garde l'ancien cache s'il existe */ }
    }

    private fun minutes(hhmm: String): Int = hhmm.substring(0, 2).toInt() * 60 + hhmm.substring(2, 4).toInt()

    private fun lire(f: File): Map<Int, List<Emission>> {
        val m = HashMap<Int, MutableList<Emission>>()
        try {
            f.bufferedReader(Charsets.ISO_8859_1).useLines { lignes ->
                var premiere = true
                for (ligne in lignes) {
                    if (premiere) { premiere = false; continue }   // en-tête (largeurs de colonnes)
                    val c = ligne.split(';')
                    if (c.size < 7 || c[0].isBlank() || c[4].isBlank()) continue
                    val k = c[0].toDoubleOrNull()?.let { Math.round(it).toInt() } ?: continue
                    val plage = c[1].trim()
                    val (deb, fin) = try { minutes(plage.substring(0, 4)) to minutes(plage.substring(5, 9)) }
                                     catch (_: Exception) { 0 to 1440 }
                    m.getOrPut(k) { mutableListOf() }.add(Emission(deb, fin, c[4].trim(), c[5].trim(), c[6].trim()))
                }
            }
        } catch (_: Exception) { return emptyMap() }
        return m
    }

    /** Minutes UTC depuis minuit. */
    fun minutesUtc(): Int {
        val cal = java.util.Calendar.getInstance(java.util.TimeZone.getTimeZone("UTC"))
        return cal.get(java.util.Calendar.HOUR_OF_DAY) * 60 + cal.get(java.util.Calendar.MINUTE)
    }

    /** Station(s) émettant sur kHz à l'heure UTC donnée : exact d'abord, puis ±1, ±2 kHz. */
    fun station(khz: Double, minUtc: Int, idx: Map<Int, List<Emission>> = index.value): Station? {
        if (idx.isEmpty()) return null
        val k = Math.round(khz).toInt()
        for (ecart in 0..2) {
            val dks = if (ecart == 0) listOf(0) else listOf(ecart, -ecart)
            val trouves = ArrayList<Emission>()
            val vus = HashSet<String>()
            for (dk in dks) for (e in idx[k + dk] ?: emptyList()) {
                val actif = if (e.deb <= e.fin) minUtc in e.deb until e.fin
                            else minUtc >= e.deb || minUtc < e.fin
                if (actif && vus.add(e.nom)) trouves.add(e)
            }
            if (trouves.isNotEmpty()) {
                val e = trouves[0]
                return Station(e.nom, e.lng, e.cible, trouves.size - 1)
            }
        }
        return null
    }
}
