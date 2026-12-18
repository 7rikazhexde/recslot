# Install, start, update and uninstall the built Setup.exe silently, checking each step.
# It changes the current user's installation, so it runs on a CI runner only:
#   pwsh -File packaging\windows\test-installer.ps1 dist\recslot-Setup-X.Y.Z.exe
param([Parameter(Mandatory)][string]$Setup)

$ErrorActionPreference = "Stop"
if ($env:GITHUB_ACTIONS -ne "true") { throw "Run this on a CI runner: it installs and uninstalls recslot." }

$app = Join-Path $env:LOCALAPPDATA "Programs\recslot"
$shortcut = Join-Path ([Environment]::GetFolderPath("Programs")) "recslot.lnk"
$settings = Join-Path $env:APPDATA "recslot"
$silent = "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"

function Assert-That([bool]$Condition, [string]$What) {
    if (-not $Condition) { throw "FAILED: $What" }
    Write-Host "ok: $What"
}
function Invoke-Setup { (Start-Process $Setup -ArgumentList $silent -Wait -PassThru).ExitCode }

Assert-That ((Invoke-Setup) -eq 0) "Setup installs without administrator rights"
$version = & "$app\python\python.exe" -m recslot --version
Assert-That ((Split-Path $Setup -Leaf) -eq "recslot-Setup-$($version -replace '^recslot ').exe") "the installed app is $version"
Assert-That (Test-Path $shortcut) "the Start menu shortcut exists"

New-Item -ItemType Directory -Force $settings | Out-Null
Set-Content "$settings\config.toml" "lead = 7"
$gui = Start-Process "$app\python\pythonw.exe" -ArgumentList "`"$app\recslot-gui.pyw`"" -PassThru
$client = $null
foreach ($attempt in 1..60) {
    $client = Get-CimInstance Win32_Process -Filter "ParentProcessId=$($gui.Id) AND Name='flet.exe'"
    if ($client) { break }
    Start-Sleep -Milliseconds 500
}
Assert-That ($client.ExecutablePath -eq "$app\flet\flet.exe") "the GUI starts the bundled client"
Assert-That ((Invoke-Setup) -ne 0) "Setup refuses to run while recslot is running"
taskkill /PID $gui.Id /T /F | Out-Null
Start-Sleep 2

Set-Content "$app\python\Lib\site-packages\stale.py" ""
Assert-That ((Invoke-Setup) -eq 0) "Setup installs over the same version"
Assert-That (-not (Test-Path "$app\python\Lib\site-packages\stale.py")) "an update leaves no old modules"

Start-Process "$app\unins000.exe" -ArgumentList $silent -Wait
# The uninstaller continues in a copy of itself after the first process ends.
foreach ($attempt in 1..60) { if (-not (Test-Path $app)) { break }; Start-Sleep -Milliseconds 500 }
Assert-That (-not (Test-Path $app)) "uninstalling removes the app folder"
Assert-That (-not (Test-Path $shortcut)) "uninstalling removes the shortcut"
Assert-That (Test-Path "$settings\config.toml") "uninstalling keeps the settings"
