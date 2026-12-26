param([string]$Server, [string]$Token, [switch]$Print)
$ErrorActionPreference = 'SilentlyContinue'
$ProgressPreference = 'SilentlyContinue'

$os = Get-CimInstance Win32_OperatingSystem
$cs = Get-CimInstance Win32_ComputerSystem
$cpuInfo = Get-CimInstance Win32_Processor | Select-Object -First 1
$product = "$($cs.Model)".Trim()
if ($product -match 'To be filled|System Product|Default string|^MS-' -or -not $product) { $product = '' }
$smart = @("$env:ProgramFiles\smartmontools\bin\smartctl.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
$script:pc = $null
$lib = Join-Path $PSScriptRoot 'lib\LibreHardwareMonitorLib.dll'
if (Test-Path $lib) {
  try {
    Add-Type -TypeDefinition @'
using System; using System.IO; using System.Reflection;
public static class YlabResolver {
  static string dir;
  public static void Init(string d) { dir = d; AppDomain.CurrentDomain.AssemblyResolve += Find; }
  static Assembly Find(object s, ResolveEventArgs a) {
    string p = Path.Combine(dir, new AssemblyName(a.Name).Name + ".dll");
    return File.Exists(p) ? Assembly.LoadFrom(p) : null;
  }
}
'@ -ErrorAction Stop
    [YlabResolver]::Init((Split-Path $lib))
    Add-Type -Path $lib -ErrorAction Stop
    $script:pc = New-Object LibreHardwareMonitor.Hardware.Computer
    $script:pc.IsCpuEnabled = $true; $script:pc.IsMotherboardEnabled = $true; $script:pc.IsMemoryEnabled = $true
    $script:pc.IsGpuEnabled = -not (Get-Command nvidia-smi.exe)
    $script:pc.Open()
  } catch { $script:pc = $null; "$(Get-Date) capteurs : $_" | Out-File (Join-Path $PSScriptRoot 'erreur.txt') }
}
# ---- Sauvegarde vers le DAS. En C# : bien plus rapide que PowerShell, et compatible avec PowerShell 5.1
Add-Type -IgnoreWarnings -TypeDefinition @'
using System; using System.Collections.Generic; using System.IO; using System.Net; using System.Text;
using System.Runtime.InteropServices; using System.Threading;
public static class YlabBackup {
  [DllImport("kernel32.dll")] static extern uint SetThreadExecutionState(uint f);
  static readonly DateTime Epoch = new DateTime(1970, 1, 1, 0, 0, 0, DateTimeKind.Utc);
  static readonly object Gate = new object();
  static readonly List<string[]> Results = new List<string[]>();
  public static bool Running;
  static bool Win { get { return Path.DirectorySeparatorChar == '\\'; } }

  public static string[][] Done() { lock (Gate) { return Results.ToArray(); } }
  public static void Forget(int n) { lock (Gate) { Results.RemoveRange(0, Math.Min(n, Results.Count)); } }

  // folders : dossier reel, nom dans la sauvegarde, dossier reel, nom...
  public static void Start(string id, string url, string[] folders, string[] warn) {
    Running = true;
    Thread t = new Thread(delegate() {
      string ok = "1", msg;
      try { msg = Run(url, folders, new List<string>(warn)); }
      catch (Exception e) { ok = "0"; msg = e.Message; }
      lock (Gate) { Results.Add(new string[] { id, ok, msg }); }
      Running = false;
    });
    t.IsBackground = true; t.Priority = ThreadPriority.BelowNormal; t.Start();
  }

  // Chemins de plus de 260 caracteres, si ce Windows les accepte
  static readonly bool LongOk = TestLong();
  static bool TestLong() { try { return Win && new DirectoryInfo("\\\\?\\" + Path.GetPathRoot(Environment.SystemDirectory)).GetFileSystemInfos().Length > 0; } catch (Exception) { return false; } }
  static string Long(string p) { return LongOk && !p.StartsWith("\\\\") ? "\\\\?\\" + p : p; }

  static string Run(string url, string[] folders, List<string> warn) {
    if (Win) SetThreadExecutionState(0x80000001);          // pas de mise en veille pendant la copie
    try {
      List<string> files = new List<string>(); StringBuilder list = new StringBuilder(); int cloud = 0;
      for (int k = 0; k + 1 < folders.Length; k += 2) {
        string root = folders[k], name = folders[k + 1];
        if (!Directory.Exists(Long(root))) { warn.Add("dossier absent : " + root); continue; }
        Stack<KeyValuePair<DirectoryInfo, string>> todo = new Stack<KeyValuePair<DirectoryInfo, string>>();
        todo.Push(new KeyValuePair<DirectoryInfo, string>(new DirectoryInfo(Long(root)), name));
        while (todo.Count > 0) {
          KeyValuePair<DirectoryInfo, string> cur = todo.Pop();
          FileSystemInfo[] items;
          try { items = cur.Key.GetFileSystemInfos(); }
          catch (Exception) { warn.Add("illisible : " + cur.Value); continue; }
          foreach (FileSystemInfo i in items) {
            string rel = cur.Value + "/" + i.Name; int a = (int)i.Attributes;
            DirectoryInfo d = i as DirectoryInfo;
            if (d != null) {
              // Jonctions et liens ignores. Les dossiers OneDrive (0x400000 et suivants) sont de vrais dossiers.
              if ((a & 0x400) != 0 && (a & 0x580000) == 0 && !Cloud(d)) continue;
              todo.Push(new KeyValuePair<DirectoryInfo, string>(d, rel)); continue;
            }
            if ((a & 0x441000) != 0) { cloud++; continue; }     // fichier present seulement dans le nuage
            if (i.Name == "desktop.ini" || i.Name == "Thumbs.db") continue;
            FileInfo f = (FileInfo)i;
            try {
              long t = (long)Math.Floor((f.LastWriteTimeUtc - Epoch).TotalSeconds);
              list.Append(f.Length).Append('\t').Append(t).Append('\t').Append(rel).Append('\n'); files.Add(f.FullName);
            } catch (Exception) { }
          }
        }
      }
      if (cloud > 0) warn.Add(cloud + " fichier(s) seulement dans le nuage (OneDrive)");
      string need = Post(url + "/liste", new MemoryStream(Encoding.UTF8.GetBytes(list.ToString())), 1);
      int sent = 0;
      foreach (string n in need.Split(new char[] { '\n' }, StringSplitOptions.RemoveEmptyEntries)) {
        FileStream s;
        try { s = new FileStream(files[int.Parse(n)], FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete, 1 << 16, FileOptions.SequentialScan); }
        catch (Exception) { continue; }                      // ouvert par une appli : le serveur le note
        using (s) { try { Post(url + "/f/" + n, s, 4); sent++; } catch (IOException) { } }
      }
      StringBuilder j = new StringBuilder("{\"warn\":[");
      for (int w = 0; w < warn.Count && w < 100; w++) j.Append(w > 0 ? "," : "").Append(Quote(warn[w]));
      Post(url + "/fin", new MemoryStream(Encoding.UTF8.GetBytes(j + "]}")), 4);
      return files.Count + " fichiers vus, " + sent + " envoyes";
    } finally { if (Win) SetThreadExecutionState(0x80000000); }
  }

  static bool Cloud(DirectoryInfo d) {
    try { return d.FullName.IndexOf("OneDrive", StringComparison.OrdinalIgnoreCase) >= 0; } catch (Exception) { return false; }
  }

  static string Quote(string s) {
    StringBuilder b = new StringBuilder("\"");
    foreach (char c in s) { if (c == '"' || c == '\\') b.Append('\\').Append(c); else if (c < 32 || c > 126) b.Append("\\u").Append(((int)c).ToString("x4")); else b.Append(c); }
    return b.Append('"').ToString();
  }

  static string Post(string url, Stream body, int tries) {
    for (int k = 1; ; k++) {
      body.Position = 0; long left = body.Length;
      HttpWebRequest q = (HttpWebRequest)WebRequest.Create(url);
      q.Method = "POST"; q.Proxy = null; q.ContentLength = left; q.AllowWriteStreamBuffering = false; q.AllowAutoRedirect = false;
      q.Timeout = 1800000; q.ReadWriteTimeout = 600000; q.ServicePoint.Expect100Continue = false; q.ServicePoint.UseNagleAlgorithm = false;
      try {
        using (Stream o = q.GetRequestStream()) {
          byte[] b = new byte[1 << 18];
          while (left > 0) {
            int n = body.Read(b, 0, (int)Math.Min(left, b.Length));
            if (n <= 0) { Array.Clear(b, 0, b.Length); n = (int)Math.Min(left, b.Length); }   // fichier raccourci entre-temps
            o.Write(b, 0, n); left -= n;
          }
        }
        using (WebResponse a = q.GetResponse()) using (StreamReader t = new StreamReader(a.GetResponseStream(), Encoding.UTF8)) return t.ReadToEnd();
      } catch (WebException e) {
        HttpWebResponse x = e.Response as HttpWebResponse;
        if (x != null) { using (StreamReader t = new StreamReader(x.GetResponseStream())) throw new Exception("refuse par le serveur : " + t.ReadToEnd()); }
        if (k >= tries) throw new Exception("liaison avec le serveur perdue");
      }
      Thread.Sleep(5000 * k);
    }
  }
}
'@
$folderKeys = @{ documents = 'Personal'; desktop = 'Desktop'; pictures = 'My Pictures'; videos = 'My Video'; downloads = '{374DE290-123F-4565-9164-39C4925E467B}' }

function Get-Sources($folders) {
  # Dossiers de chaque compte, meme deplaces dans OneDrive ou sur un autre disque, et meme sans session ouverte
  $out = @(); $people = @(Get-CimInstance Win32_UserProfile | Where-Object { -not $_.Special -and $_.LocalPath -and (Test-Path (Join-Path $_.LocalPath 'NTUSER.DAT')) })
  foreach ($u in $people) {
    $hive = $u.SID; $mine = $false
    if (-not (Test-Path "Registry::HKEY_USERS\$hive")) { $hive = 'YLAB_' + $u.SID; & reg.exe load "HKU\$hive" (Join-Path $u.LocalPath 'NTUSER.DAT') 2>&1 | Out-Null; $mine = $true }
    $key = [Microsoft.Win32.Registry]::Users.OpenSubKey("$hive\Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders")
    foreach ($f in $folders) {
      if (-not $f.key -or -not $folderKeys[$f.key]) { continue }
      $v = $null; if ($key) { $v = $key.GetValue($folderKeys[$f.key], $null, 'DoNotExpandEnvironmentNames') }
      if (-not $v) { $v = '%USERPROFILE%\' + @{ documents = 'Documents'; desktop = 'Desktop'; pictures = 'Pictures'; videos = 'Videos'; downloads = 'Downloads' }[$f.key] }
      $path = [Environment]::ExpandEnvironmentVariables(($v -ireplace '%USERPROFILE%', $u.LocalPath.Replace('$', '$$')))
      $as = $f.as; if ($people.Count -gt 1) { $as = (Split-Path $u.LocalPath -Leaf) + '/' + $f.as }
      $out += $path, $as
    }
    if ($key) { $key.Close() }
    if ($mine) { [GC]::Collect(); [GC]::WaitForPendingFinalizers(); & reg.exe unload "HKU\$hive" 2>&1 | Out-Null }
  }
  foreach ($f in $folders) { if ($f.path -match '^[A-Za-z]:\\') { $out += [string]$f.path, [string]$f.as } }
  $out
}

function Invoke-Task($t) {
  # Seul ordre accepte ici : la sauvegarde
  if ($t.do -cne 'backup' -or "$($t.session)" -notmatch '^[0-9a-f]{32}$') { return }
  if ([YlabBackup]::Running) { return }
  $url = 'http://' + ([Uri]$Server).Host + ':' + [int]$t.port + '/s/' + $t.session
  $src = @(Get-Sources $t.folders)
  [YlabBackup]::Start([string]$t.id, $url, [string[]]$src, [string[]]@())
}

$script:slow = $null; $script:slowAt = [DateTime]::MinValue
$script:net = $null; $script:netAt = $null

function Get-Slow {
  if (((Get-Date) - $script:slowAt).TotalSeconds -gt 300) {
    $script:slowAt = Get-Date
    $script:slow = @(Get-PhysicalDisk | ForEach-Object {
      $t = ($_ | Get-StorageReliabilityCounter).Temperature
      $sleep = $false
      if (-not ($t -gt 0 -and $t -lt 130) -and $smart) {
        foreach ($type in 'auto', 'sat', 'sat,12', 'usbjmicron') {
          $j = (& $smart -n standby -A -j -d $type "/dev/pd$($_.DeviceId)") -join "`n"
          if ($j -match 'in standby mode') { $sleep = $true; break }
          $t = ($j | ConvertFrom-Json).temperature.current
          if ($t -gt 0) { break }
        }
      }
      $rel = $_ | Get-StorageReliabilityCounter
      $h = @{ ok = ("$($_.HealthStatus)" -eq 'Healthy'); hours = $rel.PowerOnHours; wear = $rel.Wear; media = $rel.ReadErrorsUncorrected }
      if ($smart -and -not $sleep -and "$($_.MediaType)" -ne 'SCM') {
        foreach ($type in 'auto', 'sat') {
          $j = (& $smart -n standby -H -A -j -d $type "/dev/pd$($_.DeviceId)") -join "`n" | ConvertFrom-Json
          if ($j.ata_smart_attributes.table) {
            foreach ($x in $j.ata_smart_attributes.table) { switch ($x.id) { 5 { $h.realloc = $x.raw.value } 197 { $h.pending = $x.raw.value } 198 { $h.bad = $x.raw.value } } }
            if ($j.smart_status.passed -eq $false) { $h.ok = $false }; $h.hours = $j.power_on_time.hours; break
          }
        }
      }
      $kind = "$($_.MediaType)"; if ("$($_.BusType)" -eq 'NVMe') { $kind = 'NVMe' }
      if ($kind -eq 'Unspecified') { $kind = '' }
      @{ dev = "$($_.DeviceId)"; model = "$($_.FriendlyName)"; size = [double]$_.Size; kind = $kind
         usb = ("$($_.BusType)" -eq 'USB'); sleep = $sleep; health = $h; c = $(if ($t -gt 0 -and $t -lt 130) { [double]$t } else { $null }) }
    })
  }
  $script:slow
}

function Get-Gpu {
  $exe = (Get-Command nvidia-smi.exe).Source
  if (-not $exe) { return }
  & $exe '--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw' '--format=csv,noheader,nounits' | ForEach-Object {
    $f = $_ -split ',' | ForEach-Object { $_.Trim() }
    if ($f.Count -eq 6) {
      $v = $f[1..5] | ForEach-Object { if ($_ -match '^[\d.]+$') { [double]::Parse($_, [Globalization.CultureInfo]::InvariantCulture) } else { 0 } }
      @{ name = $f[0]; pct = $v[0]; mem_used = $v[1] * 1MB; mem_total = $v[2] * 1MB; c = $v[3]; watts = $v[4] }
    }
  }
}

function Read-LhmNode($node, $hardware, $parent) {
  $isTemp = ($node.Type -eq 'Temperature') -or ("$($node.SensorId)" -match '/temperature/')
  if ($isTemp -and "$($node.Value)" -match '(-?\d+([.,]\d+)?)') {
    $c = [double]::Parse($Matches[1].Replace(',', '.'), [Globalization.CultureInfo]::InvariantCulture)
    if ($c -gt 0 -and $c -lt 130) { @{ comp = $hardware; name = "$($node.Text)"; c = [math]::Round($c, 1); disk = '' } }
  }
  foreach ($k in $node.Children) { Read-LhmNode $k $parent "$($node.Text)" }
}

function Read-Hardware($h, $out) {
  $h.Update()
  $comp = switch -regex ("$($h.HardwareType)") { '^Cpu' { 'Processeur' } '^Memory' { 'RAM' } '^Gpu' { 'Carte graphique' } default { 'Carte mere' } }
  if ($comp -eq 'Carte mere') { $comp = 'Carte m' + [char]0xE8 + 're' }
  foreach ($s in $h.Sensors) {
    if ($null -eq $s.Value) { continue }
    $v = [double]$s.Value; $n = "$($s.Name)"
    switch ("$($s.SensorType)") {
      'Temperature' { if ($v -gt 5 -and $v -lt 125 -and $n -notmatch 'Distance|Limit|Resolution|Average|Critical') {
          [void]$out.temps.Add(@{ comp = $comp; name = $n; c = [math]::Round($v, 1); disk = '' }) } }
      'Fan' { if ($v -gt 0) { [void]$out.fans.Add(@{ name = $n; rpm = [math]::Round($v) }) } }
      'Power' { if ($comp -eq 'Processeur' -and $n -match '^(CPU )?Package$') { $out.watts = [math]::Round($v, 1) } }
    }
  }
  foreach ($k in $h.SubHardware) { Read-Hardware $k $out }
}

function Get-Sensors {
  $out = @{ temps = New-Object Collections.ArrayList; fans = New-Object Collections.ArrayList; watts = $null }
  if ($script:pc) { foreach ($h in $script:pc.Hardware) { try { Read-Hardware $h $out } catch { } } }
  $out
}

function Get-LhmTemps {
  $d = Invoke-RestMethod 'http://127.0.0.1:8085/data.json' -TimeoutSec 2
  if ($d) { Read-LhmNode $d '' '' }
}

function Get-Sample {
  $os = Get-CimInstance Win32_OperatingSystem
  $perf = @(Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor)
  $total = ($perf | Where-Object Name -eq '_Total').PercentProcessorTime
  $cores = @($perf | Where-Object Name -ne '_Total' | Sort-Object { [int]$_.Name } | ForEach-Object { [double]$_.PercentProcessorTime })
  $route = Get-NetRoute -DestinationPrefix '0.0.0.0/0' | Sort-Object { $_.RouteMetric + $_.InterfaceMetric } | Select-Object -First 1
  $main = Get-NetAdapter -InterfaceIndex $route.InterfaceIndex
  $others = @(Get-NetAdapter -Physical | Where-Object { $_.MacAddress -and $_.PhysicalMediaType -eq '802.3' })
  $macs = @(@($main.MacAddress) + @($others.MacAddress) | Where-Object { $_ } | Select-Object -Unique)
  $ip = (Get-NetIPAddress -InterfaceIndex $route.InterfaceIndex -AddressFamily IPv4 | Select-Object -First 1).IPAddress
  $st = $main | Get-NetAdapterStatistics; $now = Get-Date; $rx = 0; $tx = 0
  if ($script:net -and $st) {
    $dt = [math]::Max(($now - $script:netAt).TotalSeconds, 0.1)
    $rx = [math]::Max(0, ($st.ReceivedBytes - $script:net.ReceivedBytes) / $dt)
    $tx = [math]::Max(0, ($st.SentBytes - $script:net.SentBytes) / $dt)
  }
  $script:net = $st; $script:netAt = $now
  $gpu = @(Get-Gpu); $disks = @(Get-Slow); $sens = Get-Sensors; $lhm = @()
  if (-not $sens.temps.Count) { $lhm = @(Get-LhmTemps) }
  $temps = @($sens.temps) + $lhm
  if (-not $lhm.Count) {
    $temps += @($gpu | Where-Object { $_.c } | ForEach-Object { @{ comp = 'Carte graphique'; name = $_.name; c = $_.c; disk = '' } })
    $temps += @($disks | Where-Object { $_.c } | ForEach-Object { @{ comp = 'Disque'; name = $_.model; c = $_.c; disk = $_.dev } })
  }
  $fs = @(Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' | Where-Object Size | ForEach-Object {
    @{ mount = $_.DeviceID; label = "$($_.VolumeName)"; fs = $_.FileSystem; total = [double]$_.Size; used = [double]($_.Size - $_.FreeSpace) } })
  $up = ((Get-Date) - $os.LastBootUpTime).TotalSeconds
  @{ agent = 'windows'; power = 1; caps = 2; session = [bool](Get-Process explorer); done = @([YlabBackup]::Done() | ForEach-Object { @{ id = $_[0]; ok = ($_[1] -eq '1'); msg = $_[2] } }); host = $env:COMPUTERNAME; os = $os.Caption; kernel = $os.Version; product = $product
     macs = $macs; ip = $ip; uptime = $up; lhm = [bool]@($temps | Where-Object { $_.comp -notin "Carte graphique", "Disque" }).Count
     cpu = @{ model = ($cpuInfo.Name -replace '\((R|TM)\)|CPU|@.*', '').Trim(); pct = [double]$total; cores = $cores; load = @() }
     mem = @{ total = [double]$os.TotalVisibleMemorySize * 1024; used = [double]($os.TotalVisibleMemorySize - $os.FreePhysicalMemory) * 1024 }
     temps = $temps; fans = @($sens.fans); disks = $disks; fs = $fs; gpu = $gpu; watts = $sens.watts; containers = @()
     net = @{ iface = "$($main.Name)"; mbps = [math]::Round($main.ReceiveLinkSpeed / 1e6); rx = $rx; tx = $tx } }
}

if ($Print) { Get-Sample | Out-Null; Start-Sleep 1; Get-Sample | ConvertTo-Json -Depth 5; return }
[Net.WebRequest]::DefaultWebProxy = $null
$wait = 2
while ($true) {
  Start-Sleep -Seconds $wait
  $wait = 15
  try {
    $m = Get-Sample
    $body = [Text.Encoding]::UTF8.GetBytes(($m | ConvertTo-Json -Depth 5 -Compress))
    $r = Invoke-RestMethod "$($Server.TrimEnd('/'))/api/push" -Method Post -Body $body -ContentType 'application/json' -Headers @{ 'X-Token' = $Token } -TimeoutSec 10 -ErrorAction Stop
    [YlabBackup]::Forget(@($m.done).Count)
    foreach ($t in @($r.tasks)) { if ($t) { Invoke-Task $t } }
    # Ordre du dashboard. 15 secondes pour enregistrer ; "shutdown /a" annule.
    if ($r.command -ceq 'off') { & "$env:SystemRoot\System32\shutdown.exe" /s /t 15 /c 'Extinction demandee depuis le dashboard Y-LAB' }
    elseif ($r.command -ceq 'reboot') { & "$env:SystemRoot\System32\shutdown.exe" /r /t 15 /c 'Redemarrage demande depuis le dashboard Y-LAB' }
    if ($r.interval) { $wait = [math]::Min([math]::Max([int]$r.interval, 2), 60) }
  } catch { }
}
