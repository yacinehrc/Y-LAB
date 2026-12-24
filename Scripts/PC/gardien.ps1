param([string]$ServeurIP, [int]$MinutesMini = 10, [int]$MinutesCalme = 3)
$fichier = "$env:ProgramData\Y-LAB\presence.txt"
$journal = "$env:ProgramData\Y-LAB\gardien.log"
function Noter($texte) { "$(Get-Date -Format 'dd/MM HH:mm:ss') $texte" | Add-Content $journal }
if ((Test-Path $journal) -and (Get-Item $journal).Length -gt 200KB) { Remove-Item $journal }
Remove-Item $fichier -ErrorAction SilentlyContinue

Add-Type -Namespace YLab -Name Veille -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
$continu = [uint32]2147483648
$occupe = [uint32]2147483649

$depart = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
$reveille = $false
foreach ($i in 1..12) {
    try {
        $age = (Invoke-RestMethod -Uri "http://${ServeurIP}:11435/reveil" -TimeoutSec 5).age
        $ecoule = ((Get-Date) - $depart).TotalSeconds
        $reveille = ($null -ne $age) -and ($age -lt $ecoule + 180)
        break
    } catch { Start-Sleep -Seconds 10 }
}
Noter $(if ($reveille) { 'Demarrage demande par le serveur' } else { 'Demarrage normal : pas d''extinction automatique' })

$dernier = Get-Date
$ancien = ''
while ($true) {
    $charge = $false
    try {
        $r = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/ps' -TimeoutSec 5
        $charge = @($r.models | Where-Object { $_ }).Count -gt 0
    } catch { }

    $present = $false
    if (@(Get-Process -Name explorer -ErrorAction SilentlyContinue).Count -gt 0) {
        $present = $true
        $f = Get-Item $fichier -ErrorAction SilentlyContinue
        if ($f -and ((Get-Date) - $f.LastWriteTime).TotalSeconds -lt 60) {
            $present = "$(Get-Content $fichier -ErrorAction SilentlyContinue)".Trim() -ne 'libre'
        }
    }
    if ($charge -or $present) { $dernier = Get-Date }
    $etat = "modele charge : $charge, PC utilise : $present"
    if ($etat -ne $ancien) { Noter $etat; $ancien = $etat }

    $seul = $reveille -and -not $present
    [YLab.Veille]::SetThreadExecutionState($(if ($charge -or $seul) { $occupe } else { $continu })) | Out-Null

    $allume = ((Get-Date) - $depart).TotalMinutes
    $calme = ((Get-Date) - $dernier).TotalMinutes
    if ($seul -and $allume -ge $MinutesMini -and $calme -ge $MinutesCalme) {
        Noter 'Extinction'
        shutdown.exe /s /f /t 0
        Start-Sleep -Seconds 120
    }
    Start-Sleep -Seconds 10
}
