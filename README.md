# ATS Mini Console

Pilote un ou plusieurs récepteurs ATS Mini (SI4732, firmware 2.48) en Wi-Fi ou par l'USB, depuis **Linux**, **Windows** et **Android**. Sous Android, aussi en Bluetooth (depuis la 1.2.0).

![La console sous Linux](docs/linux.webp)

## Télécharger

| Pour | Fichier |
|---|---|
| Windows 10 et 11, 64 bits | [ATS-Mini-Console-Windows.exe](https://github.com/F4HXN/ats-mini-console/releases/latest/download/ATS-Mini-Console-Windows.exe) |
| Debian 12, Ubuntu 22.04 ou plus récents | [ATS-Mini-Console-Linux.deb](https://github.com/F4HXN/ats-mini-console/releases/latest/download/ATS-Mini-Console-Linux.deb) |
| Autres Linux 64 bits (Fedora, Arch…), sans installation | [ATS-Mini-Console-Linux.AppImage](https://github.com/F4HXN/ats-mini-console/releases/latest/download/ATS-Mini-Console-Linux.AppImage) |
| Android 8 ou plus | [ATS-Mini-Console-Android.apk](https://github.com/F4HXN/ats-mini-console/releases/latest/download/ATS-Mini-Console-Android.apk) |

L'application Android et son code sont dans le dossier [android](android/).

## Sur le poste

Settings → TCP Mode → **Ad hoc** pour le Wi-Fi, USB Mode → **Ad hoc** pour l'USB, Bluetooth → **Ad hoc** pour le Bluetooth (Android seulement). En Wi-Fi, le poste n'accepte qu'une liaison à la fois : fermer les autres applis PC qui le pilotent.

## Fonctions

- **Choix du poste** : recherche automatique au démarrage et par le bouton « Rechercher ». Wi-Fi : annonces mDNS, puis balayage du réseau local si rien ne répond ; USB : puces Espressif (303A), suivies au branchement. Le dernier poste choisi est repris ; à plusieurs, c'est à l'utilisateur de choisir. Adresse ou port saisissable à la main.
- **Mémoires** sur le côté : clic = bande, mode, fréquence. « Modifier… » ouvre la liste dans une fenêtre : ajouter, supprimer, déplacer, trier, importer et exporter en CSV (`numéro,bande,Hz,mode,nom`).
  Rien n'est écrit avant « Écrire dans le poste ». Seules les différences partent, puis tout est relu et comparé. Copie d'avant dans `~/.local/share/ats-mini-console/`.
- **Ordre des touches** : bouton en haut à droite, puis glisser une paire sur une autre.
- **Couleur de fond** : bouton « Couleur », neuf couleurs ou une autre au choix, avec aperçu en direct. La barre de titre suit (`barre.py`).
- **Bande + et Bande −** : toujours vers le haut ou vers le bas en fréquence, alors que le poste range ses bandes de radiodiffusion à l'envers.
- Clavier : ↑ ↓ accord, Page ↑ ↓ bande, M mode, S pas, F filtre, + − volume, Entrée fréquence.

## Limites du poste

- Le son ne sort que du poste : ni l'USB, ni le Wi-Fi, ni le Bluetooth ne le transportent.
- SoftMute, squelch et AVC n'ont pas de commande dans le protocole Ad hoc (`ParserAdhoc.cpp` v2.48) : pas de touche.
- « Cherche » est fait par l'appli, pas à pas : le poste ne donne que deux mesures par seconde.
- Le nom RDS n'est pas transmis ; le nom affiché vient des mémoires ou d'EiBi (ondes courtes et moyennes). Les horaires EiBi sont pris sur rtl-sdr.fr, sinon sur eibispace.de.
- Essayé avec le firmware 2.48. Le Wi-Fi demande au moins la 2.39, les noms des mémoires la 2.42 ; ces versions n'ont pas été essayées.

## Installer sur un PC, sans rien d'autre

Paquets complets (Python et Qt compris), à fabriquer avec `./paquets/construire.sh ../ats-mini-console-sortie` (Docker) :

- **Windows 10 ou 11, 64 bits** : `ATS-Mini-Console-<version>-Setup.exe`, sans droits d'administrateur. Non signé : SmartScreen demande « Informations complémentaires », puis « Exécuter quand même ».
- **Debian 12, Ubuntu 22.04 ou plus récents** : `ats-mini-console_<version>_amd64.deb`, par `sudo apt install ./fichier.deb` ou un double-clic. Aucune dépendance à ajouter ; autorise aussi l'USB du poste. Retrait : `sudo apt remove ats-mini-console`.
- **Autres Linux 64 bits** (glibc 2.34 ou plus : Ubuntu 22.04, Debian 12, Fedora 35…) : `ATS-Mini-Console-<version>-x86_64.AppImage`, à rendre exécutable puis à ouvrir. USB refusé : `sudo usermod -aG dialout $USER`, puis redémarrer.

Le programme ne suppose aucun réglage : au premier démarrage il cherche les postes, et le bouton « Aide » explique la liaison.

## Depuis les sources

    python3 -m venv .venv && .venv/bin/pip install -r paquets/requirements-linux.txt
    .venv/bin/python ats_mini_console.py      # options : --hote ADRESSE, --usb PORT
    .venv/bin/python essais.py                # essais sur un poste simulé (30 s)

`install.sh` ajoute au menu l'AppImage donnée : `./install.sh ../ats-mini-console-sortie/ATS-Mini-Console-<version>-x86_64.AppImage`.

Réglages : `~/.config/ats-mini-console.json` sous Linux, `%APPDATA%\ats-mini-console.json` sous Windows.

## Licence

GPL v3 (voir `LICENSE`). Composants fournis avec les paquets : `paquets/LICENCES.txt`. Programme fourni sans garantie.
