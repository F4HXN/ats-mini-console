#!/bin/sh
# Pose l'AppImage dans ~/.local/share/ats-mini-console et l'ajoute au menu, sans sudo : ./install.sh fichier.AppImage
set -e
[ -f "$1" ] || { echo "Usage : $0 ATS-Mini-Console-<version>-x86_64.AppImage"; exit 1; }
DIR=$(cd "$(dirname "$0")" && pwd)
DATA=${XDG_DATA_HOME:-$HOME/.local/share}
DEST=$DATA/ats-mini-console/ATS-Mini-Console.AppImage
mkdir -p "$DATA/ats-mini-console" "$DATA/applications" "$DATA/icons/hicolor/scalable/apps"
cp "$1" "$DEST.nouveau" && chmod +x "$DEST.nouveau" && mv "$DEST.nouveau" "$DEST"
cp "$DIR/icon.svg" "$DATA/icons/hicolor/scalable/apps/ats-mini-console.svg"
gtk-update-icon-cache -q -t "$DATA/icons/hicolor" 2>/dev/null || true
# AppImageLauncher, s'il est là, ne doit pas déplacer ce fichier
sed "s|@DIR@/ats_mini_console.py|env APPIMAGELAUNCHER_DISABLE=1 $DEST|" "$DIR/ats-mini-console.desktop" > "$DATA/applications/ats-mini-console.desktop"
update-desktop-database "$DATA/applications" 2>/dev/null || true
echo "« ATS Mini Console » ajouté au menu des applications."
