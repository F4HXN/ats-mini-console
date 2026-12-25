package fr.f4hxn.atsconsole

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.layout.*
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.*

val Jaune = Color(0xFFFFE014); val Vert = Color(0xFF3DFF5A); val Rouge = Color(0xFFFF4D4D); val Texte = Color(0xFFF2F8FC); val Encre = Color(0xFF071018)

/** Couleurs tirées du fond choisi ; un fond trop clair est assombri pour garder le texte lisible. */
class Theme(fond: Long) {
    private val t: Float; private val s: Float; private val l: Float
    init {
        val c = Color(fond); val mx = max(c.red, max(c.green, c.blue)); val mn = min(c.red, min(c.green, c.blue)); val d = mx - mn
        val lum = (mx + mn) / 2
        s = if (d < 1e-4f) 0f else d / (1 - abs(2 * lum - 1))
        t = if (d < 1e-4f) 0f else ((60 * when (mx) { c.red -> (c.green - c.blue) / d; c.green -> (c.blue - c.red) / d + 2; else -> (c.red - c.green) / d + 4 }) + 360) % 360
        l = lum.coerceIn(.07f, .30f)
    }
    private fun c(lum: Float, k: Float = 1f) = Color.hsl(t, (s * k).coerceIn(0f, 1f), lum.coerceIn(0f, 1f))
    val haut = c(l * 1.28f); val milieu = c(l); val bas = c(l * .6f)
    val doux = c(.80f, .7f); val trait = c(.42f, .7f); val clair = c(.75f, .7f); val choisi = c(.30f); val sombre = c(.11f)
    val bord = clair.copy(alpha = .32f)
}
val LocalTheme = compositionLocalOf { Theme(COULEUR) }

private val SEGMENTS = mapOf('0' to "abcdef", '1' to "bc", '2' to "abged", '3' to "abgcd", '4' to "fgbc", '5' to "afgcd", '6' to "afgedc",
    '7' to "abc", '8' to "abcdefg", '9' to "abcdfg", '-' to "g")

/** Fréquence en chiffres à sept segments, segments éteints visibles en filigrane. */
@Composable
fun Afficheur(texte: String, modifier: Modifier) = Canvas(modifier.semantics { contentDescription = "Fréquence $texte" }) {
    val chiffres = texte.filter { it != '.' }
    val n = max(chiffres.length, 7)
    var h = size.height * .84f
    if (h * .54f * 1.24f * n > size.width * .96f) h = size.width * .96f / n / 1.24f / .54f
    val l = h * .54f; val pas = l * 1.24f; val e = h * .115f; val j = e * .14f; val m = e / 2
    val x0 = (size.width - pas * chiffres.length) / 2 + h * .07f; val y0 = (size.height - h) / 2
    fun p(x: Float, y: Float) = Offset(x0 + x - .07f * y, y0 + y)
    var x = -pas
    for (c in texte) {
        if (c == '.') { drawCircle(Jaune, e * .62f, p(x + l + (pas - l) / 2, h - e * .55f)); continue }
        x += pas
        for (nom in "abcdefg") {
            val pts = if (nom in "agd") {
                val y = when (nom) { 'a' -> m; 'g' -> h / 2; else -> h - m }; val g = x + m + j; val d = x + l - m - j
                listOf(p(g, y), p(g + m, y - m), p(d - m, y - m), p(d, y), p(d - m, y + m), p(g + m, y + m))
            } else {
                val cx = x + if (nom in "fe") m else l - m
                val a = (if (nom in "fb") m else h / 2) + j; val b = (if (nom in "fb") h / 2 else h - m) - j
                listOf(p(cx, a), p(cx + m, a + m), p(cx + m, b - m), p(cx, b), p(cx - m, b - m), p(cx - m, a + m))
            }
            val tr = Path().apply { moveTo(pts[0].x, pts[0].y); pts.drop(1).forEach { lineTo(it.x, it.y) }; close() }
            drawPath(tr, if (nom in SEGMENTS[c].orEmpty()) Jaune else Jaune.copy(alpha = .06f))
        }
    }
}

/** Barre à segments graduée, rouge à partir de « chaud ». */
@Composable
fun Metre(titre: String, valeur: Float, reperes: List<Pair<Float, String>>, chaud: Float, modifier: Modifier) {
    val th = LocalTheme.current
    Column(modifier, horizontalAlignment = Alignment.CenterHorizontally) {
        Text(titre, color = Texte, fontSize = 13.sp, fontWeight = FontWeight.Bold, maxLines = 1)
        BoxWithConstraints(Modifier.fillMaxWidth().height(15.dp)) {
            val l = maxWidth
            for ((x, t) in reperes) Text(t, color = th.doux, fontSize = 9.sp, maxLines = 1, lineHeight = 11.sp,
                textAlign = androidx.compose.ui.text.style.TextAlign.Center, modifier = Modifier.width(28.dp).offset(x = (l - 28.dp) * x))
        }
        Canvas(Modifier.fillMaxWidth().padding(horizontal = 12.dp).height(13.dp)) {
            val n = 40; val w = size.width / n; val allumes = (valeur.coerceIn(0f, 1f) * n).roundToInt()
            for (i in 0 until n) drawRoundRect((if ((i + .5f) / n > chaud) Rouge else Vert).copy(alpha = if (i < allumes) 1f else .15f),
                Offset(i * w + w * .1f, 0f), Size(w * .8f, size.height), CornerRadius(w * .15f))
        }
    }
}

/** Tourner du doigt : accord, un cran tous les 15° ; toucher : bouton du poste. */
@Composable
fun Molette(modifier: Modifier, cran: (Int) -> Unit, clic: () -> Unit) {
    var angle by remember { mutableFloatStateOf(0f) }
    val cranA by rememberUpdatedState(cran); val clicA by rememberUpdatedState(clic)
    val vibre = LocalHapticFeedback.current
    Canvas(modifier.aspectRatio(1f).semantics { contentDescription = "Molette d'accord" }.pointerInput(Unit) {
        awaitEachGesture {
            fun a(o: Offset) = Math.toDegrees(atan2(o.y - size.height / 2.0, o.x - size.width / 2.0)).toFloat()
            val d = awaitFirstDown(); d.consume()
            var prec = a(d.position); var cumul = 0f; var bouge = false
            while (true) {
                val c = awaitPointerEvent().changes.firstOrNull { it.id == d.id } ?: break
                if (!c.pressed) { c.consume(); if (!bouge) clicA(); break }
                val n = a(c.position); val e = ((n - prec + 540) % 360) - 180
                prec = n; angle += e; cumul += e; c.consume()
                if ((c.position - d.position).getDistance() > viewConfiguration.touchSlop) bouge = true
                while (abs(cumul) >= 15) { val s = if (cumul > 0) 1 else -1; cranA(s); vibre.performHapticFeedback(HapticFeedbackType.TextHandleMove); cumul -= 15 * s; bouge = true }
            }
        }
    }) {
        val r = size.minDimension / 2 * .95f; val c = center
        fun q(deg: Float, k: Float) = c + Offset(cos(Math.toRadians(deg.toDouble())).toFloat(), sin(Math.toRadians(deg.toDouble())).toFloat()) * (r * k)
        drawCircle(Color.Black.copy(alpha = .25f), r * 1.04f, c)
        drawCircle(Color(0xFF07121B), r, c)
        for (i in 0 until 60) drawLine(Color(0xFF4A555C), q(i * 6 + angle, .93f), q(i * 6 + angle, .98f), r * .012f)
        drawCircle(Brush.linearGradient(listOf(Color(0xFF4A5A66), Color(0xFF2B3740), Color(0xFF1A2329)), c - Offset(r * .6f, r), c + Offset(r * .6f, r)), r * .86f, c)
        drawCircle(Color(0xFF7D94A3), r * .86f, c, style = Stroke(r * .01f))
        val g = q(angle - 90, .55f)
        drawCircle(Brush.radialGradient(0f to Color(0xFF0B1114), .8f to Color(0xFF141C21), 1f to Color(0xFF2C3A44), center = g, radius = r * .2f), r * .2f, g)
        drawCircle(Color(0xFF8FA6B4), r * .2f, g, style = Stroke(r * .008f))
    }
}
