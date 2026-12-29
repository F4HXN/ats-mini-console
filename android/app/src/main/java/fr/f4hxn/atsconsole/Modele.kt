package fr.f4hxn.atsconsole

import android.app.Application
import android.content.Context
import android.hardware.usb.UsbManager
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** Paires de touches : textes, commandes (null : action de l'appli), répétition. */
class Touches(val cle: String, val moins: String, val plus: String, val cmdMoins: String?, val cmdPlus: String?, val repete: Boolean = false)

val TOUCHES = listOf(
    Touches("bande", "Bande −", "Bande +", null, null), Touches("mode", "Mode −", "Mode +", "m", "M"),
    Touches("pas", "Pas −", "Pas +", "s", "S"), Touches("filtre", "Filtre −", "Filtre +", "w", "W"),
    Touches("recherche", "Cherche −", "Cherche +", null, null), Touches("memoire", "Mém −", "Mém +", null, null),
    Touches("volume", "Vol −", "Vol +", "v", "V", true), Touches("muet", "Muet", "Son", null, null),
    Touches("agc", "AGC −", "AGC +", "a", "A"), Touches("ecran", "Lum −", "Lum +", "l", "L", true),
    Touches("veille", "Éteindre", "Allumer", "O", "o"), Touches("cal", "Cal −", "Cal +", "i", "I", true)).associateBy { it.cle }

const val COULEUR = 0xFF3A444D
val COULEURS = listOf("Anthracite" to COULEUR, "Bleu" to 0xFF07507A, "Bleu nuit" to 0xFF1B2A5C, "Turquoise" to 0xFF0A5E62, "Vert" to 0xFF1C5A3A,
    "Violet" to 0xFF472A72, "Bordeaux" to 0xFF6A1F35, "Brun" to 0xFF5A3D26, "Noir" to 0xFF121416)

/** Tout ce qui survit à une rotation de l'écran : poste, réglages, recherche, mémoires en cours de modification. */
class Modele(app: Application) : AndroidViewModel(app) {
    private val prefs = app.getSharedPreferences("console", Context.MODE_PRIVATE)
    val poste = Poste(app)
    var source by mutableStateOf<Source?>(null); private set
    var trouves by mutableStateOf<List<Source>>(emptyList()); private set
    var cherche by mutableStateOf(false); private set
    /** Plusieurs postes trouvés : c'est à l'utilisateur de choisir. */
    var choisir by mutableStateOf(false)
    var message by mutableStateOf(""); private set
    var couleur by mutableStateOf(prefs.getLong("couleur", COULEUR)); private set
    var ordre by mutableStateOf(lireOrdre()); private set
    var pleinEcran by mutableStateOf(prefs.getBoolean("pleinEcran", true)); private set
    var volumeAvant by mutableStateOf(0); private set
    private var muetA = 0L
    private var bandeVisee = 0; private var bandeA = 0L
    var rappelee by mutableStateOf<Int?>(null); private set
    /** Mémoires en cours de modification ; null quand l'éditeur est fermé. */
    var brouillon by mutableStateOf<Map<Int, Memoire>?>(null)
    var origine: Map<Int, Memoire> = emptyMap(); private set
    var compteRendu by mutableStateOf<Pair<Boolean, String>?>(null)
    var demanderUsb: (Source) -> Unit = {}
    var demanderBluetooth: () -> Unit = {}
    private var devant = false
    private var effacer: Job? = null

    init {
        poste.dire = { t -> viewModelScope.launch { dire(t) } }
        viewModelScope.launch { Eibi.charger(app) }
        viewModelScope.launch {                                                   // une lecture des mémoires par liaison
            poste.liaison.collect { if (it.first == Liaison.Ok && poste.memoires.value == null) { delay(300); poste.lireMemoires() } }
        }
        viewModelScope.launch {
            poste.etat.collect { if (it != null && it.volume > 0 && volumeAvant > 0 && System.currentTimeMillis() - muetA > 1500) volumeAvant = 0 }
        }
        source = lireSource("source")
    }

    fun dire(t: String) {
        message = t
        effacer?.cancel(); effacer = viewModelScope.launch { delay(5000); message = "" }
    }

    // ---- réglages
    private fun lireOrdre(): List<String> {
        val o = prefs.getString("ordre", "")!!.split(",").filter { it in TOUCHES }.distinct()
        return o + TOUCHES.keys.filter { it !in o }
    }
    fun colorer(c: Long, garder: Boolean = true) { couleur = c; if (garder) prefs.edit().putLong("couleur", c).apply() }
    fun echanger(a: String, b: String) {
        ordre = ordre.map { if (it == a) b else if (it == b) a else it }
        prefs.edit().putString("ordre", ordre.joinToString(",")).apply()
    }
    fun ordreDefaut() { ordre = TOUCHES.keys.toList(); prefs.edit().remove("ordre").apply() }
    fun basculerPleinEcran() { pleinEcran = !pleinEcran; prefs.edit().putBoolean("pleinEcran", pleinEcran).apply() }

    private fun json(s: Source) = JSONObject().put("genre", s.genre).put("cible", s.cible).put("nom", s.nom)
    private fun lire(o: JSONObject) = Source(o.getString("genre"), o.getString("cible"), o.getString("nom"))
    private fun lireSource(cle: String) = try { prefs.getString(cle, null)?.let { lire(JSONObject(it)) } } catch (_: Exception) { null }
    private fun connus(): List<Source> = try { JSONArray(prefs.getString("connus", "[]")).let { a -> (0 until a.length()).map { lire(a.getJSONObject(it)) } } } catch (_: Exception) { emptyList() }

    // ---- choix du poste
    fun chercher(demander: Boolean = true) {
        if (cherche) return
        if (demander && !Bluetooth.autorise(getApplication())) { demanderBluetooth(); return }      // la recherche reprend après la réponse
        cherche = true
        viewModelScope.launch {
            trouves = Recherche.tout(getApplication(), connus())
            cherche = false
            if (source == null) when (trouves.size) {
                0 -> {}
                1 -> prendre(trouves[0])
                else -> choisir = true
            }
        }
    }

    fun prendre(s: Source) {
        choisir = false
        source = s; rappelee = null; volumeAvant = 0
        val e = prefs.edit().putString("source", json(s).toString())
        if (s.genre == "wifi") e.putString("connus", JSONArray((listOf(s) + connus().filter { it.cible != s.cible }).take(8).map { json(it) }).toString())
        e.apply()
        relier()
    }

    fun saisirAdresse(t: String): String? {
        val a = t.trim().removePrefix("http://").trimEnd('/')
        if (!Regex("[A-Za-z0-9.\\-]+(:\\d{1,5})?").matches(a)) return "Adresse illisible"
        prendre(Source("wifi", a, a)); return null
    }

    fun relier() {
        val s = source ?: return
        if (!devant) return
        if (s.genre == "usb") {
            val g = getApplication<Application>().getSystemService(Context.USB_SERVICE) as UsbManager
            val d = g.deviceList[s.cible] ?: g.deviceList.values.firstOrNull { it.vendorId == VID_ESPRESSIF }      // le nom change à chaque branchement
            if (d == null) { poste.fermer(); dire("Aucun poste branché en USB"); return }
            val vrai = s.copy(cible = d.deviceName); source = vrai
            if (g.hasPermission(d)) poste.ouvrir(vrai) else { poste.fermer(); demanderUsb(vrai) }
        } else if (s.genre == "ble" && !Bluetooth.autorise(getApplication())) { poste.fermer(); demanderBluetooth() }
        else poste.ouvrir(s)
    }

    /** Réponse à la demande d'accès au Bluetooth. Refusé : le Wi-Fi et l'USB marchent quand même. */
    fun bluetoothRepondu(oui: Boolean) {
        if (source?.genre == "ble" && !choisir) { if (oui) relier() else dire("Accès au Bluetooth refusé : autorise « Appareils à proximité » pour cette appli") }
        else chercher(false)
    }

    /** En arrière-plan la liaison est rendue : le poste n'en accepte qu'une en Wi-Fi. Une écriture en cours va d'abord au bout. */
    fun auPremierPlan(oui: Boolean) {
        if (devant == oui) return
        devant = oui
        if (oui) { if (source == null) { if (trouves.isEmpty()) chercher() } else if (poste.liaison.value.first != Liaison.Ok) relier() }
        else viewModelScope.launch(Dispatchers.Default) {
            poste.occupe.first { it != "Écriture des mémoires" }
            if (!devant) poste.fermer()
        }
    }

    override fun onCleared() { poste.fermer() }

    // ---- touches
    fun touche(t: Touches, plus: Boolean) {
        val e = poste.etat.value
        when (t.cle) {
            "bande" -> if (e != null) {
                val t0 = System.currentTimeMillis()
                // appuis rapprochés : le poste n'a pas encore répondu
                val rang = if (t0 - bandeA < 1500) bandeVisee else rangBande(e.bande, e.hz)
                if (rang < 0) return
                val (cible, commandes) = versBande(rang, if (plus) 1 else -1)
                bandeVisee = cible; bandeA = t0; poste.envoyer(commandes)
            }
            "recherche" -> if (poste.occupe.value == "Recherche") poste.interrompre() else if (e != null) poste.chercher(if (plus) 1 else -1)
            "memoire" -> {
                val tri = poste.memoires.value?.keys?.sorted().orEmpty()
                if (tri.isEmpty() || e == null) return
                val k = tri.indexOf(active(e) ?: rappelee ?: -1)
                rappeler(tri[if (k < 0) (if (plus) 0 else tri.size - 1) else Math.floorMod(k + if (plus) 1 else -1, tri.size)])
            }
            "muet" -> if (e != null) {
                if (!plus && e.volume > 0 && volumeAvant == 0) { volumeAvant = e.volume; muetA = System.currentTimeMillis(); poste.envoyer("v".repeat(e.volume)) }
                else if (plus && volumeAvant > 0) { poste.envoyer("V".repeat(maxOf(0, volumeAvant - e.volume))); volumeAvant = 0 }
            }
            else -> poste.envoyer((if (plus) t.cmdPlus else t.cmdMoins)!!)
        }
    }

    fun active(e: Etat?): Int? {
        if (e == null) return null
        val p = poste.memoires.value.orEmpty().filter { it.value.hz == e.hz && it.value.mode == e.mode }.keys
        return if (rappelee in p) rappelee else p.minOrNull()
    }

    fun rappeler(n: Int) {
        val m = poste.memoires.value?.get(n) ?: return
        if (poste.etat.value != null && poste.aller(m)) { bandeA = 0; rappelee = n; dire("Mémoire %02d  %s".format(n, m.nom)) }
    }

    // ---- modification des mémoires
    fun modifier() { poste.memoires.value?.let { origine = it; brouillon = it } }
    fun change() = brouillon != null && brouillon != origine

    fun ecrire() {
        val b = brouillon ?: return
        val ok = poste.ecrireMemoires(origine, b, { copie(it) }) { ok, t -> viewModelScope.launch { compteRendu = Pair(ok, t); if (ok) { origine = b; brouillon = b } } }
        if (!ok) dire("Une opération est déjà en cours")
    }

    fun relire() {
        if (poste.lireMemoires()) viewModelScope.launch {
            poste.occupe.first { it.isEmpty() }
            poste.memoires.value?.let { origine = it; if (brouillon != null) brouillon = it }
        }
    }

    /** Copie d'avant écriture, dans le dossier de l'appli. */
    private fun copie(m: Map<Int, Memoire>) {
        val d = File(getApplication<Application>().getExternalFilesDir(null) ?: getApplication<Application>().filesDir, "sauvegardes")
        d.mkdirs()
        File(d, "memoires-" + SimpleDateFormat("yyyyMMdd-HHmmss", Locale.ROOT).format(Date()) + ".csv").writeText(ecrireCsv(m))
    }
}
