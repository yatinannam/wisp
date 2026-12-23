; Installer for the current user. No administrator rights. Run it through packaging/build.ps1,
; which passes VERSION, SOURCE (the packaged app) and OUTPUT (the installer to write).
Unicode true
SetCompressor /SOLID lzma
RequestExecutionLevel user

!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "FileFunc.nsh"

!define FOLDER "$LOCALAPPDATA\Programs\Wisp"
!define TRAY_WINDOW "WispTray"
!define QUIT_YOURSELF 0x8004
!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Wisp"

Name "Wisp"
OutFile "${OUTPUT}"
InstallDir "${FOLDER}"
BrandingText "Wisp ${VERSION}"
ShowInstDetails nevershow
ShowUninstDetails nevershow
VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "Wisp"
VIAddVersionKey "FileDescription" "Wisp installer"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "Yatin Annam, MIT licence"

!define MUI_ICON "..\wisp\wisp.ico"
!define MUI_UNICON "..\wisp\wisp.ico"
!define MUI_FINISHPAGE_TITLE "Wisp is ready"
!define MUI_FINISHPAGE_TEXT "Hold up a hand, pinch your thumb and index finger, and move.$\r$\n$\r$\nCtrl+Alt+H turns Wisp on and off. You can find it in the Start menu and beside the clock."
!define MUI_FINISHPAGE_RUN "$INSTDIR\Wisp.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Start Wisp"
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

; Ask a running Wisp to quit, so that it lets go of the mouse and the camera, and wait for it.
!macro CloseWisp UN
Function ${UN}CloseWisp
  StrCpy $1 0
  ${Do}
    FindWindow $0 "${TRAY_WINDOW}"
    ${If} $0 == 0
      ${ExitDo}
    ${EndIf}
    System::Call "user32::PostMessage(p $0, i ${QUIT_YOURSELF}, p 0, p 0)"
    Sleep 250
    IntOp $1 $1 + 1
  ${LoopUntil} $1 > 40
  Sleep 1000
FunctionEnd
!macroend
!insertmacro CloseWisp ""
!insertmacro CloseWisp "un."

; Both programs empty this folder, so it must never be another one, whatever the command
; line says or wherever the uninstaller was copied to.
Function .onInit
  StrCpy $INSTDIR "${FOLDER}"
FunctionEnd
Function un.onInit
  StrCpy $INSTDIR "${FOLDER}"
FunctionEnd

; Windows refuses to rename a folder while a program in it runs. So either the whole old
; version goes, or nothing does.
!macro RemoveOld UN
Function ${UN}RemoveOld
  Call ${UN}CloseWisp
  ${If} ${FileExists} "$INSTDIR\*.*"
    RMDir /r "$INSTDIR.old"
    ClearErrors
    Rename "$INSTDIR" "$INSTDIR.old"
    ${If} ${Errors}
      MessageBox MB_ICONSTOP "Wisp is still running. Quit it from its icon beside the clock, then try again." /SD IDOK
      SetErrorLevel 2
      Quit
    ${EndIf}
    RMDir /r "$INSTDIR.old"
  ${EndIf}
FunctionEnd
!macroend
!insertmacro RemoveOld ""
!insertmacro RemoveOld "un."

Section "Wisp"
  Call RemoveOld
  SetOutPath "$INSTDIR"
  File /r "${SOURCE}\*.*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\Wisp.lnk" "$INSTDIR\Wisp.exe"
  ; Wisp updates itself with /S /RESTART, and then starts again in the tray.
  ${GetParameters} $R0
  ClearErrors
  ${GetOptions} $R0 "/RESTART" $R1
  ${IfNot} ${Errors}
    ${If} $R1 == "=off"  ; Wisp was off, so the camera must stay off
      Exec '"$INSTDIR\Wisp.exe" --hidden --updated --off'
    ${Else}
      Exec '"$INSTDIR\Wisp.exe" --hidden --updated'
    ${EndIf}
  ${EndIf}

  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "Wisp"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayIcon" "$INSTDIR\Wisp.exe"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "Publisher" "Yatin Annam"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "URLInfoAbout" "https://github.com/yatinannam/wisp"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${UNINSTALL_KEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "EstimatedSize" $0
SectionEnd

Section "Uninstall"
  SetOutPath "$TEMP"  ; a folder cannot be removed while it is the current one
  Call un.RemoveOld
  Delete "$SMPROGRAMS\Wisp.lnk"
  RMDir /r "$LOCALAPPDATA\Wisp\updates"  ; installers that were waiting
  RMDir "$LOCALAPPDATA\Wisp"  ; only if it is empty
  RMDir /r "$TEMP\Wisp updates"  ; where version 0.2.0 kept them
  DeleteRegKey HKCU "${UNINSTALL_KEY}"
  DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "Wisp"  ; see wisp/startup.py
  ; Silent uninstalls keep the settings.
  MessageBox MB_YESNO|MB_ICONQUESTION|MB_DEFBUTTON2 "Also delete your Wisp settings, what Wisp learned about your hand, and your recordings in $APPDATA\Wisp?" /SD IDNO IDNO keep
    RMDir /r "$APPDATA\Wisp"
  keep:
SectionEnd
