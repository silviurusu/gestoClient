# Da contului serviciului GestoScheduler dreptul sa porneasca DocImpServer.exe prin DCOM.
#
# DocImpServer e inregistrat fara AppID, deci cade pe permisiunile DCOM implicite ale masinii:
# Administrators, INTERACTIVE, SYSTEM. Serviciul ruleaza ca mentor2, care nu e admin, iar
# dintr-un logon de serviciu nu are nici INTERACTIVE: Dispatch() primeste E_ACCESSDENIED.
#
# Scriptul creeaza AppID-ul si ii pune LaunchPermission: cele trei grupuri implicite raman
# (pornirea manuala din sesiunea utilizatorului merge ca inainte), plus contul serviciului.
#
# Din PowerShell ridicat:
#     powershell -ExecutionPolicy Bypass -File "c:\Vectron\gestoClient\task_schedule\register_docimpserver_dcom.ps1" -Account "mentorserver\mentor2"
#
# Anulare: sterge HKLM\SOFTWARE\Classes\AppID\{9FCBA6AD-F7A3-440D-BDD1-E7CC6C427282},
# HKLM\SOFTWARE\Classes\AppID\DocImpServer.exe si valoarea AppID de pe CLSID.

param(
    [Parameter(Mandatory)][string]$Account   # ex. mentorserver\mentor2
)

$ErrorActionPreference = "Stop"

$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Ruleaza scriptul dintr-un PowerShell ridicat (Run as administrator)."
}

$clsid = "{9FCBA6AD-F7A3-440D-BDD1-E7CC6C427282}"
$exe = "DocImpServer.exe"

# serverul e pe 32 de biti, deci CLSID-ul sta in vederea WOW6432Node; cheia AppID e comuna
$clsidKey = "HKLM:\SOFTWARE\Classes\WOW6432Node\CLSID\$clsid"
$appIdKey = "HKLM:\SOFTWARE\Classes\AppID\$clsid"
$exeKey = "HKLM:\SOFTWARE\Classes\AppID\$exe"

if (-not (Test-Path $clsidKey)) {
    throw "Nu gasesc $clsidKey. Inregistreaza intai serverul: <folder WinMentor>\1DOCIMPSERVER\DocImpServer.exe /regserver"
}

$sid = (New-Object Security.Principal.NTAccount($Account)).Translate([Security.Principal.SecurityIdentifier]).Value

# COM_RIGHTS: CC = EXECUTE, DC = EXECUTE_LOCAL, LC = EXECUTE_REMOTE, SW = ACTIVATE_LOCAL,
# RP = ACTIVATE_REMOTE; contul serviciului primeste doar lansare si activare locala
$sddl = "O:BAG:BAD:" +
        "(A;;CCDCLCSWRP;;;BA)" +
        "(A;;CCDCLCSWRP;;;IU)" +
        "(A;;CCDCLCSWRP;;;SY)" +
        "(A;;CCDCSW;;;$sid)"

$sd = New-Object Security.AccessControl.RawSecurityDescriptor($sddl)
$bytes = New-Object byte[] $sd.BinaryLength
$sd.GetBinaryForm($bytes, 0)

New-Item -Path $appIdKey -Force | Out-Null
Set-ItemProperty -Path $appIdKey -Name "(default)" -Value "DocImpServer"
Set-ItemProperty -Path $appIdKey -Name "LaunchPermission" -Value $bytes -Type Binary

New-Item -Path $exeKey -Force | Out-Null
Set-ItemProperty -Path $exeKey -Name "AppID" -Value $clsid

Set-ItemProperty -Path $clsidKey -Name "AppID" -Value $clsid

Write-Host "AppID $clsid creat; $Account ($sid) poate lansa DocImpServer local."
Write-Host "Nu e nevoie de restart: urmatoarea rulare a serviciului foloseste permisiunea noua."
