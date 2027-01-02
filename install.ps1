param([switch]$Uninstall)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$icmHome = Join-Path $env:USERPROFILE '.icm'
$bin = Join-Path $icmHome 'bin'
$line = 'Remove-Item Alias:icm -Force -ErrorAction SilentlyContinue  # added by ICM'
$profilePath = $PROFILE.CurrentUserAllHosts

function Set-UserPath([bool]$Add) {
    # Edit the registry value directly: setx would truncate a long PATH.
    $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $true)
    $old = [string]$key.GetValue('Path', '', 'DoNotExpandEnvironmentNames')
    $parts = @($old -split ';' | Where-Object { $_ -and $_ -ne $bin })
    if ($Add) { $parts += $bin }
    $key.SetValue('Path', ($parts -join ';'), 'ExpandString')
    $key.Close()
    # Tell Windows that the environment changed.
    [Environment]::SetEnvironmentVariable('ICM_REFRESH', '1', 'User')
    [Environment]::SetEnvironmentVariable('ICM_REFRESH', $null, 'User')
}

if ($Uninstall) {
    Set-UserPath $false
    if (Test-Path "$bin\icm.cmd") { Remove-Item "$bin\icm.cmd" }
    if (Test-Path $profilePath) {
        $kept = @(Get-Content $profilePath | Where-Object { $_ -notlike '*# added by ICM' })
        Set-Content $profilePath $kept
    }
    Write-Host "Command removed. Memory is kept in $icmHome"
    exit 0
}

if (-not (Test-Path "$root\.venv\Scripts\python.exe")) {
    python -m venv "$root\.venv"
    if ($LASTEXITCODE -ne 0) { throw 'Cannot create the environment. Is Python on PATH?' }
}
& "$root\.venv\Scripts\python.exe" -m pip install -e "$root[tokens]"
if ($LASTEXITCODE -ne 0) { throw 'Installation failed.' }

New-Item -ItemType Directory -Force $bin | Out-Null
$old = Join-Path (Split-Path $root -Parent) 'icm-v030'
if ((Test-Path "$old\data\icm.sqlite3") -and -not (Test-Path "$icmHome\icm.sqlite3")) {
    if ((Read-Host "Copy memory and settings from $old ? [y/N]") -match '^(y|yes)$') {
        & "$root\.venv\Scripts\icm.exe" init --from $old
    }
}
if (-not (Test-Path "$icmHome\.env")) { Copy-Item "$root\.env.example" "$icmHome\.env" }

Set-Content -Path "$bin\icm.cmd" -Value "@`"$root\.venv\Scripts\icm.exe`" %*" -Encoding OEM
Set-UserPath $true

Write-Host ''
Write-Host 'In PowerShell "icm" is a built-in alias of Invoke-Command.'
if ((Read-Host 'Remove that alias in your PowerShell profile, so that icm starts ICM? [y/N]') -match '^(y|yes)$') {
    New-Item -ItemType Directory -Force (Split-Path $profilePath -Parent) | Out-Null
    if (-not (Test-Path $profilePath) -or -not (Select-String -Path $profilePath -SimpleMatch $line -Quiet)) {
        Add-Content -Path $profilePath -Value "`r`n$line"
    }
    $policy = Get-ExecutionPolicy -Scope CurrentUser
    if ($policy -eq 'Undefined') { $policy = Get-ExecutionPolicy -Scope LocalMachine }
    if ('Undefined', 'Restricted', 'AllSigned' -contains $policy) {
        Write-Host 'PowerShell does not run profile scripts now.'
        if ((Read-Host 'Allow local scripts for your user (RemoteSigned)? [y/N]') -match '^(y|yes)$') {
            try { Set-ExecutionPolicy RemoteSigned -Scope CurrentUser -Force } catch { Write-Host $_.Exception.Message }
        }
    }
}
Write-Host ''
Write-Host 'Done. Open a NEW terminal window and type: icm doctor'
