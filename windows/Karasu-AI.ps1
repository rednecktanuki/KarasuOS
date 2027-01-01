<#
  Karasu AI: starts her language model on this PC with one click.

  -Install   copy it to %USERPROFILE%\.karasu\app, get llama.cpp if it is missing, and put a shortcut on the desktop
  -Serve     used by the window itself: runs the model in a hidden PowerShell window

  -ShareOn, -ShareOff   used by the window, as administrator: open or close port 8080 for the home network

  The model listens on one address only: the Hyper-V "Default Switch", or this PC's home network address
  when "Let my laptops use it" is ticked. It always needs the key in %USERPROFILE%\.karasu\key.txt.
#>
param([switch]$Install, [switch]$Serve, [switch]$ShareOn, [switch]$ShareOff, [string]$Address, [switch]$Cpu)

$home_ = Join-Path $env:USERPROFILE '.karasu'
$keyFile = Join-Path $home_ 'key.txt'
$port = 8080
$ruleName = 'KarasuAI-HomeNetwork'
$model = 'ggml-org/gemma-4-E4B-it-GGUF:Q4_0'

# The firewall change. Only computers on the same network, and only while Windows calls it a private one.
if ($ShareOn -or $ShareOff) {
    Get-NetFirewallRule -Name $ruleName -ErrorAction SilentlyContinue | Remove-NetFirewallRule
    if ($ShareOff) { exit 0 }
    try {
        [void](New-NetFirewallRule -Name $ruleName -DisplayName 'Karasu AI (home network only)' -Direction Inbound -Action Allow -Protocol TCP -LocalPort $port -Profile Private -RemoteAddress LocalSubnet -ErrorAction Stop)
    }
    catch { exit 1 }
    # Saying no to an old Windows pop-up leaves a rule that blocks her, and a block always wins
    $blocks = @(Get-NetFirewallRule -Direction Inbound -Action Block -Enabled True -ErrorAction SilentlyContinue | Where-Object { ($_ | Get-NetFirewallApplicationFilter).Program -like '*\llama-server.exe' })
    if ($blocks.Count) {
        Add-Type -AssemblyName System.Windows.Forms
        $a = [Windows.Forms.MessageBox]::Show("Windows Firewall has a rule that blocks llama-server, from an earlier pop-up. Your laptops can't connect while it is on.`n`nTurn that rule off?", 'Karasu AI', 'YesNo', 'Question')
        if ($a -eq 'Yes') { $blocks | Disable-NetFirewallRule }
    }
    exit 0
}

Add-Type -Namespace Karasu -Name Win -MemberDefinition @'
[DllImport("user32.dll")] public static extern bool ShowWindow(System.IntPtr h, int how);
[DllImport("user32.dll")] public static extern bool SetForegroundWindow(System.IntPtr h);
[DllImport("user32.dll")] public static extern bool IsWindow(System.IntPtr h);
[DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern System.IntPtr FindWindow(string kind, string title);
[DllImport("kernel32.dll")] public static extern System.IntPtr GetConsoleWindow();
'@
$engineWindow = Join-Path $PSScriptRoot 'engine-window'

# The hidden PowerShell window. "Show its window" makes it visible.
if ($Serve) {
    [IO.File]::WriteAllText($engineWindow, [Karasu.Win]::GetConsoleWindow().ToInt64().ToString())
    $Host.UI.RawUI.WindowTitle = 'Karasu AI engine (closing this stops her AI)'
    # A smaller working area than llama.cpp's default, so the model and a virtual machine fit in 16 GB
    $more = @('-c', '4096', '-b', '512', '-ub', '256')
    if ($Cpu) { $more += @('--device', 'none') }
    & llama-server -hf $model --no-mmproj --host $Address --port $port --api-key-file $keyFile -np 1 --cache-ram 0 --reasoning off @more
    Write-Host ''
    Write-Host "The AI has stopped (code $LASTEXITCODE). The lines above say why." -ForegroundColor Yellow
    Read-Host 'Press Enter to close'
    exit
}

if ($Install) {
    $app = Join-Path $home_ 'app'
    if ($PSScriptRoot -ne $app) {
        [void](New-Item -ItemType Directory -Force $app)
        foreach ($f in 'Karasu-AI.ps1', 'karasu.ico', 'loading.png', 'problem.png', 'ready.png', 'stopped.png') {
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot $f) -Destination $app -Force -ErrorAction Stop
            Unblock-File -LiteralPath (Join-Path $app $f)
        }
    }
    if (-not (Get-Command llama-server -ErrorAction SilentlyContinue)) {
        Write-Host 'Karasu AI needs llama.cpp, a free program that runs AI models on your own PC.'
        if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { Write-Host 'Get it from https://github.com/ggml-org/llama.cpp/releases, then run this again.' -ForegroundColor Yellow }
        elseif ((Read-Host 'Install it now with winget? [Y/n]') -notmatch '^[Nn]') { winget install --id ggml.llamacpp -e }
    }
    $lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Karasu AI.lnk'
    $s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
    # Through conhost, because Windows Terminal doesn't hide a window that asks to be hidden
    $s.TargetPath = Join-Path $env:SystemRoot 'System32\conhost.exe'
    $s.Arguments = '"{0}" -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "{1}"' -f (Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'), (Join-Path $app 'Karasu-AI.ps1')
    $s.WindowStyle = 7
    $s.IconLocation = Join-Path $app 'karasu.ico'
    $s.WorkingDirectory = $app
    $s.Description = "Start Karasu's AI"
    $s.Save()
    Write-Host "Done. 'Karasu AI' is on your desktop." -ForegroundColor Green
    Write-Host 'The first start downloads the AI model, a few gigabytes. That happens once.'
    exit
}

Add-Type -AssemblyName System.Windows.Forms, System.Drawing, System.Net.Http
[Windows.Forms.Application]::EnableVisualStyles()

$black = [Karasu.Win]::GetConsoleWindow()
if ($black -ne [IntPtr]::Zero) { [void][Karasu.Win]::ShowWindow($black, 0) }

$first = $false
$mutex = New-Object Threading.Mutex($true, 'KarasuAIWindow', [ref]$first)
if (-not $first) {
    # Already open: bring that window to the front, even if it was hidden or minimized
    $h = [Karasu.Win]::FindWindow([NullString]::Value, 'Karasu AI')
    if ($h -ne [IntPtr]::Zero) { [void][Karasu.Win]::ShowWindow($h, 9); [void][Karasu.Win]::SetForegroundWindow($h); exit }
    if ([Windows.Forms.MessageBox]::Show('An older Karasu AI is stuck without a window. Close it and open a new one?', 'Karasu AI', 'YesNo', 'Question') -ne 'Yes') { exit }
    Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" | Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -like '*Karasu-AI.ps1*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    try { [void]$mutex.WaitOne(4000) } catch { }
}

function New-Key {
    # 24 easy-to-type characters: no 0/o or 1/l/i
    $letters = 'abcdefghjkmnpqrstuvwxyz23456789'
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    $b = New-Object byte[] 1
    $out = ''
    while ($out.Length -lt 24) {
        $rng.GetBytes($b)
        if ($b[0] -lt 248) { $out += $letters[$b[0] % 31] }
    }
    $out
}

function Get-HomeNetwork {
    # The real Wi-Fi or cable connection: not a VPN, and not a virtual machine network
    foreach ($a in @(Get-NetAdapter -Physical -ErrorAction SilentlyContinue | Where-Object Status -eq 'Up')) {
        $c = Get-NetIPConfiguration -InterfaceIndex $a.ifIndex -ErrorAction SilentlyContinue
        if ($c.IPv4DefaultGateway -and $c.IPv4Address) {
            $kind = (Get-NetConnectionProfile -InterfaceIndex $a.ifIndex -ErrorAction SilentlyContinue).NetworkCategory
            return [pscustomobject]@{ Address = @($c.IPv4Address)[0].IPAddress; Private = "$kind" -eq 'Private' }
        }
    }
}

function Get-HostAddress {
    if ($share.Checked) { return (Get-HomeNetwork).Address }
    (Get-NetIPAddress -InterfaceAlias 'vEthernet (Default Switch)' -AddressFamily IPv4 -ErrorAction SilentlyContinue | Select-Object -First 1).IPAddress
}

function Get-Engine {
    # Only llama-server programs that we started, or that hold our port
    $ids = @()
    if ($script:shell -and -not $script:shell.HasExited) {
        $ids += Get-CimInstance Win32_Process -Filter "ParentProcessId=$($script:shell.Id)" | Where-Object Name -eq 'llama-server.exe' | ForEach-Object ProcessId
    }
    $ids += Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | ForEach-Object OwningProcess
    $ids | Select-Object -Unique | ForEach-Object { Get-Process -Id $_ -ErrorAction SilentlyContinue } | Where-Object ProcessName -eq 'llama-server'
}

if (-not (Test-Path $keyFile)) {
    [void](New-Item -ItemType Directory -Force $home_)
    [IO.File]::WriteAllText($keyFile, (New-Key))
}

# ---- the window ----
$night = [Drawing.Color]::FromArgb(14, 24, 62)
$soft = [Drawing.Color]::FromArgb(178, 196, 236)
$white = [Drawing.Color]::White
$violet = [Drawing.Color]::FromArgb(95, 88, 189)

$form = New-Object Windows.Forms.Form
$form.Text = 'Karasu AI'
$form.ClientSize = New-Object Drawing.Size(500, 310)
$form.FormBorderStyle = 'FixedSingle'
$form.MaximizeBox = $false
$form.StartPosition = 'CenterScreen'
$form.BackColor = $night
$form.ForeColor = $white
$form.Font = New-Object Drawing.Font('Segoe UI', 9.5)
$icon = Join-Path $PSScriptRoot 'karasu.ico'
if (Test-Path $icon) { $form.Icon = New-Object Drawing.Icon($icon) }

$faces = @{}
foreach ($n in 'stopped', 'loading', 'ready', 'problem') {
    $f = Join-Path $PSScriptRoot "$n.png"
    if (Test-Path $f) { $faces[$n] = [Drawing.Image]::FromFile($f) }
}
$pic = New-Object Windows.Forms.PictureBox
$pic.SetBounds(12, 40, 150, 182)
$pic.SizeMode = 'Zoom'
$form.Controls.Add($pic)

function Add-Label($text, $x, $y, $w, $h, $size, $color) {
    $l = New-Object Windows.Forms.Label
    $l.Text = $text
    $l.SetBounds($x, $y, $w, $h)
    $l.Font = New-Object Drawing.Font('Segoe UI', $size)
    $l.ForeColor = $color
    $l.UseMnemonic = $false
    $form.Controls.Add($l)
    $l
}
function Add-Button($text, $x, $y, $w, $color) {
    $b = New-Object Windows.Forms.Button
    $b.Text = $text
    $b.SetBounds($x, $y, $w, 32)
    $b.FlatStyle = 'Flat'
    $b.FlatAppearance.BorderColor = $soft
    $b.BackColor = $color
    $b.ForeColor = $white
    $form.Controls.Add($b)
    $b
}
$blue = [Drawing.Color]::FromArgb(38, 62, 130)
$title = Add-Label 'Asleep' 176 12 312 34 15 $white
$note = Add-Label '' 178 48 310 44 9.5 $soft
[void](Add-Label 'Address' 178 99 60 22 9.5 $soft)
$addr = Add-Label '' 240 98 170 24 10.5 $white
[void](Add-Label 'Key' 178 133 60 22 9.5 $soft)
$keyText = Add-Label '(hidden)' 240 132 170 38 10.5 $white
$copy = Add-Button 'Copy' 420 94 66 $blue
$show = Add-Button 'Show' 420 129 66 $blue
$go = Add-Button 'Start' 178 178 148 $violet
$peek = Add-Button 'Show its window' 338 178 148 $blue
$labDone = Join-Path $env:ProgramFiles 'KarasuOS Lab\KarasuOS-Lab.ps1'
$labNew = Join-Path $PSScriptRoot 'lab\KarasuOS-Lab.ps1'
$lab = Add-Button 'KarasuOS Lab' 12 236 150 $blue
$lab.Visible = (Test-Path $labDone) -or (Test-Path $labNew)
$mem = Add-Label '' 178 272 310 32 8.5 $soft
$slow = New-Object Windows.Forms.CheckBox
$slow.Text = 'Processor only (steadier when memory is low)'
$slow.SetBounds(178, 218, 316, 24)
$slow.ForeColor = $soft
$form.Controls.Add($slow)
$share = New-Object Windows.Forms.CheckBox
$share.Text = 'Let my laptops use it (home network only)'
$share.SetBounds(178, 243, 316, 24)
$share.ForeColor = $soft
$shareFile = Join-Path $PSScriptRoot 'home-network'
$share.Checked = (Test-Path $shareFile) -and [bool](Get-NetFirewallRule -Name $ruleName -ErrorAction SilentlyContinue)
$form.Controls.Add($share)
$keyText.Font = New-Object Drawing.Font('Consolas', 11)

$http = New-Object Net.Http.HttpClient
$http.Timeout = [TimeSpan]::FromSeconds(4)
$thinker = New-Object Net.Http.HttpClient
$thinker.Timeout = [TimeSpan]::FromMinutes(4)
$script:try = $null
$script:shell = $null; $script:ask = $null; $script:state = ''; $script:since = Get-Date; $script:ip = Get-HostAddress; $script:hide = $null; $script:low = $false

function Set-State($s, $head, $text) {
    if ($script:state -ne $s) {
        $script:state = $s
        if ($faces[$s]) { $pic.Image = $faces[$s] }
        $go.Text = if ($s -in 'loading', 'ready') { 'Stop' } else { 'Start' }
    }
    if ($title.Text -ne $head) { $title.Text = $head }
    if ($note.Text -ne $text) { $note.Text = $text }
}

function Start-Test {
    # Loading isn't proof: ask for one word after a prompt as long as Karasu's own
    $body = '{"messages":[{"role":"user","content":"' + ('hello ' * 900) + 'Say hi."}],"max_tokens":2,"cache_prompt":false}'
    $q = New-Object Net.Http.HttpRequestMessage([Net.Http.HttpMethod]::Post, "http://$($script:ip):$port/v1/chat/completions")
    [void]$q.Headers.TryAddWithoutValidation('Authorization', 'Bearer ' + ([IO.File]::ReadAllText($keyFile)).Trim())
    $q.Content = New-Object Net.Http.StringContent($body, [Text.Encoding]::UTF8, 'application/json')
    $script:try = $thinker.SendAsync($q)
}

function Start-Karasu {
    $script:ip = Get-HostAddress
    if (-not $script:ip -and $share.Checked) { return Set-State 'problem' 'No home network' 'This PC is not on Wi-Fi or a network cable. Connect it, then press Start.' }
    if (-not $script:ip) { return Set-State 'problem' 'One more step' 'Tick "Let my laptops use it" below, so KarasuOS computers in your home can reach her.' }
    $addr.Text = "http://$($script:ip):$port"
    if (-not (Get-Command llama-server -ErrorAction SilentlyContinue)) { return Set-State 'problem' 'llama.cpp is missing' 'Install it in PowerShell with: winget install llama.cpp' }
    if (Get-Engine) { $script:since = Get-Date; return Set-State 'loading' 'Checking on her...' 'Something is already running. Checking whether it is her AI.' }
    $exe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $line = '-NoProfile -ExecutionPolicy Bypass -File "{0}" -Serve -Address {1}' -f $PSCommandPath, $script:ip
    if ($slow.Checked) { $line += ' -Cpu' }
    $script:shell = Start-Process $exe -ArgumentList $line -WindowStyle Hidden -PassThru
    $script:since = Get-Date
    Set-State 'loading' 'Waking up...' 'Loading the model. This usually takes under a minute.'
}

function Stop-Karasu {
    Get-Engine | Stop-Process -Force -ErrorAction SilentlyContinue
    if ($script:shell -and -not $script:shell.HasExited) { Stop-Process -Id $script:shell.Id -Force -ErrorAction SilentlyContinue }
    $script:shell = $null; $script:ask = $null; $script:try = $null; $peek.Text = 'Show its window'
    Set-State 'stopped' 'Asleep' 'Press Start when you want her AI. She still works without it.'
}

function Update-State {
    $free = (Get-CimInstance Win32_OperatingSystem -Property FreePhysicalMemory).FreePhysicalMemory / 1MB
    $mem.Text = 'Free memory: {0:N1} GB' -f $free
    if ($script:state -ne 'loading' -and $script:state -ne 'ready') { $script:low = $free -lt 5 }
    if ($script:low -and $script:state -ne 'ready') { $mem.Text += '. She needs about 5 GB, so close a few big programs.' }
    if ($script:hide -and (Get-Date) -gt $script:hide) { $keyText.Text = '(hidden)'; $show.Text = 'Show'; $script:hide = $null }
    if ($script:state -notin 'loading', 'ready') { return }
    if ($script:ask -and $script:ask.IsCompleted) {
        $code = 0
        if ($script:ask.Status -eq 'RanToCompletion') { $code = [int]$script:ask.Result.StatusCode; $script:ask.Result.Dispose() }
        $script:ask = $null
        if ($code -eq 200 -and $script:state -eq 'loading' -and -not $script:try) {
            Set-State 'loading' 'Almost...' 'Loaded. Checking that she can really answer. This can take half a minute.'
            Start-Test
        }
        elseif ($code -notin 200, 503 -and -not $script:try -and ((Get-Date) - $script:since).TotalSeconds -gt 12 -and -not (Get-Engine)) {
            $mark = Join-Path $PSScriptRoot 'stopped'
            if ((Test-Path $mark) -and (Get-Item $mark).LastWriteTime -gt (Get-Date).AddMinutes(-1)) { Stop-Karasu; return }   # KarasuOS Lab did it on purpose
            Set-State 'problem' 'It stopped' 'Press "Show its window" to see why. Low memory is the usual reason.'
            return
        }
    }
    if ($script:try -and $script:try.IsCompleted) {
        $code = 0
        if ($script:try.Status -eq 'RanToCompletion') { $code = [int]$script:try.Result.StatusCode; $script:try.Result.Dispose() }
        $script:try = $null
        if ($code -eq 200) {
            $how = if ($slow.Checked) { ' (on the processor)' } else { '' }
            if ($share.Checked -and -not (Get-HomeNetwork).Private) { Set-State 'ready' "She's awake, but hidden" 'Laptops are blocked: Windows treats this Wi-Fi as public. Set it to Private network in Wi-Fi settings.' }
            else { Set-State 'ready' "She's awake" "Tested, and she can answer$how. You can minimize this window." }
        }
        elseif ($code -eq 401) { Set-State 'problem' 'Wrong key' 'Another AI is running with a different key. Press Start to replace it.'; return }
        elseif (-not $slow.Checked) {
            # The graphics chip ran out of memory. The processor needs none of it.
            Stop-Karasu
            $slow.Checked = $true
            Start-Sleep -Milliseconds 800
            Start-Karasu
            Set-State 'loading' 'Trying another way...' 'The graphics chip ran out of memory, so she is using the processor instead.'
            return
        }
        else { Set-State 'problem' "She can't think" 'There is too little free memory. Close some programs, then press Start.'; return }
    }
    if (-not $script:ask) { $script:ask = $http.GetAsync("http://$($script:ip):$port/health") }
}

$copy.Add_Click({ if ($addr.Text) { [Windows.Forms.Clipboard]::SetText($addr.Text); $copy.Text = 'Copied' } })
$show.Add_Click({
    if ($script:hide) { $keyText.Text = '(hidden)'; $show.Text = 'Show'; $script:hide = $null }
    else { $keyText.Text = ([IO.File]::ReadAllText($keyFile)).Trim(); $show.Text = 'Hide'; $script:hide = (Get-Date).AddMinutes(2) }
})
$share.Add_Click({
    $on = $share.Checked
    if ($on) {
        $a = [Windows.Forms.MessageBox]::Show("Let other computers on your home network use Karasu's AI?`n`nThis opens port $port in Windows Firewall for your own network only, never the internet. The key is still needed. Windows will ask for permission.", 'Karasu AI', 'YesNo', 'Question')
        if ($a -ne 'Yes') { $share.Checked = $false; return }
    }
    $exe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $what = if ($on) { '-ShareOn' } else { '-ShareOff' }
    $code = 1
    try { $code = (Start-Process $exe -Verb RunAs -WindowStyle Hidden -Wait -PassThru -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}" {1}' -f $PSCommandPath, $what) -ErrorAction Stop).ExitCode } catch { }
    if ($code -ne 0) {
        $share.Checked = -not $on
        [void][Windows.Forms.MessageBox]::Show('Nothing was changed, because Windows did not allow it.', 'Karasu AI')
        return
    }
    if ($on) { [IO.File]::WriteAllText($shareFile, 'on') } else { Remove-Item -LiteralPath $shareFile -ErrorAction SilentlyContinue }
    Stop-Karasu
    Start-Sleep -Milliseconds 800
    Start-Karasu
})
$lab.Add_Click({
    # Opens it, or sets it up first when it is missing or older. Windows asks for administrator rights.
    $exe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $old = -not (Test-Path $labDone) -or ((Test-Path $labNew) -and (Get-FileHash $labNew).Hash -ne (Get-FileHash $labDone).Hash)
    $line = if ($old) { '-NoProfile -ExecutionPolicy Bypass -File "{0}" -Install' -f $labNew } else { '-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $labDone }
    try { Start-Process $exe -Verb RunAs -WindowStyle Hidden -ArgumentList $line -ErrorAction Stop } catch { }
})
$go.Add_Click({ if ($script:state -in 'loading', 'ready') { Stop-Karasu } else { Stop-Karasu; Start-Karasu } })
$peek.Add_Click({
    $w = [IntPtr]::Zero
    if (Test-Path $engineWindow) { try { $w = [IntPtr][int64]([IO.File]::ReadAllText($engineWindow)) } catch { } }
    if ($script:shell -and -not $script:shell.HasExited -and $w -ne [IntPtr]::Zero -and [Karasu.Win]::IsWindow($w)) {
        if ($peek.Text -eq 'Hide its window') { [void][Karasu.Win]::ShowWindow($w, 0); $peek.Text = 'Show its window' }
        else { [void][Karasu.Win]::ShowWindow($w, 9); [void][Karasu.Win]::SetForegroundWindow($w); $peek.Text = 'Hide its window' }
    }
    else { $peek.Text = 'Show its window'; [void][Windows.Forms.MessageBox]::Show('There is no engine window that I started. If the AI is running, it was started somewhere else.', 'Karasu AI') }
})
$form.Add_FormClosing({
    param($sender, $e)
    if ($script:state -in 'loading', 'ready') {
        $a = [Windows.Forms.MessageBox]::Show("Stop Karasu's AI too?`n`nYes: stop it and free the memory.`nNo: leave it running.", 'Karasu AI', 'YesNoCancel', 'Question')
        if ($a -eq 'Cancel') { $e.Cancel = $true } elseif ($a -eq 'Yes') { Stop-Karasu }
    }
    elseif ($script:shell -and -not $script:shell.HasExited) { Stop-Karasu }      # no hidden window stays behind
})

$timer = New-Object Windows.Forms.Timer
$timer.Interval = 1500
$timer.Add_Tick({ Update-State })
$form.Add_Shown({ [void][Karasu.Win]::ShowWindow($form.Handle, 9); [void][Karasu.Win]::SetForegroundWindow($form.Handle); $form.Activate(); Update-State; Start-Karasu; $timer.Start() })
if ($script:ip) { $addr.Text = "http://$($script:ip):$port" }
Set-State 'stopped' 'Asleep' ''
[void]$form.ShowDialog()
$timer.Stop(); $http.Dispose(); $thinker.Dispose(); try { $mutex.ReleaseMutex() } catch { }
