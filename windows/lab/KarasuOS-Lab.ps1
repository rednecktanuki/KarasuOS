<#
  KarasuOS Lab: start, update and shut down the KarasuOS virtual machines from one window.

  -Install   copy itself to Program Files and put a shortcut on the desktop (asks for administrator rights)
  -Build     used by the window itself: builds a new version in its own PowerShell window

  -Public    with -Build: the version for everyone, without anything private, plus its source code
  -Sign      used by the window itself: signs a finished public version with your own key

  It only ever touches the virtual machines named in $testVM and $buildVM.
#>
param([switch]$Install, [switch]$Build, [switch]$Public, [string]$Package, [switch]$Sign, [string]$Folder)

$testVM = 'KarasuOS-Test'
$buildVM = 'KarasuOS-Stage1'
# Your own login name on the build machine, and its last known address, are in lab.json next to this file:
#   { "user": "name", "address": "192.0.2.10" }
$user = 'builder'
$lastAddress = $null
$own = Join-Path $PSScriptRoot 'lab.json'
if (Test-Path $own) {
    $o = Get-Content $own -Raw | ConvertFrom-Json
    if ($o.user -match '^[a-z_][a-z0-9_-]{0,31}$') { $user = $o.user }
    if ($o.address -match '^\d{1,3}(\.\d{1,3}){3}$') { $lastAddress = $o.address }
}
$downloads = Join-Path $env:USERPROFILE 'Downloads'
$places = @($downloads, (Join-Path $env:USERPROFILE 'Desktop'))
$ps = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if ($Install) {
    if (-not $admin) {
        Start-Process $ps -Verb RunAs -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}" -Install' -f $PSCommandPath)
        exit
    }
    # Program Files, because this runs as administrator: ordinary programs must not be able to change it
    $dir = Join-Path $env:ProgramFiles 'KarasuOS Lab'
    [void](New-Item -ItemType Directory -Force $dir)
    foreach ($f in 'KarasuOS-Lab.ps1', 'karasuos.ico', 'orb.png', 'lab.json') { if (Test-Path (Join-Path $PSScriptRoot $f)) { Copy-Item (Join-Path $PSScriptRoot $f) $dir -Force } }
    $lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'KarasuOS Lab.lnk'
    $s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
    # Through conhost, because Windows Terminal doesn't hide a window that asks to be hidden
    $line = '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "{0}"' -f (Join-Path $dir 'KarasuOS-Lab.ps1')
    $s.TargetPath = Join-Path $env:SystemRoot 'System32\conhost.exe'
    $s.Arguments = '"{0}" {1}' -f $ps, $line
    $s.WindowStyle = 7
    $s.IconLocation = Join-Path $dir 'karasuos.ico'
    $s.WorkingDirectory = $dir
    $s.Description = 'Start, update and shut down KarasuOS test machines'
    $s.Save()
    $b = [IO.File]::ReadAllBytes($lnk); $b[21] = $b[21] -bor 0x20; [IO.File]::WriteAllBytes($lnk, $b)   # "Run as administrator"
    # Hyper-V restarts machines that were on when Windows shut down. That is how they pile up.
    # The project used to be called RavenOS. Same machines, new names.
    foreach ($p in @('RavenOS-Test', $testVM), @('RavenOS-Stage1', $buildVM)) {
        if ((Get-VM $p[0] -ErrorAction SilentlyContinue) -and -not (Get-VM $p[1] -ErrorAction SilentlyContinue)) { Rename-VM -Name $p[0] -NewName $p[1] }
    }
    Remove-Item (Join-Path ([Environment]::GetFolderPath('Desktop')) 'RavenOS Lab.lnk') -Force -ErrorAction SilentlyContinue
    Remove-Item (Join-Path $env:ProgramFiles 'RavenOS Lab') -Recurse -Force -ErrorAction SilentlyContinue
    foreach ($n in $testVM, $buildVM) { Get-VM $n -ErrorAction SilentlyContinue | Set-VM -AutomaticStartAction Nothing }
    Start-Process $ps -ArgumentList $line -WindowStyle Hidden
    exit
}

if ($Sign) {
    $Host.UI.RawUI.WindowTitle = 'KarasuOS signing'
    function Stop-Here($t) { Write-Host "`n$t" -ForegroundColor Yellow; Read-Host 'Press Enter to close'; exit 1 }
    if (-not (Get-Command ssh-keygen -ErrorAction SilentlyContinue)) { Stop-Here 'ssh-keygen is missing. Add "OpenSSH Client" under Settings, System, Optional features.' }
    # The private key stays in this folder on this PC. Nothing here sends it anywhere.
    $keys = Join-Path $env:USERPROFILE '.karasu\signing'
    $key = Join-Path $keys 'karasuos-release'
    if (-not (Test-Path $key)) {
        [void](New-Item -ItemType Directory -Force $keys)
        Write-Host 'This makes your signing key. It happens once.' -ForegroundColor Cyan
        Write-Host 'Choose a passphrase you will remember. Nothing shows while you type. Never share it, or the file karasuos-release.'
        Write-Host 'Keep a copy of that file on a USB stick. If it is lost, upgrades can not be signed with it any more.'
        ssh-keygen -t ed25519 -f $key -C 'KarasuOS release'
        if (-not (Test-Path $key)) { Stop-Here 'No key was made.' }
    }
    # The public half, in the form that checks signatures. This one is meant to be shared.
    $public_ = ((Get-Content "$key.pub" -TotalCount 1) -split ' ')[0..1] -join ' '
    $signers = 'karasuos namespaces="karasuos" ' + $public_
    $todo = @(Get-ChildItem -LiteralPath $Folder -File | Where-Object { $_.Name -match '^KarasuOS-[0-9.]+-[A-Za-z]+-(x86_64\.iso\.sha256|upgrade\.run)$' -and $_.Name -notmatch 'Private' })
    if (-not $todo.Count) { Stop-Here "There is nothing to sign in $Folder" }
    foreach ($p in $Folder, (Join-Path $env:USERPROFILE '.karasu\app')) { if (Test-Path $p) { [IO.File]::WriteAllText((Join-Path $p 'release-signers'), $signers + "`n") } }
    foreach ($t in $todo) {
        Write-Host "`nSigning $($t.Name)" -ForegroundColor Cyan
        Remove-Item -LiteralPath "$($t.FullName).sig" -ErrorAction SilentlyContinue
        ssh-keygen -Y sign -n karasuos -f $key $t.FullName
        if (-not (Test-Path -LiteralPath "$($t.FullName).sig")) { Stop-Here 'It was not signed. Was the passphrase right?' }
        $check = 'ssh-keygen -Y verify -f "{0}" -I karasuos -n karasuos -s "{1}.sig" < "{1}"' -f (Join-Path $Folder 'release-signers'), $t.FullName
        cmd /d /c "`"$check`""
        if ($LASTEXITCODE) { Stop-Here 'The signature does not check out. Do not publish this.' }
    }
    Write-Host "`nDone. Upload the .sig files and release-signers next to the files in $Folder" -ForegroundColor Green
    Read-Host 'Press Enter to close'
    exit 0
}

function Find-Address {
    # Void doesn't tell Hyper-V its address, so look up who answers to the machine's network card
    $mac = (Get-VMNetworkAdapter -VMName $buildVM).MacAddress -replace '(..)(?!$)', '$1-'
    $all = @(Get-NetNeighbor -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.LinkLayerAddress -eq $mac -and $_.State -ne 'Unreachable' } | ForEach-Object IPAddress) + $lastAddress
    foreach ($ip in $all | Select-Object -Unique) {
        $t = New-Object Net.Sockets.TcpClient
        try { if ($ip -and $t.ConnectAsync($ip, 22).Wait(1500)) { return $ip } } catch { } finally { $t.Dispose() }
    }
}

if ($Build) {
    $Host.UI.RawUI.WindowTitle = 'KarasuOS build'
    function Step($t) { Write-Host "`n==> $t" -ForegroundColor Cyan }
    function Stop-Here($t) { Write-Host "`n$t" -ForegroundColor Yellow; Read-Host 'Press Enter to close'; exit 1 }
    if ((Split-Path $Package -Leaf) -notmatch $(if ($Public) { '^karasuos-[0-9.]+-public( \(\d+\))?\.tar\.gz$' } else { '^karasuos-[0-9.]+(-private)?( \(\d+\))?\.tar\.gz$' }) -or -not (Test-Path -LiteralPath $Package)) { Stop-Here 'That is not a KarasuOS package.' }
    Step 'Starting the build machine'
    if ((Get-VM $buildVM).State -ne 'Running') {
        try { Start-VM $buildVM -ErrorAction Stop } catch { Stop-Here "It would not start: $($_.Exception.Message)" }
    }
    $ip = $null; $end = (Get-Date).AddMinutes(3)
    while (-not $ip -and (Get-Date) -lt $end) { Start-Sleep 3; Write-Host '.' -NoNewline; $ip = Find-Address }
    if (-not $ip) { Stop-Here 'The build machine started, but it does not answer. Open its screen in Hyper-V Manager to see why.' }
    Write-Host "`nIt is at $ip. It asks for your $user password a few times. Nothing shows while you type."
    Step 'Copying the new version over'
    scp $Package "${user}@${ip}:karasuos-new.tar.gz"
    if ($LASTEXITCODE) { Stop-Here 'The copy did not work.' }
    if ($Public) {
        $folder = Join-Path $downloads ('KarasuOS-{0}-public' -f ((Split-Path $Package -Leaf) -replace '^karasuos-([0-9.]+[0-9]).*$', '$1'))
        $steps = 'sudo ./build.sh --release 2>&1 | tee build.log && release/public.sh'
        Step 'Building the public version and collecting its source code. This can take an hour or two'
    }
    else {
        $folder = $downloads
        $steps = 'sudo ./build.sh 2>&1 | tee build.log'
        Step 'Building. This takes around 10 to 20 minutes'
    }
    ssh -t -o ServerAliveInterval=30 "${user}@${ip}" ('set -o pipefail; tar tzf karasuos-new.tar.gz >/dev/null || exit 1; rm -rf karasuos-previous karasuos/public; rm -f karasuos/*.iso karasuos/*.iso.sha256; if [ -d karasuos ]; then mv karasuos karasuos-previous; fi; room() { df --output=avail -BG /var/tmp | tail -n1 | tr -dc 0-9; }; if [ $(room) -lt 13 ]; then echo Making room: removing downloaded source files, a public build fetches them again; rm -rf karasuos-sources; fi; echo Free on the build machine: $(room) GB; tar xf karasuos-new.tar.gz && cd karasuos && ' + $steps + ' && rm -rf ../karasuos-previous ../karasuos-new.tar.gz')
    if ($LASTEXITCODE) { Stop-Here 'The build stopped. The lines above say why. The version before it is still on the build machine, in karasuos-previous.' }
    Step 'Bringing the finished image back'
    $began = Get-Date
    if ($Public) {
        [void](New-Item -ItemType Directory -Force $folder)
        Get-ChildItem -LiteralPath $folder -File | Remove-Item -Force
        scp "${user}@${ip}:karasuos/public/*" $folder
    }
    else { scp -r "${user}@${ip}:karasuos/KarasuOS-*" "${user}@${ip}:karasuos/report" $folder }
    if ($LASTEXITCODE) { Stop-Here 'The image was built, but the copy back did not work.' }
    $sum = Get-ChildItem $folder -Filter 'KarasuOS-*.iso.sha256' | Where-Object LastWriteTime -ge $began.AddSeconds(-5) | Sort-Object LastWriteTime | Select-Object -Last 1
    if ($sum) {
        $want = ((Get-Content -LiteralPath $sum.FullName -TotalCount 1) -split '\s+')[0]
        $iso = $sum.FullName -replace '\.sha256$', ''
        if ((Get-FileHash -LiteralPath $iso -Algorithm SHA256).Hash -ne $want) { Stop-Here 'The image arrived damaged. Run the build again.' }
        Write-Host 'The image arrived intact.'
    }
    Step 'Shutting the build machine down'
    Stop-VM $buildVM -Force
    if ($Public) {
        if (Test-Path (Join-Path $folder 'missing.txt')) { Stop-Here "The public image is in $folder, but some source files could not be fetched. Don't publish it yet. Send missing.txt to Claude." }
        Write-Host "`nDone. The public version is in $folder" -ForegroundColor Green
        Write-Host 'Try it with Start KarasuOS before you publish it.'
        Read-Host 'Press Enter to close'; exit 0
    }
    Write-Host "`nDone. The new version is ready in KarasuOS Lab." -ForegroundColor Green
    Start-Sleep 6
    exit 0
}

# ---- the window ----
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()
if (-not $admin) {
    [void][Windows.Forms.MessageBox]::Show('KarasuOS Lab needs administrator rights to control Hyper-V. Open it from its desktop icon.', 'KarasuOS Lab')
    exit
}
Add-Type -Namespace KarasuLab -Name Win -MemberDefinition @'
[DllImport("user32.dll")] public static extern bool ShowWindow(System.IntPtr h, int how);
[DllImport("user32.dll")] public static extern bool SetForegroundWindow(System.IntPtr h);
[DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern System.IntPtr FindWindow(string kind, string title);
[DllImport("kernel32.dll")] public static extern System.IntPtr GetConsoleWindow();
'@
$black = [KarasuLab.Win]::GetConsoleWindow()
if ($black -ne [IntPtr]::Zero) { [void][KarasuLab.Win]::ShowWindow($black, 0) }
$first = $false
$mutex = New-Object Threading.Mutex($true, 'KarasuOSLabWindow', [ref]$first)
if (-not $first) {
    # Already open: bring that window to the front, even if it was hidden or minimized
    $h = [KarasuLab.Win]::FindWindow([NullString]::Value, 'KarasuOS Lab')
    if ($h -ne [IntPtr]::Zero) { [void][KarasuLab.Win]::ShowWindow($h, 9); [void][KarasuLab.Win]::SetForegroundWindow($h); exit }
    # Something holds the name but has no window, so it is stuck
    if ([Windows.Forms.MessageBox]::Show('An older KarasuOS Lab is stuck without a window. Close it and open a new one?', 'KarasuOS Lab', 'YesNo', 'Question') -ne 'Yes') { exit }
    Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" | Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -like '*KarasuOS-Lab.ps1*' -and $_.CommandLine -notlike '* -Build *' -and $_.CommandLine -notlike '* -Sign *' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    try { [void]$mutex.WaitOne(4000) } catch { }
}

$night = [Drawing.Color]::FromArgb(14, 24, 62); $soft = [Drawing.Color]::FromArgb(178, 196, 236); $white = [Drawing.Color]::White
$blue = [Drawing.Color]::FromArgb(38, 62, 130); $bright = [Drawing.Color]::FromArgb(52, 104, 206); $violet = [Drawing.Color]::FromArgb(95, 88, 189)
$form = New-Object Windows.Forms.Form
$form.Text = 'KarasuOS Lab'
$form.ClientSize = New-Object Drawing.Size(560, 376)
$form.FormBorderStyle = 'FixedSingle'
$form.MaximizeBox = $false
$form.StartPosition = 'CenterScreen'
$form.BackColor = $night
$form.ForeColor = $white
$form.Font = New-Object Drawing.Font('Segoe UI', 9.5)
$icon = Join-Path $PSScriptRoot 'karasuos.ico'
if (Test-Path $icon) { $form.Icon = New-Object Drawing.Icon($icon) }
$pic = New-Object Windows.Forms.PictureBox
$pic.SetBounds(18, 34, 132, 132)
$pic.SizeMode = 'Zoom'
if (Test-Path (Join-Path $PSScriptRoot 'orb.png')) { $pic.Image = [Drawing.Image]::FromFile((Join-Path $PSScriptRoot 'orb.png')) }
$form.Controls.Add($pic)

function Add-Label($text, $x, $y, $w, $h, $size, $color) {
    $l = New-Object Windows.Forms.Label
    $l.Text = $text; $l.SetBounds($x, $y, $w, $h); $l.Font = New-Object Drawing.Font('Segoe UI', $size); $l.ForeColor = $color; $l.UseMnemonic = $false
    $form.Controls.Add($l); $l
}
function Add-Button($text, $x, $y, $w, $color) {
    $b = New-Object Windows.Forms.Button
    $b.Text = $text; $b.SetBounds($x, $y, $w, 36); $b.FlatStyle = 'Flat'; $b.FlatAppearance.BorderColor = $soft; $b.BackColor = $color; $b.ForeColor = $white
    $form.Controls.Add($b); $b
}
$title = Add-Label '' 170 14 380 34 15 $white
$note = Add-Label '' 172 50 376 42 9.5 $soft
[void](Add-Label 'Version' 172 101 60 22 9.5 $soft)
$pick = New-Object Windows.Forms.ComboBox
$pick.DropDownStyle = 'DropDownList'
$pick.SetBounds(236, 98, 306, 26)
$form.Controls.Add($pick)
$run = Add-Button 'Start KarasuOS' 172 136 180 $violet
$see = Add-Button 'Show its screen' 362 136 180 $blue
$up = Add-Button 'Build new version' 172 182 180 $blue
$end = Add-Button 'Shut everything down' 362 182 180 $bright
$pub = Add-Button 'Build public version' 172 228 180 $blue
$sig = Add-Button 'Sign public version' 362 228 180 $blue
$ai = New-Object Windows.Forms.CheckBox
$ai.Text = "Stop Karasu's AI while building, to free memory"
$ai.Checked = $true
$ai.ForeColor = $soft
$ai.SetBounds(172, 274, 370, 24)
$form.Controls.Add($ai)
$state1 = Add-Label '' 18 310 262 22 9 $soft
$state2 = Add-Label '' 18 332 262 22 9 $soft
$mem = Add-Label '' 290 310 260 22 9 $soft
$other = Add-Label '' 290 332 260 36 8.5 $soft

$script:building = $null; $script:ending = $null; $script:leave = $null; $script:message = $null; $script:images = @()

function Say($head, $text) { $script:message = @($head, $text); $title.Text = $head; $note.Text = $text; [Windows.Forms.Application]::DoEvents() }
function Ask($text, $buttons = 'YesNo') { [Windows.Forms.MessageBox]::Show($text, 'KarasuOS Lab', $buttons, 'Question') }
function Get-Mine { @(Get-VM -ErrorAction SilentlyContinue | Where-Object Name -in $testVM, $buildVM) }
function Get-On { @(Get-Mine | Where-Object { "$($_.State)" -notin 'Off', 'Saved' }) }
function Get-Free { (Get-CimInstance Win32_OperatingSystem -Property FreePhysicalMemory).FreePhysicalMemory / 1MB }
function Test-Building { $script:building -and -not $script:building.HasExited }

function Update-Images {
    $forAllDirs = @(Get-ChildItem $downloads -Directory -Filter 'KarasuOS-*-public' -ErrorAction SilentlyContinue | ForEach-Object FullName)
    $script:images = @($places + $forAllDirs | Where-Object { Test-Path $_ } | ForEach-Object { Get-ChildItem $_ -Filter '*.iso' | Where-Object Name -match '^(KarasuOS|ravenos)-' } | Sort-Object LastWriteTime -Descending)
    $pick.Items.Clear()
    foreach ($i in $script:images) { [void]$pick.Items.Add(('{0}{2}   ({1:d MMM HH:mm})' -f $i.BaseName, $i.LastWriteTime, $(if ($i.DirectoryName -in $forAllDirs) { ', public' }))) }
    if ($script:images.Count) { $pick.SelectedIndex = 0 }
}

function Close-Screens { Get-Process vmconnect -ErrorAction SilentlyContinue | Where-Object MainWindowTitle -like 'KarasuOS-*' | Stop-Process -Force -ErrorAction SilentlyContinue }

function Open-Screen { Start-Process (Join-Path $env:SystemRoot 'System32\vmconnect.exe') -ArgumentList 'localhost', $testVM }

function Stop-AI {
    $p = Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue } | Where-Object ProcessName -eq 'llama-server'
    if ($p) {
        # Tells the Karasu AI window that this was on purpose
        Set-Content (Join-Path $env:USERPROFILE '.karasu\app\stopped') (Get-Date).ToString('o') -ErrorAction SilentlyContinue
        $p | Stop-Process -Force -ErrorAction SilentlyContinue
    }
}

function Close-KarasuAI {
    # Her AI, its window, and the hidden window that runs the engine
    Stop-AI
    Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" | Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -like '*Karasu-AI.ps1*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}

function Clear-OldBuilds {
    # Packages that a newer one replaced go to the Recycle Bin. Images, and the newest package of each kind, stay.
    $n = 0
    try {
        Add-Type -AssemblyName Microsoft.VisualBasic
        foreach ($kind in 'private', 'public') {
            $all = @($places | Where-Object { Test-Path $_ } | ForEach-Object { Get-ChildItem $_ -File -Filter 'karasuos-*.tar.gz' } | Where-Object { $_.Name -match '^karasuos-[0-9.]+(-private|-public)?( \(\d+\))?\.tar\.gz$' -and ($_.Name -match '-public') -eq ($kind -eq 'public') } |
                Sort-Object { [version](($_.Name -replace '^karasuos-([0-9.]+[0-9]).*$', '$1')) }, LastWriteTime)
            foreach ($old in $all | Select-Object -SkipLast 1) { [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile($old.FullName, 'OnlyErrorDialogs', 'SendToRecycleBin'); $n++ }
        }
    }
    catch { }
    $n
}

function Stop-All($then) {
    # A normal shutdown first. The test machine keeps nothing, so it may be switched off if it is slow.
    $on = Get-On
    $script:ending = @{ Since = Get-Date; Then = $then; Before = Get-Free; Asked = $false; Had = $on.Count }
    foreach ($v in $on) {
        if ("$($v.State)" -eq 'Running') { [void](Stop-VM -Name $v.Name -Force -AsJob) }
        elseif ($v.Name -eq $testVM) { Stop-VM -Name $v.Name -TurnOff -Force -ErrorAction SilentlyContinue }
    }
    Close-Screens
    if ($then -in 'all', 'close') { Close-KarasuAI }
    Say 'Shutting down...' 'Letting the machines close properly. This usually takes a few seconds.'
}

function Step-Ending {
    $on = Get-On
    $took = ((Get-Date) - $script:ending.Since).TotalSeconds
    if (-not $on.Count) {
        $e = $script:ending; $script:ending = $null
        Get-Job | Where-Object State -ne 'Running' | Remove-Job -Force -ErrorAction SilentlyContinue
        if ($e.Then -eq 'close') { $form.Close(); return }
        if ($e.Then -eq 'start') { Start-Test; return }
        $gone = Clear-OldBuilds
        $free = Get-Free
        $script:leave = (Get-Date).AddSeconds(5)
        $extra = if ($gone) { " $gone old package$(if ($gone -gt 1) { 's' }) went to the Recycle Bin." } else { '' }
        if ($e.Had) { Say 'All off' ('{0:N1} GB is free now, up from {1:N1}.{2} Closing...' -f $free, $e.Before, $extra) }
        else { Say 'All off' ('{0:N1} GB is free.{1} Closing...' -f $free, $extra) }
        return
    }
    if ($took -gt 25 -and $testVM -in $on.Name) { Stop-VM -Name $testVM -TurnOff -Force -ErrorAction SilentlyContinue }
    if ($took -gt 90 -and $buildVM -in $on.Name -and -not $script:ending.Asked) {
        $script:ending.Asked = $true
        if ((Ask 'The build machine is not shutting down by itself. Switch it off? Only do this if nothing is building.') -eq 'Yes') { Stop-VM -Name $buildVM -TurnOff -Force -ErrorAction SilentlyContinue }
        else { $script:ending = $null; Say 'Build machine still on' 'It is using about 4 GB. Press Shut everything down to try again.' }
    }
}

function Start-Test {
    if (-not $script:images.Count) { return Say 'No version found' 'Put a KarasuOS-....iso in Downloads, or press Build new version.' }
    $iso = $script:images[$pick.SelectedIndex]
    if (-not $iso -or -not (Test-Path -LiteralPath $iso.FullName)) { Update-Images; return Say 'That file is gone' 'Pick another version from the list.' }
    Say 'Starting KarasuOS...' $iso.BaseName
    try {
        Set-VM -Name $testVM -AutomaticStartAction Nothing -ErrorAction Stop
        Set-VMDvdDrive -VMName $testVM -Path $iso.FullName -ErrorAction Stop
        Start-VM -Name $testVM -ErrorAction Stop
        Open-Screen
        $script:message = $null
    }
    catch {
        $why = $_.Exception.Message
        if ($why -match 'memory') { Say 'Not enough free memory' 'KarasuOS needs about 4 GB. Close some big programs, then try again.' }
        else { Say 'It would not start' $why }
    }
}

function Update-State {
    if ($script:leave) { if ((Get-Date) -gt $script:leave) { $form.Close() }; return }
    if ($script:ending) { Step-Ending; if ($form.IsDisposed -or $script:leave) { return } }
    $vms = Get-Mine
    $say = { param($n, $label) $v = $vms | Where-Object Name -eq $n; if (-not $v) { "${label}: not on this PC" } elseif ("$($v.State)" -in 'Off', 'Saved') { "${label}: off" } else { '{0}: {1}, {2:N0} GB' -f $label, "$($v.State)".ToLower(), ($v.MemoryAssigned / 1GB) } }
    $state1.Text = & $say $testVM 'KarasuOS'
    $state2.Text = & $say $buildVM 'Build machine'
    $mem.Text = 'Free memory: {0:N1} GB' -f (Get-Free)
    $more = @(Get-VM -ErrorAction SilentlyContinue | Where-Object { $_.Name -notin $testVM, $buildVM -and "$($_.State)" -eq 'Running' })
    $other.Text = if ($more.Count) { 'Also running, not mine: ' + ($more.Name -join ', ') } else { '' }
    if ($script:building -and $script:building.HasExited) {
        $ok = $script:building.ExitCode -eq 0; $script:building = $null; Update-Images
        if ($ok) { Say 'New version ready' 'Press Start KarasuOS to try it.' } else { Say 'The build did not finish' 'The build machine may still be on. Press Shut everything down to free its memory.' }
    }
    $testOn = $testVM -in (Get-On).Name
    $busy = [bool]$script:ending -or (Test-Building)
    $run.Enabled = -not $busy -and -not $testOn; $up.Enabled = -not $busy; $pub.Enabled = -not $busy; $sig.Enabled = -not $busy; $see.Enabled = $testOn; $end.Enabled = -not $script:ending; $pick.Enabled = -not $busy -and -not $testOn
    if ($script:ending) { return }
    if (Test-Building) { $title.Text = 'Building...'; $note.Text = 'Follow it in the other window. It asks for your password there.' }
    elseif ($testOn) { $title.Text = 'KarasuOS is running'; $note.Text = 'Shut it down here when you are done, so it gives its memory back.' }
    elseif ($buildVM -in (Get-On).Name -and -not $script:message) { $title.Text = 'Build machine is still on'; $note.Text = 'Nothing is building. Press Shut everything down to get about 4 GB back.' }
    elseif (-not $script:message) { $title.Text = 'Ready'; $note.Text = 'Nothing of KarasuOS is running.' }
}

$run.Add_Click({ $script:message = $null; if ((Get-On).Count) { Stop-All 'start' } else { Start-Test }; Update-State })
$see.Add_Click({ Close-Screens; Open-Screen })
$end.Add_Click({
    if ((Test-Building) -and (Ask 'A new version is being built. Stop it and shut everything down?') -ne 'Yes') { return }
    if (Test-Building) { Stop-Process -Id $script:building.Id -Force -ErrorAction SilentlyContinue; $script:building = $null }
    foreach ($b in $run, $see, $up, $pub, $sig, $end) { $b.Enabled = $false }
    Stop-All 'all'
})
$startBuild = {
    param([bool]$forAll)
    # Private packages say so in their name, and only a public one is ever built for the public
    $want = if ($forAll) { '^karasuos-[0-9.]+-public( \(\d+\))?\.tar\.gz$' } else { '^karasuos-[0-9.]+(-private)?( \(\d+\))?\.tar\.gz$' }
    $new = $places | Where-Object { Test-Path $_ } | ForEach-Object { Get-ChildItem $_ -Filter 'karasuos-*.tar.gz' } | Where-Object Name -match $want |
        Sort-Object { [version](($_.Name -replace '^karasuos-([0-9.]+[0-9]).*$', '$1')) }, LastWriteTime | Select-Object -Last 1
    if (-not $new) { return Say 'No package found' "Download karasuos-...-$(if ($forAll) { 'public' } else { 'private' }).tar.gz first. I look in Downloads and on the desktop." }
    $what = if ($forAll) { "Build the public version from $($new.Name)?`n`nIt has none of your own settings in it. It also collects the source code. That can take an hour or two the first time. This shuts down KarasuOS if it is running." }
    else { "Build $($new.Name)?`n`nThis shuts down KarasuOS if it is running, and takes 10 to 20 minutes." }
    if ((Ask $what) -ne 'Yes') { return }
    $script:message = $null
    if ($testVM -in (Get-On).Name) { Stop-VM -Name $testVM -TurnOff -Force; Close-Screens }
    if ($ai.Checked) { Stop-AI }
    $script:building = Start-Process $ps -PassThru -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}" -Build{2} -Package "{1}"' -f $PSCommandPath, $new.FullName, $(if ($forAll) { ' -Public' }))
    [void]$script:building.Handle
    Update-State
}
$up.Add_Click({ & $startBuild $false })
$pub.Add_Click({ & $startBuild $true })
$sig.Add_Click({
    $f = Get-ChildItem $downloads -Directory -Filter 'KarasuOS-*-public' -ErrorAction SilentlyContinue | Where-Object { Get-ChildItem -LiteralPath $_.FullName -Filter 'KarasuOS-*.sha256' } | Sort-Object LastWriteTime | Select-Object -Last 1
    if (-not $f) { return Say 'Nothing to sign yet' 'Build the public version first. Its folder appears in Downloads.' }
    if ((Ask "Sign the public version in $($f.Name) with your own key?`n`nThe first time, it makes the key and asks you for a passphrase.") -ne 'Yes') { return }
    Start-Process $ps -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}" -Sign -Folder "{1}"' -f $PSCommandPath, $f.FullName)
})
$form.Add_FormClosing({
    param($sender, $e)
    if ($script:ending) { $e.Cancel = $true; $script:ending.Then = 'close'; return }
    if (Test-Building) {
        if ((Ask 'A new version is still being built in the other window. Close KarasuOS Lab anyway? The build shuts its machine down when it finishes.') -ne 'Yes') { $e.Cancel = $true }
        return
    }
    if ((Get-On).Count) {
        $a = Ask "Shut KarasuOS down to free its memory?`n`nYes: shut everything down.`nNo: leave it running." 'YesNoCancel'
        if ($a -eq 'Cancel') { $e.Cancel = $true }
        elseif ($a -eq 'Yes') { $e.Cancel = $true; Stop-All 'close' }
    }
})
$timer = New-Object Windows.Forms.Timer
$timer.Interval = 2000
$timer.Add_Tick({ $timer.Stop(); try { Update-State } finally { if (-not $form.IsDisposed) { $timer.Start() } } })
$form.Add_Shown({ [void][KarasuLab.Win]::ShowWindow($form.Handle, 9); [void][KarasuLab.Win]::SetForegroundWindow($form.Handle); $form.Activate(); Update-Images; Update-State; $timer.Start() })
[void]$form.ShowDialog()
$timer.Dispose(); try { $mutex.ReleaseMutex() } catch { }
