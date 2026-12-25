"""EiBi : nom des stations en ondes courtes et moyennes (http://www.eibispace.de). """
import os
import time
import urllib.request

EIBI_DOSSIER = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "ats-mini-console", "eibi")
# copie de rtl-sdr.fr en premier (mise à jour chaque semaine), puis la source officielle EiBi
EIBI_SOURCES = ("https://rtl-sdr.fr/eibi/", "http://www.eibispace.de/dx/")

# quelques codes de langue EiBi vers un libellé lisible (les autres restent tels quels)
LANGUES = {"E": "anglais", "F": "français", "G": "allemand", "S": "espagnol", "A": "arabe",
           "C": "chinois", "R": "russe", "I": "italien", "P": "portugais", "D": "néerlandais",
           "TU": "turc", "V": "vietnamien", "Q": "persan", "HI": "hindi", "J": "japonais",
           "K": "coréen", "U": "ourdou", "PO": "polonais", "SW": "swahili", "GR": "grec"}


def eibi_saison(t=None):
    """Fichier EiBi de la saison en cours : B (hiver) de fin octobre à fin mars, A (été) sinon."""
    t = t or time.gmtime()
    m = t.tm_mon
    if 4 <= m <= 9:
        s, an = "a", t.tm_year
    else:
        s, an = "b", t.tm_year if m >= 10 else t.tm_year - 1
    return f"sked-{s}{an % 100:02d}.csv"


def eibi_fichier():
    return os.path.join(EIBI_DOSSIER, eibi_saison())


def _eibi_dernier_present():
    try:
        fics = [x for x in os.listdir(EIBI_DOSSIER) if x.startswith("sked-") and x.endswith(".csv")]
    except OSError:
        return None
    if not fics:
        return None
    return os.path.join(EIBI_DOSSIER, max(fics, key=lambda x: os.path.getmtime(os.path.join(EIBI_DOSSIER, x))))


def eibi_telecharger():
    """Télécharge le fichier de la saison s'il manque ou date de plus de 10 jours. Renvoie un chemin ou None."""
    chemin = eibi_fichier()
    try:
        frais = (os.path.getsize(chemin) > 10000 and time.time() - os.path.getmtime(chemin) < 10 * 86400)
    except OSError:
        frais = False
    if frais:
        return chemin
    os.makedirs(EIBI_DOSSIER, exist_ok=True)
    for base in EIBI_SOURCES:
        try:
            req = urllib.request.Request(base + eibi_saison(), headers={"User-Agent": "ats-mini-console"})
            with urllib.request.urlopen(req, timeout=20) as r:
                data = r.read()
            if len(data) > 10000:
                with open(chemin, "wb") as g:
                    g.write(data)
                return chemin
        except Exception:
            continue
    return chemin if os.path.exists(chemin) else _eibi_dernier_present()


def _eibi_min(hhmm):
    return int(hhmm[:2]) * 60 + int(hhmm[2:])


def eibi_charger(chemin):
    """Lit un CSV EiBi -> {kHz entier: [(début_min, fin_min, nom, langue, cible), ...]}."""
    index = {}
    if not chemin:
        return index
    try:
        with open(chemin, encoding="latin-1") as fichier:
            fichier.readline()                      # ligne d'en-tête (largeurs de colonnes)
            for ligne in fichier:
                c = ligne.rstrip("\n").split(";")
                if len(c) < 7 or not c[0] or not c[4].strip():
                    continue
                try:
                    k = int(round(float(c[0])))
                except ValueError:
                    continue
                plage = c[1].strip()
                try:
                    deb, fin = _eibi_min(plage[:4]), _eibi_min(plage[5:9])
                except (ValueError, IndexError):
                    deb, fin = 0, 1440
                index.setdefault(k, []).append((deb, fin, c[4].strip(), c[5].strip(), c[6].strip()))
    except OSError:
        return {}
    return index


def eibi_station(index, khz, minutes_utc):
    """Station(s) émettant sur kHz à l'heure UTC donnée : (nom, langue, cible, nb_autres) ou None."""
    if not index:
        return None
    k = int(round(khz))
    for ecart in (0, 1, 2):                          # exact d'abord, puis +/-1, +/-2 kHz
        trouves, vus = [], set()
        for dk in ((0,) if ecart == 0 else (ecart, -ecart)):
            for deb, fin, nom, lng, cible in index.get(k + dk, ()):
                actif = (deb <= minutes_utc < fin) if deb <= fin else (minutes_utc >= deb or minutes_utc < fin)
                if actif and nom not in vus:
                    vus.add(nom)
                    trouves.append((nom, lng, cible))
        if trouves:
            nom, lng, cible = trouves[0]
            return nom, lng, cible, len(trouves) - 1
    return None


