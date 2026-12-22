; Instalador de Windows: un solo .exe. Pide el código, encuentra el juego, deja el acceso en el escritorio y abre el launcher,
; que baja el parche. No pide permisos de administrador (solo si el juego está en Archivos de programa).
;   makensis -DORIGEN=<carpeta con todo> -DSALIDA=<archivo.exe> instalador.nsi
Unicode true
SetCompressor /SOLID lzma
!include nsDialogs.nsh
!include LogicLib.nsh
!define NOMBRE "FIFA 13 Históricos"
!define ACCESO "FIFA 13 Historicos.lnk"
!define REG "Software\Microsoft\Windows\CurrentVersion\Uninstall\fifa13-historicos"
Name "${NOMBRE}"
OutFile "${SALIDA}"
InstallDir "$LOCALAPPDATA\fifa13-historicos"
RequestExecutionLevel user
ManifestDPIAware true
ShowInstDetails nevershow
AutoCloseWindow true
Caption "${NOMBRE}"
BrandingText " "
UninstallCaption "Desinstalar ${NOMBRE}"
MiscButtonText "Atrás" "Siguiente" "Cancelar" "Cerrar"
InstallButtonText "Instalar"
LoadLanguageFile "${NSISDIR}\Contrib\Language files\SpanishInternational.nlf"
Page custom PaginaCodigo SalirCodigo
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles
Var Campo
Var Codigo
!define MOTOR '"$INSTDIR\bin\python\python.exe" -X utf8 "$INSTDIR\bin\motor.py"'

Function .onInit
  ReadEnvStr $Codigo FIFA13H_CODIGO          ; para las pruebas (/S)
  InitPluginsDir
  System::Call 'kernel32::CreateMutexW(p 0, i 1, w "fifa13-historicos-instalador") p .r1 ?e'
  Pop $0
  ${If} $0 = 183
    Abort
  ${EndIf}
FunctionEnd

Function PaginaCodigo
  ${If} ${FileExists} "$INSTDIR\config\restic-clave"      ; ya se instaló antes: no hace falta el código
    Abort
  ${EndIf}
  nsDialogs::Create 1018
  Pop $0
  CreateFont $1 "$(^Font)" 14 700
  ${NSD_CreateLabel} 0 0 100% 16u "${NOMBRE}"
  Pop $0
  SendMessage $0 ${WM_SETFONT} $1 1
  ${NSD_CreateLabel} 0 24u 100% 20u "Instala el parche en tu FIFA 13 y después lo mantiene actualizado."
  Pop $0
  ${NSD_CreateLabel} 0 50u 100% 10u "Pegá el código que te pasaron:"
  Pop $0
  ${NSD_CreateText} 0 63u 60% 14u "$Codigo"
  Pop $Campo
  ${NSD_CreateLabel} 0 90u 100% 20u "Cerrá FIFA 13 si lo tenés abierto."
  Pop $0
  ${NSD_SetFocus} $Campo
  nsDialogs::Show
FunctionEnd

Function SalirCodigo
  ${NSD_GetText} $Campo $Codigo
  ${If} $Codigo == ""
    MessageBox MB_ICONEXCLAMATION "Falta el código."
    Abort
  ${EndIf}
FunctionEnd

Section "Instalar"
  SetOutPath "$INSTDIR\bin"
  SetOverwrite try
  DetailPrint "Copiando..."
  File /r "${ORIGEN}\*.*"
  SetOutPath "$INSTDIR"
  System::Call 'kernel32::SetEnvironmentVariableW(w "FIFA13H_BASE", w "$INSTDIR")'

  ${IfNot} ${FileExists} "$INSTDIR\config\restic-clave"
    ; el código va por el entorno, no por la línea de órdenes (podría traer comillas)
    System::Call 'kernel32::SetEnvironmentVariableW(w "FIFA13H_CODIGO", w "$Codigo")'
    nsExec::Exec '${MOTOR} codigo entorno'
    Pop $0
    ${If} $0 != 0
      MessageBox MB_ICONSTOP "El código no es correcto. Copialo tal cual te lo pasaron y volvé a abrir el instalador."
      SetErrorLevel 1
      Quit
    ${EndIf}
  ${EndIf}

  DetailPrint "Buscando FIFA 13 en la PC (puede tardar un minuto)..."
  nsExec::Exec '${MOTOR} buscar-juego'
  Pop $0
  ${While} $0 != 0
    ${If} $0 == 4
      MessageBox MB_ICONSTOP "Windows no deja escribir en la carpeta del FIFA 13. Volvé a abrir el instalador y, cuando pregunte si permitís los cambios, tocá Sí."
      Quit
    ${ElseIf} $0 == 3
      StrCpy $1 "Encontré un FIFA 13, pero no es la versión 1.7. ¿Lo tenés en otra carpeta?"
    ${Else}
      StrCpy $1 "No encontré el FIFA 13. ¿Querés buscarlo vos? Es el archivo fifa13.exe, en la carpeta Game."
    ${EndIf}
    MessageBox MB_YESNO|MB_ICONQUESTION "$1" IDYES +3
    SetErrorLevel 1
    Quit
    nsDialogs::SelectFileDialog open "" "fifa13.exe|fifa13.exe"
    Pop $2
    ${If} $2 == ""
      StrCpy $0 2
    ${Else}
      nsExec::Exec '${MOTOR} buscar-juego "$2"'
      Pop $0
    ${EndIf}
  ${EndWhile}

  SetOutPath "$INSTDIR\bin"
  CreateShortcut "$DESKTOP\${ACCESO}" "$INSTDIR\bin\fifa13-launcher.exe" "" "$INSTDIR\bin\fifa13.ico"
  CreateShortcut "$SMPROGRAMS\${ACCESO}" "$INSTDIR\bin\fifa13-launcher.exe" "" "$INSTDIR\bin\fifa13.ico"
  WriteUninstaller "$INSTDIR\Desinstalar.exe"
  WriteRegStr HKCU "${REG}" "DisplayName" "${NOMBRE}"
  WriteRegStr HKCU "${REG}" "UninstallString" '"$INSTDIR\Desinstalar.exe"'
  WriteRegStr HKCU "${REG}" "DisplayIcon" "$INSTDIR\bin\fifa13.ico"
  WriteRegDWORD HKCU "${REG}" "NoModify" 1
  WriteRegDWORD HKCU "${REG}" "NoRepair" 1
  ${IfNot} ${Silent}
    Exec '"$INSTDIR\bin\fifa13-launcher.exe"'
  ${EndIf}
SectionEnd

Section "Uninstall"
  System::Call 'kernel32::SetEnvironmentVariableW(w "FIFA13H_BASE", w "$INSTDIR")'
  DetailPrint "Sacando el parche del juego..."
  nsExec::Exec '${MOTOR} desinstalar'
  Pop $0
  ${If} $0 != 0
    MessageBox MB_ICONSTOP "No se pudo sacar el parche. Cerrá FIFA 13 y probá de nuevo."
    Quit
  ${EndIf}
  Delete "$DESKTOP\${ACCESO}"
  Delete "$SMPROGRAMS\${ACCESO}"
  DeleteRegKey HKCU "${REG}"
  SetOutPath "$TEMP"
  RMDir /r "$INSTDIR\bin"
  RMDir /r "$INSTDIR\config"
  RMDir /r "$INSTDIR\espejo"
  RMDir /r "$INSTDIR\cache"
  Delete "$INSTDIR\instalada"
  Delete "$INSTDIR\.cerrojo"
  Delete "$INSTDIR\*.log*"
  Delete "$INSTDIR\Desinstalar.exe"
  RMDir "$INSTDIR"
SectionEnd
