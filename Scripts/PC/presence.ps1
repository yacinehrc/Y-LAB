param([string]$Fichier = "$env:ProgramData\Y-LAB\presence.txt")
Add-Type @"
using System;
using System.Runtime.InteropServices;
public static class YLabSaisie {
    [StructLayout(LayoutKind.Sequential)] struct Info { public uint cbSize; public uint dwTime; }
    [DllImport("user32.dll")] static extern bool GetLastInputInfo(ref Info i);
    public static uint Derniere() {
        Info i = new Info(); i.cbSize = (uint)Marshal.SizeOf(typeof(Info));
        return GetLastInputInfo(ref i) ? i.dwTime : 0;
    }
}
"@
$fin = (Get-Date).AddSeconds(60)
$reference = [YLabSaisie]::Derniere()
$utilise = $false
while ($true) {
    $actuel = [YLabSaisie]::Derniere()
    if ((Get-Date) -lt $fin) { $reference = $actuel }
    elseif ($actuel -ne $reference) { $utilise = $true }
    try { Set-Content -Path $Fichier -Value $(if ($utilise) { 'utilise' } else { 'libre' }) -ErrorAction Stop } catch { }
    Start-Sleep -Seconds 10
}
