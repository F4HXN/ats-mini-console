package fr.f4hxn.atsconsole

import android.content.Context
import android.hardware.usb.UsbManager
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.nsd.NsdManager
import android.net.nsd.NsdServiceInfo
import android.net.wifi.WifiManager
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.withContext
import java.io.IOException
import java.net.Inet4Address
import java.net.InetSocketAddress
import java.net.Socket
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit

const val VID_ESPRESSIF = 0x303A

/** Recherche des postes, sans rien connaître à l'avance : USB, Bluetooth, annonces du réseau, puis balayage du réseau local. */
object Recherche {
    fun usb(ctx: Context): List<Source> = (ctx.getSystemService(Context.USB_SERVICE) as UsbManager).deviceList.values
        .filter { it.vendorId == VID_ESPRESSIF }.map { Source("usb", it.deviceName, "USB" + if (it.deviceName.length > 3) " " + it.deviceName.takeLast(3) else "") }

    suspend fun tout(ctx: Context, connus: List<Source>): List<Source> = withContext(Dispatchers.IO) {
        val bluetooth = async { Bluetooth.postes(ctx) }
        val r = usb(ctx).toMutableList()
        fun vus() = r.map { it.cible }
        for ((nom, ip) in annonces(ctx)) if (ip !in vus() && (nom.contains("ats", true) || estAts(ip, 2500))) r += Source("wifi", ip, nom)
        for (c in connus) if (c.genre == "wifi" && c.cible !in vus() && estAts(c.cible.substringBefore(':'), 4000)) r += c
        if (r.none { it.genre == "wifi" }) r += balayer(ctx).map { Source("wifi", it, "ATS Mini ${it.substringAfterLast('.')}") }
        r + bluetooth.await()
    }

    /** Services web annoncés sur le réseau (mDNS) : nom, adresse. */
    private fun annonces(ctx: Context): List<Pair<String, String>> {
        val nsd = ctx.getSystemService(Context.NSD_SERVICE) as? NsdManager ?: return emptyList()
        val verrou = (ctx.applicationContext.getSystemService(Context.WIFI_SERVICE) as? WifiManager)?.createMulticastLock("ats")
        val file = LinkedBlockingQueue<NsdServiceInfo>()
        val ecoute = object : NsdManager.DiscoveryListener {
            override fun onStartDiscoveryFailed(t: String, e: Int) {}
            override fun onStopDiscoveryFailed(t: String, e: Int) {}
            override fun onDiscoveryStarted(t: String) {}
            override fun onDiscoveryStopped(t: String) {}
            override fun onServiceFound(s: NsdServiceInfo) { file.add(s) }
            override fun onServiceLost(s: NsdServiceInfo) {}
        }
        val r = mutableListOf<Pair<String, String>>()
        try {
            verrou?.acquire()
            nsd.discoverServices("_http._tcp", NsdManager.PROTOCOL_DNS_SD, ecoute)
            val fin = System.nanoTime() + 5_000_000_000
            while (true) {
                val reste = (fin - System.nanoTime()) / 1_000_000
                if (reste <= 0) break
                val s = file.poll(reste, TimeUnit.MILLISECONDS) ?: break
                val rep = LinkedBlockingQueue<String>()                  // une résolution à la fois : Android n'en accepte pas plus
                @Suppress("DEPRECATION")
                nsd.resolveService(s, object : NsdManager.ResolveListener {
                    override fun onResolveFailed(i: NsdServiceInfo, e: Int) { rep.add("") }
                    override fun onServiceResolved(i: NsdServiceInfo) { rep.add((i.host as? Inet4Address)?.hostAddress ?: "") }
                })
                rep.poll(2500, TimeUnit.MILLISECONDS)?.takeIf { it.isNotEmpty() }?.let { r += Pair(s.serviceName, it) }
            }
        } catch (_: RuntimeException) {
        } finally {
            try { nsd.stopServiceDiscovery(ecoute) } catch (_: RuntimeException) {}
            try { verrou?.release() } catch (_: RuntimeException) {}
        }
        return r
    }

    /** La page d'accueil du poste porte son nom ; ne touche pas à la liaison de pilotage. */
    private fun estAts(ip: String, delai: Int): Boolean = try {
        Socket().use { s ->
            s.connect(InetSocketAddress(ip, 80), delai); s.soTimeout = delai
            s.getOutputStream().write("GET / HTTP/1.0\r\nHost: $ip\r\nConnection: close\r\n\r\n".toByteArray())
            val b = ByteArray(20000); var n = 0
            while (n < b.size) { val k = s.getInputStream().read(b, n, b.size - n); if (k < 0) break; n += k
                                 if (String(b, 0, n).let { it.contains("ats-mini", true) || it.contains("ats mini", true) }) return true }
            false
        }
    } catch (_: IOException) { false }

    private suspend fun balayer(ctx: Context): List<String> = coroutineScope {
        val moi = adresse(ctx) ?: return@coroutineScope emptyList()
        val base = moi.substringBeforeLast('.'); val places = Semaphore(40)
        (1..254).map { "$base.$it" }.filter { it != moi }.map { ip ->
            async(Dispatchers.IO) {
                places.withPermit {
                    val ouvert = try { Socket().use { it.connect(InetSocketAddress(ip, 80), 1500) }; true } catch (_: IOException) { false }
                    if (ouvert && estAts(ip, 6000)) ip else null
                }
            }
        }.awaitAll().filterNotNull()
    }

    /** Adresse privée de cet appareil sur le Wi-Fi ou l'Ethernet : le réseau mobile et les VPN ne sont jamais balayés. */
    private fun adresse(ctx: Context): String? {
        val g = ctx.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        @Suppress("DEPRECATION")
        for (n in g.allNetworks) {
            val c = g.getNetworkCapabilities(n) ?: continue
            if (c.hasTransport(NetworkCapabilities.TRANSPORT_VPN) || !(c.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) || c.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET))) continue
            g.getLinkProperties(n)?.linkAddresses?.map { it.address }?.firstOrNull { it is Inet4Address && it.isSiteLocalAddress }?.let { return it.hostAddress }
        }
        return null
    }
}
