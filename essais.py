#!/usr/bin/env python3
"""Essais sur un poste simulé : ./essais.py [dossier pour les images]"""
import os
import sys
import tempfile
import time

T = tempfile.mkdtemp()
os.environ.update(XDG_CONFIG_HOME=T, XDG_DATA_HOME=T, QT_QPA_PLATFORM=os.environ.get("QT_QPA_PLATFORM", "offscreen"))
from PyQt5 import QtCore, QtTest, QtWidgets
import ats_mini_console as a
import memoires
import poste
from faux_poste import FauxPoste

app = QtWidgets.QApplication([]); app.setStyle("Fusion");
images = sys.argv[1] if len(sys.argv) > 1 else None
MEM = {1: ("MW1", 162000, "AM", "ALS162"), 2: ("40M", 7074000, "USB", "FT8 40"), 3: ("15M", 21074000, "USB", "FT8 15"),
       4: ("VHF", 103500000, "FM", "ADULT"), 7: ("15M", 18950000, "AM", ""), 9: ("20M", 14074500, "USB", "TEST")}


def attendre(c, delai=10, quoi=""):
    fin = time.monotonic() + delai
    while not c():
        assert time.monotonic() < fin, "trop long : " + quoi
        app.processEvents(); time.sleep(.01)


def libre():
    attendre(lambda: not f.poste._op.is_alive() and not f.occupe, 15, "fin d'opération")


def image(w, nom):
    if images:
        app.processEvents(); w.grab().save(os.path.join(images, nom))


# règles et textes
for hz, m in ((103500000, "FM"), (7074000, "USB"), (14074123, "USB"), (87512345, "FM")):
    assert memoires.lire_hz(memoires.texte_hz(hz, m), m) == hz
assert poste.erreur_memoire("40M", 7074000, "FM", "") and poste.erreur_memoire("40M", 7074000, "USB", "été")
assert not poste.erreur_memoire("15M", 21074000, "USB", "x") and poste.rang_bande("15M", 21074000) == 24
for b in poste.BANDES:
    assert poste.bande_pour((b[1] + b[2]) // 2, "FM" if b[0] == "VHF" else "AM"), b

faux = FauxPoste(MEM)
f = a.Fenetre({"genre": "wifi", "cible": f"127.0.0.1:{faux.port}", "nom": "essai"}); f.show()
attendre(lambda: f.memoires == MEM, quoi="lecture des mémoires"); libre()
attendre(lambda: f.b_modifier.isEnabled())
assert f.freq.texte == "103.50" and f.liste.count() == 6
image(f, "console.png")

# rappels : bande en double, mode, BFO, puis touches Mém
for n in (3, 7, 9, 2, 4, 1):
    f.rappeler(n); libre()
    attendre(lambda: f.etat.hz == MEM[n][1] and f.etat.mode == MEM[n][2] and f._memoire_active() == n, quoi=f"rappel {n}")
f._touche("memoire", 1); libre(); attendre(lambda: f._memoire_active() == 2, quoi="Mém +")
f._touche("memoire", 0); libre(); attendre(lambda: f._memoire_active() == 1, quoi="Mém −")

# touches Bande : la fréquence monte avec +, descend avec −, et toutes les bandes y passent
assert sorted(poste.BANDES_MONTANTES) == list(range(len(poste.BANDES)))
milieu = [sum(b[1:]) / 2 for b in poste.BANDES]
for suite in ([*range(17, 1, -1)], [*range(18, 26), 27, 26]):
    assert all(poste.vers_bande(x, 1)[0] == y and poste.vers_bande(y, -1)[0] == x and milieu[x] < milieu[y] for x, y in zip(suite, suite[1:]))
f.rappeler(4); libre(); attendre(lambda: f.etat.bande == "VHF")
for i, ordre in ((1, poste.BANDES_MONTANTES), (0, poste.BANDES_MONTANTES[::-1])):
    k = ordre.index(0)
    for r in (ordre[k + 1:] + ordre[:k + 1]):
        f.poste._visee = (0, 0.0); f._touche("bande", i)
        attendre(lambda: poste.rang_bande(f.etat.bande, f.etat.hz) == r, quoi=f"bande {poste.BANDES[r][0]}")
f._touche("bande", 1); f._touche("bande", 1); f._touche("bande", 1); attendre(lambda: f.etat.bande == "40M", quoi="trois appuis rapprochés")
time.sleep(1.6); f.rappeler(1); libre(); attendre(lambda: f.etat.hz == 162000)

# muet
f._touche("muet", 0); attendre(lambda: f.etat.volume == 0); f._touche("muet", 1); attendre(lambda: f.etat.volume == 34)

# recherche, puis arrêt
f.rappeler(4); libre(); attendre(lambda: f.etat.hz == 103500000)
f._touche("recherche", 1); libre(); assert f.poste.dernier.hz == 104300000, f.poste.dernier.hz
f._touche("recherche", 1); attendre(lambda: f.occupe == "Recherche"); f._touche("recherche", 1); libre()

# ordre des touches : glisser à la souris, enregistré et relu
f.b_ordre.setChecked(True); image(f, "ordre.png")
p, q = f.paires["bande"], f.paires["cal"]
QtWidgets.QApplication.widgetAt = staticmethod(lambda pos: next((x for x in f.paires.values() if x.rect().contains(x.mapFromGlobal(pos))), None))
QtTest.QTest.mousePress(p, QtCore.Qt.LeftButton)
QtTest.QTest.mouseRelease(p, QtCore.Qt.LeftButton, pos=p.mapFromGlobal(q.mapToGlobal(q.rect().center()))); assert f.ordre[0] == "cal" and f._charger()["ordre"] == f.ordre
f.b_ordre.setChecked(False); f._ordre_origine(); assert f.ordre == a.ORDRE

# couleurs de fond : toutes utilisables, choix enregistré, texte lisible même sur du blanc
for nom, c in list(a.COULEURS.items()) + [("blanc", "#ffffff")]:
    f.colorer(c); assert "@" not in app.styleSheet() and f._charger()["couleur"] == c
    image(f, f"couleur-{nom}.png")
f.reglages["couleur"] = "n'importe quoi"; f.colorer(f.reglages["couleur"], garder=False); assert f.couleur == a.COULEURS[a.COULEUR]
f.b_couleur.menu().popup(f.b_couleur.mapToGlobal(QtCore.QPoint(0, 40))); image(f.b_couleur.menu(), "menu.png"); f.b_couleur.menu().close()

# barre de titre : dans la fenêtre sous Linux, à la couleur du thème, sur les boîtes aussi
b = f._barre
assert f.windowFlags() & QtCore.Qt.FramelessWindowHint and b.height() == 36 and b.isVisible() and len(b.boutons) == 3
assert all(f.layout().itemAt(i).geometry().top() >= 36 for i in range(2)), "contenu sous la barre"
b.basculer(); attendre(f.isMaximized, quoi="agrandir"); assert b.width() == f.width() and not b.bords[0].isVisible()
b.basculer(); attendre(lambda: not f.isMaximized(), quoi="rétablir")
q = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Question, "Essai", "Une question ?", QtWidgets.QMessageBox.Yes, f); q.show(); app.processEvents()
assert q._barre.isVisible() and len(q._barre.boutons) == 1 and min(x.geometry().top() for x in q.findChildren(QtWidgets.QLabel) if x.isVisible()) >= 36
image(q, "boite.png"); q._barre.boutons[0].click(); assert not q.isVisible()
d = f.aide(); image(d, "aide.png"); d.close()

# filtre de la liste
f.filtre.setText("ft8"); assert f.liste.count() == 2; f.filtre.clear()

# fenêtre des mémoires : modifier, ajouter, supprimer, déplacer, écrire
QtWidgets.QMessageBox.question = staticmethod(lambda *_: QtWidgets.QMessageBox.Yes)
attendre(lambda: f.b_modifier.isEnabled()); f.modifier(); w = f.fenetre
assert not w.b_ecrire.isEnabled()
w.table.item(1, w.NOM).setText("trop long nom"); assert not w.b_ecrire.isEnabled()
w.table.item(1, w.NOM).setText("FT8, 40m"); assert w.b_ecrire.isEnabled()
w.table.item(1, w.FREQ).setText("14 100,5"); assert w._texte(1, w.BANDE) == "20M"
w.table.selectRow(0); w.supprimer(); w.ajouter(); w.table.closePersistentEditor(w.table.currentItem())
w.table.selectRow(1); w.bouger(1); image(w, "memoires.png")
voulu, err = w.contenu(); assert not err
n0 = len(faux.recu); w.ecrire(); attendre(lambda: not w._ecrit, 15, "écriture")
assert faux.mem == voulu == f.memoires and "identiques" in w.info.text(), (w.info.text(), faux.mem, voulu)
ecrites = [r for r in faux.recu[n0:] if r.startswith("#")]; assert len(ecrites) == 3, ecrites
assert memoires.lire_csv(w.copie) == MEM

# poste modifié ailleurs entre-temps : rien ne doit être écrit
faux.mem[50] = ("49M", 6000000, "AM", "AUTRE"); w.table.item(0, w.NOM).setText("X"); n0 = len(faux.recu)
w.ecrire(); attendre(lambda: not w._ecrit, 15); assert "Rien n'est écrit" in w.info.text() and not [r for r in faux.recu[n0:] if r[0] == "#"]
w.relire(); attendre(lambda: 50 in w.origine)

# refus par le poste : signalé
faux.panne = 50; w.table.item(w.table.rowCount() - 1, w.NOM).setText("REFUS"); w.ecrire(); attendre(lambda: not w._ecrit, 15)
assert "différentes" in w.info.text() and "50" in w.info.text(); libre()

# tri, export, import
w.relire(); attendre(lambda: not w.change); libre(); w.trier(); r, err = w.contenu(); assert not err and list(r) == list(range(1, len(r) + 1))
c = os.path.join(T, "x.csv"); memoires.ecrire_csv(c, r); assert memoires.lire_csv(c) == r

assert f.close() and not f.fenetre
print("Essais réussis")
