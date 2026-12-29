package fr.f4hxn.atsconsole

import android.Manifest
import android.annotation.SuppressLint
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattDescriptor
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothProfile
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanResult
import android.bluetooth.le.ScanSettings
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.os.ParcelUuid
import java.io.IOException
import java.util.UUID
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit

/** Service série Nordic, ouvert par le poste quand son Bluetooth est sur « Ad hoc ». */
private val SERVICE = UUID.fromString("6E400001-B5A3-F393-E0A9-E50E24DCCA9E")
private val VERS_POSTE = UUID.fromString("6E400002-B5A3-F393-E0A9-E50E24DCCA9E")
private val DU_POSTE = UUID.fromString("6E400003-B5A3-F393-E0A9-E50E24DCCA9E")
private val ABONNEMENT = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb")

@SuppressLint("MissingPermission")
object Bluetooth {
    val PERMISSIONS: Array<String> =
        if (Build.VERSION.SDK_INT >= 31) arrayOf(Manifest.permission.BLUETOOTH_SCAN, Manifest.permission.BLUETOOTH_CONNECT)
        else arrayOf(Manifest.permission.ACCESS_FINE_LOCATION)

    fun adaptateur(ctx: Context): BluetoothAdapter? = (ctx.getSystemService(Context.BLUETOOTH_SERVICE) as? BluetoothManager)?.adapter
    fun autorise(ctx: Context) = PERMISSIONS.all { ctx.checkSelfPermission(it) == PackageManager.PERMISSION_GRANTED }

    /** Postes à portée. Tri fait ici : le filtre d'Android ne rend rien sur certains téléphones. */
    fun postes(ctx: Context, duree: Long = 6000): List<Source> {
        if (!autorise(ctx)) return emptyList()
        val r = ConcurrentHashMap<String, String>()
        val rappel = object : ScanCallback() {
            override fun onScanResult(type: Int, s: ScanResult) {
                if (s.scanRecord?.serviceUuids?.contains(ParcelUuid(SERVICE)) != true) return
                val nom = s.scanRecord?.deviceName ?: s.device.name
                if (nom != null) r[s.device.address] = nom else r.putIfAbsent(s.device.address, "ATS Mini")
            }
        }
        try {
            val a = adaptateur(ctx)?.takeIf { it.isEnabled }?.bluetoothLeScanner ?: return emptyList()
            a.startScan(null, ScanSettings.Builder().setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY).build(), rappel)
            try { Thread.sleep(duree) } finally { a.stopScan(rappel) }
        } catch (_: RuntimeException) {}                                          // Bluetooth coupé pendant la recherche
        return r.map { Source("ble", it.key, it.value) }
    }
}

/** Liaison Bluetooth LE. Les réponses d'Android arrivent sur un autre fil : tout passe par des files. */
@SuppressLint("MissingPermission")
internal class LienBle(ctx: Context, adresse: String) : Lien {
    private val recus = LinkedBlockingQueue<ByteArray>()
    private val etapes = LinkedBlockingQueue<String>()
    private val ecrits = LinkedBlockingQueue<Boolean>()
    @Volatile private var coupe = false
    @Volatile private var paquet = 20
    private val gatt: BluetoothGatt
    private val sortie: BluetoothGattCharacteristic

    private val rappel = object : BluetoothGattCallback() {
        override fun onConnectionStateChange(g: BluetoothGatt, status: Int, etat: Int) {
            if (etat == BluetoothProfile.STATE_CONNECTED) etapes.add("relié")
            else if (etat == BluetoothProfile.STATE_DISCONNECTED) { coupe = true; etapes.add("coupé"); ecrits.add(false) }
        }
        override fun onMtuChanged(g: BluetoothGatt, mtu: Int, status: Int) {
            if (status == BluetoothGatt.GATT_SUCCESS) paquet = mtu - 3
            etapes.add("mtu")
        }
        override fun onServicesDiscovered(g: BluetoothGatt, status: Int) { etapes.add("services") }
        override fun onDescriptorWrite(g: BluetoothGatt, d: BluetoothGattDescriptor, status: Int) {
            etapes.add(if (status == BluetoothGatt.GATT_SUCCESS) "abonné" else "refusé")
        }
        override fun onCharacteristicWrite(g: BluetoothGatt, c: BluetoothGattCharacteristic, status: Int) { ecrits.add(status == BluetoothGatt.GATT_SUCCESS) }
        @Deprecated("Android 12 et avant")
        @Suppress("DEPRECATION")
        override fun onCharacteristicChanged(g: BluetoothGatt, c: BluetoothGattCharacteristic) { if (Build.VERSION.SDK_INT < 33) recus.add(c.value.copyOf()) }
        override fun onCharacteristicChanged(g: BluetoothGatt, c: BluetoothGattCharacteristic, v: ByteArray) { recus.add(v) }
    }

    init {
        if (!Bluetooth.autorise(ctx)) throw IOException("autorisation refusée")
        val a = Bluetooth.adaptateur(ctx)?.takeIf { it.isEnabled } ?: throw IOException("éteint sur cet appareil")
        gatt = a.getRemoteDevice(adresse).connectGatt(ctx, false, rappel, BluetoothDevice.TRANSPORT_LE) ?: throw IOException("liaison impossible")
        try {
            attendre("relié", 12_000)
            if (gatt.requestMtu(247)) attendre("mtu", 5000)
            if (!gatt.discoverServices()) throw IOException("le poste ne répond pas")
            attendre("services", 10_000)
            val s = gatt.getService(SERVICE)
            val entree = s?.getCharacteristic(DU_POSTE); val versPoste = s?.getCharacteristic(VERS_POSTE)
            val d = entree?.getDescriptor(ABONNEMENT)
            if (entree == null || versPoste == null || d == null) throw IOException("mets le Bluetooth du poste sur « Ad hoc »")
            sortie = versPoste
            gatt.setCharacteristicNotification(entree, true)
            if (Build.VERSION.SDK_INT >= 33) gatt.writeDescriptor(d, BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE)
            else @Suppress("DEPRECATION") { d.value = BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE; gatt.writeDescriptor(d) }
            attendre("abonné", 5000)
        } catch (e: Exception) { fermer(); throw e }
    }

    private fun attendre(etape: String, delai: Long) {
        val fin = System.nanoTime() + delai * 1_000_000
        while (true) {
            val e = etapes.poll(fin - System.nanoTime(), TimeUnit.NANOSECONDS)
            if (e == etape) return
            if (e == null || e == "coupé" || e == "refusé") throw IOException("le poste ne répond pas")
        }
    }

    override fun lire(t: ByteArray): Int {
        val o = recus.poll(300, TimeUnit.MILLISECONDS) ?: return if (coupe) -1 else 0
        o.copyInto(t); return o.size
    }

    /** Une ligne (mémoire, fréquence) part d'un bloc ; les commandes d'une lettre partent une par une. */
    override fun ecrire(o: ByteArray) {
        val taille = if (o.last() == '\r'.code.toByte()) paquet else 1
        for (i in o.indices step taille) envoyer(o.copyOfRange(i, minOf(i + taille, o.size)))
    }

    private fun envoyer(o: ByteArray) {
        repeat(20) {
            if (coupe) throw IOException("liaison coupée")
            ecrits.clear()
            val parti = if (Build.VERSION.SDK_INT >= 33) gatt.writeCharacteristic(sortie, o, BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE) == 0
                else @Suppress("DEPRECATION") run { sortie.writeType = BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE; sortie.value = o; gatt.writeCharacteristic(sortie) }
            if (parti) { ecrits.poll(400, TimeUnit.MILLISECONDS); Thread.sleep(15); return }
            Thread.sleep(50)                                                      // Android encore occupé par l'envoi d'avant
        }
        throw IOException("écriture Bluetooth impossible")
    }

    override fun fermer() { coupe = true; try { gatt.disconnect(); gatt.close() } catch (_: RuntimeException) {} }
}
