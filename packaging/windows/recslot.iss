; Inno Setup script for recslot-Setup-X.Y.Z.exe. Compiled by build.py, which passes
; AppVersion, SourceDir (the assembled app folder) and OutputDir.

#ifndef AppVersion
  #error Run packaging/windows/build.py, which passes AppVersion, SourceDir and OutputDir.
#endif

[Setup]
; Never change AppId: it is how an update finds the installed version.
AppId={{6E0B5C1C-6A0E-4B0B-9A52-2E7B1B0C9D41}
AppName=recslot
AppVersion={#AppVersion}
AppPublisher=7rikazhexde
AppPublisherURL=https://github.com/7rikazhexde/recslot
AppSupportURL=https://github.com/7rikazhexde/recslot/issues
AppUpdatesURL=https://github.com/7rikazhexde/recslot/releases
VersionInfoVersion={#AppVersion}
; Per user: no administrator rights, and recslot never runs elevated.
PrivilegesRequired=lowest
DefaultDirName={autopf}\recslot
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
; Never let Setup close a running recslot: a recording would be left running.
AppMutex=recslot.gui
CloseApplications=no
SetupIconFile={#SourceDir}\recslot.ico
UninstallDisplayIcon={app}\recslot.ico
OutputDir={#OutputDir}
OutputBaseFilename=recslot-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
; Each license page ends with the text of LICENSE; the Japanese one has a translation first.
Name: "en"; MessagesFile: "compiler:Default.isl"; LicenseFile: "LICENSE.en.txt"
Name: "ja"; MessagesFile: "compiler:Languages\Japanese.isl"; LicenseFile: "LICENSE.ja.txt"

[Messages]
; The default text says that all components are removed, which sounds like the settings too.
en.ConfirmUninstall=Uninstall %1?%n%nThe next step asks whether to delete the settings file and the logs too.
ja.ConfirmUninstall=%1 をアンインストールしますか？%n%n設定ファイルとログも削除するかは、次の画面で確認します。
; The default texts, with a line break before the second sentence: it used to wrap after 「.
ja.SetupAppRunningError=セットアップは実行中の %1 を検出しました。%n%n開いているアプリケーションをすべて閉じてから「OK」をクリックしてください。%n「キャンセル」をクリックすると、セットアップを終了します。
ja.UninstallAppRunningError=アンインストールは実行中の %1 を検出しました。%n%n開いているアプリケーションをすべて閉じてから「OK」をクリックしてください。%n「キャンセル」をクリックすると、セットアップを終了します。

[CustomMessages]
en.RemoveSettings=Also delete the settings file and the logs of recslot?%n%n%1%n%nChoose No to keep them, for example to install recslot again.
ja.RemoveSettings=recslot の設定ファイルとログも削除しますか？%n%n%1%n%n再インストールする場合などは、「いいえ」を選ぶと残ります。

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[InstallDelete]
; An update must not leave modules of the old version behind.
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\flet"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\recslot"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\recslot-gui.pyw"""; WorkingDir: "{%USERPROFILE}"; IconFilename: "{app}\recslot.ico"; AppUserModelID: "recslot.gui"; Comment: "recslot - schedule screen recordings"
Name: "{autodesktop}\recslot"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\recslot-gui.pyw"""; WorkingDir: "{%USERPROFILE}"; IconFilename: "{app}\recslot.ico"; AppUserModelID: "recslot.gui"; Comment: "recslot - schedule screen recordings"; Tasks: desktopicon

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\recslot-gui.pyw"""; WorkingDir: "{%USERPROFILE}"; Description: "{cm:LaunchProgram,recslot}"; Flags: nowait postinstall skipifsilent unchecked

[UninstallDelete]
Type: filesandordirs; Name: "{app}\python"

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Settings: String;
begin
  Settings := ExpandConstant('{userappdata}\recslot');
  if (CurUninstallStep = usPostUninstall) and DirExists(Settings) then
    { A silent uninstall answers No and keeps them. }
    if SuppressibleMsgBox(FmtMessage(CustomMessage('RemoveSettings'), [Settings]),
        mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES then
      DelTree(Settings, True, True, True);
end;
