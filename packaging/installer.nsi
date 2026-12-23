; Installer for the current user. No administrator rights. Run it through packaging/build.ps1,
; which passes VERSION, SOURCE (the packaged app) and OUTPUT (the installer to write).
Unicode true
SetCompressor /SOLID lzma
RequestExecutionLevel user

!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "FileFunc.nsh"

!ifndef NAME  ; packaging/test_installer.ps1 uses another one, so that it never touches an installed Wisp
  !define NAME "Wisp"
!endif
!define FOLDER "$LOCALAPPDATA\Programs\${NAME}"
!define TRAY_WINDOW "${NAME}Tray"
!define QUIT_YOURSELF 0x8004
!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\${NAME}"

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
!define MUI_FINISHPAGE_TEXT "Wisp opens now. Begin with the one-minute setup, sitting where you normally sit.$\r$\n$\r$\nCtrl+Alt+H turns Wisp and the camera on and off. You can find Wisp in the Start menu and beside the clock."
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

; Wisp updates itself with /S /RESTART, and then starts again in the tray. $0 says whether the update worked.
Function StartAgain
  ${GetParameters} $R0
  ClearErrors
  ${GetOptions} $R0 "/RESTART" $R1
  ${IfNot} ${Errors}
  ${AndIf} ${FileExists} "$INSTDIR\Wisp.exe"
    ${If} $R1 == "=off"  ; Wisp was off, so the camera must stay off
      Exec '"$INSTDIR\Wisp.exe" --hidden $0 --off'
    ${Else}
      Exec '"$INSTDIR\Wisp.exe" --hidden $0'
    ${EndIf}
  ${EndIf}
FunctionEnd

; Virus scanners hold on to files for a moment, above all to new ones. The error flag says that it never worked.
!macro PatientRename FROM TO
  StrCpy $1 0
  ${Do}
    ClearErrors
    Rename "${FROM}" "${TO}"
    ${IfNot} ${Errors}
      ${ExitDo}
    ${EndIf}
    Sleep 500
    IntOp $1 $1 + 1
    SetErrors
  ${LoopUntil} $1 > 9
!macroend

; The old version is still there, so go on with that one.
Function GoBack
  SetOutPath "$TEMP"
  ${If} ${FileExists} "$INSTDIR\Wisp.exe"  ; otherwise the new one may be all there is
    RMDir /r "$INSTDIR.new"
  ${EndIf}
  StrCpy $0 ""
  Call StartAgain
FunctionEnd
Function un.GoBack
FunctionEnd
Function .onInstFailed  ; for example because the disk is full
  Call GoBack
FunctionEnd

; Nobody can write to a program that runs. $2 becomes 1 if one of ours does, for example a lesson, which
; has no icon to ask. Windows may still rename its folder, and then its files would go one by one.
!macro LookAt FILE
  ${If} ${FileExists} "${FILE}"
    ClearErrors
    FileOpen $3 "${FILE}" a
    ${If} ${Errors}
      StrCpy $2 1
    ${Else}
      FileClose $3
    ${EndIf}
  ${EndIf}
!macroend

; Either the whole old version is put aside, or nothing is.
!macro PutAside UN
Function ${UN}PutAside
  Call ${UN}CloseWisp
  ${If} ${FileExists} "$INSTDIR\*.*"
    RMDir /r "$INSTDIR.old"
    StrCpy $1 0
    ${Do}
      StrCpy $2 0
      !insertmacro LookAt "$INSTDIR\Wisp.exe"
      !insertmacro LookAt "$INSTDIR\wisp-console.exe"
      ${If} $2 == 0
        ${ExitDo}
      ${EndIf}
      Sleep 500
      IntOp $1 $1 + 1
    ${LoopUntil} $1 > 6
    ${If} $2 == 0
      !insertmacro PatientRename "$INSTDIR" "$INSTDIR.old"
    ${EndIf}
    ${If} ${FileExists} "$INSTDIR\*.*"
      Call ${UN}GoBack
      MessageBox MB_ICONSTOP "Wisp or one of its lessons is still running. Close it, then try again." /SD IDOK
      SetErrorLevel 2
      Quit
    ${EndIf}
  ${EndIf}
FunctionEnd
!macroend
!insertmacro PutAside ""
!insertmacro PutAside "un."

Section "Wisp"
  ; First unpack everything next to the old version, which stays complete until the new one is.
  RMDir /r "$INSTDIR.new"
  ClearErrors
  SetOutPath "$INSTDIR.new"
  File /r "${SOURCE}\*.*"
  WriteUninstaller "$INSTDIR.new\Uninstall.exe"
  ${If} ${Errors}
    Abort
  ${EndIf}
  SetOutPath "$TEMP"  ; a folder cannot be renamed while it is the current one
  Call PutAside
  !insertmacro PatientRename "$INSTDIR.new" "$INSTDIR"
  ${If} ${Errors}
    !insertmacro PatientRename "$INSTDIR.old" "$INSTDIR"
    Abort
  ${EndIf}
  RMDir /r "$INSTDIR.old"
  SetOutPath "$INSTDIR"  ; where the shortcut starts
  CreateShortcut "$SMPROGRAMS\${NAME}.lnk" "$INSTDIR\Wisp.exe"
  StrCpy $0 "--updated"
  Call StartAgain

  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "${NAME}"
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
  Call un.PutAside
  RMDir /r "$INSTDIR.old"
  RMDir /r "$INSTDIR.new"
  Delete "$SMPROGRAMS\${NAME}.lnk"
  RMDir /r "$LOCALAPPDATA\${NAME}\updates"  ; installers that were waiting
  RMDir "$LOCALAPPDATA\${NAME}"  ; only if it is empty
  RMDir /r "$TEMP\${NAME} updates"  ; where version 0.2.0 kept them
  DeleteRegKey HKCU "${UNINSTALL_KEY}"
  DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "${NAME}"  ; see wisp/startup.py
  ; Silent uninstalls keep the settings.
  MessageBox MB_YESNO|MB_ICONQUESTION|MB_DEFBUTTON2 "Also delete your Wisp settings, what Wisp learned about your hand, and your recordings in $APPDATA\${NAME}?" /SD IDNO IDNO keep
    RMDir /r "$APPDATA\${NAME}"
  keep:
SectionEnd
