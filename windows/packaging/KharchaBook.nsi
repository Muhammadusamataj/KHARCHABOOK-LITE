; KharchaBook Lite - Windows installer (NSIS 3, Modern UI 2)
; Per-user install: no administrator prompt. Data is never touched by install/upgrade.
; Build:  makensis packaging\KharchaBook.nsi   (expects dist\KharchaBook\ from PyInstaller)

Unicode true
SetCompressor /SOLID lzma
ManifestDPIAware true

!define APPNAME     "Diwan-e-Hisaab"
!define OLDAPPNAME  "KharchaBook Lite"   ; shortcut name before 2.9.0, removed on update
!define EXENAME     "KharchaBook.exe"
!ifndef VERSION
  !define VERSION   "2.9.10"
!endif
!define PUBLISHER   "Diwan-e-Hisaab"
!define UNINSTKEY   "Software\Microsoft\Windows\CurrentVersion\Uninstall\KharchaBookLite"
!ifndef DISTDIR
  !define DISTDIR "..\dist\KharchaBook"
!endif
!ifndef OUTFILE
  !define OUTFILE "..\dist\KharchaBook-Lite-Setup-${VERSION}.exe"
!endif

Name "${APPNAME}"
OutFile "${OUTFILE}"
InstallDir "$LOCALAPPDATA\Programs\KharchaBook Lite"
InstallDirRegKey HKCU "${UNINSTKEY}" "InstallLocation"
RequestExecutionLevel user
BrandingText "${APPNAME} ${VERSION}"

VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "${APPNAME}"
VIAddVersionKey "FileDescription" "${APPNAME} Setup"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "CompanyName" "${PUBLISHER}"
VIAddVersionKey "LegalCopyright" "${APPNAME}"

!include "MUI2.nsh"
!include "FileFunc.nsh"

!define MUI_ICON   "..\assets\diwan.ico"
!define MUI_UNICON "..\assets\diwan.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEFINISHPAGE_BITMAP "..\assets\installer-side.bmp"
!define MUI_UNWELCOMEFINISHPAGE_BITMAP "..\assets\installer-side.bmp"
!define MUI_HEADERIMAGE
!define MUI_HEADERIMAGE_RIGHT
!define MUI_HEADERIMAGE_BITMAP "..\assets\installer-header.bmp"
!define MUI_HEADERIMAGE_UNBITMAP "..\assets\installer-header.bmp"
!define MUI_FINISHPAGE_TITLE "Diwan-e-Hisaab is ready"
!define MUI_FINISHPAGE_TEXT "Find it on your desktop and in the Start menu.$\r$\n$\r$\nYour data stays on this computer in $PROFILE\KharchaBookLite. If you updated, a safety copy of your data was saved first, and you can go back to the previous version from Settings."
!define MUI_WELCOMEPAGE_TITLE "Welcome to ${APPNAME}"
!define MUI_WELCOMEPAGE_TEXT "A private, offline expense book for your plots, projects and home.$\r$\n$\r$\nYour existing registers and expense entries are kept exactly as they are.$\r$\n$\r$\nClick Next to continue."
!define MUI_FINISHPAGE_RUN "$INSTDIR\${EXENAME}"
!define MUI_FINISHPAGE_RUN_TEXT "Open ${APPNAME}"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

; Put the previous version back if an upgrade could not complete (data is never touched here).
Function RestorePrevious
  IfFileExists "$INSTDIR\previous\${EXENAME}" 0 norestore
    RMDir /r "$INSTDIR\_internal"
    Delete "$INSTDIR\${EXENAME}"
    Rename "$INSTDIR\previous\_internal" "$INSTDIR\_internal"
    Rename "$INSTDIR\previous\${EXENAME}" "$INSTDIR\${EXENAME}"
    Delete "$INSTDIR\version.txt"
    Rename "$INSTDIR\previous\version.txt" "$INSTDIR\version.txt"
  norestore:
FunctionEnd

Function .onInstFailed
  IfFileExists "$INSTDIR\${EXENAME}" +2 0
    Call RestorePrevious
FunctionEnd

Var PREVVER
Section "Install"
  ReadRegStr $PREVVER HKCU "${UNINSTKEY}" "DisplayVersion"
  ; Use the new app's SQLite-safe backup helper without installing it first.
  InitPluginsDir
  SetOutPath "$PLUGINSDIR\Preflight"
  ClearErrors
  File /r "${DISTDIR}\*.*"
  IfErrors preflight_failed
  ExecWait '"$PLUGINSDIR\Preflight\${EXENAME}" --quit'
  Sleep 1000
  ExecWait '"$PLUGINSDIR\Preflight\${EXENAME}" --setup-backup "$INSTDIR"' $R0
  IfErrors preflight_failed
  StrCmp $R0 "0" preflight_ok preflight_failed
  preflight_failed:
    MessageBox MB_OK|MB_ICONSTOP "Setup could not verify a backup of your existing data. No application files were replaced." /SD IDOK
    SetErrorLevel 2
    Quit
  preflight_ok:
  IfFileExists "$INSTDIR\${EXENAME}" 0 fresh
    ; ---- keep this version for rollback
    RMDir /r "$INSTDIR\previous"
    CreateDirectory "$INSTDIR\previous"
    StrCpy $R1 0
    retry:
      Rename "$INSTDIR\${EXENAME}" "$INSTDIR\previous\${EXENAME}"
      IfFileExists "$INSTDIR\${EXENAME}" 0 moved
      IntOp $R1 $R1 + 1
      Sleep 1000
      IntCmp $R1 10 0 retry 0
      MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "Diwan-e-Hisaab is still open. Please close it, then click Retry." /SD IDCANCEL IDRETRY retry
      Abort
    moved:
    Rename "$INSTDIR\_internal" "$INSTDIR\previous\_internal"
    IfFileExists "$INSTDIR\version.txt" 0 +3
      Rename "$INSTDIR\version.txt" "$INSTDIR\previous\version.txt"
      Goto fresh
    StrCmp $PREVVER "" fresh 0
      FileOpen $R2 "$INSTDIR\previous\version.txt" w
      FileWrite $R2 "$PREVVER"
      FileClose $R2
  fresh:

  SetOutPath "$INSTDIR"
  RMDir /r "$INSTDIR\_internal"
  ClearErrors
  File /r "${DISTDIR}\*.*"
  IfErrors copyfail
  IfFileExists "$INSTDIR\${EXENAME}" copyok
  copyfail:
    DetailPrint "Copying files failed - putting the previous version back…"
    Call RestorePrevious
    MessageBox MB_OK|MB_ICONSTOP "Setup couldn't finish copying files. Your previous version of Diwan-e-Hisaab was put back and your data was not changed." /SD IDOK
    SetErrorLevel 2
    Quit
  copyok:
  FileOpen $R2 "$INSTDIR\version.txt" w
  FileWrite $R2 "${VERSION}"
  FileClose $R2

  ; Shortcuts: desktop + Start Menu (the old KharchaBook Lite ones are replaced)
  Delete "$DESKTOP\${OLDAPPNAME}.lnk"
  Delete "$SMPROGRAMS\${OLDAPPNAME}.lnk"
  CreateShortCut "$DESKTOP\${APPNAME}.lnk" "$INSTDIR\${EXENAME}" "" "$INSTDIR\${EXENAME}" 0 SW_SHOWNORMAL "" "Private offline expense book"
  CreateShortCut "$SMPROGRAMS\${APPNAME}.lnk" "$INSTDIR\${EXENAME}" "" "$INSTDIR\${EXENAME}" 0 SW_SHOWNORMAL "" "Private offline expense book"

  ; Double-clicking a backup / transfer file opens it in Diwan-e-Hisaab
  WriteRegStr HKCU "Software\Classes\.kbackup" "" "KharchaBook.Backup"
  WriteRegStr HKCU "Software\Classes\KharchaBook.Backup" "" "Diwan-e-Hisaab Backup"
  WriteRegStr HKCU "Software\Classes\KharchaBook.Backup\DefaultIcon" "" "$INSTDIR\${EXENAME},0"
  WriteRegStr HKCU "Software\Classes\KharchaBook.Backup\shell\open\command" "" '"$INSTDIR\${EXENAME}" "%1"'
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'

  ; Uninstaller + Apps & Features entry
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "${UNINSTKEY}" "DisplayName" "${APPNAME}"
  WriteRegStr HKCU "${UNINSTKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNINSTKEY}" "Publisher" "${PUBLISHER}"
  WriteRegStr HKCU "${UNINSTKEY}" "DisplayIcon" "$INSTDIR\${EXENAME}"
  WriteRegStr HKCU "${UNINSTKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${UNINSTKEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegDWORD HKCU "${UNINSTKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINSTKEY}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  IntFmt $0 "0x%08X" $0
  WriteRegDWORD HKCU "${UNINSTKEY}" "EstimatedSize" "$0"
SectionEnd

Section "Uninstall"
  ExecWait '"$INSTDIR\${EXENAME}" --quit'
  Sleep 800
  Delete "$DESKTOP\${APPNAME}.lnk"
  Delete "$SMPROGRAMS\${APPNAME}.lnk"
  Delete "$DESKTOP\${OLDAPPNAME}.lnk"
  Delete "$SMPROGRAMS\${OLDAPPNAME}.lnk"
  RMDir /r "$INSTDIR\_internal"
  RMDir /r "$INSTDIR\previous"
  Delete "$INSTDIR\${EXENAME}"
  Delete "$INSTDIR\version.txt"
  Delete "$INSTDIR\Uninstall.exe"
  DeleteRegKey HKCU "Software\Classes\.kbackup"
  DeleteRegKey HKCU "Software\Classes\KharchaBook.Backup"
  RMDir "$INSTDIR"
  ; App window cache only (not your data)
  RMDir /r "$LOCALAPPDATA\KharchaBookLite\Window"
  RMDir "$LOCALAPPDATA\KharchaBookLite"
  DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "KharchaBookLite"
  DeleteRegKey HKCU "${UNINSTKEY}"

  ; Expense data is kept unless the user explicitly chooses to remove it.
  ; Silent uninstall (/S) always keeps the data.
  IfFileExists "$PROFILE\KharchaBookLite\kharchabook.sqlite3" 0 done
    MessageBox MB_YESNO|MB_ICONQUESTION|MB_DEFBUTTON2 "Also delete your Diwan-e-Hisaab data?$\r$\n$\r$\n$PROFILE\KharchaBookLite$\r$\n$\r$\nChoose No to keep your registers and entries (recommended)." /SD IDNO IDNO done
    RMDir /r "$PROFILE\KharchaBookLite"
  done:
SectionEnd