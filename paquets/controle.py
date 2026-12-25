"""Contrôle du programme installé, sur un poste simulé : lanceur.py auto-controle [image.png]"""
import os
import sys
import tempfile
import time

os.environ['XDG_CONFIG_HOME'] = os.environ['XDG_DATA_HOME'] = tempfile.mkdtemp()     # PC vierge : aucun réglage
from PyQt5 import QtGui, QtWidgets
import ats_mini_console as a
import poste
from faux_poste import FauxPoste

app = QtWidgets.QApplication([a.ID]); app.setStyle('Fusion')
print(a.NOM, a.VERSION, '; Python', sys.version.split()[0], sys.platform)
assert not QtGui.QIcon(os.path.join(os.path.dirname(a.__file__), 'icon.svg')).pixmap(64).isNull(), 'icône illisible'
assert poste.serial, 'USB absent'
print('ports USB :', poste.ports_usb(), '; adresses :', poste._adresses_locales())
faux = FauxPoste({4: ('VHF', 103500000, 'FM', 'ESSAI'), 2: ('40M', 7074000, 'USB', 'FT8 40')})
f = a.Fenetre({'genre': 'wifi', 'cible': f'127.0.0.1:{faux.port}', 'nom': 'essai'}); f.show()


def attendre(c, quoi):
    fin = time.monotonic() + 15
    while not c():
        assert time.monotonic() < fin, 'trop long : ' + quoi
        app.processEvents(); time.sleep(.01)


attendre(lambda: len(f.memoires) == 2 and f.etat, 'mémoires')
f.rappeler(2); attendre(lambda: f.etat.hz == 7074000 and f.etat.mode == 'USB', 'rappel')
if len(sys.argv) > 2:
    f.grab().save(sys.argv[2])
assert f.close()
print('OK')
