# Mở dashboard trên máy chủ qua đường hầm SSH, không phải gõ mật khẩu.
#
#   Bấm đúp scripts\dashboard.cmd, hoặc chạy: .\scripts\dashboard.cmd [-Port 8001] [-NoBrowser]
#
# Cần STOCK_IP, STOCK_USER, STOCK_PASS ở biến môi trường. Bấm Ctrl+C để đóng.
param([int]$Port = 8000, [switch]$NoBrowser)

$ErrorActionPreference = 'Stop'
$missing = 'STOCK_IP', 'STOCK_USER', 'STOCK_PASS' | Where-Object { -not [Environment]::GetEnvironmentVariable($_) }
if ($missing) { Write-Host "Thiếu biến môi trường: $($missing -join ', ')"; exit 2 }

$folder = Join-Path $HOME '.stock-analysis'
$known = Join-Path $folder 'known_hosts'
if (-not (Test-Path $known)) {
    Write-Host 'Chưa có khóa của máy chủ. Hãy chạy trước: uv run python scripts/deploy.py --dry-run'
    exit 2
}
# deploy.py lưu khóa máy chủ dưới tên đã băm, nên phải chỉ cho ssh đúng tên đó.
$name = ((Get-Content $known -TotalCount 1) -split ' ')[0]

# ssh gọi file này để lấy mật khẩu. File chỉ đọc biến môi trường, không chứa mật khẩu.
$askpass = Join-Path $folder 'askpass.cmd'
Set-Content $askpass '@powershell -NoProfile -Command "[Console]::Out.Write($env:STOCK_PASS)"' -Encoding ascii

if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
    try { $alive = (Invoke-RestMethod "http://localhost:$Port/healthz" -TimeoutSec 5).status -eq 'alive' } catch { $alive = $false }
    if ($alive) {
        Write-Host "Dashboard đã mở sẵn: http://localhost:$Port"
        if (-not $NoBrowser) { Start-Process "http://localhost:$Port" }
        exit 0
    }
    Write-Host "Cổng $Port đang bị phần mềm khác dùng. Hãy thử: .\scripts\dashboard.cmd -Port $($Port + 1)"
    exit 1
}

$old = $env:SSH_ASKPASS, $env:SSH_ASKPASS_REQUIRE
$ssh = $null
try {
    $env:SSH_ASKPASS = $askpass
    $env:SSH_ASKPASS_REQUIRE = 'force'
    $ssh = Start-Process ssh -NoNewWindow -PassThru -ArgumentList @(
        '-N', '-L', "${Port}:127.0.0.1:8000",
        '-o', 'ExitOnForwardFailure=yes', '-o', 'ServerAliveInterval=30',
        '-o', 'NumberOfPasswordPrompts=1', '-o', 'StrictHostKeyChecking=yes',
        '-o', "`"UserKnownHostsFile=\`"$($known -replace '\\', '/')\`"`"",
        '-o', "HostKeyAlias=$name", "$env:STOCK_USER@$env:STOCK_IP"
    )
    $null = $ssh.Handle  # giữ để đọc được mã thoát
    Write-Host 'Đang kết nối...'
    $ready = $false
    $deadline = (Get-Date).AddSeconds(40)
    while (-not $ready -and -not $ssh.HasExited -and (Get-Date) -lt $deadline) {
        Start-Sleep -Milliseconds 700
        try {
            $null = Invoke-WebRequest "http://localhost:$Port/healthz" -UseBasicParsing -TimeoutSec 5
            $ready = -not $ssh.HasExited
        } catch { }
    }
    if (-not $ready) {
        Write-Host 'Không mở được dashboard. Xem lỗi của ssh ở trên; kiểm tra mạng và ba biến STOCK_*.'
        exit 1
    }
    Write-Host "Dashboard: http://localhost:$Port  (giữ cửa sổ này mở, bấm Ctrl+C để đóng)"
    if (-not $NoBrowser) { Start-Process "http://localhost:$Port" }
    $ssh.WaitForExit()
    Write-Host 'Kết nối đã đóng.'
} finally {
    if ($ssh -and -not $ssh.HasExited) { $ssh.Kill() }
    $env:SSH_ASKPASS, $env:SSH_ASKPASS_REQUIRE = $old
}