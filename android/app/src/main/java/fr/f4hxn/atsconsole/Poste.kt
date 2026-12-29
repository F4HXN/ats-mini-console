package fr.f4hxn.atsconsole

import android.content.Context
import android.hardware.usb.UsbConstants
import android.hardware.usb.UsbDevice
import android.hardware.usb.UsbManager
import kotlinx.coroutines.flow.MutableStateFlow
import java.io.IOException
import java.net.InetSocketAddress
import java.net.Socket
import java.net.SocketTimeoutException
import java.util.concurrent.Executors
import kotlin.concurrent.thread
import kotlin.math.abs
import kotlin.math.min

/** Un poste trouvé ou saisi. genre : « wifi » (cible = adresse), « ble » (cible = adresse Bluetooth) ou « usb » (cible = nom du périphérique). */
data class Source(val genre: String, val cible: String, val nom: String)

enum class Liaison { Coupee, Attente, Ok }

internal interface Lien {
    /** Octets lus, 0 si rien n'est arrivé, −1 si la liaison est coupée. */
    fun lire(t: ByteArray): Int
    fun ecrire(o: ByteArray)
    fun fermer()
}

private class LienWifi(cible: String) : Lien {
    private val s = Socket()
    init {
        val hote = cible.substringBefore(':'); val port = cible.substringAfter(':', "60000").toIntOrNull() ?: 60000
        try { s.connect(InetSocketAddress(hote, port), 8000) } catch (e: IOException) { s.close(); throw e }
        s.soTimeout = 300; s.tcpNoDelay = true
    }
    override fun lire(t: ByteArray) = try { s.getInputStream().read(t) } catch (_: SocketTimeoutException) { 0 }
    override fun ecrire(o: ByteArray) { s.getOutputStream().write(o) }
    override fun fermer() { try { s.close() } catch (_: IOException) {} }
}

/** Port série USB de l'ESP32-S3 (CDC-ACM), sans bibliothèque. */
private class LienUsb(g: UsbManager, d: UsbDevice) : Lien {
    private val donnees = (0 until d.interfaceCount).map { d.getInterface(it) }.firstOrNull { it.interfaceClass == UsbConstants.USB_CLASS_CDC_DATA }
        ?: throw IOException("port série absent")
    private val controle = (0 until d.interfaceCount).map { d.getInterface(it) }.firstOrNull { it.interfaceClass == UsbConstants.USB_CLASS_COMM }
    private val points = (0 until donnees.endpointCount).map { donnees.getEndpoint(it) }.filter { it.type == UsbConstants.USB_ENDPOINT_XFER_BULK }
    private val entree = points.first { it.direction == UsbConstants.USB_DIR_IN }
    private val sortie = points.first { it.direction == UsbConstants.USB_DIR_OUT }
    private val c = g.openDevice(d) ?: throw IOException("accès USB refusé")
    @Volatile private var ferme = false

    init {
        val ok = (controle == null || c.claimInterface(controle, true)) && c.claimInterface(donnees, true)
        if (!ok) { c.close(); throw IOException("port USB déjà utilisé") }
        val n = controle?.id ?: 0
        c.controlTransfer(0x21, 0x20, 0, n, byteArrayOf(0, 0xC2.toByte(), 1, 0, 0, 0, 8), 7, 1000)      // 115200 8N1
        c.controlTransfer(0x21, 0x22, 3, n, null, 0, 1000)                                              // DTR et RTS
    }
    private var vide = 0L
    override fun lire(t: ByteArray): Int {
        val debut = System.nanoTime()
        val n = c.bulkTransfer(entree, t, t.size, 300)
        if (n >= 0) return n
        // débranché : l'échec est immédiat, alors qu'une attente sans données dure 300 ms
        vide = if (System.nanoTime() - debut < 50_000_000) vide + 1 else 0
        if (ferme || vide > 20) return -1
        if (vide > 0) Thread.sleep(20)
        return 0
    }
    override fun ecrire(o: ByteArray) {
        var i = 0
        while (i < o.size) {
            val n = c.bulkTransfer(sortie, o, i, min(64, o.size - i), 2000)
            if (n <= 0) throw IOException("écriture USB impossible")
            i += n
        }
    }
    override fun fermer() {
        if (ferme) return
        ferme = true
        c.releaseInterface(donnees); controle?.let { c.releaseInterface(it) }; c.close()
    }
}

/** Liaison avec un poste à la fois. La lecture a son fil ; les suites de commandes en ont un autre. */
class Poste(private val ctx: Context) {
    private val usb = ctx.getSystemService(Context.USB_SERVICE) as UsbManager
    val liaison = MutableStateFlow(Pair(Liaison.Coupee, ""))
    val etat = MutableStateFlow<Etat?>(null)
    /** null : pas encore lues. */
    val memoires = MutableStateFlow<Map<Int, Memoire>?>(null)
    val occupe = MutableStateFlow("")
    var dire: (String) -> Unit = {}

    private val envois = Executors.newSingleThreadExecutor()
    private val verrou = Any()
    private class Session { @Volatile var arret = false; @Volatile var lien: Lien? = null }
    @Volatile private var session: Session? = null
    @Volatile private var stopOp = false
    @Volatile private var nbEtats = 0
    @Volatile private var collecte: MutableMap<Int, Memoire>? = null
    @Volatile private var derniereErreur: String? = null
    private var op: Thread? = null

    // ---- liaison
    fun ouvrir(s: Source) {
        fermer()
        val n = Session(); session = n
        liaison.value = Pair(Liaison.Attente, "Connexion à ${s.nom}…")
        thread(name = "poste") { boucle(s, n) }
    }

    fun fermer() {
        val s = session; session = null
        stopOp = true
        etat.value = null; memoires.value = null
        liaison.value = Pair(Liaison.Coupee, "")
        if (s != null) { s.arret = true; thread { couper(s) } }
    }

    private fun couper(s: Session) = synchronized(verrou) {
        val l = s.lien; s.lien = null
        if (l != null) {
            // l'USB garde sa session : on arrête la ligne d'état avant de partir
            if (l is LienUsb && nbEtats > 0) try { l.ecrire("t".toByteArray()) } catch (_: IOException) {}
            l.fermer()
        }
    }

    private fun ecrire(texte: String): Boolean = synchronized(verrou) {
        val l = session?.lien ?: return false
        try { l.ecrire(texte.toByteArray(Charsets.US_ASCII)); true } catch (_: IOException) { false }
    }

    fun envoyer(texte: String) { envois.execute { ecrire(texte) } }

    private fun boucle(src: Source, s: Session) {
        fun annoncer(l: Liaison, t: String) { if (session === s) liaison.value = Pair(l, t) }
        while (!s.arret) {
            nbEtats = 0
            val l = try {
                when (src.genre) {
                    "usb" -> LienUsb(usb, usb.deviceList[src.cible] ?: throw IOException("poste débranché"))
                    "ble" -> LienBle(ctx, src.cible)
                    else -> LienWifi(src.cible)
                }
            } catch (e: Exception) {
                annoncer(Liaison.Coupee, when (src.genre) {
                    "usb" -> "USB : ${e.message}"
                    "ble" -> "Bluetooth : ${e.message}, nouvel essai…"
                    else -> "${src.cible} ne répond pas, nouvel essai… Hors de chez toi, choisis le poste en Bluetooth"
                })
                dormir(s, 4000); continue
            }
            val garde = synchronized(verrou) { if (s.arret) false else { s.lien = l; true } }
            if (!garde) { l.fermer(); return }
            val raison = lire(src, s, l, ::annoncer)
            if (s.arret) return
            stopOp = true
            couper(s)
            if (session === s) etat.value = null
            annoncer(Liaison.Coupee, raison)
            dormir(s, 5000)
        }
    }


    private fun dormir(s: Session, ms: Long) { val fin = maintenant() + ms; while (!s.arret && maintenant() < fin) Thread.sleep(50) }
    private fun maintenant() = System.nanoTime() / 1_000_000

    /** Lit jusqu'à la coupure ; renvoie la raison. */
    private fun lire(src: Source, s: Session, l: Lien, annoncer: (Liaison, String) -> Unit): String {
        val wifi = src.genre == "wifi"
        var derniere = maintenant()
        // en USB et en Bluetooth la ligne d'état peut déjà être active : on écoute avant de la demander (« t » l'inverse)
        if (wifi) ecrire("t")
        var relance = derniere + if (wifi) 3000 else 1200
        var signale = false; var recu = false
        val t = ByteArray(4096); val ligne = StringBuilder()
        while (!s.arret) {
            val n = try { l.lire(t) } catch (_: IOException) { return "Liaison perdue, reconnexion…" }
            if (n < 0) return if (recu || !wifi) "Liaison perdue, reconnexion…"
                              else "Le poste refuse la liaison : un autre appareil le pilote déjà, ou TCP Mode est éteint"
            if (n > 0) recu = true
            for (i in 0 until n) {
                val c = t[i].toInt().toChar()
                if (c != '\n') { if (ligne.length < 4000) ligne.append(c); continue }
                if (session === s && traiter(ligne.toString().trim())) {
                    derniere = maintenant(); relance = derniere + 3000
                    if (nbEtats == 1) { annoncer(Liaison.Ok, "Connecté"); signale = false }
                }
                ligne.setLength(0)
            }
            val m = maintenant()
            if (m > relance) { ecrire("t"); relance = m + 3000 }
            if (m - derniere > 7000 && !signale) {
                signale = true; nbEtats = 0
                annoncer(Liaison.Coupee, "Pas d'état reçu : dans le poste, Settings → ${when (src.genre) { "usb" -> "USB Mode"; "ble" -> "Bluetooth"; else -> "TCP Mode" }} → Ad hoc")
            }
        }
        return ""
    }

    private fun traiter(l: String): Boolean {
        val e = Etat.lire(l)
        if (e != null) { etat.value = e; nbEtats++; return true }
        if (l.startsWith("#")) lireMemoire(l)?.let { (n, m) -> collecte?.let { c -> synchronized(c) { c[n] = m } } }
        else if (l.startsWith("Error:")) {
            derniereErreur = l.drop(6).trim()
            if (derniereErreur!!.startsWith("Frequency is out of range")) dire("Fréquence hors de la bande en cours")
        }
        return false
    }

    // ---- suites de commandes, une seule à la fois
    private fun lancer(nom: String, f: () -> Unit): Boolean {
        if (op?.isAlive == true) { dire("Une opération est déjà en cours"); return false }
        stopOp = false
        occupe.value = nom
        op = thread(name = "operation") { try { f() } finally { occupe.value = "" } }
        return true
    }

    fun interrompre() { stopOp = true }

    private fun attendre(delai: Long, condition: (Etat) -> Boolean): Boolean {
        val fin = maintenant() + delai
        while (maintenant() < fin && !stopOp) {
            if (etat.value?.let(condition) == true) return true
            Thread.sleep(40)
        }
        return false
    }

    /** Liste complète, ou null. Le poste l'envoie d'un bloc : deux lignes d'état après, elle est finie. */
    private fun lireListe(): Map<Int, Memoire>? {
        val c = sortedMapOf<Int, Memoire>(); collecte = c
        val depart = nbEtats; val t0 = maintenant()
        val ok = ecrire("$") && attendre(10_000) { nbEtats >= depart + 3 && maintenant() - t0 > 1200 }
        collecte = null
        return if (ok) synchronized(c) { c.toMap() } else null
    }

    fun lireMemoires() = lancer("Lecture des mémoires") {
        val l = lireListe()
        if (l == null) dire("Mémoires non lues : le poste n'a pas répondu") else memoires.value = l
    }

    /** Écrit seulement les différences, puis relit et compare. rendre(réussi, compte rendu). */
    fun ecrireMemoires(avant: Map<Int, Memoire>, apres: Map<Int, Memoire>, copie: (Map<Int, Memoire>) -> Unit, rendre: (Boolean, String) -> Unit) =
        lancer("Écriture des mémoires") {
            val changes = (avant.keys + apres.keys).sorted().filter { avant[it] != apres[it] }
            val actuelles = lireListe()
            if (actuelles == null) { rendre(false, "Rien n'est écrit : le poste ne répond pas."); return@lancer }
            if (actuelles != avant) {
                memoires.value = actuelles
                rendre(false, "Rien n'est écrit : les mémoires du poste ont changé depuis la lecture. Touche « Relire », puis refais tes changements.")
                return@lancer
            }
            try { copie(actuelles) } catch (e: IOException) { rendre(false, "Rien n'est écrit : copie de secours impossible (${e.message})."); return@lancer }
            derniereErreur = null
            for ((i, n) in changes.withIndex()) {
                val m = apres[n]
                dire("Écriture ${i + 1}/${changes.size}…")
                val l = if (m != null) "%02d,%s,%d,%s,%s".format(java.util.Locale.ROOT, n, m.bande, m.hz, m.mode, m.nom)
                        else "%02d,%s,0,%s,".format(java.util.Locale.ROOT, n, avant.getValue(n).bande, avant.getValue(n).mode)
                if (stopOp || !ecrire("#$l\r")) break
                Thread.sleep(200)
            }
            val relues = lireListe()
            if (relues == null) { rendre(false, "Écriture envoyée, mais la relecture a échoué : relis le poste."); return@lancer }
            memoires.value = relues
            val faux = (relues.keys + apres.keys).sorted().filter { relues[it] != apres[it] }
            if (faux.isEmpty()) rendre(true, "${changes.size} mémoire(s) modifiée(s), relues identiques.")
            else rendre(false, "Mémoires différentes après écriture : ${faux.joinToString()}" + (derniereErreur?.let { " ($it)" } ?: ""))
        }

    /** Bande au plus court, puis mode, puis fréquence. */
    fun aller(m: Memoire) = lancer("Accord") {
        val e = etat.value ?: return@lancer
        val cible = rangBande(m.bande, m.hz); val actuel = rangBande(e.bande, e.hz)
        if (cible < 0 || actuel < 0) { dire("Bande ${m.bande} inconnue"); return@lancer }
        if (cible != actuel) {
            val n = BANDES.size; val avance = Math.floorMod(cible - actuel, n); val pas = min(avance, n - avance)
            repeat(pas) { ecrire(if (avance <= n / 2) "B" else "b"); Thread.sleep(30) }
            if (!attendre(4000L + 150 * pas) { it.bande == m.bande && rangBande(it.bande, it.hz) == cible }) {
                dire("Le poste n'est pas passé sur la bande ${m.bande}"); return@lancer
            }
        }
        val cur = etat.value?.mode ?: m.mode
        if (cur != m.mode && cur in CYCLE_MODES && m.mode in CYCLE_MODES) {
            ecrire(if (Math.floorMod(CYCLE_MODES.indexOf(m.mode) - CYCLE_MODES.indexOf(cur), 3) == 1) "M" else "m")
            if (!attendre(3000) { it.mode == m.mode }) { dire("Le poste n'est pas passé en ${m.mode}"); return@lancer }
        }
        ecrire("F${m.hz}\r")
    }

    /** Avance pas à pas jusqu'à un signal net. Le poste donne 2 mesures par seconde : c'est lent mais sûr. */
    fun chercher(sens: Int) = lancer("Recherche") {
        val depart = etat.value?.hz ?: return@lancer
        var quitte = false
        repeat(400) {
            val avant = etat.value
            if (stopOp || avant == null || !ecrire(if (sens > 0) "R" else "r") || !attendre(2000) { it !== avant && abs(it.hz - avant.hz) > 0 }) {
                dire("Recherche arrêtée"); return@lancer
            }
            val e = etat.value ?: return@lancer
            val net = if (e.mode == "FM") e.rssi >= 20 && e.snr >= 10 else e.snr >= 12
            quitte = quitte || !net                                    // sortir d'abord de la station de départ
            if (e.hz == depart) { dire("Aucune autre station nette"); return@lancer }
            if (net && quitte) { dire("Station trouvée"); return@lancer }
        }
        dire("Aucune autre station nette")
    }
}
