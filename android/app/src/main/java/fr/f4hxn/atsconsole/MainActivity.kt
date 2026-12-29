package fr.f4hxn.atsconsole

import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.hardware.usb.UsbManager
import android.os.Bundle
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.core.content.ContextCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat

class MainActivity : ComponentActivity() {
    private val m: Modele by viewModels()
    private val accord = "fr.f4hxn.atsconsole.USB"

    private val usb = object : BroadcastReceiver() {
        override fun onReceive(c: Context, i: Intent) {
            when (i.action) {
                accord -> if (i.getBooleanExtra(UsbManager.EXTRA_PERMISSION_GRANTED, false)) m.relier() else m.dire("Accès USB refusé : touche le poste pour redemander")
                UsbManager.ACTION_USB_DEVICE_DETACHED -> if (m.source?.genre == "usb") m.poste.fermer()
            }
        }
    }

    private val bluetooth = registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { m.bluetoothRepondu(Bluetooth.autorise(this)) }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val sombre = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT)       // le fond du thème continue sous les barres d'Android
        enableEdgeToEdge(sombre, sombre)
        if (android.os.Build.VERSION.SDK_INT >= 29) window.isNavigationBarContrastEnforced = false
        ContextCompat.registerReceiver(this, usb, IntentFilter(accord).apply { addAction(UsbManager.ACTION_USB_DEVICE_DETACHED) }, ContextCompat.RECEIVER_EXPORTED)
        m.demanderUsb = { s ->
            val g = getSystemService(Context.USB_SERVICE) as UsbManager
            val drapeau = if (android.os.Build.VERSION.SDK_INT >= 31) PendingIntent.FLAG_MUTABLE else 0
            g.deviceList[s.cible]?.let { g.requestPermission(it, PendingIntent.getBroadcast(this, 0, Intent(accord).setPackage(packageName), drapeau)) }
        }
        m.demanderBluetooth = { bluetooth.launch(Bluetooth.PERMISSIONS) }
        if (savedInstanceState == null) branche(intent)
        setContent {
            val liaison by m.poste.liaison.collectAsState()
            LaunchedEffect(liaison.first) {
                if (liaison.first == Liaison.Ok) window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                else window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            }
            LaunchedEffect(m.pleinEcran) {
                val c = WindowCompat.getInsetsController(window, window.decorView)
                c.systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
                if (m.pleinEcran) c.hide(WindowInsetsCompat.Type.systemBars()) else c.show(WindowInsetsCompat.Type.systemBars())
            }
            Ecran(m)
        }
    }

    /** Poste branché en USB : Android ouvre l'appli et donne l'accès. Adresse passée à l'ouverture : pour les essais. */
    private fun branche(i: Intent?) {
        if (i?.action == UsbManager.ACTION_USB_DEVICE_ATTACHED) Recherche.usb(this).firstOrNull()?.let { m.prendre(it) }
        i?.getStringExtra("hote")?.let { m.saisirAdresse(it) }
    }

    override fun onNewIntent(intent: Intent) { super.onNewIntent(intent); branche(intent) }
    override fun onStart() { super.onStart(); m.auPremierPlan(true) }
    override fun onStop() { if (!isChangingConfigurations) m.auPremierPlan(false); super.onStop() }
    override fun onDestroy() { unregisterReceiver(usb); m.demanderUsb = {}; m.demanderBluetooth = {}; super.onDestroy() }
}
