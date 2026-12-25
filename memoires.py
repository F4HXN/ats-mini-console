"""Fenêtre de modification des mémoires du poste."""
import csv
import os
import time

from PyQt5 import QtCore, QtGui, QtWidgets

from poste import MEMOIRES_MAX, MODES, NOM_MAX, NOMS_BANDES, bande_pour, erreur_memoire

SAUVEGARDES = os.path.join(os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")), "ats-mini-console")


def texte_hz(hz, mode):
    """Hz → texte à modifier : MHz en FM, kHz sinon, sans perdre un seul hertz."""
    n, d = divmod(hz, 1_000_000 if mode == "FM" else 1000)
    dec = f"{d:0{6 if mode == 'FM' else 3}d}".rstrip("0")
    return f"{n},{dec}" if dec else str(n)


def lire_hz(texte, mode):
    try:
        v = float(texte.replace(" ", "").replace("\u202f", "").replace(",", "."))
        return round(v * (1_000_000 if mode == "FM" else 1000))
    except (ValueError, OverflowError):
        return None


def ecrire_csv(chemin, memoires):
    """numéro,bande,Hz,mode,nom."""
    with open(chemin, "w", encoding="utf-8", newline="") as f:
        f.write("# Mémoires ATS Mini : numéro,bande,Hz,mode,nom\n")
        for n in sorted(memoires):
            f.write(f"{n}," + ",".join(map(str, memoires[n])) + "\n")


def lire_csv(chemin):
    r = {}
    with open(chemin, encoding="utf-8-sig") as f:
        for i, c in enumerate(csv.reader(f), 1):
            if not c or c[0].lstrip().startswith("#"):
                continue
            try:
                n, bande, hz, mode = int(c[0]), c[1].strip(), int(c[2]), c[3].strip()
            except (ValueError, IndexError):
                raise ValueError(f"ligne {i} illisible")
            nom = ",".join(c[4:]).strip()
            err = erreur_memoire(bande, hz, mode, nom)
            if not 1 <= n <= MEMOIRES_MAX or n in r or err:
                raise ValueError(f"ligne {i} : {err or 'numéro invalide ou en double'}")
            r[n] = (bande, hz, mode, nom)
    return r


class Choix(QtWidgets.QStyledItemDelegate):
    """Liste déroulante pour les colonnes Bande et Mode."""
    def __init__(self, valeurs, parent):
        super().__init__(parent)
        self.valeurs = valeurs

    def createEditor(self, parent, *_):
        c = QtWidgets.QComboBox(parent)
        c.addItems(self.valeurs)
        c.activated.connect(lambda _: (self.commitData.emit(c), self.closeEditor.emit(c)))
        return c

    def setEditorData(self, c, i):
        c.setCurrentText(i.data())
        QtCore.QTimer.singleShot(0, c.showPopup)

    def setModelData(self, c, modele, i):
        modele.setData(i, c.currentText())


class FenetreMemoires(QtWidgets.QDialog):
    fermee = QtCore.pyqtSignal()
    NUM, NOM, FREQ, MODE, BANDE = range(5)

    def __init__(self, parent, poste, memoires, nom_poste, courant):
        super().__init__(parent)
        self.poste, self.courant, self.nom_poste = poste, courant, nom_poste
        self.setObjectName("fond")
        self.setWindowTitle(f"Mémoires · {nom_poste}")
        self.setWindowFlag(QtCore.Qt.WindowMaximizeButtonHint)
        self.resize(760, 680)
        self.origine, self._remplit, self._ecrit = {}, False, False

        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(18, 16, 18, 16); v.setSpacing(12)
        haut = QtWidgets.QHBoxLayout()
        for texte, f, aide in (("Ajouter", self.ajouter, "Nouvelle mémoire, sur la fréquence en cours"),
                               ("Supprimer", self.supprimer, "Supprime les lignes choisies"),
                               ("Monter", lambda: self.bouger(-1), "Échange avec la ligne au-dessus"),
                               ("Descendre", lambda: self.bouger(1), "Échange avec la ligne au-dessous"),
                               ("Trier par fréquence", self.trier, "Range et renumérote à partir de 1")):
            b = QtWidgets.QPushButton(texte); b.setToolTip(aide); b.setAutoDefault(False); b.clicked.connect(f)
            haut.addWidget(b)
        haut.addStretch()
        v.addLayout(haut)

        t = self.table = QtWidgets.QTableWidget(0, 5)
        t.setHorizontalHeaderLabels(["N°", "Nom", "Fréquence", "Mode", "Bande"])
        t.verticalHeader().hide()
        t.verticalHeader().setDefaultSectionSize(34)
        t.setSelectionBehavior(t.SelectRows)
        t.setAlternatingRowColors(True)
        t.setShowGrid(False)
        t.horizontalHeader().setSectionResizeMode(self.NOM, QtWidgets.QHeaderView.Stretch)
        for c, l in ((self.NUM, 60), (self.FREQ, 180), (self.MODE, 100), (self.BANDE, 110)):
            t.setColumnWidth(c, l)
        t.setItemDelegateForColumn(self.MODE, Choix(MODES, t))
        t.setItemDelegateForColumn(self.BANDE, Choix(NOMS_BANDES, t))
        t.itemChanged.connect(self._change)
        v.addWidget(t, 1)
        aide = QtWidgets.QLabel(f"Double-clic pour modifier. Fréquence en MHz pour la FM, en kHz sinon. "
                                f"Nom : {NOM_MAX} caractères au plus, sans accent.")
        aide.setObjectName("doux"); aide.setWordWrap(True)
        v.addWidget(aide)
        self.info = QtWidgets.QLabel(); self.info.setWordWrap(True); self.info.setMinimumHeight(36)
        v.addWidget(self.info)
        bas = QtWidgets.QHBoxLayout()
        self.b_fichiers = []
        for texte, f in (("Importer…", self.importer), ("Exporter…", self.exporter), ("Relire le poste", self.relire)):
            b = QtWidgets.QPushButton(texte); b.setAutoDefault(False); b.clicked.connect(f); bas.addWidget(b)
        bas.addStretch()
        fermer = QtWidgets.QPushButton("Fermer"); fermer.setAutoDefault(False); fermer.clicked.connect(self.close)
        self.b_ecrire = QtWidgets.QPushButton("Écrire dans le poste")
        self.b_ecrire.setObjectName("principal"); self.b_ecrire.setAutoDefault(False)
        self.b_ecrire.clicked.connect(self.ecrire)
        bas.addWidget(fermer); bas.addWidget(self.b_ecrire)
        v.addLayout(bas)
        QtWidgets.QShortcut(QtGui.QKeySequence.Delete, t, activated=self.supprimer, context=QtCore.Qt.WidgetShortcut)
        poste.ecriture.connect(self._ecriture)
        self.charger(memoires)

    # ---- tableau
    def charger(self, memoires):
        self.origine = dict(memoires)
        self._remplir(memoires)

    def _remplir(self, memoires):
        self._remplit = True
        self.table.setRowCount(0)
        for n in sorted(memoires):
            self._ligne(self.table.rowCount(), n, memoires[n])
        self._remplit = False
        self.verifier()

    def _ligne(self, i, n, m):
        bande, hz, mode, nom = m
        self.table.insertRow(i)
        for c, t in ((self.NUM, str(n)), (self.NOM, nom), (self.FREQ, texte_hz(hz, mode)), (self.MODE, mode), (self.BANDE, bande)):
            it = QtWidgets.QTableWidgetItem(t)
            if c in (self.NUM, self.FREQ):
                it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            self.table.setItem(i, c, it)

    def _texte(self, i, c):
        it = self.table.item(i, c)
        return it.text().strip() if it else ""

    def _change(self, it):
        if self._remplit:
            return
        if it.column() in (self.FREQ, self.MODE):        # la bande suit, si elle ne convient plus
            i = it.row()
            mode = self._texte(i, self.MODE)
            hz = lire_hz(self._texte(i, self.FREQ), mode)
            if hz and erreur_memoire(self._texte(i, self.BANDE), hz, mode, ""):
                b = bande_pour(hz, mode)
                if b:
                    self._remplit = True
                    self.table.item(i, self.BANDE).setText(b)
                    self._remplit = False
        self.verifier()

    def contenu(self):
        """→ mémoires, {ligne: erreur}"""
        r, erreurs = {}, {}
        for i in range(self.table.rowCount()):
            num, mode, bande, nom = (self._texte(i, c) for c in (self.NUM, self.MODE, self.BANDE, self.NOM))
            hz = lire_hz(self._texte(i, self.FREQ), mode)
            if not num.isdigit() or not 1 <= int(num) <= MEMOIRES_MAX:
                erreurs[i] = f"numéro de 1 à {MEMOIRES_MAX}"
            elif int(num) in r:
                erreurs[i] = f"numéro {num} déjà pris"
            elif not hz:
                erreurs[i] = "fréquence illisible"
            else:
                err = erreur_memoire(bande, hz, mode, nom)
                if err:
                    erreurs[i] = err
                r[int(num)] = (bande, hz, mode, nom)
        return r, erreurs

    def verifier(self):
        r, erreurs = self.contenu()
        self._remplit = True
        for i in range(self.table.rowCount()):
            num = self._texte(i, self.NUM)
            nouveau = num.isdigit() and r.get(int(num)) != self.origine.get(int(num))
            coul = QtGui.QColor("#ff8a8a" if i in erreurs else "#ffe014" if nouveau else "#f2f8fc")
            for c in range(5):
                it = self.table.item(i, c)
                if it:
                    it.setForeground(coul); it.setToolTip(erreurs.get(i, ""))
        self._remplit = False
        n = len([k for k in set(r) | set(self.origine) if r.get(k) != self.origine.get(k)])
        if erreurs:
            i = min(erreurs)
            self.info.setText(f"⚠ Ligne {i + 1} : {erreurs[i]}")
        elif n:
            self.info.setText(f"{n} changement(s) à écrire, sur {len(r)} mémoires")
        else:
            self.info.setText(f"{len(r)} mémoires, identiques au poste")
        self.b_ecrire.setEnabled(bool(n) and not erreurs and not self._ecrit)
        self.change = bool(n or erreurs)

    def _choisies(self):
        return sorted({i.row() for i in self.table.selectionModel().selectedRows()})

    def ajouter(self):
        r, _ = self.contenu()
        pris = {int(t) for t in (self._texte(i, self.NUM) for i in range(self.table.rowCount())) if t.isdigit()}
        libre = next((n for n in range(1, MEMOIRES_MAX + 1) if n not in pris), None)
        if libre is None:
            return self.info.setText(f"Les {MEMOIRES_MAX} mémoires sont prises")
        m = self.courant() or ("VHF", 100_000_000, "FM", "")
        i = sum(1 for t in range(self.table.rowCount()) if self._texte(t, self.NUM).isdigit() and int(self._texte(t, self.NUM)) < libre)
        self._remplit = True
        self._ligne(i, libre, m)
        self._remplit = False
        self.verifier()
        self.table.setCurrentCell(i, self.NOM)
        self.table.editItem(self.table.item(i, self.NOM))

    def supprimer(self):
        for i in reversed(self._choisies()):
            self.table.removeRow(i)
        self.verifier()

    def bouger(self, sens):
        """Les numéros restent en place, le contenu des deux lignes s'échange."""
        s = self._choisies()
        if len(s) != 1 or not 0 <= s[0] + sens < self.table.rowCount():
            return
        a, b = s[0], s[0] + sens
        self._remplit = True
        for c in (self.NOM, self.FREQ, self.MODE, self.BANDE):
            x, y = self.table.item(a, c), self.table.item(b, c)
            tx, ty = x.text(), y.text()
            x.setText(ty); y.setText(tx)
        self._remplit = False
        self.table.selectRow(b)
        self.verifier()

    def trier(self):
        r, erreurs = self.contenu()
        if erreurs:
            return self.verifier()
        self._remplir(dict(enumerate(sorted(r.values(), key=lambda m: (m[1], m[2], m[3])), 1)))

    # ---- fichiers et poste
    def importer(self):
        f, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Importer des mémoires", "", "CSV (*.csv)")
        if not f:
            return
        try:
            r = lire_csv(f)
        except (OSError, ValueError) as e:
            QtWidgets.QMessageBox.warning(self, "Importer", f"Fichier refusé : {e}")
            return
        self._remplir(r)

    def exporter(self):
        r, erreurs = self.contenu()
        if erreurs:
            return self.verifier()
        f, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Exporter les mémoires", "memoires-ats-mini.csv", "CSV (*.csv)")
        if f:
            try:
                ecrire_csv(f, r)
                self.info.setText(f"Exporté : {f}")
            except OSError as e:
                QtWidgets.QMessageBox.warning(self, "Exporter", str(e))

    def _abandon(self):
        return not self.change or QtWidgets.QMessageBox.question(
            self, "Mémoires", "Les changements ne sont pas écrits dans le poste. Les abandonner ?") == QtWidgets.QMessageBox.Yes

    def relire(self):
        if self._abandon():
            self.change = False
            self.poste.lire_memoires()

    def recues(self, memoires):
        """Mémoires relues du poste : ne remplace jamais des changements en cours."""
        if not self.change and not self._ecrit:
            self.charger(memoires)

    def ecrire(self):
        r, erreurs = self.contenu()
        if erreurs:
            return self.verifier()
        ote = sorted(set(self.origine) - set(r))
        if ote and QtWidgets.QMessageBox.question(
                self, "Mémoires", f"{len(ote)} mémoire(s) seront effacées du poste. Continuer ?") != QtWidgets.QMessageBox.Yes:
            return
        try:                                              # copie de l'état d'avant, toujours
            os.makedirs(SAUVEGARDES, exist_ok=True)
            nom = "".join(c if c.isalnum() or c in "-_" else "_" for c in self.nom_poste)
            self.copie = os.path.join(SAUVEGARDES, f"memoires-{nom}-{time.strftime('%Y%m%d-%H%M%S')}.csv")
            ecrire_csv(self.copie, self.origine)
        except OSError as e:
            QtWidgets.QMessageBox.warning(self, "Mémoires", f"Rien n'est écrit : copie de secours impossible ({e})")
            return
        self._ecrit = self.poste.ecrire_memoires(self.origine, r)
        if self._ecrit:
            self._voulues = r
            self.table.setEnabled(False)
            self.info.setText("Écriture en cours…")
        self.b_ecrire.setEnabled(not self._ecrit)

    def _ecriture(self, ok, texte):
        if not self._ecrit:
            return
        self._ecrit = False
        self.table.setEnabled(True)
        if ok:
            self.charger(self._voulues)
        else:
            self.verifier()
        self.info.setText(texte + (f" Copie d'avant : {self.copie}" if ok else ""))

    def closeEvent(self, e):
        if self._ecrit or not self._abandon():
            e.ignore()
        else:
            self.poste.ecriture.disconnect(self._ecriture)
            e.accept()
            self.fermee.emit()

    def reject(self):                                    # touche Échap : même question que la croix
        self.close()
