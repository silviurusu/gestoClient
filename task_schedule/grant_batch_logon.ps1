# Da contului dat (-Account) dreptul "Log on as a batch job" (SeBatchLogonRight).
# Fara el, task-ul WinMentor_verify_running (LogonType = Password, ruleaza si fara utilizator
# logat) nu porneste deloc: contul nu e in Administrators, iar pe Windows dreptul il au
# implicit doar Administrators, Backup Operators si Performance Log Users.
# Se ruleaza dintr-un PowerShell ridicat (Run as administrator):
#     powershell -ExecutionPolicy Bypass -File "c:\Vectron\gestoClient\task_schedule\grant_batch_logon.ps1" -Account "mentorserver\mentor2"

param(
    [Parameter(Mandatory)][string]$Account   # ex. mentorserver\mentor2
)

$ErrorActionPreference = 'Stop'

$account = $Account
$right   = 'SeBatchLogonRight'
$sid     = ([Security.Principal.NTAccount]$account).Translate([Security.Principal.SecurityIdentifier]).Value

$work = Join-Path $env:TEMP 'grant_batch_logon'
New-Item -ItemType Directory -Force $work | Out-Null
$export = Join-Path $work 'export.inf'
$import = Join-Path $work 'import.inf'
$db     = Join-Path $work 'secedit.sdb'

secedit /export /cfg $export /areas USER_RIGHTS | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'secedit /export a esuat - scriptul trebuie rulat ca administrator.' }

$line = Get-Content $export | Where-Object { $_ -match "^$right\s*=" }
$current = if ($line) { ($line -split '=', 2)[1].Trim() } else { '' }

if ($current -split ',' | Where-Object { $_.Trim() -eq "*$sid" }) {
    Write-Host "$account are deja $right."
} else {
    $new = if ($current) { "$current,*$sid" } else { "*$sid" }
    @(
        '[Unicode]', 'Unicode=yes',
        '[Version]', 'signature="$CHICAGO$"', 'Revision=1',
        '[Privilege Rights]', "$right = $new"
    ) | Set-Content $import -Encoding Unicode

    secedit /configure /db $db /cfg $import /areas USER_RIGHTS | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "secedit /configure a esuat ($LASTEXITCODE)" }
    Write-Host "Am dat $right lui $account."
}

Remove-Item $work -Recurse -Force

# istoricul Task Scheduler: fara el, un task care nu porneste nu lasa nicio urma
wevtutil sl Microsoft-Windows-TaskScheduler/Operational /e:true

Start-ScheduledTask -TaskName 'WinMentor_verify_running'
Start-Sleep -Seconds 15
Get-ScheduledTask -TaskName 'WinMentor_verify_running' | Get-ScheduledTaskInfo |
    Select-Object LastRunTime, LastTaskResult, NextRunTime | Format-List
