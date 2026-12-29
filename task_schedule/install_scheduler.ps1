# Instaleaza serviciul GestoScheduler si watchdog-ul WinMentor_verify_running.
# Se ruleaza dintr-un PowerShell ridicat (Run as administrator), de ex. pentru La Nadiniere:
#     powershell -ExecutionPolicy Bypass -File "c:\Vectron\gestoClient\task_schedule\install_scheduler.ps1" `
#         -Account "mentorserver\mentor2" `
#         -Python "C:\Users\mentor2\AppData\Local\Programs\Python\Python314\python.exe" `
#         -TaskXml "c:\Vectron\gestoClient\task_schedule\La Nadiniere\WinMentor_verify_running.xml"
# Parola contului se cere la prompt; nu se salveaza nicaieri.

param(
    [Parameter(Mandatory)][string]$Account,   # contul serviciului, ex. mentorserver\mentor2
    [Parameter(Mandatory)][string]$Python,    # python.exe in care e instalat apscheduler
    [Parameter(Mandatory)][string]$TaskXml,   # watchdog-ul clientului, din task_schedule\<client>\
    [string]$Nssm   = 'C:\nssm\nssm.exe',
    [string]$AppDir = (Split-Path $PSScriptRoot -Parent)
)

$ErrorActionPreference = 'Stop'

$nssm    = $Nssm
$python  = $Python
$appDir  = $AppDir
$account = $Account
$service = 'GestoScheduler'
$taskXml = $TaskXml

$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Ruleaza scriptul dintr-un PowerShell deschis cu Run as administrator.'
}

foreach ($path in @($nssm, $python, $taskXml, (Join-Path $appDir 'scheduler.py'))) {
    if (-not (Test-Path $path)) { throw "Lipseste: $path" }
}

$secure = Read-Host "Parola pentru $account" -AsSecureString
$password = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
    [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))

# --- serviciul ---
if (Get-Service $service -ErrorAction SilentlyContinue) {
    Write-Host "$service exista deja: il opresc si il reconfigurez."
    & $nssm stop $service | Out-Null
} else {
    & $nssm install $service $python (Join-Path $appDir 'scheduler.py')
    if ($LASTEXITCODE -ne 0) { throw "nssm install a esuat ($LASTEXITCODE)" }
}

& $nssm set $service Application $python
& $nssm set $service AppParameters "`"$(Join-Path $appDir 'scheduler.py')`""
& $nssm set $service AppDirectory $appDir
& $nssm set $service Start SERVICE_AUTO_START
& $nssm set $service AppExit Default Restart
& $nssm set $service AppStopMethodConsole 120000
& $nssm set $service AppKillProcessTree 0
# nssm acorda singur dreptul "Log on as a service" contului
& $nssm set $service ObjectName $account $password
if ($LASTEXITCODE -ne 0) { throw "nssm set ObjectName a esuat - parola gresita?" }

& $nssm start $service
Start-Sleep -Seconds 5
Write-Host "Status serviciu: $(& $nssm status $service)"

# --- watchdog-ul ---
schtasks /Create /TN 'WinMentor_verify_running' /XML $taskXml /RU $account /RP $password /F
if ($LASTEXITCODE -ne 0) { throw "Importul watchdog-ului a esuat ($LASTEXITCODE)" }

$password = $null

Write-Host ''
Write-Host '--- scheduler.log (ultimele linii) ---'
Get-Content (Join-Path $appDir 'scheduler.log') -Tail 10
Write-Host ''
Get-ScheduledTask -TaskName 'WinMentor_verify_running' | Get-ScheduledTaskInfo |
    Select-Object TaskName, NextRunTime, LastRunTime, LastTaskResult | Format-List
