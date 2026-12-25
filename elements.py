"""Éléments dessinés : afficheur à segments, S-mètres, molette, paire de touches, ligne de mémoire."""
import math

from PyQt5 import QtCore, QtGui, QtWidgets

P, R, C = QtCore.QPointF, QtCore.QRectF, QtGui.QColor
JAUNE, VERT, ROUGE, TEXTE, DOUX = "#ffe014", "#3dff5a", "#ff4d4d", "#f2f8fc", "#b9c7d0"

SEGMENTS = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc",
            "7": "abc", "8": "abcdefg", "9": "abcdfg", "-": "g", " ": ""}


class Afficheur(QtWidgets.QWidget):
    """Fréquence en chiffres à sept segments, segments éteints visibles en filigrane."""
    def __init__(self):
        super().__init__()
        self.texte = "-----"
        self.setMinimumSize(300, 84)

    def regler(self, texte):
        if texte != self.texte:
            self.texte = texte
            self.setAccessibleName(texte)
            self.update()

    def paintEvent(self, _):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        chiffres = [c for c in self.texte if c != "."]
        h = min(self.height() - 16, 74)
        l = h * .54
        pas = l * 1.24
        if pas * max(len(chiffres), 7) > self.width() - 20:
            k = (self.width() - 20) / (pas * max(len(chiffres), 7))
            h, l, pas = h * k, l * k, pas * k
        p.translate((self.width() - pas * len(chiffres)) / 2 + h * .07, (self.height() - h) / 2)
        p.shear(-.07, 0)
        p.setPen(QtCore.Qt.NoPen)
        e = h * .115
        x = -pas
        for c in self.texte:
            if c == ".":
                p.setBrush(C(JAUNE))
                p.drawEllipse(P(x + l + (pas - l) / 2, h - e * .55), e * .62, e * .62)
                continue
            x += pas
            for nom in "abcdefg":
                p.setBrush(C(JAUNE) if nom in SEGMENTS.get(c, "") else C(255, 224, 20, 16))
                p.drawPolygon(self._segment(nom, x, l, h, e))

    @staticmethod
    def _segment(nom, x, l, h, e):
        j, m = e * .14, e / 2
        if nom in "agd":
            y = {"a": m, "g": h / 2, "d": h - m}[nom]
            g, d = x + m + j, x + l - m - j
            pts = [(g, y), (g + m, y - m), (d - m, y - m), (d, y), (d - m, y + m), (g + m, y + m)]
        else:
            cx = x + (m if nom in "fe" else l - m)
            a, b = (m, h / 2) if nom in "fb" else (h / 2, h - m)
            a, b = a + j, b - j
            pts = [(cx, a), (cx + m, a + m), (cx + m, b - m), (cx, b), (cx - m, b - m), (cx - m, a + m)]
        return QtGui.QPolygonF([P(*q) for q in pts])


class Metre(QtWidgets.QWidget):
    """Barre à segments graduée ; repères = [(position 0..1, texte)], rouge à partir de « chaud »."""
    def __init__(self, reperes, chaud=1.0):
        super().__init__()
        self.reperes, self.chaud = reperes, chaud
        self.titre, self.valeur = "", 0.0
        self.setMinimumSize(210, 56)
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)

    def regler(self, titre, valeur):
        self.titre, self.valeur = titre, min(max(valeur, 0), 1)
        self.update()

    def paintEvent(self, _):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        g, l = 12, self.width() - 24
        f = QtGui.QFont(self.font()); f.setPixelSize(13); f.setBold(True)
        p.setFont(f); p.setPen(C(TEXTE))
        p.drawText(R(0, 0, self.width(), 18), QtCore.Qt.AlignCenter, self.titre)
        f.setPixelSize(10); f.setBold(False); p.setFont(f); p.setPen(C(DOUX))
        for x, t in self.reperes:
            p.drawText(R(g + x * l - 20, 19, 40, 13), QtCore.Qt.AlignCenter, t)
        n = 40
        w = l / n
        allumes = round(self.valeur * n)
        p.setPen(QtCore.Qt.NoPen)
        for i in range(n):
            c = C(ROUGE if (i + .5) / n > self.chaud else VERT)
            c.setAlpha(255 if i < allumes else 38)
            p.setBrush(c)
            p.drawRoundedRect(R(g + i * w + .8, 36, w - 1.6, 14), 1.5, 1.5)


class Molette(QtWidgets.QWidget):
    """Molette de la souris ou glisser en tournant : accord ; clic : bouton du poste."""
    cran = QtCore.pyqtSignal(int)
    clic = QtCore.pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setMinimumSize(170, 170)
        self.angle, self._prec, self._cumul, self._bouge = 0.0, None, 0.0, False
        self.setCursor(QtCore.Qt.OpenHandCursor)
        self.setToolTip("Molette de la souris, ou glisser en tournant : accord\nClic : bouton du poste")

    def _a(self, pos):
        c = self.rect().center()
        return math.degrees(math.atan2(pos.y() - c.y(), pos.x() - c.x()))

    def wheelEvent(self, e):
        d = e.angleDelta().y()
        if d:
            n = 1 if d > 0 else -1
            self.angle += 15 * n
            self.cran.emit(n)
            self.update()

    def mousePressEvent(self, e):
        self._prec, self._bouge, self._cumul = self._a(e.pos()), False, 0.0
        self.setCursor(QtCore.Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self._prec is None:
            return
        a = self._a(e.pos())
        d = (a - self._prec + 180) % 360 - 180
        self._prec = a
        self.angle += d
        self._cumul += d
        self._bouge = self._bouge or abs(self._cumul) > 4
        while abs(self._cumul) >= 15:
            n = 1 if self._cumul > 0 else -1
            self.cran.emit(n)
            self._cumul -= 15 * n
        self.update()

    def mouseReleaseEvent(self, e):
        self.setCursor(QtCore.Qt.OpenHandCursor)
        if self._prec is not None and not self._bouge:
            self.clic.emit()
        self._prec = None

    def paintEvent(self, _):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        r = min(self.width(), self.height()) / 2 - 8
        c = P(self.width() / 2, self.height() / 2)
        p.setPen(QtCore.Qt.NoPen)
        for i in range(6):                                 # ombre portée
            p.setBrush(C(0, 0, 0, 16)); p.drawEllipse(c + P(0, 3), r + 6 - i, r + 6 - i)
        p.setBrush(C("#07121b")); p.drawEllipse(c, r, r)
        p.setPen(QtGui.QPen(C("#4a555c"), 2))
        for i in range(60):
            a = math.radians(i * 6 + self.angle)
            p.drawLine(c + P(math.cos(a), math.sin(a)) * (r - 8), c + P(math.cos(a), math.sin(a)) * (r - 3))
        g = QtGui.QLinearGradient(c - P(r * .6, r), c + P(r * .6, r))
        g.setColorAt(0, C("#4a5a66")); g.setColorAt(.5, C("#2b3740")); g.setColorAt(1, C("#1a2329"))
        p.setBrush(g); p.setPen(QtGui.QPen(C("#7d94a3"), 1.5)); p.drawEllipse(c, r * .86, r * .86)
        a = math.radians(self.angle - 90)
        q = c + P(math.cos(a), math.sin(a)) * (r * .55)
        g = QtGui.QRadialGradient(q, r * .2)
        g.setColorAt(0, C("#0b1114")); g.setColorAt(.8, C("#141c21")); g.setColorAt(1, C("#2c3a44"))
        p.setBrush(g); p.setPen(QtGui.QPen(C("#8fa6b4"), 1.2)); p.drawEllipse(q, r * .2, r * .2)


class Paire(QtWidgets.QWidget):
    """Deux touches (− et +) ; en mode « ordre », la paire se glisse sur une autre pour échanger leurs places."""
    echange = QtCore.pyqtSignal(str, str)

    def __init__(self, cle, textes, repete, aide):
        super().__init__()
        self.cle, self.deplacable = cle, False
        l = QtWidgets.QHBoxLayout(self)
        l.setContentsMargins(3, 3, 3, 3); l.setSpacing(7)
        self.touches = []
        for t in textes:
            b = QtWidgets.QPushButton(t)
            b.setObjectName("touche"); b.setMinimumSize(92, 38); b.setFocusPolicy(QtCore.Qt.NoFocus)
            b.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
            b.setMaximumHeight(52); b.setToolTip(aide)
            if repete:
                b.setAutoRepeat(True); b.setAutoRepeatDelay(450); b.setAutoRepeatInterval(120)
            l.addWidget(b)
            self.touches.append(b)

    def deplacer(self, oui):
        self.deplacable = oui
        for b in self.touches:
            b.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents, oui)
        self.setCursor(QtCore.Qt.OpenHandCursor if oui else QtCore.Qt.ArrowCursor)
        self.update()

    def mouseReleaseEvent(self, e):
        if self.deplacable:
            w = QtWidgets.QApplication.widgetAt(e.globalPos())
            while w and not isinstance(w, Paire):
                w = w.parentWidget()
            if w and w is not self:
                self.echange.emit(self.cle, w.cle)

    def mousePressEvent(self, e):
        e.setAccepted(self.deplacable)

    def paintEvent(self, _):
        if self.deplacable:
            p = QtGui.QPainter(self)
            p.setRenderHint(QtGui.QPainter.Antialiasing)
            p.setPen(QtGui.QPen(C(JAUNE), 1.4, QtCore.Qt.DashLine))
            p.drawRoundedRect(R(self.rect()).adjusted(1, 1, -1, -1), 11, 11)


class LigneMemoire(QtWidgets.QStyledItemDelegate):
    """Une mémoire de la liste : numéro, nom, bande et mode, fréquence."""
    def sizeHint(self, o, i):
        return QtCore.QSize(200, 46)

    def paint(self, p, o, i):
        n, nom, detail, freq, active = i.data(QtCore.Qt.UserRole)
        p.save()
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        r = R(o.rect).adjusted(2, 2, -4, -2)
        survol = o.state & QtWidgets.QStyle.State_MouseOver
        p.setPen(QtGui.QPen(C(JAUNE), 1.3) if active else QtCore.Qt.NoPen)
        p.setBrush(C(255, 224, 20, 30) if active else C(255, 255, 255, 28 if survol else 13))
        p.drawRoundedRect(r, 9, 9)
        f = QtGui.QFont(o.font)
        f.setPixelSize(11); p.setFont(f); p.setPen(C(DOUX))
        p.drawText(r.adjusted(9, 0, 0, 0), QtCore.Qt.AlignVCenter, f"{n:02d}")
        p.drawText(r.adjusted(34, 23, 0, -4), QtCore.Qt.AlignVCenter, detail)
        f.setPixelSize(14); f.setBold(True); p.setFont(f); p.setPen(C(TEXTE))
        p.drawText(r.adjusted(34, 4, 0, -19), QtCore.Qt.AlignVCenter, nom)
        p.setPen(C(JAUNE))
        p.drawText(r.adjusted(0, 0, -10, 0), QtCore.Qt.AlignVCenter | QtCore.Qt.AlignRight, freq)
        p.restore()
