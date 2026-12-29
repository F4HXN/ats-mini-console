# ATS Mini Console pour Android

![Sur tablette](../docs/android-tablette.webp)

Pilote un ou plusieurs ATS Mini (firmware 2.48) depuis une tablette ou un téléphone, en Wi-Fi, en Bluetooth ou par câble USB. Même aspect et mêmes fonctions que la version PC. Kotlin et Compose, Android 8 ou plus, `fr.f4hxn.atsconsole`.

- Recherche des postes au premier démarrage : USB, Bluetooth, annonces du réseau, puis balayage du réseau local. Plusieurs postes : c'est à l'utilisateur de choisir. Aucune adresse n'est dans le programme.
- Mémoires : rappel, ajout, suppression, renumérotation, tri, import et export CSV (même format que la version PC). Écriture des seules différences, relecture et comparaison ; copie d'avant dans `Android/data/fr.f4hxn.atsconsole/files/sauvegardes`.
- Ordre des touches, couleur de fond (barres d'Android comprises). Plein écran d'office, icône en haut pour en sortir ou y revenir.
- La liaison est rendue quand l'appli passe en arrière-plan : le poste n'en accepte qu'une en Wi-Fi.
- Bluetooth LE (poste sur « Ad hoc », service série Nordic) : pour piloter le poste dehors, sans Wi-Fi. Ajouté dans la 1.2.0 ; pas encore essayé sur un vrai poste.
- Le son ne sort que du poste.

## Construire

    echo "sdk.dir=$HOME/Android/Sdk" > local.properties
    ./gradlew testDebugUnitTest assembleRelease

APK : `app/build/outputs/apk/release/app-release.apk`, signé avec la clé de débogage du PC : la même clé est nécessaire pour les mises à jour.

Essai sans poste : `faux_poste.py`, à la racine du dépôt, puis `adb shell am start -n fr.f4hxn.atsconsole/.MainActivity --es hote 10.0.2.2:PORT`.
