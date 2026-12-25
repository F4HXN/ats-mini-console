package fr.f4hxn.atsconsole

import org.junit.Assert.*
import org.junit.Test

class ProtocoleTest {
    private fun etat(l: String) = Etat.lire(l)!!
    private val fm = etat("248,10350,0,0,VHF,FM,100k,Auto,0,34,65,24,0,4.02,1")
    private val usb = etat("248,7074,500,-30,40M,USB,1k,2.2k,0,34,12,2,0,4.02,1")

    @Test fun etats() {
        assertEquals(103_500_000L, fm.hz); assertEquals(7_074_500L, usb.hz)
        assertNull(Etat.lire("248,1,2")); assertNull(Etat.lire("a,b,c,d,e,f,g,h,i,j,k,l,m,n,o"))
    }
    @Test fun memoires() {
        assertEquals(Pair(2, Memoire("40M", 7074000, "USB", "FT8, 40")), lireMemoire("#02,40M,7074000,USB,FT8, 40"))
        assertEquals("", lireMemoire("#07,15M,18950000,AM")!!.second.nom); assertNull(lireMemoire("#x,1"))
        assertNull(erreurMemoire(Memoire("VHF", 103500000, "FM", "NOM")))
        assertNotNull(erreurMemoire(Memoire("40M", 103500000, "FM", ""))); assertNotNull(erreurMemoire(Memoire("40M", 7074000, "USB", "été")))
        assertNotNull(erreurMemoire(Memoire("40M", 7074000, "USB", "TROPLONGNOM")))
    }
    @Test fun bandes() {
        assertEquals(24, rangBande("15M", 21074000)); assertEquals(4, rangBande("15M", 18950000))
        assertEquals("40M", bandePour(7074000, "USB")); assertEquals("41M", bandePour(7200000, "AM")); assertNull(bandePour(50000000, "AM"))
    }
    @Test fun touchesBande() {
        assertEquals(BANDES.indices.toList(), BANDES_MONTANTES.sorted())
        for (suite in listOf((17 downTo 2).toList(), (18..25) + listOf(27, 26))) for ((x, y) in suite.zipWithNext()) {
            assertEquals(y, versBande(x, 1).first); assertEquals(x, versBande(y, -1).first)
            assertTrue(BANDES[x].min + BANDES[x].max < BANDES[y].min + BANDES[y].max)
        }
        for (r in BANDES.indices) for (s in listOf(1, -1)) {
            val (cible, c) = versBande(r, s)
            assertEquals(cible, Math.floorMod(r + c.count { it == 'B' } - c.count { it == 'b' }, BANDES.size)); assertTrue(c.length <= 10)
        }
    }
    @Test fun frequences() {
        assertEquals("103.50", texteFrequence(103500000, "FM")); assertEquals("7074.50", texteFrequence(7074500, "USB")); assertEquals("162", texteFrequence(162000, "AM"))
        for ((hz, m) in listOf(103500000L to "FM", 7074001L to "USB", 162000L to "AM", 14074050L to "USB")) assertEquals(hz, lireHz(texteHz(hz, m), m))
        assertNull(lireHz("abc", "AM"))
        assertEquals(Memoire("40M", 7100000, "USB", ""), destination("7100", usb))
        assertEquals(Memoire("VHF", 104300000, "FM", ""), destination("104,3", usb))
        assertEquals("AM", destination("6070", fm).mode)
        assertThrows(IllegalArgumentException::class.java) { destination("99999", usb) }
    }
    @Test fun csv() {
        val m = mapOf(1 to Memoire("MW1", 162000, "AM", "ALS162"), 9 to Memoire("40M", 7074000, "USB", "A,\"B"))
        assertEquals(m, lireCsv(ecrireCsv(m)))
        assertThrows(IllegalArgumentException::class.java) { lireCsv("1,40M,7074000,FM,X") }
        assertThrows(IllegalArgumentException::class.java) { lireCsv("1,40M,7074000,USB,X\n1,40M,7075000,USB,Y") }
    }
}
