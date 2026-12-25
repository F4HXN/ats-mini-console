"""Liaison avec un ATS Mini (firmware 2.4x, protocole « Ad hoc ») et recherche des postes, sans interface.

Commandes d'un caractère, « t » : ligne d'état toutes les 500 ms, « F<Hz>\\r » : accord,
« $ » : liste des mémoires, « #NN,BANDE,Hz,MODE,nom\\r » : écriture d'une mémoire (Hz = 0 : effacement).
"""
import socket
import struct
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from PyQt5 import QtCore, QtNetwork

try:
    import serial
    from serial.tools import list_ports
except ImportError:                       # l'USB reste facultatif
    serial = list_ports = None

PORT = 60000
VID_ESPRESSIF = 0x303A
NOM_MAX = 9
MEMOIRES_MAX = 99

# Bandes du firmware 2.48, dans l'ordre (Menu.cpp) : le poste ne connaît que « bande suivante / précédente »
BANDES = [
    ("VHF", 64000000, 108000000), ("ALL", 150000, 30000000), ("11M", 25600000, 26100000),
    ("13M", 21500000, 21900000), ("15M", 18900000, 19100000), ("16M", 17400000, 18100000),
    ("19M", 15100000, 15900000), ("22M", 13500000, 13900000), ("25M", 11000000, 13000000),
    ("31M", 9000000, 11000000), ("41M", 7000000, 9000000), ("49M", 5000000, 7000000),
    ("60M", 4000000, 5100000), ("75M", 3500000, 4000000), ("90M", 3000000, 3500000),
    ("MW3", 1700000, 3500000), ("MW2", 495000, 1701000), ("MW1", 150000, 1800000),
    ("160M", 1800000, 2000000), ("80M", 3500000, 4000000), ("40M", 7000000, 7300000),
    ("30M", 10000000, 10200000), ("20M", 14000000, 14400000), ("17M", 18000000, 18200000),
    ("15M", 21000000, 21500000), ("12M", 24800000, 25000000), ("10M", 28000000, 29700000),
    ("CB", 25000000, 28000000)]
NOMS_BANDES = list(dict.fromkeys(b[0] for b in BANDES))
CYCLE_MODES = ["LSB", "USB", "AM"]          # hors FM
MODES = ["FM", "AM", "LSB", "USB"]


def rang_bande(nom, hz):
    """« 15M » existe deux fois (radiodiffusion et radioamateur) : la fréquence départage."""
    rangs = [i for i, b in enumerate(BANDES) if b[0] == nom]
    for i in rangs:
        if BANDES[i][1] <= hz <= BANDES[i][2]:
            return i
    return rangs[0] if rangs else -1


def bande_pour(hz, mode):
    """Bande proposée pour une fréquence : la plus étroite, radioamateur d'abord en BLU."""
    if mode == "FM":
        return "VHF" if BANDES[0][1] <= hz <= BANDES[0][2] else None
    choix = [(i < 18 if mode in ("LSB", "USB") else i >= 18, b[2] - b[1], b[0])
             for i, b in enumerate(BANDES) if i and b[1] <= hz <= b[2]]
    return min(choix)[2] if choix else None


# Ordre des touches Bande − et Bande + : la fréquence monte toujours. Dans le poste, les bandes de radiodiffusion
# sont rangées en descendant et les bandes amateur en montant.
BANDES_MONTANTES = [*range(17, -1, -1), *range(18, 26), 27, 26]     # MW1 → 11M, ALL, VHF, 160M → 12M, CB, 10M


def vers_bande(actuel, sens):
    """Bande voisine en montant (1) ou en descendant (-1) : (rang visé, commandes pour y aller au plus court)."""
    n = len(BANDES)
    cible = BANDES_MONTANTES[(BANDES_MONTANTES.index(actuel) + sens) % n]
    avance = (cible - actuel) % n
    return cible, "B" * avance if avance <= n // 2 else "b" * (n - avance)


def erreur_memoire(bande, hz, mode, nom):
    """Mêmes règles que le firmware. Renvoie un texte, ou None si la mémoire est valable."""
    if bande not in NOMS_BANDES:
        return "bande inconnue"
    if mode not in MODES:
        return "mode inconnu"
    if not any(b[0] == bande and b[1] <= hz <= b[2] for b in BANDES):
        return f"fréquence hors de la bande {bande}"
    if (mode == "FM") != (bande == "VHF"):
        return "la FM va avec la bande VHF, et elle seule"
    if len(nom) > NOM_MAX:
        return f"nom trop long ({NOM_MAX} caractères au plus)"
    if any(not " " <= c <= "~" for c in nom):
        return "nom sans accent ni caractère spécial"
    return None


class Etat:
    """Ligne d'état : version,fréq,BFO,cal,bande,mode,pas,filtre,agc,volume,rssi,snr,capa,tension,séquence."""
    def __init__(self, c):
        self.version, self.freq, self.bfo, self.cal = int(c[0]), int(c[1]), int(c[2]), int(c[3])
        self.bande, self.mode, self.pas, self.filtre = c[4], c[5], c[6], c[7]
        self.agc, self.volume, self.rssi, self.snr = int(c[8]), int(c[9]), int(c[10]), int(c[11])
        self.capa, self.tension = int(c[12]), float(c[13])

    @property
    def hz(self):
        if self.mode == "FM":
            return self.freq * 10_000
        return self.freq * 1000 + (self.bfo if self.mode in ("LSB", "USB") else 0)

    @staticmethod
    def lire(ligne):
        c = ligne.strip().split(",")
        if len(c) != 15:
            return None
        try:
            return Etat(c)
        except ValueError:
            return None


def lire_memoire(ligne):
    """« #NN,BANDE,Hz,MODE[,nom] » → (NN, (bande, hz, mode, nom)) ou None."""
    c = ligne[1:].split(",", 4)
    if not ligne.startswith("#") or len(c) < 4 or not c[0].isdigit() or not c[2].isdigit():
        return None
    return int(c[0]), (c[1], int(c[2]), c[3], c[4] if len(c) > 4 else "")


class Poste(QtCore.QObject):
    """Un poste à la fois. La lecture tourne dans un fil ; les suites de commandes dans un autre."""
    etat = QtCore.pyqtSignal(object)
    liaison = QtCore.pyqtSignal(str, str)          # ok / attente / off, texte
    memoires = QtCore.pyqtSignal(object)           # {n: (bande, hz, mode, nom)}
    message = QtCore.pyqtSignal(str)
    ecriture = QtCore.pyqtSignal(bool, str)        # réussie, compte rendu
    occupe = QtCore.pyqtSignal(str)                # nom de l'opération en cours, ou ""

    def __init__(self):
        super().__init__()
        self._verrou = threading.Lock()
        self._lien = None
        self._arret = threading.Event()
        self._stop_op = threading.Event()
        self._op = None
        self.dernier = None
        self.nb_etats = 0
        self._collecte = None
        self._erreurs = []
        self._visee = (0, 0.0)          # dernière bande demandée, quand

    # ---- liaison
    def ouvrir(self, genre, cible):
        self.fermer()
        self._arret = threading.Event()
        threading.Thread(target=self._boucle, args=(genre, cible, self._arret), daemon=True).start()

    def fermer(self):
        self._arret.set()
        self._stop_op.set()
        self._couper()
        self.dernier = None

    def _couper(self):
        with self._verrou:
            lien, self._lien = self._lien, None
        if lien:
            try:
                if lien[0] == "usb" and self.nb_etats:
                    lien[1].write(b"t")             # l'USB garde sa session : on arrête la ligne d'état
                    lien[1].flush()
                lien[1].close()
            except (OSError, ValueError):
                pass

    def envoyer(self, texte):
        with self._verrou:
            if not self._lien:
                return False
            genre, o = self._lien
            try:
                (o.sendall if genre == "wifi" else o.write)(texte.encode("ascii"))
                return True
            except (OSError, ValueError):
                return False

    def changer_bande(self, sens):
        e = self.dernier
        rang = rang_bande(e.bande, e.hz) if e else -1
        if rang < 0:
            return False
        if time.monotonic() - self._visee[1] < 1.5:     # appuis rapprochés : le poste n'a pas encore répondu
            rang = self._visee[0]
        cible, commandes = vers_bande(rang, sens)
        self._visee = (cible, time.monotonic())
        return self.envoyer(commandes)

    def _boucle(self, genre, cible, arret):
        while not arret.is_set():
            self.nb_etats = 0
            self.liaison.emit("attente", f"Connexion à {cible}…")
            try:
                if genre == "wifi":
                    hote, _, port = cible.partition(":")
                    o = socket.create_connection((hote, int(port or PORT)), timeout=8)
                    o.settimeout(0.3)
                    lire = lambda: o.recv(2048)
                elif serial is None:
                    self.liaison.emit("off", "USB indisponible : pyserial absent")
                    return
                else:
                    o = serial.Serial(cible, 115200, timeout=0.1, write_timeout=2)
                    lire = lambda: o.read(2048)
            except (OSError, ValueError) as e:
                if isinstance(e, PermissionError) or "PermissionError" in str(e) or "Permission denied" in str(e):
                    self.liaison.emit("off", "Accès au port USB refusé : voir « Aide »" if sys.platform.startswith("linux")
                                      else "Port USB déjà utilisé par un autre programme")
                elif not arret.is_set():
                    self.liaison.emit("off", f"{cible} ne répond pas, nouvel essai… ({getattr(e, 'strerror', None) or e})")
                arret.wait(4)
                continue
            if arret.is_set():
                o.close()
                return
            with self._verrou:
                self._lien = (genre, o)
            raison = self._lire(genre, cible, lire, arret)
            if arret.is_set():
                return
            self._stop_op.set()
            self._couper()
            self.dernier = None
            self.liaison.emit("off", raison)
            arret.wait(5)

    def _lire(self, genre, cible, lire, arret):
        """Lit jusqu'à la coupure ; renvoie la raison."""
        debut = derniere = time.monotonic()
        # en USB la ligne d'état peut déjà être active : on écoute avant de la demander (« t » l'inverse)
        if genre == "wifi":
            self.envoyer("t")
        relance = debut + (1.2 if genre == "usb" else 3)
        tampon, signale, recu = b"", False, False
        while not arret.is_set():
            try:
                bloc = lire()
            except socket.timeout:
                bloc = None
            except (OSError, ValueError, TypeError):
                return "Liaison perdue, reconnexion…"
            if bloc == b"" and genre == "wifi":
                return ("Liaison perdue, reconnexion…" if recu else
                        "Le poste refuse la liaison : un autre appareil le pilote déjà, ou TCP Mode est éteint")
            if bloc:
                recu = True
                tampon += bloc
                *lignes, tampon = tampon.split(b"\n")
                for l in lignes:
                    if self._ligne(l.decode("ascii", "replace").strip()):
                        derniere = time.monotonic()
                        relance = derniere + 3
                        if self.nb_etats == 1:
                            self.liaison.emit("ok", "Connecté")
                            signale = False
            t = time.monotonic()
            if t > relance:
                self.envoyer("t")
                relance = t + 3
            if t - derniere > 7 and not signale:
                signale = True
                self.nb_etats = 0
                self.liaison.emit("off", "Pas d'état reçu : dans le poste, Settings → "
                                  + ("TCP Mode" if genre == "wifi" else "USB Mode") + " → Ad hoc")
        return ""

    def _ligne(self, l):
        """Traite une ligne reçue ; vrai si c'est une ligne d'état."""
        e = Etat.lire(l)
        if e:
            self.dernier = e
            self.nb_etats += 1
            self.etat.emit(e)
            return True
        if l.startswith("#") and self._collecte is not None:
            m = lire_memoire(l)
            if m:
                self._collecte[m[0]] = m[1]
        elif l.startswith("Error:"):
            t = l[6:].strip()
            self._erreurs.append(t)
            if t.startswith("Frequency is out of range"):
                self.message.emit("Fréquence hors de la bande en cours")
        return False

    # ---- suites de commandes, une seule à la fois
    def lancer(self, nom, fonction, *args):
        if self._op and self._op.is_alive():
            self.message.emit("Une opération est déjà en cours")
            return False
        self._stop_op = threading.Event()

        def tourner():
            self.occupe.emit(nom)
            try:
                fonction(*args)
            finally:
                self.occupe.emit("")
        self._op = threading.Thread(target=tourner, daemon=True)
        self._op.start()
        return True

    def interrompre(self):
        self._stop_op.set()

    def _attendre(self, condition, delai):
        fin = time.monotonic() + delai
        while time.monotonic() < fin and not self._stop_op.is_set():
            e = self.dernier
            if e and condition(e):
                return True
            time.sleep(0.04)
        return False

    def _lire_memoires(self):
        """Liste complète, ou None. Le poste l'envoie d'un bloc : deux lignes d'état après, elle est finie."""
        self._collecte = {}
        depart = self.nb_etats
        t0 = time.monotonic()
        if not self.envoyer("$"):
            self._collecte = None
            return None
        ok = self._attendre(lambda _: self.nb_etats >= depart + 3 and time.monotonic() - t0 > 1.2, 10)
        lues, self._collecte = self._collecte, None
        return lues if ok else None

    def lire_memoires(self):
        def f():
            lues = self._lire_memoires()
            if lues is None:
                self.message.emit("Mémoires non lues : le poste n'a pas répondu")
            else:
                self.memoires.emit(lues)
        return self.lancer("Lecture des mémoires", f)

    def ecrire_memoires(self, avant, apres):
        """Écrit seulement les différences, puis relit et compare."""
        def f():
            changes = [n for n in sorted(set(avant) | set(apres)) if avant.get(n) != apres.get(n)]
            actuelles = self._lire_memoires()
            if actuelles is None:
                return self.ecriture.emit(False, "Rien n'est écrit : le poste ne répond pas.")
            if actuelles != avant:
                self.memoires.emit(actuelles)
                return self.ecriture.emit(False, "Rien n'est écrit : les mémoires du poste ont changé depuis la "
                                                 "lecture. Clique sur « Relire le poste », puis refais tes changements.")
            self._erreurs = []
            for i, n in enumerate(changes):
                if n in apres:
                    bande, hz, mode, nom = apres[n]
                else:
                    bande, hz, mode, nom = avant[n][0], 0, avant[n][2], ""
                self.message.emit(f"Écriture {i + 1}/{len(changes)}…")
                if self._stop_op.is_set() or not self.envoyer(f"#{n:02d},{bande},{hz},{mode},{nom}\r"):
                    break
                time.sleep(0.2)
            relues = self._lire_memoires()
            if relues is None:
                return self.ecriture.emit(False, "Écriture envoyée, mais la relecture a échoué : relire le poste.")
            self.memoires.emit(relues)
            faux = [n for n in sorted(set(relues) | set(apres)) if relues.get(n) != apres.get(n)]
            if faux:
                self.ecriture.emit(False, "Mémoires différentes après écriture : " + ", ".join(map(str, faux))
                                   + (f" ({self._erreurs[0]})" if self._erreurs else ""))
            else:
                self.ecriture.emit(True, f"{len(changes)} mémoire(s) modifiée(s), relues identiques.")
        return self.lancer("Écriture des mémoires", f)

    def aller(self, bande, hz, mode):
        """Bande au plus court, puis mode, puis fréquence."""
        def f():
            e = self.dernier
            if not e:
                return
            self._visee = (0, 0.0)
            cible, actuel = rang_bande(bande, hz), rang_bande(e.bande, e.hz)
            if cible < 0 or actuel < 0:
                return self.message.emit(f"Bande {bande} inconnue")
            if cible != actuel:
                n = len(BANDES)
                avance = (cible - actuel) % n
                pas = min(avance, n - avance)
                for _ in range(pas):
                    self.envoyer("B" if avance <= n // 2 else "b")
                    time.sleep(0.03)
                if not self._attendre(lambda x: x.bande == bande and rang_bande(x.bande, x.hz) == cible, 4 + 0.15 * pas):
                    return self.message.emit(f"Le poste n'est pas passé sur la bande {bande}")
            cur = self.dernier.mode if self.dernier else mode
            if cur != mode and cur in CYCLE_MODES and mode in CYCLE_MODES:
                self.envoyer("M" if (CYCLE_MODES.index(mode) - CYCLE_MODES.index(cur)) % 3 == 1 else "m")
                if not self._attendre(lambda x: x.mode == mode, 3):
                    return self.message.emit(f"Le poste n'est pas passé en {mode}")
            self.envoyer(f"F{hz}\r")
        return self.lancer("Accord", f)

    def chercher(self, sens):
        """Avance pas à pas jusqu'à un signal net. Le poste donne 2 mesures par seconde : c'est lent mais sûr."""
        def f():
            e = self.dernier
            if not e:
                return
            depart, quitte = e.hz, False
            for _ in range(400):
                avant = self.dernier
                if self._stop_op.is_set() or not avant or not self.envoyer("R" if sens > 0 else "r"):
                    return self.message.emit("Recherche arrêtée")
                if not self._attendre(lambda x: x is not avant and x.hz != avant.hz, 2):
                    return self.message.emit("Recherche arrêtée")
                e = self.dernier
                net = e.rssi >= 20 and e.snr >= 10 if e.mode == "FM" else e.snr >= 12
                quitte = quitte or not net                  # sortir d'abord de la station de départ
                if e.hz == depart:
                    break
                if net and quitte:
                    return self.message.emit("Station trouvée")
            self.message.emit("Aucune autre station nette")
        return self.lancer("Recherche", f)


# ---------------------------------------------------------------- recherche des postes

def _nom_dns(d, i):
    """Nom DNS (avec compression) à l'indice i → (texte, indice suivant)."""
    bouts, suite, sauts = [], None, 0
    while True:
        n = d[i]
        if n & 0xC0 == 0xC0:
            suite = i + 2 if suite is None else suite
            i = (n & 0x3F) << 8 | d[i + 1]
            sauts += 1
            if sauts > 20:
                raise ValueError("boucle DNS")
        elif n == 0:
            return ".".join(bouts), (i + 1 if suite is None else suite)
        else:
            bouts.append(d[i + 1:i + 1 + n].decode("utf-8", "replace"))
            i += 1 + n


def lire_mdns(d):
    """Services http d'une réponse mDNS → {nom du service: machine}, {machine: adresse}."""
    services, adresses = {}, {}
    try:
        _, _, nq, *nr = struct.unpack(">6H", d[:12])
        i = 12
        for _ in range(nq):
            _, i = _nom_dns(d, i)
            i += 4
        for _ in range(sum(nr)):
            nom, i = _nom_dns(d, i)
            genre, _, _, taille = struct.unpack(">HHIH", d[i:i + 10])
            i += 10
            if genre == 33:
                services[nom] = _nom_dns(d, i + 6)[0].lower()
            elif genre == 1 and taille == 4:
                adresses[nom.lower()] = socket.inet_ntoa(d[i:i + 4])
            i += taille
    except (IndexError, ValueError, struct.error):
        pass
    return services, adresses


def _question(nom, genre):
    q = b"".join(bytes([len(b)]) + b.encode() for b in nom.split(".")) + b"\0"
    return struct.pack(">6H", 0, 0, 1, 0, 0, 0) + q + struct.pack(">HH", genre, 1)


def _adresses_locales():
    r = []
    drap = QtNetwork.QNetworkInterface
    for itf in drap.allInterfaces():
        f = itf.flags()
        if f & drap.IsUp and f & drap.IsRunning and f & drap.CanMulticast and not f & drap.IsLoopBack:
            r += [a.ip().toString() for a in itf.addressEntries() if a.ip().protocol() == QtNetwork.QAbstractSocket.IPv4Protocol]
    return r


def chercher_mdns(duree=4.0):
    """Interroge le réseau local → [(nom, ip)] de tous les services http annoncés."""
    socks = []
    for ip in _adresses_locales():
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            if hasattr(socket, "SO_REUSEPORT"):
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
            s.bind(("", 5353))
            s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, socket.inet_aton("224.0.0.251") + socket.inet_aton(ip))
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(ip))
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
            s.settimeout(0.05)
            socks.append(s)
        except OSError:
            continue
    services, adresses, debut, prochain = {}, {}, time.monotonic(), 0.0
    while socks and time.monotonic() - debut < duree:
        if time.monotonic() >= prochain:            # l'ESP32 dort souvent : on répète la question
            prochain = time.monotonic() + 1
            demandes = [("_http._tcp.local", 12)] + [(h, 1) for h in services.values() if h not in adresses]
            for s in socks:
                for d in demandes:
                    try:
                        s.sendto(_question(*d), ("224.0.0.251", 5353))
                    except OSError:
                        pass
        for s in socks:
            try:
                a, b = lire_mdns(s.recv(9000))
                services.update({k: v for k, v in a.items() if k.endswith("._http._tcp.local")})
                adresses.update(b)
            except OSError:
                pass
    for s in socks:
        s.close()
    return sorted({(h.removesuffix(".local"), adresses[h]) for h in services.values() if h in adresses})


def est_ats(ip, delai=6):
    """La page d'accueil du poste porte son nom ; ne touche pas à la liaison de pilotage."""
    try:
        with urllib.request.urlopen(f"http://{ip}/", timeout=delai) as r:
            t = r.read(20000).decode("utf-8", "replace").lower()
        return "ats-mini" in t or "ats mini" in t
    except (OSError, ValueError):
        return False


def _ouvert(ip):
    try:
        socket.create_connection((ip, 80), timeout=3).close()
        return ip
    except OSError:
        return None


def balayer():
    """Secours quand les annonces du réseau n'arrivent pas (pare-feu) : cherche la page web du poste sur le réseau local."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))                     # rien n'est envoyé : donne l'adresse de ce PC
            moi = s.getsockname()[0]
    except OSError:
        return []
    if not (moi.startswith(("10.", "192.168.")) or moi.startswith("172.") and 16 <= int(moi.split(".")[1]) < 32):
        return []
    base = moi.rsplit(".", 1)[0]
    with ThreadPoolExecutor(64) as p:
        ouverts = [i for i in p.map(_ouvert, [f"{base}.{n}" for n in range(1, 255) if f"{base}.{n}" != moi]) if i]
        return [i for i, oui in zip(ouverts, p.map(est_ats, ouverts)) if oui]


def ports_usb():
    if list_ports is None:
        return []
    return [(f"USB {p.device.split('/')[-1]}" + (f" · {p.serial_number[-5:]}" if p.serial_number else ""), p.device)
            for p in list_ports.comports() if p.vid == VID_ESPRESSIF]


class Chercheur(QtCore.QThread):
    """Cherche les postes, en USB et en Wi-Fi → liste de dictionnaires {genre, cible, nom}."""
    trouves = QtCore.pyqtSignal(list)

    def __init__(self, connus=(), parent=None):
        super().__init__(parent)
        self.connus = [c for c in connus if c["genre"] == "wifi"]

    def run(self):
        r = [{"genre": "usb", "cible": c, "nom": n} for n, c in ports_usb()]
        vus = chercher_mdns()
        ips = set()
        for nom, ip in vus:
            if ip not in ips and ("ats" in nom.lower() or est_ats(ip, 2)):
                ips.add(ip)
                r.append({"genre": "wifi", "cible": ip, "nom": nom})
        for c in self.connus:                       # poste connu qui n'a pas répondu à l'annonce
            if c["cible"] not in ips and c["nom"] not in [x["nom"] for x in r] and est_ats(c["cible"].partition(":")[0], 4):
                ips.add(c["cible"])
                r.append(dict(c))
        if not ips:
            r += [{"genre": "wifi", "cible": ip, "nom": f"ATS Mini {ip.rsplit('.', 1)[1]}"} for ip in balayer()]
        self.trouves.emit(r)
