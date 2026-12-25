/* ATS Mini Console.exe : lance app\lanceur.py avec le Python fourni, sans console. */
#include <windows.h>
#include <wchar.h>

int WINAPI wWinMain(HINSTANCE h, HINSTANCE p, LPWSTR args, int n)
{
    static wchar_t d[32768], commande[65536];
    STARTUPINFOW si = { sizeof si };
    PROCESS_INFORMATION pi;
    (void)h; (void)p; (void)n;
    GetModuleFileNameW(NULL, d, 32767);
    *wcsrchr(d, L'\\') = 0;
    _snwprintf(commande, 65535, L"\"%ls\\python\\pythonw.exe\" -I -X utf8 \"%ls\\app\\lanceur.py\" %ls", d, d, args);
    if (!CreateProcessW(NULL, commande, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi)) {
        MessageBoxW(NULL, L"Le programme ne démarre pas : fichiers manquants. Relancez l'installateur.", L"ATS Mini Console", MB_ICONERROR);
        return 1;
    }
    AllowSetForegroundWindow(pi.dwProcessId);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return 0;
}
