#!/usr/bin/env python3
"""ATS Mini Console : pilotage d'un ou plusieurs ATS Mini depuis le PC, en Wi-Fi ou par l'USB."""
import argparse
import json
import os
import signal
import sys
import time

from PyQt5 import QtCore, QtGui, QtWidgets

import barre
import eibi
from elements import Afficheur, LigneMemoire, Metre, Molette, Paire
from memoires import FenetreMemoires, lire_hz
from poste import Chercheur, Poste, bande_pour, erreur_memoire, ports_usb, rang_bande

NOM, ID = "ATS Mini Console", "ats-mini-console"
VERSION = "1.1.2"
REGLAGES = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "ats-mini-console.json")

# clé : (textes, commandes ou nom d'action, répétition, aide)
TOUCHES = {
    "bande": (("Bande −", "Bande +"), "bande", False, "Bande plus basse ou plus haute en fréquence (Page ↓ ↑)"),
    "mode": (("Mode −", "Mode +"), ("m", "M"), False, "AM, LSB, USB (M)"),
    "pas": (("Pas −", "Pas +"), ("s", "S"), False, "Pas d'accord (S)"),
    "filtre": (("Filtre −", "Filtre +"), ("w", "W"), False, "Largeur de bande (F)"),
    "recherche": (("Cherche −", "Cherche +"), "recherche", False, "Station suivante ; un nouvel appui arrête"),
    "memoire": (("Mém −", "Mém +"), "memoire", False, "Mémoire précédente ou suivante"),
    "volume": (("Vol −", "Vol +"), ("v", "V"), True, "Volume du poste (− +)"),
    "muet": (("Muet", "Son"), "muet", False, "Coupe ou remet le volume du poste"),
    "agc": (("AGC −", "AGC +"), ("a", "A"), False, "AGC automatique ou atténuateur"),
    "ecran": (("Lum −", "Lum +"), ("l", "L"), True, "Luminosité de l'écran du poste"),
    "veille": (("Éteindre", "Allumer"), ("O", "o"), False, "Écran du poste"),
    "cal": (("Cal −", "Cal +"), ("i", "I"), True, "Calibration, en LSB et USB seulement"),
}
ORDRE = ["bande", "mode", "pas", "filtre", "recherche", "memoire", "volume", "muet", "agc", "ecran", "veille", "cal"]

# couleurs de fond proposées ; tout le reste de l'habillage en est tiré
COULEURS = {"Anthracite": "#3a444d", "Bleu": "#07507a", "Bleu nuit": "#1b2a5c", "Turquoise": "#0a5e62", "Vert": "#1c5a3a",
            "Violet": "#472a72", "Bordeaux": "#6a1f35", "Brun": "#5a3d26", "Noir": "#121416"}
COULEUR = "Anthracite"

STYLE = """
* { font-family:'Ubuntu Sans','Segoe UI','Noto Sans',sans-serif; font-size:13px; }
QWidget#fond { background:qlineargradient(x1:0,y1:0,x2:.6,y2:1, stop:0 @haut, stop:.55 @milieu, stop:1 @bas); }
QLabel { color:#f2f8fc; background:transparent; }
QLabel#doux { color:@doux; font-size:12px; }
QLabel#station { color:#f2f8fc; font-size:14px; font-weight:600; }
QLabel#grand { font-size:22px; font-weight:700; }
QFrame#vitre { background:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #0a0e11, stop:1 #020405); border:1px solid @trait; border-radius:18px; }
QFrame#cadre { background:#05090b; border:1px solid @trait; border-radius:14px; }
QFrame#bandeau, QFrame#etat { background:rgba(0,0,0,.55); border:1px solid rgba(@rvb,.28); border-radius:12px; }
QFrame#panneau { background:rgba(0,0,0,.45); border:1px solid rgba(@rvb,.28); border-radius:18px; }
QPushButton { background:rgba(0,0,0,.55); color:#f2f8fc; border:1px solid rgba(@rvb,.35); border-radius:9px; padding:7px 13px; font-weight:600; }
QPushButton:hover { background:@survol; }
QPushButton:pressed { background:#ffe014; color:#071018; }
QPushButton:checked { background:#ffe014; color:#071018; border-color:#ffe014; }
QPushButton:disabled { color:#8a979f; border-color:rgba(@rvb,.15); }
QPushButton#touche { background:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #20272c, stop:1 #0b0e10); border:1px solid @trait; border-radius:11px; padding:0 4px; font-size:14px; }
QPushButton#touche:hover { background:@survol; border-color:@vif; }
QPushButton#touche:pressed { background:#ffe014; color:#071018; }
QPushButton#rond { border-radius:24px; font-size:22px; padding:0; }
QPushButton#principal { background:#ffe014; color:#071018; border-color:#ffe014; }
QPushButton#principal:disabled { background:rgba(255,224,20,.18); color:#8aa0ac; border-color:transparent; }
QComboBox, QLineEdit { background:rgba(0,0,0,.5); color:#f2f8fc; border:1px solid rgba(@rvb,.35); border-radius:9px; padding:7px 10px; selection-background-color:#ffe014; selection-color:#071018; }
QComboBox::drop-down { border:0; width:24px; }
QComboBox QAbstractItemView { background:@sombre; color:#f2f8fc; border:1px solid @trait; selection-background-color:@choisi; outline:0; }
QSlider::groove:horizontal { height:6px; background:rgba(@rvb,.25); border-radius:3px; }
QSlider::sub-page:horizontal { background:#ffe014; border-radius:3px; }
QSlider::handle:horizontal { background:#f2f8fc; width:16px; margin:-5px 0; border-radius:8px; }
QSlider::sub-page:horizontal:disabled, QSlider::handle:horizontal:disabled { background:#6d777d; }
QMenu::item:disabled { color:@doux; }
QListWidget { background:transparent; border:0; outline:0; }
QScrollArea, QScrollArea > QWidget > QWidget { background:transparent; }
QTableWidget { background:rgba(0,0,0,.55); alternate-background-color:rgba(255,255,255,.045); color:#f2f8fc; border:1px solid rgba(@rvb,.28); border-radius:10px; selection-background-color:@choisi; outline:0; }
QTableWidget QLineEdit, QTableWidget QComboBox { border-radius:0; padding:2px 6px; background:@sombre; }
QHeaderView::section { background:@entete; color:@doux; border:0; padding:8px; font-weight:600; }
QScrollBar:vertical { background:transparent; width:9px; }
QScrollBar::handle:vertical { background:rgba(@rvb,.45); border-radius:4px; min-height:30px; }
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page { background:transparent; height:0; }
QPushButton::menu-indicator { image:none; width:0; }
QMenu { border:1px solid @trait; padding:6px; }
QMenu::item { padding:7px 26px 7px 10px; border-radius:6px; }
QMenu::item:selected { background:@choisi; }
QMenu::item:checked { color:#ffe014; font-weight:700; }
QMenu::separator { height:1px; background:@trait; margin:5px 8px; }
QMessageBox, QInputDialog, QColorDialog, QMenu { background:@sombre; color:#f2f8fc; }
QToolTip { background:@sombre; color:#f2f8fc; border:1px solid @trait; }
"""


def style(couleur):
    """Feuille de style et couleur du haut pour un fond ; trop clair, il est assombri pour garder le texte lisible."""
    t, sat, l, _ = QtGui.QColor(couleur).getHslF()
    t, l = max(t, 0), min(max(l, .07), .30)

    def c(lum, k=1.0):
        return QtGui.QColor.fromHslF(t, min(sat * k, 1), min(lum, 1))
    clair = c(.75, .7)
    r = {"@haut": c(l * 1.28), "@milieu": c(l), "@bas": c(l * .6), "@doux": c(.80, .7), "@trait": c(.42, .7), "@vif": c(.65, .9),
         "@survol": c(.24), "@choisi": c(.30), "@sombre": c(.11), "@entete": c(.15)}
    s = STYLE.replace("@rvb", f"{clair.red()},{clair.green()},{clair.blue()}")
    for nom, v in r.items():
        s = s.replace(nom, v.name())
    return s, r["@haut"]



AIDE = """<h3>1. Relier le poste</h3>
<p><b>Par le câble USB</b> : branche-le au PC. Sur le poste : Settings → USB Mode → Ad hoc.</p>
<p><b>En Wi-Fi</b> : le poste et le PC doivent être sur le même réseau. Sur le poste : Settings → Wi-Fi → AP+Connect ou Connect
(le nom et le mot de passe du réseau se saisissent sur la page web du poste), puis Settings → TCP Mode → Ad hoc.
Un seul programme à la fois peut piloter le poste en Wi-Fi.</p>
<p>Clique ensuite sur <b>Rechercher</b>. Si le poste n'apparaît pas, « Saisir une adresse… » dans la liste accepte son adresse IP,
affichée sur son écran, ou le nom du port USB.</p>
<h3>2. Écouter la FM (VHF, 64 à 108 MHz)</h3>
<p>Le plus rapide : clique sur l'afficheur, ou appuie sur Entrée, puis tape la fréquence en MHz, par exemple <b>103,5</b>.
Le poste passe tout seul sur la bande VHF, en FM.</p>
<p>Avec les touches : <b>Bande +</b> ou <b>Bande −</b> jusqu'à ce que <b>VHF</b> s'affiche, puis <b>Cherche +</b> pour aller à la
station suivante. Un nouvel appui arrête la recherche. Pour la molette, choisis un pas de <b>100k</b> avec <b>Pas</b>.</p>
<p>Déplie l'antenne du poste. Le son sort du poste : règle-le avec <b>Vol</b>. S'il reste muet, touche <b>Son</b>.
Pour garder la station : <b>Modifier…</b>, <b>Ajouter</b>, puis <b>Écrire dans le poste</b>.</p>
<h3>3. Mémoires et touches</h3>
<p>Un clic sur une mémoire accorde le poste. <b>Modifier…</b> ouvre la liste ; rien n'est changé dans le poste avant
« Écrire dans le poste ». <b>Ordre des touches</b> : glisse une paire de touches sur une autre.</p>
<p>Clavier : ↑ ↓ accord, Page ↑ ↓ bande, M mode, S pas, F filtre, + − volume, Entrée fréquence.</p>
<h3>4. Firmware du poste</h3>
<p>La console est essayée avec le firmware <b>2.48</b>. Sa version est affichée en bas de la fenêtre.</p>
<ul><li><b>2.42 à 2.47</b> : devrait marcher, en Wi-Fi et en USB ; pas essayé.</li>
<li><b>2.39 à 2.41</b> : Wi-Fi possible, mais sans les noms des mémoires ; pas essayé.</li>
<li><b>Avant 2.39</b> : pas de pilotage en Wi-Fi, il faut mettre le poste à jour.</li></ul>
<p>Mise à jour : à partir de la 2.40, en Wi-Fi par Settings → Update FW sur le poste (il installe une version plus récente
que la 2.48, pas encore essayée ici). Avant la 2.40, avec le câble USB.</p>"""
AIDE_LINUX = """<h3>USB refusé sous Linux</h3>
<p>Si l'accès au port USB est refusé, tape une fois cette commande dans un terminal, puis redémarre le PC :<br>
<code>sudo usermod -aG dialout $USER</code></p>"""


def texte_frequence(hz, mode):
    """Afficheur : MHz en FM, kHz sinon."""
    return f"{hz / 1e6:.2f}" if mode == "FM" else f"{hz / 1e3:.2f}" if mode in ("LSB", "USB") else f"{hz // 1000}"


def cadre(nom, marges=(14, 10, 14, 10), genre=QtWidgets.QHBoxLayout):
    f = QtWidgets.QFrame(); f.setObjectName(nom)
    l = genre(f); l.setContentsMargins(*marges)
    return f, l


class ChargeurEiBi(QtCore.QThread):
    prete = QtCore.pyqtSignal(dict)

    def run(self):
        self.prete.emit(eibi.eibi_charger(eibi.eibi_telecharger()))


class Fenetre(QtWidgets.QWidget):
    def __init__(self, source=None, sans_reseau=False):
        super().__init__()
        self.setObjectName("fond")
        self.setWindowTitle(NOM)
        self.reglages = self._charger()
        self.etat, self.memoires, self.eibi = None, {}, {}
        self.rappelee = self.volume_avant = self.fenetre = self.chercheur = None
        self.sources, self.source, self.liee = [], None, False
        self.poste = Poste()
        self.poste.etat.connect(self._etat)
        self.poste.liaison.connect(self._liaison)
        self.poste.memoires.connect(self._memoires)
        self.poste.message.connect(self.dire)
        self.poste.occupe.connect(self._occupe)
        self.occupe = ""
        self._construire()
        self._raccourcis()
        geo = self.reglages.get("fenetre")
        if geo:
            self.restoreGeometry(QtCore.QByteArray.fromBase64(geo.encode()))

        self.horloge = QtCore.QTimer(self, interval=1000, timeout=self._seconde)
        self.horloge.start()
        self.usb = QtCore.QTimer(self, interval=3000, timeout=self._surveiller_usb)
        if source:
            self.sources = [source]
            self._lister()
            self.choisir(source)
        elif not sans_reseau:
            self.sources = list(self.reglages.get("connus", []))
            self._lister()
            self.chercher()
            self.usb.start()
        if not sans_reseau:
            self.chargeur = ChargeurEiBi(self)
            self.chargeur.prete.connect(self._eibi)
            self.chargeur.start()

    # ---- réglages
    @staticmethod
    def _charger():
        try:
            with open(REGLAGES, encoding="utf-8") as f:
                r = json.load(f)
            return r if isinstance(r, dict) else {}
        except (OSError, ValueError):
            return {}

    def _sauver(self):
        try:
            os.makedirs(os.path.dirname(REGLAGES), exist_ok=True)
            with open(REGLAGES + ".tmp", "w", encoding="utf-8") as f:
                json.dump(self.reglages, f, indent=1, ensure_ascii=False)
            os.replace(REGLAGES + ".tmp", REGLAGES)
        except OSError as e:
            self.dire(f"Réglages non enregistrés : {e}")

    # ---- construction
    def _construire(self):
        racine = QtWidgets.QHBoxLayout(self)
        racine.setContentsMargins(16, 16, 16, 16); racine.setSpacing(16)

        # mémoires, sur le côté
        f, l = cadre("panneau", (12, 12, 8, 12), QtWidgets.QVBoxLayout)
        f.setFixedWidth(290); l.setSpacing(9)
        h = QtWidgets.QHBoxLayout()
        t = QtWidgets.QLabel("Mémoires"); t.setObjectName("grand")
        self.nb_mem = QtWidgets.QLabel(""); self.nb_mem.setObjectName("doux")
        h.addWidget(t); h.addStretch(); h.addWidget(self.nb_mem); h.addSpacing(6)
        l.addLayout(h)
        self.filtre = QtWidgets.QLineEdit(); self.filtre.setPlaceholderText("Chercher une mémoire")
        self.filtre.setClearButtonEnabled(True); self.filtre.textChanged.connect(self._liste)
        l.addWidget(self.filtre)
        self.liste = QtWidgets.QListWidget()
        self.liste.setItemDelegate(LigneMemoire(self.liste)); self.liste.setMouseTracking(True)
        self.liste.setSelectionMode(self.liste.NoSelection); self.liste.setFocusPolicy(QtCore.Qt.NoFocus)
        self.liste.setVerticalScrollMode(self.liste.ScrollPerPixel)
        self.liste.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.liste.itemClicked.connect(lambda i: self.rappeler(i.data(QtCore.Qt.UserRole)[0]))
        l.addWidget(self.liste, 1)
        h = QtWidgets.QHBoxLayout()
        self.b_modifier = self._bouton("Modifier…", self.modifier, "Ouvre la liste dans une fenêtre pour la changer")
        self.b_relire = self._bouton("Relire", self.poste.lire_memoires, "Relit les mémoires du poste")
        h.addWidget(self.b_modifier, 1); h.addWidget(self.b_relire); h.setContentsMargins(0, 0, 4, 0)
        l.addLayout(h)
        racine.addWidget(f)

        droite = QtWidgets.QVBoxLayout(); droite.setSpacing(12)
        racine.addLayout(droite, 1)

        # choix du poste
        h = QtWidgets.QHBoxLayout(); h.setSpacing(9)
        self.voyant = QtWidgets.QLabel("●")
        self.combo = QtWidgets.QComboBox(); self.combo.setMinimumWidth(270); self.combo.setFocusPolicy(QtCore.Qt.ClickFocus)
        self.combo.setToolTip("Poste à piloter"); self.combo.activated.connect(self._combo)
        self.b_chercher = self._bouton("Rechercher", self.chercher, "Cherche les ATS Mini en Wi-Fi et en USB")
        self.t_liaison = QtWidgets.QLabel(""); self.t_liaison.setObjectName("doux"); self.t_liaison.setWordWrap(True)
        self.b_defaut = self._bouton("Ordre d'origine", self._ordre_origine); self.b_defaut.hide()
        self.b_aide = self._bouton("Aide", self.aide, "Mise en route : liaison, mémoires, touches")
        self.b_ordre = self._bouton("Ordre des touches", None, "Glisse une paire de touches sur une autre pour les échanger")
        self.b_couleur = self._bouton("Couleur", None, "Couleur de fond"); self.b_couleur.setMenu(self._menu_couleurs())
        self.b_ordre.setCheckable(True); self.b_ordre.toggled.connect(self._mode_ordre)
        for w in (self.voyant, self.combo, self.b_chercher):
            h.addWidget(w)
        h.addWidget(self.t_liaison, 1); h.addWidget(self.b_defaut); h.addWidget(self.b_couleur); h.addWidget(self.b_ordre); h.addWidget(self.b_aide)
        droite.addLayout(h)

        # afficheur
        f, l = cadre("vitre", (26, 18, 26, 14)); l.setSpacing(26)
        g = QtWidgets.QVBoxLayout(); g.setSpacing(6)
        c, lc = cadre("cadre", (10, 4, 10, 4))
        self.freq = Afficheur(); lc.addWidget(self.freq)
        c.setCursor(QtCore.Qt.PointingHandCursor); c.setToolTip("Clic : saisir une fréquence (Entrée)")
        c.mouseReleaseEvent = lambda _: self.saisir()
        self.station = QtWidgets.QLabel(" "); self.station.setObjectName("station"); self.station.setAlignment(QtCore.Qt.AlignCenter)
        g.addWidget(c, 1); g.addWidget(self.station)
        l.addLayout(g, 3)
        m = QtWidgets.QVBoxLayout(); m.setSpacing(2)
        self.bande, self.mode, self.unite = (QtWidgets.QLabel("—") for _ in range(3))
        self.bande.setObjectName("grand"); self.unite.setObjectName("doux")
        self.mode.setStyleSheet("color:#ffe014; font-size:17px; font-weight:700;")
        m.addStretch()
        for w in (self.bande, self.mode, self.unite):
            w.setAlignment(QtCore.Qt.AlignCenter); w.setMinimumWidth(66); m.addWidget(w)
        m.addStretch()
        l.addLayout(m)
        g = QtWidgets.QVBoxLayout()
        self.smetre = Metre([(0, "S1"), (24 / 108, "S5"), (48 / 108, "S9"), (68 / 108, "+20"), (88 / 108, "+40"), (1, "+60")], 48 / 108)
        self.snr = Metre([(i / 5, str(i * 10)) for i in range(6)])
        g.addWidget(self.smetre); g.addWidget(self.snr)
        l.addLayout(g, 2)
        droite.addWidget(f)

        # bandeau
        f, l = cadre("bandeau", (22, 8, 22, 8))
        self.bandeau = QtWidgets.QLabel(""); self.bandeau.setAlignment(QtCore.Qt.AlignCenter)
        self.bandeau.setStyleSheet("font-weight:600; font-size:14px;")
        l.addWidget(self.bandeau)
        droite.addWidget(f)

        # touches et molette
        h = QtWidgets.QHBoxLayout(); h.setSpacing(14)
        self.grilles = [QtWidgets.QVBoxLayout(), QtWidgets.QVBoxLayout()]
        for g in self.grilles:
            g.setSpacing(3)
        self.paires = {}
        for cle, (textes, action, repete, aide) in TOUCHES.items():
            p = self.paires[cle] = Paire(cle, textes, repete, aide)
            p.echange.connect(self._echanger)
            for i, b in enumerate(p.touches):
                b.clicked.connect(lambda _, a=action, i=i: self._touche(a, i))
        ordre = self.reglages.get("ordre")
        self.ordre = ordre if isinstance(ordre, list) and sorted(map(str, ordre)) == sorted(ORDRE) else list(ORDRE)
        self._placer()
        self.molette = Molette()
        self.molette.cran.connect(lambda n: self.poste.envoyer("R" if n > 0 else "r"))
        self.molette.clic.connect(lambda: self.poste.envoyer("e"))
        h.addLayout(self.grilles[0], 2)
        for t, c in (("←", "r"), (None, None), ("→", "R")):
            if t is None:
                h.addWidget(self.molette, 3)
                continue
            b = self._bouton(t, lambda _=0, c=c: self.poste.envoyer(c), "Accord d'un pas")
            b.setObjectName("rond"); b.setFixedSize(48, 48); b.setAutoRepeat(True)
            b.setAutoRepeatDelay(400); b.setAutoRepeatInterval(100)
            h.addWidget(b)
        h.addLayout(self.grilles[1], 2)
        droite.addLayout(h, 1)

        f, l = cadre("etat", (16, 9, 16, 9))
        self.ligne = QtWidgets.QLabel(""); self.ligne.setAlignment(QtCore.Qt.AlignCenter)
        self.ligne.setStyleSheet("font-family:'Ubuntu Mono','DejaVu Sans Mono',Consolas,monospace; font-size:13px;")
        self.ligne.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Preferred)
        l.addWidget(self.ligne)
        droite.addWidget(f)
        self.setMinimumSize(1120, 660)
        self.resize(1240, 720)
        self._effacer()

    @staticmethod
    def _bouton(texte, f, aide=""):
        b = QtWidgets.QPushButton(texte); b.setToolTip(aide); b.setFocusPolicy(QtCore.Qt.NoFocus)
        if f:
            b.clicked.connect(lambda _: f())
        return b

    def _raccourcis(self):
        K = QtCore.Qt
        for k, f in ((K.Key_Up, "R"), (K.Key_Down, "r"), (K.Key_PageUp, lambda: self.poste.changer_bande(1)),
                     (K.Key_PageDown, lambda: self.poste.changer_bande(-1)), (K.Key_M, "M"),
                     (K.Key_S, "S"), (K.Key_F, "W"), (K.Key_Plus, "V"), (K.Key_Minus, "v"),
                     (K.Key_Return, self.saisir), (K.Key_Enter, self.saisir)):
            if isinstance(f, str):
                f = lambda c=f: self.poste.envoyer(c)
            QtWidgets.QShortcut(QtGui.QKeySequence(k), self, activated=f)

    def aide(self):
        d = QtWidgets.QDialog(self); d.setObjectName("fond"); d.setWindowTitle(f"{NOM} {VERSION} · mise en route"); d.resize(640, 560)
        v = QtWidgets.QVBoxLayout(d); v.setContentsMargins(20, 18, 20, 16); v.setSpacing(12)
        t = QtWidgets.QLabel(AIDE + (AIDE_LINUX if sys.platform.startswith("linux") else "")); t.setWordWrap(True); t.setTextFormat(QtCore.Qt.RichText)
        t.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse); t.setAlignment(QtCore.Qt.AlignTop)
        z = QtWidgets.QScrollArea(); z.setWidgetResizable(True); z.setFrameShape(z.NoFrame); z.setWidget(t)
        b = QtWidgets.QPushButton("Fermer"); b.clicked.connect(d.close)
        v.addWidget(z, 1); v.addWidget(b, 0, QtCore.Qt.AlignRight)
        d.setAttribute(QtCore.Qt.WA_DeleteOnClose); d.open()
        return d

    # ---- couleur de fond
    def _menu_couleurs(self):
        m = QtWidgets.QMenu(self)
        self.g_couleurs = QtWidgets.QActionGroup(m)
        for nom, c in COULEURS.items():
            a = m.addAction(self._pastille(c), nom)
            a.setCheckable(True); a.setData(c); self.g_couleurs.addAction(a)
            a.triggered.connect(lambda _, c=c: self.colorer(c))
        m.addSeparator()
        m.addAction("Autre couleur…", self._autre_couleur)
        self.colorer(self.reglages.get("couleur"), garder=False)
        return m

    @staticmethod
    def _pastille(c):
        i = QtGui.QPixmap(18, 18); i.fill(QtCore.Qt.transparent)
        p = QtGui.QPainter(i); p.setRenderHint(QtGui.QPainter.Antialiasing)
        p.setBrush(QtGui.QColor(c)); p.setPen(QtGui.QColor("#d5dde2")); p.drawEllipse(1, 1, 15, 15); p.end()
        return QtGui.QIcon(i)

    def colorer(self, c, garder=True):
        if not isinstance(c, str) or not QtGui.QColor(c).isValid():
            c = COULEURS[COULEUR]
        self.couleur = c
        feuille, haut = style(c)
        QtWidgets.QApplication.instance().setStyleSheet(feuille)
        barre.teinter(haut)
        for a in self.g_couleurs.actions():
            a.setChecked(a.data() == c)
        if garder:
            self.reglages["couleur"] = c
            self._sauver()

    def _autre_couleur(self):
        d = QtWidgets.QColorDialog(QtGui.QColor(self.couleur), self)
        d.setWindowTitle("Couleur de fond"); d.setOption(d.DontUseNativeDialog)
        avant = self.couleur
        d.currentColorChanged.connect(lambda c: self.colorer(c.name(), garder=False))      # aperçu en direct
        if d.exec_():
            self.colorer(d.currentColor().name())
        else:
            self.colorer(avant, garder=False)

    # ---- ordre des touches
    def _placer(self):
        for g in self.grilles:
            while g.count():
                g.takeAt(0)
        for i, cle in enumerate(self.ordre):
            self.grilles[i // 6].addWidget(self.paires[cle])

    def _echanger(self, a, b):
        i, j = self.ordre.index(a), self.ordre.index(b)
        self.ordre[i], self.ordre[j] = b, a
        self._placer()
        self.reglages["ordre"] = self.ordre
        self._sauver()

    def _ordre_origine(self):
        self.ordre = list(ORDRE)
        self._placer()
        self.reglages.pop("ordre", None)
        self._sauver()

    def _mode_ordre(self, oui):
        for p in self.paires.values():
            p.deplacer(oui)
        self.b_ordre.setText("Terminer" if oui else "Ordre des touches")
        self.b_defaut.setVisible(oui)
        self.dire("Glisse une paire de touches sur une autre pour les échanger" if oui else "Ordre des touches enregistré")

    # ---- choix du poste
    @staticmethod
    def _meme(a, b):
        return bool(a and b) and a["genre"] == b["genre"] and (a["cible"] == b["cible"] or a["genre"] == "wifi" and a["nom"] == b["nom"])

    def _lister(self):
        self.combo.clear()
        if not self.sources:
            self.combo.addItem("Aucun poste trouvé", None)
        for s in self.sources:
            self.combo.addItem(f"Wi-Fi · {s['nom']} ({s['cible']})" if s["genre"] == "wifi" else s["nom"], s)
        self.combo.addItem("Saisir une adresse…", "saisie")
        for i in range(self.combo.count()):
            if isinstance(self.combo.itemData(i), dict) and self._meme(self.combo.itemData(i), self.source):
                self.combo.setCurrentIndex(i)

    def _combo(self, i):
        s = self.combo.itemData(i)
        if s == "saisie":
            t, ok = QtWidgets.QInputDialog.getText(self, "Ajouter un poste", "Adresse IP, ou port USB (/dev/ttyACM0, COM5) :")
            t = t.strip()
            if not ok or not t:
                return self._lister()
            s = {"genre": "usb" if t.startswith("/dev/") or t.upper().startswith("COM") else "wifi", "cible": t, "nom": t}
            if not any(self._meme(s, x) for x in self.sources):
                self.sources.append(s)
        if s:
            self.choisir(s)

    def choisir(self, s):
        if self.fenetre and not self.fenetre.close():
            return self._lister()                       # mémoires modifiées et pas encore écrites
        self.source = s
        self.reglages["source"] = s
        if s["genre"] == "wifi":
            self.reglages["connus"] = [x for x in self.reglages.get("connus", []) if not self._meme(x, s)] + [s]
        self._sauver()
        self._lister()
        self.liee = False
        self.rappelee = self.volume_avant = None
        self._memoires({})
        self._effacer()
        self.poste.ouvrir(s["genre"], s["cible"])

    def chercher(self):
        if self.chercheur and self.chercheur.isRunning():
            return
        self.b_chercher.setText("Recherche…"); self.b_chercher.setEnabled(False)
        self.chercheur = Chercheur(self.reglages.get("connus", []), self)
        self.chercheur.trouves.connect(self._trouves)
        self.chercheur.start()

    def _trouves(self, r):
        self.b_chercher.setText("Rechercher"); self.b_chercher.setEnabled(True)
        if self.source and not any(self._meme(s, self.source) for s in r) and self.liee:
            r.append(self.source)
        self.sources = r
        self._lister()
        self.dire(f"{len(r)} ATS Mini trouvé(s)" if r else "Aucun ATS Mini trouvé : voir « Aide »")
        if self.liee:
            return
        # poste déjà choisi une fois, sinon le seul présent ; à plusieurs, l'utilisateur choisit
        voulu = self.source or self.reglages.get("source")
        s = next((x for x in r if self._meme(x, voulu)), r[0] if len(r) == 1 and not voulu else None)
        if s and s != self.source:
            self.choisir(s)
        elif not s and r:
            self.t_liaison.setText("Choisis un poste dans la liste")

    def _surveiller_usb(self):
        """Câble USB branché ou retiré : la liste suit toute seule."""
        presents = {c: n for n, c in ports_usb()}
        connus = {s["cible"] for s in self.sources if s["genre"] == "usb"}
        if set(presents) - connus or connus - set(presents) - {self.source and self.source["cible"]}:
            self.sources = [{"genre": "usb", "cible": c, "nom": n} for c, n in presents.items()] + \
                           [s for s in self.sources if s["genre"] == "wifi"]
            if not self.combo.view().isVisible():
                self._lister()
            if not self.source and len(self.sources) == 1:
                self.choisir(self.sources[0])

    def _liaison(self, code, texte):
        self.liee = code == "ok"
        self.voyant.setStyleSheet("font-size:17px; color:" + {"ok": "#3dff5a", "attente": "#ffe014"}.get(code, "#ff4d4d"))
        self.t_liaison.setText(texte)
        if self.liee:
            self.poste.lire_memoires()
        else:
            self._effacer()

    def _effacer(self):
        self.etat = None
        self.freq.regler("-----"); self.station.setText(" ")
        for w in (self.bande, self.mode):
            w.setText("—")
        self.unite.setText("")
        self.smetre.regler("Signal", 0); self.snr.regler("SNR", 0)
        self.ligne.setText("Aucun poste relié")
        self.b_modifier.setEnabled(False); self.b_relire.setEnabled(False)

    # ---- réception
    def _etat(self, e):
        if not self.source:
            return
        self.etat = e
        self.freq.regler(texte_frequence(e.hz, e.mode))
        self.bande.setText(e.bande); self.mode.setText(e.mode); self.unite.setText("MHz" if e.mode == "FM" else "kHz")
        s = max(1, round(9 + (e.rssi - 34) / 6))                 # S9 = 34 dBµV, 6 dB par point
        self.smetre.regler(f"{'S' + str(s) if e.rssi <= 34 else f'S9+{e.rssi - 34}'}  ({e.rssi} dBµV)", (e.rssi + 14) / 108)
        self.snr.regler(f"SNR {e.snr} dB", e.snr / 50)
        self._station()
        cal = f"{e.cal} Hz" if e.mode in ("LSB", "USB") else "—"
        pile = f"USB {e.tension:.2f} V" if e.tension >= 4.35 else f"Batterie {min(100, max(0, round((e.tension - 3.3) / .9 * 100)))} %"
        self._ecrire_ligne((f"Mode {e.mode}", f"Pas {e.pas}", f"Filtre {e.filtre}", f"Vol {e.volume}",
                                         "AGC auto" if e.agc == 0 else f"Att {e.agc}", f"Cal {cal}", pile.replace(".", ","),
                                         f"Firmware {e.version // 100}.{e.version % 100:02d}"))
        self._marquer()
        if e.volume and self.volume_avant and time.monotonic() > self._muet_a + 1.5:
            self.volume_avant = None                            # le volume a été remis sur le poste
        pret = not self.occupe
        self.b_modifier.setEnabled(bool(self.memoires_lues) and pret); self.b_relire.setEnabled(pret)

    def _ecrire_ligne(self, champs):
        """Fenêtre étroite : les derniers champs sont laissés plutôt que de couper le texte aux deux bouts."""
        champs = list(champs)
        while len(champs) > 1 and self.ligne.fontMetrics().horizontalAdvance(" | ".join(champs)) > self.ligne.width():
            champs.pop()
        self.ligne.setText(" | ".join(champs))

    def _station(self):
        e = self.etat
        n = self._memoire_active()
        texte = self.memoires[n][3] if n else ""
        if e.mode != "FM":
            g = time.gmtime()
            r = eibi.eibi_station(self.eibi, e.hz / 1000, g.tm_hour * 60 + g.tm_min)
            if r:
                langue = eibi.LANGUES.get(r[1], r[1])
                texte = (texte + "  ·  " if texte else "") + r[0] + (f" ({langue})" if langue else "")
        self.station.setText(texte or " ")

    def _eibi(self, index):
        self.eibi = index

    def _seconde(self):
        if time.monotonic() > getattr(self, "_dit_jusqua", 0):
            self.bandeau.setText(time.strftime("%H:%M:%S") + "   ·   " + time.strftime("%H:%M UTC", time.gmtime()))

    def dire(self, texte):
        self.bandeau.setText(texte)
        self._dit_jusqua = time.monotonic() + 5

    def _occupe(self, nom):
        self.occupe = nom
        en = nom == "Recherche"
        for b in self.paires["recherche"].touches:
            b.setText("Arrêter" if en else TOUCHES["recherche"][0][self.paires["recherche"].touches.index(b)])

    # ---- mémoires
    memoires_lues = False

    def _memoires(self, r):
        self.memoires = r
        self.memoires_lues = self.liee
        self._liste()
        if self.fenetre:
            self.fenetre.recues(r)

    def _memoire_active(self):
        e = self.etat
        if not e:
            return None
        pareilles = [n for n, m in self.memoires.items() if m[1] == e.hz and m[2] == e.mode]
        return self.rappelee if self.rappelee in pareilles else min(pareilles, default=None)

    def _liste(self, *_):
        cherche = self.filtre.text().strip().lower().replace(",", ".")
        self.liste.clear()
        active = self._active = self._memoire_active()
        for n in sorted(self.memoires):
            bande, hz, mode, nom = self.memoires[n]
            f = texte_frequence(hz, mode)
            if cherche and cherche not in f"{n} {nom} {bande} {mode} {f}".lower():
                continue
            it = QtWidgets.QListWidgetItem()
            it.setData(QtCore.Qt.UserRole, (n, nom or "Sans nom", f"{bande} · {mode}", f, n == active))
            it.setToolTip(f"{nom or 'Sans nom'} : {f} {'MHz' if mode == 'FM' else 'kHz'} {mode}, bande {bande}")
            self.liste.addItem(it)
        self.nb_mem.setText(str(len(self.memoires)) if self.memoires else "")

    def _marquer(self):
        active = self._memoire_active()
        if active == self._active:
            return
        self._active = active
        for i in range(self.liste.count()):
            it = self.liste.item(i)
            d = it.data(QtCore.Qt.UserRole)
            if d[4] != (d[0] == active):
                it.setData(QtCore.Qt.UserRole, d[:4] + (d[0] == active,))
            if d[0] == active:
                self.liste.scrollToItem(it)

    def rappeler(self, n):
        if n in self.memoires and self.etat:
            bande, hz, mode, nom = self.memoires[n]
            if self.poste.aller(bande, hz, mode):
                self.rappelee = n
                self.dire(f"Mémoire {n:02d}  {nom}")

    def modifier(self):
        if not self.fenetre:
            self.fenetre = FenetreMemoires(self, self.poste, self.memoires, self.source["nom"], self._courant)
            self.fenetre.setAttribute(QtCore.Qt.WA_DeleteOnClose)
            self.fenetre.fermee.connect(lambda: setattr(self, "fenetre", None))
        self.fenetre.show(); self.fenetre.raise_(); self.fenetre.activateWindow()

    def _courant(self):
        e = self.etat
        return (e.bande, e.hz, e.mode, "") if e else None

    # ---- touches
    def _touche(self, action, i):
        if isinstance(action, tuple):
            self.poste.envoyer(action[i])
        elif action == "bande":
            self.poste.changer_bande(1 if i else -1)
        elif action == "recherche":
            if self.occupe == "Recherche":
                self.poste.interrompre()
            elif self.etat:
                self.poste.chercher(1 if i else -1)
        elif action == "memoire" and self.memoires:
            tri = sorted(self.memoires)
            n = self._memoire_active() or self.rappelee
            k = tri.index(n) + (1 if i else -1) if n in tri else (0 if i else -1)
            self.rappeler(tri[k % len(tri)])
        elif action == "muet" and self.etat:
            if i == 0 and self.etat.volume and not self.volume_avant:
                self.volume_avant, self._muet_a = self.etat.volume, time.monotonic()
                self.poste.envoyer("v" * self.etat.volume)
            elif i == 1 and self.volume_avant:
                self.poste.envoyer("V" * max(0, self.volume_avant - self.etat.volume))
                self.volume_avant = None

    def saisir(self):
        e = self.etat
        if not e:
            return
        fm = e.mode == "FM"
        t, ok = QtWidgets.QInputDialog.getText(self, "Fréquence", "En MHz (ex. 103,5) :" if fm else "En kHz (ex. 7074 ou 14074,5), ou en MHz pour la FM (ex. 103,5) :")
        if not ok or not t.strip():
            return
        mode = e.mode
        hz = lire_hz(t, mode)
        if hz and fm and hz > 108_000_000:                      # kHz tapés alors que le poste est en FM
            mode, hz = "AM", lire_hz(t, "AM")
        elif hz and not fm and 64_000 <= hz <= 108_000:         # MHz tapés hors FM
            mode, hz = "FM", hz * 1000
        if not hz:
            return self.dire("Fréquence illisible")
        # reste sur la bande en cours si elle convient
        bande = e.bande if not erreur_memoire(e.bande, hz, mode, "") and rang_bande(e.bande, hz) == rang_bande(e.bande, e.hz) else bande_pour(hz, mode)
        if not bande:
            return self.dire("Fréquence hors des bandes du poste")
        self.poste.aller(bande, hz, mode)

    def closeEvent(self, e):
        if self.fenetre and not self.fenetre.close():
            return e.ignore()
        self.reglages["fenetre"] = bytes(self.saveGeometry().toBase64()).decode()
        self._sauver()
        self.poste.fermer()
        for f in (self.chercheur, getattr(self, "chargeur", None)):
            if f and f.isRunning():
                f.wait(6000)
        super().closeEvent(e)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--hote", help="adresse du poste en Wi-Fi (port 60000), sans recherche")
    ap.add_argument("--usb", help="port série du poste, sans recherche (ex. /dev/ttyACM0)")
    a = ap.parse_args()
    os.environ.setdefault("RESOURCE_NAME", ID)
    QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling)
    app = QtWidgets.QApplication([ID])
    app.setApplicationName(NOM); app.setDesktopFileName(ID); app.setStyle("Fusion")
    app.setWindowIcon(QtGui.QIcon(os.path.join(os.path.dirname(os.path.realpath(__file__)), "icon.svg")))
    source = None
    if a.hote or a.usb:
        source = {"genre": "usb" if a.usb else "wifi", "cible": a.usb or a.hote, "nom": a.usb or a.hote}
    f = Fenetre(source)
    f.show()
    signal.signal(signal.SIGTERM, lambda *_: f.close())        # arrêt demandé : fermeture normale, réglages gardés
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
