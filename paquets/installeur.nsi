; Installateur de ATS Mini Console (NSIS), pour l'utilisateur courant : pas de droits d'administrateur.
Unicode true
!ifdef RAPIDE
SetCompressor zlib
!else
SetCompressor /SOLID lzma
!endif
!include MUI2.nsh
!include x64.nsh
!define CLE "Software\Microsoft\Windows\CurrentVersion\Uninstall\F4HXN-AtsMiniConsole"
Name "ATS Mini Console"
OutFile "${SORTIE}"
InstallDir "$LOCALAPPDATA\Programs\ATS Mini Console"
RequestExecutionLevel user
!define MUI_ICON "${APP}\ats-mini-console.ico"
!define MUI_UNICON "${APP}\ats-mini-console.ico"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\ATS Mini Console.exe"
!define MUI_FINISHPAGE_TEXT "Installation terminée. ATS Mini Console est dans le menu Démarrer et sur le Bureau.$\r$\n$\r$\nLe bouton « Aide » explique comment relier le poste."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "${APP}\licences\LICENCES.txt"
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "French"
VIProductVersion "${VERSION}.0"
VIAddVersionKey /LANG=1036 "ProductName" "ATS Mini Console"
VIAddVersionKey /LANG=1036 "FileDescription" "Installateur de ATS Mini Console"
VIAddVersionKey /LANG=1036 "FileVersion" "${VERSION}"
VIAddVersionKey /LANG=1036 "LegalCopyright" "F4HXN"

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "ATS Mini Console demande Windows 10 ou 11 en 64 bits." /SD IDOK
    Abort
  ${EndIf}
FunctionEnd

; Le programme en marche garde python314.dll : on ne touche à rien avant qu'il soit fermé.
!macro FERMER
  ${If} ${FileExists} "$INSTDIR\python\python314.dll"
    essai:
    ClearErrors
    Rename "$INSTDIR\python\python314.dll" "$INSTDIR\python\python314.anc"
    Delete "$INSTDIR\python\python314.anc"
    ${If} ${Errors}
      Rename "$INSTDIR\python\python314.anc" "$INSTDIR\python\python314.dll"
      MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "Fermez ATS Mini Console, attendez quelques secondes, puis cliquez sur Réessayer." /SD IDCANCEL IDRETRY essai
      SetErrorLevel 2
      Abort
    ${EndIf}
  ${EndIf}
!macroend

; Seulement nos propres dossiers : jamais $INSTDIR en entier.
!macro RETIRER
  RMDir /r "$INSTDIR\python"
  RMDir /r "$INSTDIR\app"
  RMDir /r "$INSTDIR\licences"
  Delete "$INSTDIR\ATS Mini Console.exe"
  Delete "$INSTDIR\ats-mini-console.ico"
!macroend

Section
  !insertmacro FERMER
  !insertmacro RETIRER
  SetOutPath "$INSTDIR"
  File /r "${APP}\*.*"
  DetailPrint "Préparation du premier démarrage…"
  ExecWait '"$INSTDIR\python\pythonw.exe" -I -X utf8 "$INSTDIR\app\lanceur.py" preparer' $1
  WriteUninstaller "$INSTDIR\Desinstaller.exe"
  CreateShortCut "$SMPROGRAMS\ATS Mini Console.lnk" "$INSTDIR\ATS Mini Console.exe" "" "" 0 SW_SHOWNORMAL "" "Pilote un ou plusieurs ATS Mini"
  CreateShortCut "$DESKTOP\ATS Mini Console.lnk" "$INSTDIR\ATS Mini Console.exe" "" "" 0 SW_SHOWNORMAL "" "Pilote un ou plusieurs ATS Mini"
  WriteRegStr HKCU "${CLE}" "DisplayName" "ATS Mini Console"
  WriteRegStr HKCU "${CLE}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${CLE}" "Publisher" "F4HXN"
  WriteRegStr HKCU "${CLE}" "DisplayIcon" "$INSTDIR\ATS Mini Console.exe"
  WriteRegStr HKCU "${CLE}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${CLE}" "UninstallString" '"$INSTDIR\Desinstaller.exe"'
  WriteRegStr HKCU "${CLE}" "QuietUninstallString" '"$INSTDIR\Desinstaller.exe" /S'
  WriteRegDWORD HKCU "${CLE}" "NoModify" 1
  WriteRegDWORD HKCU "${CLE}" "NoRepair" 1
SectionEnd

; Les réglages (%APPDATA%\ATS Mini Console) restent.
Section "Uninstall"
  !insertmacro FERMER
  !insertmacro RETIRER
  Delete "$SMPROGRAMS\ATS Mini Console.lnk"
  Delete "$DESKTOP\ATS Mini Console.lnk"
  Delete "$INSTDIR\Desinstaller.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${CLE}"
SectionEnd
