"""Barre de titre à la couleur du thème : teinter(couleur) l'applique à toutes les fenêtres, présentes et à venir.

Windows 11 : la barre du système est teintée. Linux : le bureau dessine la barre et n'accepte pas de couleur,
elle est donc remplacée par celle-ci (déplacer, agrandir, réduire, fermer et bords pour changer la taille).
Sous Windows 11, la barre du système est colorée ; sous Linux, elle est dessinée par le programme.
"""
import sys

from PyQt5 import QtCore, QtGui, QtWidgets

Qt = QtCore.Qt
WINDOWS = sys.platform == "win32"
HAUTEUR, BORD = 36, 6
TEXTE = "#f2f8fc"
_habilleur = None


class Bouton(QtWidgets.QAbstractButton):
    """Dessiné ici, pour ne pas dépendre de la feuille de style du programme."""
    def __init__(self, parent, genre, aide, f):
        super().__init__(parent)
        self.genre = genre
        self.setToolTip(aide); self.setAccessibleName(aide)
        self.setFocusPolicy(Qt.NoFocus); self.setFixedSize(40, HAUTEUR); self.setAttribute(Qt.WA_Hover)
        self.clicked.connect(lambda _: f())

    def paintEvent(self, _):
        p = QtGui.QPainter(self); p.setRenderHint(p.Antialiasing)
        if self.underMouse():
            p.setPen(Qt.NoPen); p.setBrush(QtGui.QColor("#d83b3b") if self.genre == "fermer" else QtGui.QColor(255, 255, 255, 60 if self.isDown() else 35))
            p.drawEllipse(QtCore.QPointF(20, HAUTEUR / 2), 13, 13)
        p.setPen(QtGui.QPen(QtGui.QColor(TEXTE), 1.5)); p.setBrush(Qt.NoBrush)
        p.translate(20, HAUTEUR / 2)
        if self.genre == "fermer":
            p.drawLine(QtCore.QPointF(-4.5, -4.5), QtCore.QPointF(4.5, 4.5)); p.drawLine(QtCore.QPointF(-4.5, 4.5), QtCore.QPointF(4.5, -4.5))
        elif self.genre == "reduire":
            p.drawLine(QtCore.QPointF(-5, 4), QtCore.QPointF(5, 4))
        elif self.window().isMaximized():
            p.drawRect(QtCore.QRectF(-5, -2, 7, 7)); p.drawPolyline(QtGui.QPolygonF([QtCore.QPointF(x, y) for x, y in ((-2, -5), (5, -5), (5, 2))]))
        else:
            p.drawRect(QtCore.QRectF(-4.5, -4.5, 9, 9))


class Bord(QtWidgets.QWidget):
    """Bord ou coin de la fenêtre : change sa taille."""
    def __init__(self, parent, cotes):
        super().__init__(parent)
        self.cotes = cotes
        v, h = bool(cotes & (Qt.TopEdge | Qt.BottomEdge)), bool(cotes & (Qt.LeftEdge | Qt.RightEdge))
        self.setCursor(Qt.SizeVerCursor if not h else Qt.SizeHorCursor if not v else
                       Qt.SizeFDiagCursor if cotes in (Qt.TopEdge | Qt.LeftEdge, Qt.BottomEdge | Qt.RightEdge) else Qt.SizeBDiagCursor)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.window().windowHandle().startSystemResize(Qt.Edges(self.cotes))


class Barre(QtWidgets.QWidget):
    def __init__(self, f):
        super().__init__(f)
        self.f, self.appui = f, None
        m = f.contentsMargins()
        f.setContentsMargins(m.left(), m.top() + HAUTEUR, m.right(), m.bottom())
        if f.minimumHeight():
            f.setMinimumHeight(f.minimumHeight() + HAUTEUR)
        principale = f.windowType() == Qt.Window
        self.agrandir = principale or bool(f.windowFlags() & Qt.WindowMaximizeButtonHint)
        self.boutons = []
        if principale:
            self.boutons.append(Bouton(self, "reduire", "Réduire", f.showMinimized))
        if self.agrandir:
            self.boutons.append(Bouton(self, "agrandir", "Agrandir ou rétablir", self.basculer))
        self.boutons.append(Bouton(self, "fermer", "Fermer", f.close))
        T, B, G, D = Qt.TopEdge, Qt.BottomEdge, Qt.LeftEdge, Qt.RightEdge
        self.bords = [Bord(f, c) for c in (T, B, G, D, T | G, T | D, B | G, B | D)]
        f.installEventFilter(self)
        self.placer(); self.show()
        for b in self.bords:
            b.show()

    def basculer(self):
        self.f.showNormal() if self.f.isMaximized() else self.f.showMaximized()

    def placer(self):
        l, h, b = self.f.width(), self.f.height(), BORD
        self.setGeometry(0, 0, l, HAUTEUR); self.raise_()
        x = l - 6
        for bt in reversed(self.boutons):
            x -= bt.width(); bt.move(x, 0)
        fixe = self.f.isMaximized() or self.f.isFullScreen() or self.f.minimumSize() == self.f.maximumSize()
        for w, r in zip(self.bords, ((b, 0, l - 2 * b, 4), (b, h - b, l - 2 * b, b), (0, b, b, h - 2 * b), (l - b, b, b, h - 2 * b),
                                     (0, 0, b, b), (l - b, 0, b, b), (0, h - b, b, b), (l - b, h - b, b, b))):
            w.setGeometry(*r); w.setVisible(not fixe); w.raise_()

    def eventFilter(self, o, e):
        if e.type() in (QtCore.QEvent.Resize, QtCore.QEvent.WindowStateChange, QtCore.QEvent.Show):
            self.placer()
        elif e.type() in (QtCore.QEvent.WindowTitleChange, QtCore.QEvent.ActivationChange):
            self.update()
        return False

    def mousePressEvent(self, e):
        self.appui = e.pos() if e.button() == Qt.LeftButton else None

    def mouseMoveEvent(self, e):
        if self.appui is not None and (e.pos() - self.appui).manhattanLength() > 4:
            self.appui = None
            self.f.windowHandle().startSystemMove()

    def mouseReleaseEvent(self, e):
        self.appui = None

    def mouseDoubleClickEvent(self, e):
        self.appui = None
        if self.agrandir and e.button() == Qt.LeftButton:
            self.basculer()

    def paintEvent(self, _):
        p = QtGui.QPainter(self)
        if self.f.objectName() != "fond":                   # « fond » : la fenêtre a déjà le dégradé du thème, qui continue dessous
            p.fillRect(self.rect(), _habilleur.couleur)
        t = p.font(); t.setBold(True); p.setFont(t)
        c = QtGui.QColor(TEXTE); c.setAlpha(255 if self.f.isActiveWindow() else 150); p.setPen(c)
        cote = 40 * len(self.boutons) + 14
        r = self.rect().adjusted(cote, 0, -cote, 0)
        p.drawText(r, Qt.AlignCenter, p.fontMetrics().elidedText(self.f.windowTitle(), Qt.ElideRight, r.width()))


def _windows(f, couleur):
    """Windows 11 : couleurs de la barre, du texte et du bord. Windows 10 ne connaît que « sombre »."""
    import ctypes
    def rvb(c):
        c = QtGui.QColor(c); return c.red() | c.green() << 8 | c.blue() << 16
    for attribut, v in ((20, 1), (35, rvb(couleur)), (36, rvb(TEXTE)), (34, rvb(couleur))):
        ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(int(f.winId())), attribut, ctypes.byref(ctypes.c_int(v)), 4)


class Habilleur(QtCore.QObject):
    couleur = QtGui.QColor("#000000")

    def eventFilter(self, o, e):
        # Polish : une seule fois par fenêtre, juste avant qu'elle n'apparaisse
        if e.type() == QtCore.QEvent.Polish and isinstance(o, QtWidgets.QWidget) and o.isWindow():
            self.habiller(o)
        return False

    def habiller(self, f):
        if f.windowType() not in (Qt.Window, Qt.Dialog) or f.property("barre"):
            return
        f.setProperty("barre", True)
        if WINDOWS:
            return _windows(f, self.couleur)
        f.overrideWindowFlags(f.windowFlags() | Qt.FramelessWindowHint)
        if f.windowHandle():
            f.windowHandle().setFlags(f.windowFlags())
        f._barre = Barre(f)


def teinter(couleur):
    global _habilleur
    app = QtWidgets.QApplication.instance()
    if _habilleur is None:
        _habilleur = Habilleur(app); app.installEventFilter(_habilleur)
    _habilleur.couleur = QtGui.QColor(couleur)
    for f in app.topLevelWidgets():
        if f.property("barre"):
            _windows(f, couleur) if WINDOWS else f.update()
