# Deep USB, Network, and Device Detection Script
# Run with: powershell -NoProfile -ExecutionPolicy Bypass -File detect_devices.ps1

Write-Host "======================================================="
Write-Host "  AV Control v3 - Deep Device & Network Detection"
Write-Host "======================================================="
Write-Host ""

# ── USB Devices ──
Write-Host "=== USB DEVICES ==="
Get-PnpDevice | Where-Object { $_.InstanceId -like "USB*" -or $_.Class -eq "USB" } | ForEach-Object {
    Write-Host "Name: $($_.FriendlyName)"
    Write-Host "  DeviceID: $($_.DeviceID)"
    Write-Host "  Class: $($_.Class)"
    Write-Host "  Status: $($_.Status)"
    Write-Host "  Manufacturer: $($_.Manufacturer)"
    Write-Host ""
}

# ── USB Storage Drives ──
Write-Host "=== USB STORAGE DRIVES ==="
Get-Disk | Where-Object { $_.BusType -eq "USB" } | ForEach-Object {
    $sizeGB = [math]::Round($_.Size / 1GB, 2)
    $partitions = Get-Partition -DiskNumber $_.DiskNumber -ErrorAction SilentlyContinue
    Write-Host "Disk: $($_.FriendlyName)"
    Write-Host "  Size: $sizeGB GB"
    Write-Host "  Health: $($_.HealthStatus)"
    Write-Host "  Partition Style: $($_.PartitionStyle)"
    $partitions | ForEach-Object {
        $vol = Get-Volume -Partition $_ -ErrorAction SilentlyContinue
        $totalGB = [math]::Round($_.Size / 1GB, 2)
        $freeGB = if($vol) { [math]::Round($_.SizeRemaining / 1GB, 2) } else { "N/A" }
        Write-Host "  Partition: Label=$($vol.FileSystemLabel) Total=${totalGB}GB Free=${freeGB}GB FileSystem=$($vol.FileSystem)"
    }
    Write-Host ""
}

# ── Printers ──
Write-Host "=== PRINTERS ==="
Get-Printer | ForEach-Object {
    Write-Host "Printer: $($_.Name)"
    Write-Host "  Driver: $($_.DriverName)"
    Write-Host "  Port: $($_.PortName)"
    Write-Host "  Type: $($_.Type)"
    Write-Host "  Shared: $($_.Shared)"
    Write-Host ""
}

# ── USB Printers specifically ──
Get-PnpDevice | Where-Object { $_.Class -eq "Printer" -or $_.Class -eq "USB" } | Where-Object { $_.FriendlyName -like "*print*" -or $_.FriendlyName -like "*printer*" } | ForEach-Object {
    Write-Host "USB Printer: $($_.FriendlyName)"
    Write-Host "  Manufacturer: $($_.Manufacturer)"
    Write-Host "  Status: $($_.Status)"
    Write-Host ""
}

# ── Network Adapters with Speed ──
Write-Host "=== NETWORK ADAPTERS & SPEED ==="
Get-NetAdapter | ForEach-Object {
    Write-Host "Adapter: $($_.Name)"
    Write-Host "  Interface: $($_.InterfaceDescription)"
    Write-Host "  Status: $($_.Status)"
    Write-Host "  Link Speed: $($_.LinkSpeed)"
    Write-Host "  MAC: $($_.MacAddress)"
    $ips = Get-NetIPAddress -InterfaceIndex $_.ifIndex -ErrorAction SilentlyContinue | Where-Object { $_.AddressFamily -eq "IPv4" }
    $ips | ForEach-Object { Write-Host "  IP: $($_.IPAddress)/$($_.PrefixLength)" }
    Write-Host ""
}

# ── Internet Connection Speed ──
Write-Host "=== INTERNET SPEED TEST ==="
try {
    $result = Invoke-WebRequest -Uri "http://speedtest.tele2.net/10MB.zip" -UseBasicParsing -TimeoutSec 15
    Write-Host "Download test completed. Length: $($result.RawContentLength) bytes"
} catch {
    Write-Host "Speed test: Using alternative method..."
}
$tcpTest = Test-NetConnection -ComputerName "8.8.8.8" -Port 53 -WarningAction SilentlyContinue
Write-Host "Internet (8.8.8.8:53): Ping=$($tcpTest.PingSucceeded) RTT=$($tcpTest.PingReplyDetails.RoundtripTime)ms"
Write-Host ""

# ── Tethering Detection ──
Write-Host "=== TETHERING & REMOTE NETWORK ==="
Get-NetAdapter | Where-Object { $_.Name -like "*remote*" -or $_.Name -like "*tether*" -or $_.InterfaceDescription -like "*RNDIS*" -or $_.InterfaceDescription -like "*NCM*" -or $_.InterfaceDescription -like "*CDC*" -or $_.Name -like "*Ethernet*" } | ForEach-Object {
    Write-Host "Potential Tether: $($_.Name)"
    Write-Host "  Description: $($_.InterfaceDescription)"
    Write-Host "  Speed: $($_.LinkSpeed)"
    Write-Host "  Status: $($_.Status)"
    Write-Host ""
}

# ── USB Hub / Dongle Detection ──
Write-Host "=== USB DONGLES & ADAPTERS ==="
Get-PnpDevice | Where-Object { $_.Class -eq "Net" -and $_.InstanceId -like "*USB*" } | ForEach-Object {
    Write-Host "USB Network Adapter: $($_.FriendlyName)"
    Write-Host "  DeviceID: $($_.DeviceID)"
    Write-Host "  Status: $($_.Status)"
    Write-Host ""
}

# ── Phone Detection ──
Write-Host "=== PHONE / MOBILE DEVICE ==="
Get-PnpDevice | Where-Object { $_.FriendlyName -like "*phone*" -or $_.FriendlyName -like "*android*" -or $_.FriendlyName -like "*iphone*" -or $_.FriendlyName -like "*ipad*" -or $_.FriendlyName -like "*MTP*" -or $_.FriendlyName -like "*ADB*" -or $_.FriendlyName -like "*WinUSB*" } | ForEach-Object {
    Write-Host "Mobile Device: $($_.FriendlyName)"
    Write-Host "  Class: $($_.Class)"
    Write-Host "  Status: $($_.Status)"
    Write-Host "  Manufacturer: $($_.Manufacturer)"
    Write-Host ""
}

# ── Network Usage Stats ──
Write-Host "=== NETWORK USAGE STATS ==="
Get-NetAdapterStatistics | ForEach-Object {
    $sentMB = [math]::Round($_.SentBytes / 1MB, 2)
    $recvMB = [math]::Round($_.ReceivedBytes / 1MB, 2)
    Write-Host "Adapter: $($_.Name)"
    Write-Host "  Sent: ${sentMB} MB  Received: ${recvMB} MB"
    Write-Host ""
}

Write-Host "=== DETECTION COMPLETE ==="
