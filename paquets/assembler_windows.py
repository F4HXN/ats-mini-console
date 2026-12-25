"""Assemblage de ATS Mini Console pour Windows, exécuté dans le conteneur Debian (voir construire.sh)."""
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess

source, sortie, t = Path('/source'), Path('/sortie'), Path('/tmp/t')
ici, outils = source / 'paquets', sortie / 'outils'
PROGRAMME = ('ats_mini_console.py', 'barre.py', 'poste.py', 'elements.py', 'memoires.py', 'eibi.py', 'faux_poste.py', 'icon.svg')
app = Path('/tmp/app')
code, py = app / 'app', app / 'python'
for d in (t, code, app / 'licences'):
    d.mkdir(parents=True)
run = lambda *c, **k: subprocess.run([str(x) for x in c], check=True, **k)
version = re.search(r'^VERSION = "([\d.]+)"', (source / 'ats_mini_console.py').read_text(), re.M)[1]

# 1. Programme
for n in (*PROGRAMME, 'paquets/lanceur.py', 'paquets/controle.py'):
    shutil.copy(source / n, code)
(app / 'licences/LICENCES.txt').write_text('\ufeff' + (ici / 'LICENCES.txt').read_text(), newline='\r\n')

# 2. Python et PyQt5
run('tar', '-xzf', outils / 'python.tar.gz', '-C', app)
site = py / 'Lib/site-packages'
shutil.rmtree(site)
run('python3', '-m', 'pip', 'install', '-q', '--no-cache-dir', '--no-compile', '--no-deps', '--only-binary=:all:', '--platform', 'win_amd64',
    '--python-version', '3.14', '--implementation', 'cp', '--target', site, '-r', ici / 'requirements-windows.txt')
for n in ('test', 'idlelib', 'turtledemo', 'ensurepip', 'tkinter', 'lib2to3'):
    shutil.rmtree(py / 'Lib' / n, ignore_errors=True)
for p in (py / 'include', py / 'libs', py / 'Scripts', py / 'tcl', site / 'bin'):
    shutil.rmtree(p, ignore_errors=True)
for p in list(app.rglob('*.pdb')):
    p.unlink()


def besoins(p):
    r = subprocess.run(['x86_64-w64-mingw32-objdump', '-p', str(p)], capture_output=True, text=True).stdout
    return re.findall(r'DLL Name: (\S+)', r)


# 3. Qt : seulement les modules utiles et ce dont ils dépendent
qt = site / 'PyQt5'
garder = {'QtCore', 'QtGui', 'QtWidgets', 'QtSvg', 'QtNetwork', 'sip'}
for p in list(qt.iterdir()):
    if p.is_file() and (p.suffix == '.pyi' or p.suffix == '.pyd' and p.stem.split('.')[0] not in garder):
        p.unlink()
for n in ('bindings', 'uic', 'Qt5/qml', 'Qt5/qsci'):
    shutil.rmtree(qt / n, ignore_errors=True)
for p in (qt / 'Qt5/plugins').iterdir():
    if p.name not in {'platforms', 'imageformats', 'iconengines', 'styles'}:
        shutil.rmtree(p)
for p in (qt / 'Qt5/translations').rglob('*.qm'):
    if not re.match(r'(qt|qtbase)_(fr|en)\.qm', p.name):
        p.unlink()
dlls = {p.name.lower(): p for p in (qt / 'Qt5/bin').glob('*.dll')}
file, utiles = [*qt.glob('*.pyd'), *(qt / 'Qt5/plugins').rglob('*.dll')], set()
while file:
    for n in map(str.lower, besoins(file.pop())):
        if n in dlls and n not in utiles:
            utiles.add(n)
            file.append(dlls[n])
for n, p in dlls.items():
    if (n.startswith('qt5') or 'ssl' in n or 'crypto' in n) and n not in utiles:
        p.unlink()
# Une seule version, récente, des bibliothèques Visual C++, à côté de python.exe
recentes = {p.name.lower(): p for p in site.rglob('*140*.dll') if (p.parent / 'vccorlib140.dll').exists()}
voulues = [n for n in recentes if re.fullmatch(r'(msvcp140(_\d|_atomic_wait|_codecvt_ids)?|vcruntime140(_1)?|concrt140)\.dll', n)]
assert {'msvcp140.dll', 'vcruntime140.dll', 'vcruntime140_1.dll'} <= set(voulues), sorted(recentes)
for n in voulues:
    shutil.copy(recentes[n], t / n)
for p in [*site.rglob('*.dll'), *py.glob('*.dll')]:
    if p.name.lower() in recentes:
        p.unlink()
for n in voulues:
    shutil.copy(t / n, py / n)

# 4. Icône et démarreur
images = []
for c in (16, 24, 32, 48, 64, 128, 256):
    run('rsvg-convert', '-w', c, '-h', c, '-o', t / 'i.png', source / 'icon.svg')
    images.append((c, (t / 'i.png').read_bytes()))
pos, entetes = 6 + 16 * len(images), b''
for c, o in images:
    entetes += struct.pack('<BBBBHHII', c % 256, c % 256, 0, 0, 1, 32, len(o), pos)
    pos += len(o)
(app / 'ats-mini-console.ico').write_bytes(struct.pack('<HHH', 0, 1, len(images)) + entetes + b''.join(o for _, o in images))
(t / 'r.rc').write_text(f'1 ICON "{app}/ats-mini-console.ico"\n')
run('x86_64-w64-mingw32-windres', t / 'r.rc', '-O', 'coff', '-o', t / 'r.o')
run('x86_64-w64-mingw32-gcc', '-O2', '-s', '-municode', '-mwindows', '-static', ici / 'demarreur.c', t / 'r.o', '-o', app / 'ATS Mini Console.exe')

# 5. Fichiers Python compilés d'avance : premier démarrage rapide
run('tar', '-xzf', outils / 'python-linux.tar.gz', '-C', t)
subprocess.run([t / 'python/bin/python3', '-I', '-W', 'ignore', '-m', 'compileall', '-q', '-j', '4', '--invalidation-mode', 'unchecked-hash',
                '-s', app, py / 'Lib', code], stdout=subprocess.DEVNULL)
assert len(list(app.rglob('*.cpython-314.pyc'))) > 400
print(sum(p.stat().st_size for p in app.rglob('*') if p.is_file()) // 10**6, 'Mo installés', flush=True)

# 6. Installateur
cible = sortie / f'ATS-Mini-Console-{version}-Setup.exe'
run('makensis', '-V2', '-INPUTCHARSET', 'UTF8', f'-DVERSION={version}', f'-DAPP={app}', f'-DSORTIE={cible}',
    *(['-DRAPIDE'] if os.environ.get('RAPIDE') else []), ici / 'installeur.nsi')
print(cible.name, cible.stat().st_size // 10**6, 'Mo à télécharger')
