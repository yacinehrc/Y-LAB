param([Parameter(Mandatory = $true)][ipaddress]$ServeurIP)
$ErrorActionPreference = 'Stop'

$moi = [Security.Principal.WindowsIdentity]::GetCurrent()
if (-not ([Security.Principal.WindowsPrincipal]$moi).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host 'Ouvre PowerShell en administrateur, puis relance le script.' -ForegroundColor Red
    exit 1
}
$exe = Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'
if (-not (Test-Path $exe)) { $exe = (Get-Command ollama.exe -ErrorAction SilentlyContinue).Source }
if (-not $exe) { Write-Host 'Ollama est introuvable. Installe-le puis relance le script.' -ForegroundColor Red; exit 1 }
$modeles = $env:OLLAMA_MODELS
if (-not $modeles) { $modeles = Join-Path $env:USERPROFILE '.ollama\models' }

Write-Host '1. Allumage par le reseau'
$carte = @(Get-NetAdapter -Physical | Where-Object { $_.Status -eq 'Up' -and $_.MediaType -eq '802.3' })[0]
if (-not $carte) { Write-Host 'Aucune carte Ethernet branchee : il faut le cable.' -ForegroundColor Red; exit 1 }
try {
    Set-NetAdapterPowerManagement -Name $carte.Name -WakeOnMagicPacket Enabled -NoRestart
    Set-NetAdapterPowerManagement -Name $carte.Name -WakeOnPattern Disabled -NoRestart
} catch {
    Write-Host "   A regler dans le Gestionnaire de peripheriques : $($_.Exception.Message)" -ForegroundColor Yellow
}
if (Get-NetAdapterAdvancedProperty -Name $carte.Name -RegistryKeyword 'S5WakeOnLan' -ErrorAction SilentlyContinue) {
    Set-NetAdapterAdvancedProperty -Name $carte.Name -RegistryKeyword 'S5WakeOnLan' -RegistryValue 1 -NoRestart
}
powercfg /deviceenablewake "$($carte.InterfaceDescription)"
Set-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power' -Name HiberbootEnabled -Value 0 -Type DWord

Write-Host '2. Ollama accessible depuis le serveur seulement'
Get-NetFirewallRule -Name 'YLAB-Ollama' -ErrorAction SilentlyContinue | Remove-NetFirewallRule
New-NetFirewallRule -Name 'YLAB-Ollama' -DisplayName 'Y-LAB : Ollama depuis le serveur' -Direction Inbound `
    -Action Allow -Protocol TCP -LocalPort 11434 -RemoteAddress $ServeurIP.ToString() | Out-Null

Write-Host '3. Demarrage et extinction automatiques'
$dossier = Join-Path $env:ProgramFiles 'Y-LAB'
New-Item -ItemType Directory -Path $dossier -Force | Out-Null
Copy-Item (Join-Path $PSScriptRoot 'lancer-ollama.ps1'), (Join-Path $PSScriptRoot 'gardien.ps1'), (Join-Path $PSScriptRoot 'presence.ps1') $dossier -Force
New-Item -ItemType Directory -Path (Join-Path $env:ProgramData 'Y-LAB') -Force | Out-Null
$raccourci = Join-Path ([Environment]::GetFolderPath('Startup')) 'Ollama.lnk'
if (Test-Path $raccourci) { Move-Item $raccourci (Join-Path $dossier 'Ollama.lnk') -Force }

$ps = '-NoProfile -ExecutionPolicy Bypass -File'
$reglages = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -AllowStartIfOnBatteries `
    -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
$demarrage = New-ScheduledTaskTrigger -AtStartup
Get-ScheduledTask -TaskName 'Y-LAB*' -ErrorAction SilentlyContinue | Stop-ScheduledTask
Get-ScheduledTask -TaskName 'Y-LAB*' -ErrorAction SilentlyContinue | Unregister-ScheduledTask -Confirm:$false
$a1 = New-ScheduledTaskAction -Execute 'powershell.exe' `
    -Argument "$ps `"$dossier\lancer-ollama.ps1`" -Exe `"$exe`" -Modeles `"$modeles`""
$compte = New-ScheduledTaskPrincipal -UserId $moi.Name -LogonType S4U -RunLevel Limited
Register-ScheduledTask -TaskName 'Y-LAB Ollama' -Action $a1 -Trigger $demarrage -Settings $reglages -Principal $compte | Out-Null
$a2 = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "$ps `"$dossier\gardien.ps1`" -ServeurIP $ServeurIP"
Register-ScheduledTask -TaskName 'Y-LAB Gardien' -Action $a2 -Trigger $demarrage -Settings $reglages -User 'SYSTEM' -RunLevel Highest | Out-Null
$a3 = New-ScheduledTaskAction -Execute 'conhost.exe' -Argument "--headless powershell.exe $ps `"$dossier\presence.ps1`""
$interactif = New-ScheduledTaskPrincipal -UserId $moi.Name -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName 'Y-LAB Presence' -Action $a3 -Trigger (New-ScheduledTaskTrigger -AtLogOn -User $moi.Name) `
    -Settings $reglages -Principal $interactif | Out-Null

Get-Process -Name 'ollama app', 'ollama' -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 2
Start-ScheduledTask -TaskName 'Y-LAB Ollama'
Start-ScheduledTask -TaskName 'Y-LAB Gardien'
Start-ScheduledTask -TaskName 'Y-LAB Presence'
$ok = $false
foreach ($i in 1..15) {
    Start-Sleep -Seconds 2
    try { Invoke-RestMethod 'http://127.0.0.1:11434/api/version' -TimeoutSec 2 | Out-Null; $ok = $true; break } catch { }
}

$ip = (Get-NetIPAddress -InterfaceIndex $carte.ifIndex -AddressFamily IPv4).IPAddress | Select-Object -First 1
Write-Host ''
if ($ok) { Write-Host 'Ollama repond.' -ForegroundColor Green }
else { Write-Host 'Ollama ne repond pas : envoie une capture de cette fenetre.' -ForegroundColor Red }
Write-Host 'A noter pour le serveur :' -ForegroundColor Green
Write-Host "   IP du PC  : $ip"
Write-Host "   MAC du PC : $($carte.MacAddress)"
