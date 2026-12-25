"""ATS Mini simulé (protocole Ad hoc sur TCP), pour essayer l'appli sans toucher au vrai poste."""
import select
import socket
import threading
import time

from poste import BANDES, erreur_memoire, lire_memoire


class FauxPoste:
    def __init__(self, memoires, panne=None):
        self.mem, self.panne = dict(memoires), panne
        self.b, self.f, self.mode, self.vol, self.pas = 0, 103_500_000, "FM", 34, 100_000
        self.recu = []
        self.serveur = socket.create_server(("127.0.0.1", 0))
        self.port = self.serveur.getsockname()[1]
        threading.Thread(target=self._servir, daemon=True).start()

    def _servir(self):
        while True:
            c, _ = self.serveur.accept()
            try:
                self._session(c)
            except OSError:
                pass
            c.close()

    def _bande(self, d):
        self.b = (self.b + d) % len(BANDES)
        self.f = (BANDES[self.b][1] + BANDES[self.b][2]) // 2000 * 1000
        self.mode = "FM" if self.b == 0 else "AM" if self.b < 18 else "USB"
        self.pas = 100_000 if self.b == 0 else 5000

    def _session(self, c):
        log, prochain, seq, tampon = False, 0, 0, b""
        while True:
            if select.select([c], [], [], .02)[0]:
                d = c.recv(4096)
                if not d:
                    return
                tampon += d
            while tampon:
                k = tampon[:1].decode()
                if k in "#F":
                    if b"\r" not in tampon:
                        break
                    l, tampon = tampon.split(b"\r", 1)
                    l = l.decode()
                    self.recu.append(l)
                    c.sendall((l + "\r\n").encode())
                    if k == "F":
                        hz = int(l[1:])
                        if BANDES[self.b][1] <= hz <= BANDES[self.b][2]:
                            self.f = hz
                        else:
                            c.sendall(b"\r\nError: Frequency is out of range for the current band\r\n")
                    else:
                        n, m = lire_memoire(l)
                        if self.panne == n:
                            c.sendall(b"\r\nError: Invalid frequency or mode\r\n")
                        elif m[1] == 0:
                            self.mem.pop(n, None)
                        else:
                            assert not erreur_memoire(*m), m
                            self.mem[n] = m
                    continue
                tampon = tampon[1:]
                self.recu.append(k)
                if k == "t": log = not log
                elif k in "Bb": self._bande(1 if k == "B" else -1)
                elif k in "Rr": self.f += self.pas if k == "R" else -self.pas
                elif k in "Vv": self.vol = min(63, max(0, self.vol + (1 if k == "V" else -1)))
                elif k in "Mm" and self.mode != "FM":
                    cy = ["LSB", "USB", "AM"]
                    self.mode = cy[(cy.index(self.mode) + (1 if k == "M" else -1)) % 3]
                elif k == "$":
                    c.sendall("".join(f"#{n:02d},{','.join(map(str, self.mem[n])).rstrip(',')}\r\n" for n in sorted(self.mem)).encode())
            if log and time.monotonic() > prochain:
                prochain, seq = time.monotonic() + .5, seq + 1
                bfo = self.f % 1000 if self.mode in ("LSB", "USB") else 0
                f = self.f // 10000 if self.mode == "FM" else self.f // 1000
                fort = self.f in (103_500_000, 104_300_000)
                c.sendall(f"248,{f},{bfo},{-30},{BANDES[self.b][0]},{self.mode},100k,Auto,0,{self.vol},{65 if fort else 12},{24 if fort else 2},0,4.02,{seq}\r\n".encode())
