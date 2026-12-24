Get-ScheduledTask -TaskName 'Y-LAB*' -ErrorAction SilentlyContinue | Stop-ScheduledTask
Get-ScheduledTask -TaskName 'Y-LAB*' -ErrorAction SilentlyContinue | Unregister-ScheduledTask -Confirm:$false
Get-NetFirewallRule -Name 'YLAB-Ollama' -ErrorAction SilentlyContinue | Remove-NetFirewallRule
Set-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power' -Name HiberbootEnabled -Value 1 -Type DWord
$dossier = Join-Path $env:ProgramFiles 'Y-LAB'
$sauve = Join-Path $dossier 'Ollama.lnk'
if (Test-Path $sauve) { Move-Item $sauve ([Environment]::GetFolderPath('Startup')) -Force }
Remove-Item $dossier -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item (Join-Path $env:ProgramData 'Y-LAB') -Recurse -Force -ErrorAction SilentlyContinue
Get-Process -Name 'ollama' -ErrorAction SilentlyContinue | Stop-Process -Force
Write-Host 'Reglages annules. Relance Ollama depuis le menu Demarrer.'
