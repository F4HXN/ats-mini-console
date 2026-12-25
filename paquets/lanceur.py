"""Entrée du programme installé, sous Linux (AppImage) et sous Windows (ATS Mini Console.exe)."""
import os
from pathlib import Path
import sys

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
sys.dont_write_bytecode = True
WINDOWS = sys.platform == 'win32'
mode = sys.argv[1] if len(sys.argv) > 1 else ''
if WINDOWS:
    import ctypes
    os.environ.setdefault('XDG_CONFIG_HOME', os.environ['APPDATA'])
    os.environ.setdefault('XDG_DATA_HOME', os.environ['APPDATA'])
    journal = Path(os.environ['APPDATA']) / 'ats-mini-console-journal.txt'
    if sys.stderr is None:                      # pythonw n'a pas de console
        sys.stdout = sys.stderr = open(journal, 'w', encoding='utf-8', buffering=1)

    def panne(type_, valeur, trace):
        sys.__excepthook__(type_, valeur, trace)
        ctypes.windll.user32.MessageBoxW(None, f'{type_.__name__} : {valeur}\n\nDétails : {journal}', 'ATS Mini Console', 0x10)
        os._exit(1)
else:
    os.environ.setdefault('QT_QPA_PLATFORM', 'xcb')
    if 'SSL_CERT_FILE' not in os.environ:       # l'emplacement des certificats dépend de la distribution
        import certifi
        os.environ['SSL_CERT_FILE'] = next((p for p in ('/etc/ssl/certs/ca-certificates.crt', '/etc/pki/tls/certs/ca-bundle.crt',
                                                        '/etc/ssl/ca-bundle.pem', '/etc/ssl/cert.pem') if os.path.isfile(p)), certifi.where())

if __name__ == '__main__':
    if mode == 'preparer':                      # à l'installation : l'antivirus examine tout maintenant, pas au premier démarrage
        import ats_mini_console  # noqa: F401
    elif mode == 'auto-controle':
        import controle  # noqa: F401
    else:
        if WINDOWS:
            sys.excepthook = panne
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p('F4HXN.AtsMiniConsole'))
        import ats_mini_console
        sys.exit(ats_mini_console.main())
