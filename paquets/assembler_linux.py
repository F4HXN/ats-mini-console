"""Assemblage de l'AppImage et du .deb, exécuté dans le conteneur Ubuntu 22.04 (voir construire.sh)."""
from pathlib import Path
import re
import shutil
import subprocess

source, sortie, app = Path('/source'), Path('/sortie'), Path('/tmp/AppDir')
ici, outils = source / 'paquets', sortie / 'outils'
PROGRAMME = ('ats_mini_console.py', 'barre.py', 'poste.py', 'elements.py', 'memoires.py', 'eibi.py', 'faux_poste.py', 'icon.svg')
run = lambda *c, **k: subprocess.run([str(x) for x in c], check=True, **k)
texte = lambda *c: subprocess.run([str(x) for x in c], check=True, capture_output=True, text=True).stdout
version = re.search(r'^VERSION = "([\d.]+)"', (source / 'ats_mini_console.py').read_text(), re.M)[1]

# 1. Programme
lib = app / 'usr/lib/ats-mini-console'
lib.mkdir(parents=True)
for n in (*PROGRAMME, 'paquets/lanceur.py', 'paquets/controle.py'): shutil.copy(source / n, lib)
shutil.copy(ici / 'AppRun', app); (app / 'AppRun').chmod(0o755)

# 2. Python et ses bibliothèques
run('tar', '-xzf', outils / 'python-linux.tar.gz', '-C', app / 'usr')
py = app / 'usr/python'
python, std = py / 'bin/python3.14', py / 'lib/python3.14'
run(python, '-I', '-m', 'pip', 'install', '-q', '--no-cache-dir', '--no-compile', '--no-deps', '--only-binary=:all:', '-r', ici / 'requirements-linux.txt')
site = std / 'site-packages'
for n in ('test', 'idlelib', 'tkinter', 'turtledemo', 'ensurepip', 'config-3.14-x86_64-linux-gnu'): shutil.rmtree(std / n, ignore_errors=True)
pl = py / 'lib'
for p in [*(q for m in ('tcl*', 'tk*', 'itcl*', 'thread*', 'libtcl*', 'libtk*') for q in pl.glob(m)), *(std / 'lib-dynload').glob('_tkinter*'),
          *py.glob('include'), *py.glob('share'), *site.glob('pip*')]:
    shutil.rmtree(p) if p.is_dir() else p.unlink()

# 3. Qt : seulement les modules utiles et ce dont ils dépendent
qt = site / 'PyQt5'
garder = {'QtCore', 'QtGui', 'QtWidgets', 'QtSvg', 'QtNetwork', 'QtDBus', 'sip'}
for p in list(qt.iterdir()):
    if p.is_file() and (p.suffix == '.pyi' or p.suffix == '.so' and p.name.split('.')[0] not in garder): p.unlink()
for n in ('bindings', 'uic', 'Qt5/qml', 'Qt5/qsci', 'Qt5/libexec', 'Qt5/resources'): shutil.rmtree(qt / n, ignore_errors=True)
for p in (qt / 'Qt5/plugins').iterdir():
    if p.name not in {'platforms', 'imageformats', 'iconengines', 'styles', 'platforminputcontexts', 'platformthemes', 'xcbglintegrations'}: shutil.rmtree(p)
for p in (qt / 'Qt5/plugins/platforms').iterdir():
    if p.name not in {'libqxcb.so', 'libqoffscreen.so', 'libqminimal.so'}: p.unlink()
for p in (qt / 'Qt5/translations').rglob('*.qm'):
    if not re.match(r'(qt|qtbase)_(fr|en)\.qm', p.name): p.unlink()

# 4. Bibliothèques d'Ubuntu manquantes. Jamais embarquées : celles du noyau, du pilote graphique et de l'affichage
SYSTEME = re.compile(r'^(ld-linux|libc\.|libm\.|libdl|libpthread|librt\.|libresolv|libutil|libanl|libnss|libGL|libEGL|libOpenGL|libdrm|libgbm|'
                     r'libX11\.|libX11-xcb|libxcb\.so|libxcb-dri|libfontconfig|libfreetype|libstdc\+\+|libgcc_s|libz\.|libexpat|libasound)')
cache = {}
for l in texte('ldconfig', '-p').splitlines():
    m = re.match(r'\s+(\S+) \(libc6,x86-64.*=> (\S+)', l)
    if m: cache.setdefault(m[1], m[2])
besoins = lambda p: texte('patchelf', '--print-needed', p).split()
paquets = set()


def completer(depart, dossier):
    file, vus = list(depart), set()
    while file:
        for n in besoins(file.pop()):
            if n in vus or SYSTEME.match(n): continue
            vus.add(n)
            dest = dossier / n
            if not dest.exists():
                assert n in cache, 'introuvable : ' + n
                vrai = Path(cache[n]).resolve()
                shutil.copy(vrai, dest); dest.chmod(0o755); run('patchelf', '--set-rpath', '$ORIGIN', dest)
                r = subprocess.run(['dpkg', '-S', '*' + str(vrai).removeprefix('/usr')], capture_output=True, text=True).stdout
                paquets.add(r.split(':')[0])
            file.append(dest)
    return vus


qtlib = qt / 'Qt5/lib'
for p in list((qt / 'Qt5/plugins').rglob('*.so')):          # greffon dont une dépendance n'existe pas : inutile
    manque = [n for n in besoins(p) if not SYSTEME.match(n) and not (qtlib / n).exists() and n not in cache]
    if manque: print('greffon retiré :', p.name, manque); p.unlink()
utiles = completer([*qt.glob('*.so'), *(qt / 'Qt5/plugins').rglob('*.so')], qtlib)
for p in list(qtlib.iterdir()):
    if p.name not in utiles: shutil.rmtree(p) if p.is_dir() and not p.is_symlink() else p.unlink()

# 5. Licences, menu, icône
doc = app / 'usr/share/doc/ats-mini-console'; doc.mkdir(parents=True)
shutil.copy(ici / 'LICENCES.txt', doc)
paquets.discard('')
for p in sorted(paquets): shutil.copy((Path('/usr/share/doc') / p / 'copyright').resolve(), doc / f'{p}.copyright')
menu = app / 'ats-mini-console.desktop'
menu.write_text((source / 'ats-mini-console.desktop').read_text().replace('@DIR@/ats_mini_console.py', 'ats-mini-console'))
(app / 'usr/share/applications').mkdir(parents=True); shutil.copy(menu, app / 'usr/share/applications')
icone = app / 'usr/share/icons/hicolor/scalable/apps/ats-mini-console.svg'; icone.parent.mkdir(parents=True)
shutil.copy(source / 'icon.svg', icone); shutil.copy(icone, app); (app / '.DirIcon').symlink_to(icone.name)

# 6. Contrôle, Python compilé d'avance, AppImage
env = {'PATH': '/usr/bin:/bin', 'HOME': '/tmp', 'QT_QPA_PLATFORM': 'offscreen'}
run(app / 'AppRun', 'auto-controle', env=env)
for p in list(app.rglob('__pycache__')): shutil.rmtree(p)
subprocess.run([python, '-I', '-W', 'ignore', '-m', 'compileall', '-q', '-j', '4', '--invalidation-mode', 'unchecked-hash', '-s', app, '-p', '/', std, lib],
               stdout=subprocess.DEVNULL)
versions = set()
for p in app.rglob('*'):
    if p.is_file() and not p.is_symlink() and p.open('rb').read(4) == b'\x7fELF':
        versions |= {tuple(map(int, v.split('.'))) for v in re.findall(r'GLIBC_(\d+\.\d+)', texte('objdump', '-T', p))}
print('glibc exigée :', '.'.join(map(str, max(versions))))
cible = sortie / f'ATS-Mini-Console-{version}-x86_64.AppImage'
shutil.copy(outils / 'appimagetool', '/tmp/appimagetool'); Path('/tmp/appimagetool').chmod(0o755)
run('/tmp/appimagetool', '--appimage-extract-and-run', '--no-appstream', '--runtime-file', outils / 'runtime', app, cible,
    env={'ARCH': 'x86_64', 'PATH': '/usr/bin:/bin', 'HOME': '/tmp', 'VERSION': version}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print(cible.name, cible.stat().st_size // 10**6, 'Mo')

# 7. Paquet Debian / Ubuntu : même contenu dans /opt, plus les bibliothèques d'affichage que tout bureau a déjà.
#    Elles restent dans « secours » : à l'installation, seules celles qui manquent au système sont reliées.
import os

deb = Path('/tmp/deb'); opt = deb / 'opt/ats-mini-console'
opt.mkdir(parents=True)
shutil.copy(app / 'AppRun', opt); shutil.copytree(app / 'usr', opt / 'usr', symlinks=True)
shutil.rmtree(opt / 'usr/share')
secours = opt / 'secours'; secours.mkdir()
JAMAIS = re.compile(r'^(ld-linux|libc\.|libm\.|libdl|libpthread|librt\.|libresolv|libutil|libanl|libnss)')
file, vus = [p for p in opt.rglob('*.so*') if p.is_file() and not p.is_symlink()], set()
while file:
    for n in besoins(file.pop()):
        if n in vus or JAMAIS.match(n) or (qtlib / n).exists() or n not in cache: continue
        vus.add(n)
        vrai = Path(cache[n]).resolve(); dest = secours / n
        shutil.copy(vrai, dest); dest.chmod(0o644); run('patchelf', '--set-rpath', '$ORIGIN', dest)
        r = subprocess.run(['dpkg', '-S', '*' + str(vrai).removeprefix('/usr')], capture_output=True, text=True).stdout
        paquets.add(r.split(':')[0]); file.append(dest)
print('secours :', ' '.join(sorted(vus)))
d = deb / 'usr/share/doc/ats-mini-console'; d.mkdir(parents=True)
shutil.copy(ici / 'LICENCES.txt', d / 'copyright')
paquets.discard('')
for p in sorted(paquets): shutil.copy((Path('/usr/share/doc') / p / 'copyright').resolve(), d / f'{p}.copyright')
for src, dst in ((menu, 'usr/share/applications/ats-mini-console.desktop'), (source / 'icon.svg', 'usr/share/icons/hicolor/scalable/apps/ats-mini-console.svg'),
                 (ici / 'deb/70-ats-mini-console.rules', 'usr/lib/udev/rules.d/70-ats-mini-console.rules')):
    (deb / dst).parent.mkdir(parents=True, exist_ok=True); shutil.copy(src, deb / dst)
(deb / 'usr/bin').mkdir(); (deb / 'usr/bin/ats-mini-console').symlink_to('/opt/ats-mini-console/AppRun')
taille = sum(p.stat().st_size for p in deb.rglob('*') if p.is_file() and not p.is_symlink()) // 1024
ctl = deb / 'DEBIAN'; ctl.mkdir()
(ctl / 'control').write_text((ici / 'deb/control').read_text().replace('@VERSION@', version).replace('@TAILLE@', str(taille)))
for n in ('postinst', 'prerm'): shutil.copy(ici / 'deb' / n, ctl); (ctl / n).chmod(0o755)
for p in (deb, *deb.rglob('*')):
    if not p.is_symlink(): p.chmod(0o755 if p.is_dir() or os.access(p, os.X_OK) else 0o644)
cible = sortie / f'ats-mini-console_{version}_amd64.deb'
run('dpkg-deb', '--root-owner-group', '-Zxz', '--build', deb, cible, stdout=subprocess.DEVNULL)
print(cible.name, cible.stat().st_size // 10**6, 'Mo')
