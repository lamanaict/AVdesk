
Write-Host "=== DEEP USB & NETWORK DETECTION ===" -ForegroundColor Cyan

# USB Storage
Write-Host "`n--- USB Storage Drives ---" -ForegroundColor Yellow
Get-Disk | Where-Object { $_.BusType -eq "USB" } | ForEach-Object {
    $sizeGB = [math]::Round($_.Size / 1GB, 2)
    Write-Host "Drive: $($_.FriendlyName) | Size: ${sizeGB}GB | Health: $($_.HealthStatus) | Type: $($_.PartitionStyle)"
    Get-Partition -DiskNumber $_.DiskNumber -EA SilentlyContinue | ForEach-Object {
        $vol = Get-Volume -Partition $_ -EA SilentlyContinue
        $totalG = [math]::Round($_.Size / 1GB, 2)
        $freeG = if($vol) { [math]::Round($vol.SizeRemaining / 1GB, 2) } else { 0 }
        $usedG = [math]::Round($totalG - $freeG, 2)
        $pct = if($totalG -gt 0) { [math]::Round($usedG / $totalG * 100, 1) } else { 0 }
        Write-Host "  Partition: Label=$($vol.FileSystemLabel) Total=${totalG}GB Used=${usedG}GB Free=${freeG}GB ($pct% used) FS=$($vol.FileSystem)"
    }
}

# Printers
Write-Host "`n--- Printers ---" -ForegroundColor Yellow
Get-Printer | ForEach-Object {
    Write-Host "Printer: $($_.Name) | Driver: $($_.DriverName) | Port: $($_.PortName) | Shared: $($_.Shared)"
}
Get-PnpDevice -Class "Printer" -EA SilentlyContinue | ForEach-Object {
    Write-Host "PnP Printer: $($_.FriendlyName) | Manufacturer: $($_.Manufacturer) | Status: $($_.Status)"
}

# USB Network Adapters (dongles, tethering)
Write-Host "`n--- USB Network Adapters / Dongles / Tethering ---" -ForegroundColor Yellow
Get-PnpDevice -Class "Net" -EA SilentlyContinue | Where-Object { $_.InstanceId -like "*USB*" } | ForEach-Object {
    Write-Host "USB Net: $($_.FriendlyName) | DeviceID: $($_.DeviceID) | Status: $($_.Status)"
}

# RNDIS / CDC / NCM (phone tethering)
Get-NetAdapter -EA SilentlyContinue | Where-Object { $_.InterfaceDescription -match "RNDIS|CDC|NCM|Remote" } | ForEach-Object {
    Write-Host "Tether/RNDIS: $($_.Name) | Desc: $($_.InterfaceDescription) | Speed: $($_.LinkSpeed) | Status: $($_.Status)"
    Get-NetIPAddress -InterfaceIndex $_.ifIndex -EA SilentlyContinue | Where-Object { $_.AddressFamily -eq "IPv4" } | ForEach-Object {
        Write-Host "  IP: $($_.IPAddress)"
    }
}

# All network adapters with speed
Write-Host "`n--- All Network Adapters ---" -ForegroundColor Yellow
Get-NetAdapter -EA SilentlyContinue | ForEach-Object {
    Write-Host "Adapter: $($_.Name) | Speed: $($_.LinkSpeed) | Status: $($_.Status) | MAC: $($_.MacAddress)"
    Get-NetIPAddress -InterfaceIndex $_.ifIndex -EA SilentlyContinue | Where-Object { $_.AddressFamily -eq "IPv4" } | ForEach-Object {
        Write-Host "  IP: $($_.IPAddress)/$($_.PrefixLength)"
    }
}

# Network usage
Write-Host "`n--- Network Usage Stats ---" -ForegroundColor Yellow
Get-NetAdapterStatistics -EA SilentlyContinue | ForEach-Object {
    $sentMB = [math]::Round($_.SentBytes / 1MB, 2)
    $recvMB = [math]::Round($_.ReceivedBytes / 1MB, 2)
    Write-Host "$($_.Name): Sent=${sentMB}MB Received=${recvMB}MB"
}

# Internet speed test
Write-Host "`n--- Internet Speed Test ---" -ForegroundColor Yellow
$sw = [System.Diagnostics.Stopwatch]::StartNew()
try {
    $wc = New-Object System.Net.WebClient
    $data = $wc.DownloadData("http://speedtest.tele2.net/1MB.zip")
    $sw.Stop()
    $ms = $sw.ElapsedMilliseconds
    $mbps = [math]::Round(8 / ($ms / 1000), 2)
    Write-Host "Download 1MB: ${ms}ms (~${mbps} Mbps)"
} catch {
    Write-Host "Speed test failed: $($_.Exception.Message)"
}
$tcpTest = Test-NetConnection -ComputerName "8.8.8.8" -Port 53 -WarningAction SilentlyContinue
Write-Host "Ping 8.8.8.8: $($tcpTest.PingReplyDetails.RoundtripTime)ms"

# Phone / Mobile detection
Write-Host "`n--- Phone / Mobile Devices ---" -ForegroundColor Yellow
Get-PnpDevice -EA SilentlyContinue | Where-Object { $_.FriendlyName -match "Phone|Android|iPhone|iPad|MTP|ADB|WinUSB|Portable" } | ForEach-Object {
    Write-Host "Mobile: $($_.FriendlyName) | Class: $($_.Class) | Status: $($_.Status) | Manufacturer: $($_.Manufacturer)"
}

# USB Hub / Composite
Write-Host "`n--- USB Hubs & Composite Devices ---" -ForegroundColor Yellow
Get-PnpDevice -Class "USB" -EA SilentlyContinue | ForEach-Object {
    Write-Host "USB: $($_.FriendlyName) | Class: $($_.Class) | Status: $($_.Status)"
}

Write-Host "`n=== DETECTION COMPLETE ===" -ForegroundColor Cyan
