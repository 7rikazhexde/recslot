<#
.SYNOPSIS
Install, update or uninstall recslot for the current user. No administrator rights needed.

.DESCRIPTION
Installs uv when it is missing, installs recslot from PyPI as a uv tool (or updates it),
and creates a Start menu shortcut for the GUI. Run it without downloading it first:

  powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/7rikazhexde/recslot/main/scripts/install.ps1 | iex"

To pass options, turn the script into a script block:

  & ([scriptblock]::Create((irm https://raw.githubusercontent.com/7rikazhexde/recslot/main/scripts/install.ps1))) -Desktop

.PARAMETER Desktop
Also create a desktop shortcut.

.PARAMETER CliOnly
Install the recslot command only: no GUI and no shortcuts.

.PARAMETER Version
Install this version instead of the latest one, for example 0.1.1.

.PARAMETER Uninstall
Remove the shortcuts and recslot. The settings and uv stay.

.PARAMETER RemoveSettings
With -Uninstall, also delete the settings folder (%APPDATA%\recslot).
#>
param(
    [switch]$Desktop,
    [switch]$CliOnly,
    [string]$Version = "",
    [switch]$Uninstall,
    [switch]$RemoveSettings
)

# Keep this file ASCII only (Windows PowerShell 5.1 misreads UTF-8 without a BOM). Run
# through iex, it shares the caller's session: everything lives in a function so that the
# preference below does not leak, and errors are thrown because "exit" would close the window.
function Invoke-RecslotSetup {
    param([switch]$Desktop, [switch]$CliOnly, [string]$Version, [switch]$Uninstall, [switch]$RemoveSettings)

    $ErrorActionPreference = "Stop"

    if ($RemoveSettings -and -not $Uninstall) { throw "-RemoveSettings works only with -Uninstall." }
    if ($Version -and $Version -notmatch '^\d+(\.\d+)*([a-z0-9.]+)?$') { throw "Not a version number: $Version" }

    # Replacing the files of a running recslot fails halfway, and stopping it could leave a
    # recording running with nothing to stop it. Let the user finish it.
    if (Get-Process -Name "recslot", "recslot-gui" -ErrorAction SilentlyContinue) {
        throw "recslot is running. Wait for the reservation to end (or close the GUI), then run this again."
    }

    $programs = [Environment]::GetFolderPath("Programs")
    $desktopFolder = [Environment]::GetFolderPath("Desktop")
    $dataDir = Join-Path $env:LOCALAPPDATA "recslot"
    $icon = Join-Path $dataDir "recslot.ico"
    $uv = Get-Command uv -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1

    if ($Uninstall) {
        foreach ($folder in $programs, $desktopFolder) {
            $path = Join-Path $folder "recslot.lnk"
            if (Test-Path -LiteralPath $path) {
                Remove-Item -LiteralPath $path
                Write-Host "Removed $path"
            }
        }
        if (Test-Path -LiteralPath $icon) { Remove-Item -LiteralPath $icon }
        if ($uv) {
            $installed = & $uv.Source tool list | Select-String -Pattern '^recslot v' -Quiet
            if ($installed) {
                & $uv.Source tool uninstall recslot
                if ($LASTEXITCODE -ne 0) { throw "uv could not uninstall recslot (exit code $LASTEXITCODE)." }
            }
            else { Write-Host "recslot is not installed as a uv tool." }
        }
        else { Write-Host "uv was not found, so there is no uv tool to remove." }

        $settings = Join-Path $env:APPDATA "recslot"
        if (Test-Path -LiteralPath $settings) {
            if ($RemoveSettings) {
                Remove-Item -LiteralPath $settings -Recurse -Force
                Write-Host "Removed the settings in $settings"
            }
            else { Write-Host "Kept the settings in $settings" }
        }
        return
    }

    if (-not $uv) {
        Write-Host "Installing uv (https://docs.astral.sh/uv/) ..."
        # A separate process: the uv installer may call exit.
        & powershell.exe -NoProfile -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/install.ps1 | iex"
        if ($LASTEXITCODE -ne 0) { throw "The uv installer failed (exit code $LASTEXITCODE)." }
        # It changes the PATH of new windows only; make uv usable in this one too.
        $env:Path = @(
            (Join-Path $env:USERPROFILE ".local\bin")
            [Environment]::GetEnvironmentVariable("Path", "User")
            $env:Path
        ) -join ";"
        $uv = Get-Command uv -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if (-not $uv) { throw "uv was installed but not found. Open a new PowerShell window and run this again." }
    }

    $package = if ($CliOnly) { "recslot" } else { "recslot[gui]" }
    if ($Version) { $package += "==$Version" }
    Write-Host "Installing $package ..."
    & $uv.Source tool install --upgrade $package
    if ($LASTEXITCODE -ne 0) {
        throw "uv could not install $package (exit code $LASTEXITCODE). If access was denied, check the history of your antivirus software."
    }

    $binDir = (& $uv.Source tool dir --bin | Select-Object -Last 1).Trim()
    $command = Join-Path $binDir "recslot.exe"
    $installedVersion = & $command --version
    if ($LASTEXITCODE -ne 0) { throw "recslot was installed but does not start: $command" }

    # uv installed by other means (winget, for example) may not have its tool folder on PATH.
    $onPath = ($env:Path -split ";" | ForEach-Object { $_.TrimEnd("\") }) -contains $binDir.TrimEnd("\")
    if (-not $onPath) {
        & $uv.Source tool update-shell
        $env:Path = "$binDir;$env:Path"
    }

    if (-not $CliOnly) {
        # Use a copy of the icon: an upgrade deletes the tool folder for a moment, and an icon
        # read while it is gone stays blank in Explorer's cache.
        $toolDir = (& $uv.Source tool dir | Select-Object -Last 1).Trim()
        $iconSource = Join-Path $toolDir "recslot\Lib\site-packages\recslot\gui\assets\recslot.ico"
        if (Test-Path -LiteralPath $iconSource) {
            New-Item -ItemType Directory -Force -Path $dataDir | Out-Null
            Copy-Item -LiteralPath $iconSource -Destination $icon -Force
        }
        $places = @($programs)
        if ($Desktop) { $places += $desktopFolder }
        $shell = New-Object -ComObject WScript.Shell
        foreach ($folder in $places) {
            $path = Join-Path $folder "recslot.lnk"
            $shortcut = $shell.CreateShortcut($path)
            $shortcut.TargetPath = Join-Path $binDir "recslot-gui.exe"
            $shortcut.WorkingDirectory = [Environment]::GetFolderPath("UserProfile")
            $shortcut.Description = "recslot - schedule screen recordings"
            if (Test-Path -LiteralPath $icon) { $shortcut.IconLocation = "$icon,0" }
            $shortcut.Save()
            Write-Host "Created $path"
        }
    }

    Write-Host ""
    Write-Host "Installed: $installedVersion" -ForegroundColor Green
    if (-not $CliOnly) { Write-Host "  Open the GUI:      recslot-gui (or recslot in the Start menu)" }
    Write-Host "  Show the commands: recslot --help"
    if (-not $onPath) { Write-Host "  Open a new terminal first, so that it finds the commands." }
    Write-Host "recslot needs NVIDIA App. Crop and resize also need ffmpeg and ffprobe with NVENC on PATH."
}

Invoke-RecslotSetup @PSBoundParameters
