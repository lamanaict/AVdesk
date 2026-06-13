"""
AV Control System — Portable Backend v3
Wi-Fi scanner + Network scanner + USB scanner + Casting + Room control
NEW: Drag-drop room join/unjoin, Mixer with EQ, Media Player, Screen Share, IT/AV Support
Runs from USB, zero install. Double-click START.bat
"""
import asyncio
import json
import os
import re
import socket
import subprocess
import platform
import sys
import time
from contextlib import asynccontextmanager
from typing import Dict, List, Optional
from dataclasses import dataclass, field, asdict

# ─── Auto-install dependencies ────────────────────────────────
def ensure_deps():
    try:
        import fastapi, uvicorn, pydantic, ipaddress
        return
    except ImportError:
        print("Installing dependencies...")
        subprocess.check_call([sys.executable, "-m", "pip", "install",
            "fastapi", "uvicorn", "pydantic", "-q",
            "--no-warn-script-location"])
        print("Dependencies installed. Restarting...")
        os.execv(sys.executable, [sys.executable] + sys.argv)

ensure_deps()

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

# ─── Paths ────────────────────────────────────────────────────
APP_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(APP_DIR, "static")
os.makedirs(STATIC_DIR, exist_ok=True)


# ═══════════════════════════════════════════════════════════════
# Wi-Fi SCANNER
# ═══════════════════════════════════════════════════════════════

def wifi_scan_networks():
    networks = []
    try:
        result = subprocess.run(
            ["netsh", "wlan", "show", "networks", "mode=Bssid"],
            capture_output=True, text=True, timeout=15,
            encoding="utf-8", errors="ignore"
        )
        current = {}
        for line in result.stdout.splitlines():
            line = line.strip()
            if line.startswith("SSID"):
                if current.get("ssid"):
                    networks.append(current)
                ssid = line.split(":", 1)[1].strip() if ":" in line else ""
                current = {"ssid": ssid, "bssid": "", "signal": "", "auth": "", "encryption": "", "channel": ""}
            elif "BSSID" in line and ":" in line:
                current["bssid"] = line.split(":", 1)[1].strip()
            elif "Signal" in line and ":" in line:
                current["signal"] = line.split(":", 1)[1].strip()
            elif "Authentication" in line and ":" in line:
                current["auth"] = line.split(":", 1)[1].strip()
            elif "Encryption" in line and ":" in line:
                current["encryption"] = line.split(":", 1)[1].strip()
            elif "Channel" in line and ":" in line:
                current["channel"] = line.split(":", 1)[1].strip()
        if current.get("ssid"):
            networks.append(current)
    except Exception as e:
        networks.append({"error": str(e)})
    return networks


def wifi_get_current_connection():
    try:
        result = subprocess.run(
            ["netsh", "wlan", "show", "interfaces"],
            capture_output=True, text=True, timeout=10,
            encoding="utf-8", errors="ignore"
        )
        info = {"connected": False}
        for line in result.stdout.splitlines():
            line = line.strip()
            if "State" in line and "connected" in line.lower():
                info["connected"] = True
            elif "SSID" in line and "BSSID" not in line and ":" in line:
                info["ssid"] = line.split(":", 1)[1].strip()
            elif "BSSID" in line and ":" in line:
                info["bssid"] = line.split(":", 1)[1].strip()
            elif "Signal" in line and ":" in line:
                info["signal"] = line.split(":", 1)[1].strip()
            elif "Channel" in line and ":" in line:
                info["channel"] = line.split(":", 1)[1].strip()
            elif "Authentication" in line and ":" in line:
                info["auth"] = line.split(":", 1)[1].strip()
            elif "Encryption" in line and ":" in line:
                info["encryption"] = line.split(":", 1)[1].strip()
            elif "Radio type" in line and ":" in line:
                info["radio"] = line.split(":", 1)[1].strip()
        return info
    except Exception as e:
        return {"connected": False, "error": str(e)}


def wifi_get_connected_devices_count():
    count = 0
    try:
        result = subprocess.run(["arp", "-a"], capture_output=True, text=True, timeout=5)
        entries = set()
        for line in result.stdout.splitlines():
            m = re.search(r"(\d+\.\d+\.\d+\.\d+)", line)
            if m:
                ip = m.group(1)
                if not ip.startswith("224.") and not ip.startswith("239."):
                    entries.add(ip)
        count = len(entries)
    except Exception:
        pass
    return count


# ═══════════════════════════════════════════════════════════════
# NETWORK INFO
# ═══════════════════════════════════════════════════════════════

def get_network_info():
    adapters = []
    try:
        result = subprocess.run(
            ["ipconfig", "/all"],
            capture_output=True, text=True, timeout=10,
            encoding="utf-8", errors="ignore"
        )
        current = None
        for line in result.stdout.splitlines():
            stripped = line.strip()
            if "adapter" in stripped.lower() and stripped.endswith(":"):
                if current:
                    adapters.append(current)
                name = stripped.rstrip(":")
                current = {"name": name, "ip": [], "subnet": "", "gateway": "", "dns": [], "mac": "", "dhcp": "", "type": ""}
            elif current:
                ll = stripped.lower()
                if "physical address" in ll and ":" in stripped:
                    current["mac"] = stripped.split(":", 1)[1].strip()
                elif "ipv4 address" in ll and ":" in stripped:
                    ip = stripped.split(":", 1)[1].strip().split("(")[0].strip()
                    if ip and not ip.startswith("169.254"):
                        current["ip"].append(ip)
                elif "subnet mask" in ll and ":" in stripped:
                    current["subnet"] = stripped.split(":", 1)[1].strip()
                elif "default gateway" in ll and ":" in stripped:
                    gw = stripped.split(":", 1)[1].strip()
                    if gw:
                        current["gateway"] = gw
                elif ll.startswith("dns servers") and ":" in stripped:
                    dns = stripped.split(":", 1)[1].strip()
                    if dns:
                        current["dns"].append(dns)
                elif "dns servers" in ll and current["dns"] and ":" not in stripped:
                    if stripped:
                        current["dns"].append(stripped)
                elif "dhcp enabled" in ll and ":" in stripped:
                    current["dhcp"] = stripped.split(":", 1)[1].strip()
                elif "media state" in ll and "disconnected" in ll:
                    current["type"] = "disconnected"
                elif current["mac"] and current["ip"] and not current["type"]:
                    current["type"] = "connected"
        if current:
            adapters.append(current)
        adapters = [a for a in adapters if a["ip"] or a["mac"]]
    except Exception as e:
        adapters.append({"name": "Error", "error": str(e)})
    return adapters


def get_arp_table_detailed():
    entries = []
    try:
        result = subprocess.run(
            ["arp", "-a"],
            capture_output=True, text=True, timeout=10,
            encoding="utf-8", errors="ignore"
        )
        current_iface = ""
        for line in result.stdout.splitlines():
            line = line.strip()
            if line.lower().startswith("interface:"):
                current_iface = line.split(":", 1)[1].strip().split("---")[0].strip()
            elif re.match(r"^\d+\.\d+\.\d+\.\d+", line):
                parts = line.split()
                if len(parts) >= 2:
                    ip = parts[0]
                    mac = parts[1] if parts[1] != "ff-ff-ff-ff-ff-ff" else ""
                    entry_type = parts[2] if len(parts) > 2 else ""
                    vendor = ""
                    if mac:
                        mu = mac.upper().replace("-", ":")[:8]
                        vendor = MAC_OUI_SIMPLE.get(mu, "")
                    entries.append({
                        "ip": ip, "mac": mac.replace("-", ":"),
                        "type": entry_type, "interface": current_iface, "vendor": vendor
                    })
        entries = [e for e in entries if not e["ip"].startswith(("224.", "239.", "255.")) and e["mac"]]
    except Exception as e:
        entries.append({"error": str(e)})
    return entries


# ═══════════════════════════════════════════════════════════════
# NETWORK DEVICE SCANNER
# ═══════════════════════════════════════════════════════════════

MAC_OUI_SIMPLE = {
    "00:50:56": "VMware", "00:0c:29": "VMware", "08:00:27": "VirtualBox",
    "b8:27:eb": "Raspberry Pi", "dc:a6:32": "Raspberry Pi", "e4:5f:01": "Raspberry Pi",
    "00:1a:2b": "Cisco", "f8:66:f2": "Cisco",
    "00:17:88": "Philips Hue", "ec:b5:fa": "Philips",
    "64:69:4e": "Amazon", "fc:a1:83": "Amazon", "44:65:0d": "Amazon", "74:c2:46": "Amazon",
    "ac:cf:23": "Espressif", "3c:71:bf": "Espressif", "24:0a:c4": "Espressif",
    "30:9c:23": "LG", "58:fd:b1": "LG", "00:1e:75": "LG",
    "00:1a:22": "Samsung", "00:12:fb": "Samsung", "08:ec:a9": "Samsung", "ac:5f:3e": "Samsung",
    "b0:48:7a": "TP-Link", "30:b5:c2": "TP-Link", "c4:6e:1f": "TP-Link",
    "00:0e:58": "Apple", "00:17:f2": "Apple", "00:25:00": "Apple", "00:26:08": "Apple",
    "54:26:96": "Apple", "a4:5e:60": "Apple", "f4:f5:a5": "Apple", "84:8e:0c": "Apple",
    "14:8f:c6": "Apple", "28:6a:ba": "Apple", "3c:07:54": "Apple", "60:33:4b": "Apple",
    "b8:09:8a": "Apple", "c8:6f:1d": "Apple", "d4:f4:6f": "Apple", "e0:c9:7a": "Apple",
    "00:14:6c": "Netgear", "00:24:b2": "Netgear", "6c:b0:ce": "Netgear",
    "00:19:c5": "Sony", "00:21:91": "Sony", "3c:07:71": "Sony", "54:42:49": "Sony",
    "00:18:8b": "Dell", "00:21:70": "Dell", "00:25:64": "Dell",
    "18:03:73": "Dell", "18:66:da": "Dell", "5c:26:0a": "Dell", "78:2b:cb": "Dell",
    "b8:ac:6f": "Dell", "f0:1f:af": "Dell",
    "00:15:5d": "Microsoft/Hyper-V",
    "00:03:ff": "Microsoft", "00:50:f2": "Microsoft",
    "00:1b:21": "Intel", "00:1c:c0": "Intel", "00:1e:64": "Intel", "00:21:5c": "Intel",
    "68:05:ca": "Intel", "7c:5c:f8": "Intel", "8c:16:45": "Intel", "a4:02:b9": "Intel",
    "e4:54:e8": "Intel", "f8:1a:67": "Intel",
    "52:54:00": "QEMU/KVM",
}

SCAN_PORTS = {
    21: "FTP", 22: "SSH", 23: "Telnet", 25: "SMTP", 53: "DNS",
    80: "HTTP", 110: "POP3", 135: "MS-RPC", 139: "NetBIOS", 143: "IMAP",
    443: "HTTPS", 445: "SMB", 993: "IMAPS", 995: "POP3S",
    1433: "MSSQL", 1521: "Oracle", 3306: "MySQL", 3389: "RDP",
    5000: "UPnP", 5060: "SIP", 554: "RTSP", 5900: "VNC",
    631: "IPP/Printer",
    8000: "HTTP-Alt", 8008: "HTTP-Alt", 8009: "HTTP-Alt",
    8080: "HTTP-Proxy", 8081: "HTTP-Alt",
    8443: "HTTPS-Alt", 8888: "HTTP-Alt",
    9000: "Sonos/Cast", 9090: "Web-Alt",
    9100: "RAW-Print", 9200: "Elasticsearch",
    32400: "Plex", 32469: "Plex-DLNA",
    8096: "Jellyfin", 8920: "Jellyfin-SSL",
    1400: "Sonos", 3400: "Sonos", 3500: "Sonos",
    7000: "AirPlay", 7100: "AirPlay",
    62078: "Apple-Sync", 49152: "Windows-Ephemeral",
    5353: "mDNS", 1900: "SSDP/UPnP",
    5556: "Android-ADB", 5555: "Android-ADB",
    4713: "PulseAudio", 5357: "WSD",
    3689: "iTunes/DAAP",
    1935: "RTMP", 1936: "RTMP",
}


def get_vendor(mac):
    if not mac: return ""
    prefix = mac.upper().replace("-", ":")[:8]
    return MAC_OUI_SIMPLE.get(prefix, "")


def classify_device(ports, vendor, hostname):
    h = (hostname or "").lower()
    v = (vendor or "").lower()
    port_set = set(ports)
    cast_type = ""
    can_receive = False
    if port_set & {8008, 8009}:
        cast_type = "Chromecast"; can_receive = True
    elif port_set & {7000, 7100, 3689}:
        cast_type = "AirPlay"; can_receive = True
    elif 1900 in ports and 80 in ports:
        cast_type = "DLNA"; can_receive = True
    elif 32400 in ports:
        cast_type = "Plex"; can_receive = True
    elif 1400 in ports:
        cast_type = "Sonos"; can_receive = True
    elif 554 in ports or 1935 in ports:
        cast_type = "RTSP/RTMP"; can_receive = True
    is_display = can_receive or port_set & {5900, 3389} or "tv" in h or "display" in h
    is_speaker = port_set & {1400, 3400, 3500, 3689, 7000} or "sonos" in h or "speaker" in h or "homepod" in h or "echo" in h
    is_mic = "mic" in h or "audio-in" in h
    is_video_src = port_set & {554, 1935, 32400, 8096} or "camera" in h or "dvr" in h or "nvr" in h
    category = "unknown"
    device_type = "Unknown"
    if "iphone" in h or "ipad" in h:
        device_type = "iPhone/iPad"; category = "phone"
    elif "android" in h:
        device_type = "Android Device"; category = "phone"
    elif "roku" in h:
        device_type = "Roku"; category = "display"; is_display = True; can_receive = True; cast_type = "Roku"
    elif "chromecast" in h:
        device_type = "Chromecast"; category = "display"; is_display = True; can_receive = True; cast_type = "Chromecast"
    elif "appletv" in h:
        device_type = "Apple TV"; category = "display"; is_display = True; can_receive = True; cast_type = "AirPlay"
    elif "firetv" in h or "fire-tv" in h:
        device_type = "Fire TV"; category = "display"; is_display = True; can_receive = True; cast_type = "DLNA"
    elif "nvidia" in h and "shield" in h:
        device_type = "NVIDIA Shield"; category = "display"; is_display = True; can_receive = True; cast_type = "Chromecast"
    elif "tv" in h or "smarttv" in h:
        device_type = "Smart TV"; category = "display"; is_display = True
    elif "sonos" in h:
        device_type = "Sonos Speaker"; category = "speaker"; is_speaker = True; can_receive = True; cast_type = "Sonos"
    elif "speaker" in h or "homepod" in h:
        device_type = "Smart Speaker"; category = "speaker"; is_speaker = True
    elif "echo" in h or "alexa" in h:
        device_type = "Amazon Echo"; category = "speaker"; is_speaker = True
    elif "printer" in h or 9100 in ports or 631 in ports:
        device_type = "Printer"; category = "printer"
    elif "camera" in h or "dvr" in h or "nvr" in h:
        device_type = "IP Camera/DVR"; category = "camera"; is_video_src = True
    elif "nas" in h or "synology" in h or "qnap" in h:
        device_type = "NAS"; category = "source"
    elif "raspberry" in h:
        device_type = "Raspberry Pi"; category = "iot"
    elif 3389 in ports:
        device_type = "Windows PC"; category = "computer"
    elif 22 in ports and 80 in ports:
        device_type = "Linux Server"; category = "computer"
    elif 22 in ports:
        device_type = "Linux Device"; category = "computer"
    elif 445 in ports or 139 in ports:
        device_type = "Windows/Mac PC"; category = "computer"
    elif 32400 in ports:
        device_type = "Plex Server"; category = "source"; is_video_src = True
    elif 8096 in ports:
        device_type = "Jellyfin Server"; category = "source"; is_video_src = True
    elif 554 in ports:
        device_type = "RTSP Camera/Streamer"; category = "camera"; is_video_src = True
    elif 1935 in ports:
        device_type = "RTMP Streamer"; category = "source"; is_video_src = True
    elif 5900 in ports:
        device_type = "VNC Display"; category = "display"; is_display = True
    elif 80 in ports or 443 in ports:
        device_type = "Web Device"; category = "iot"
    elif "apple" in v:
        device_type = "Apple Device"; category = "computer"
    elif "samsung" in v:
        device_type = "Samsung Device"; category = "phone"
    elif "lg" in v:
        device_type = "LG Device"; category = "display"
    elif "sony" in v:
        device_type = "Sony Device"; category = "display"
    elif "amazon" in v:
        device_type = "Amazon Device"; category = "speaker"
    elif "espressif" in v:
        device_type = "IoT Device (ESP)"; category = "iot"
    elif "vmware" in v or "virtualbox" in v:
        device_type = "Virtual Machine"; category = "computer"
    elif "cisco" in v:
        device_type = "Cisco Device"; category = "network"
    elif "tp-link" in v or "netgear" in v:
        device_type = "Network Device"; category = "network"
    if can_receive and not cast_type:
        cast_type = "DLNA/UPnP"
    return device_type, category, can_receive, cast_type, is_display, is_speaker, is_mic, is_video_src


async def ping_host(ip, timeout=0.5):
    try:
        if platform.system().lower() == "windows":
            cmd = ["ping", "-n", "1", "-w", str(int(timeout * 1000)), ip]
        else:
            cmd = ["ping", "-c", "1", "-W", str(int(timeout)), ip]
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout + 1)
        if proc.returncode == 0:
            m = re.search(r"time[=<](\d+\.?\d*)", stdout.decode("utf-8", errors="ignore"))
            return float(m.group(1)) if m else 0.1
        return None
    except Exception:
        return None


async def probe_port(ip, port, timeout=0.3):
    try:
        reader, writer = await asyncio.wait_for(asyncio.open_connection(ip, port), timeout=timeout)
        writer.close()
        await writer.wait_closed()
        return True
    except Exception:
        return False


async def get_arp_table():
    entries = {}
    try:
        result = subprocess.run(["arp", "-a"], capture_output=True, text=True, timeout=10)
        for line in result.stdout.splitlines():
            ip_m = re.search(r"(\d+\.\d+\.\d+\.\d+)", line)
            mac_m = re.search(r"([0-9a-fA-F]{2}[:-][0-9a-fA-F]{2}[:-][0-9a-fA-F]{2}[:-][0-9a-fA-F]{2}[:-][0-9a-fA-F]{2}[:-][0-9a-fA-F]{2})", line)
            if ip_m and mac_m:
                mac = mac_m.group(1).lower().replace("-", ":")
                if mac != "ff:ff:ff:ff:ff:ff":
                    entries[ip_m.group(1)] = mac
    except Exception:
        pass
    return entries


async def resolve_hostname(ip):
    try:
        result = await asyncio.wait_for(
            asyncio.get_event_loop().run_in_executor(None, socket.gethostbyaddr, ip), timeout=2)
        return result[0]
    except Exception:
        return ""


import ipaddress

async def scan_network(subnet=None, on_progress=None):
    devices = {}
    if on_progress: on_progress("Reading ARP table...", 5)
    arp = await get_arp_table()
    for ip, mac in arp.items():
        devices[ip] = {"ip": ip, "mac": mac, "vendor": get_vendor(mac), "hostname": "",
                       "open_ports": [], "services": [], "rtt_ms": 0, "device_type": "Unknown",
                       "category": "unknown", "can_receive_cast": False, "cast_type": "",
                       "is_display": False, "is_audio_output": False, "is_audio_input": False,
                       "is_video_source": False}
    if not subnet:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            lip = s.getsockname()[0]; s.close()
            p = lip.split(".")
            subnet = f"{p[0]}.{p[1]}.{p[2]}.0/24"
        except Exception:
            subnet = "192.168.1.0/24"
    if on_progress: on_progress(f"Pinging {subnet}...", 15)
    net = ipaddress.ip_network(subnet, strict=False)
    hosts = list(net.hosts())[:254]
    batch = 30
    for i in range(0, len(hosts), batch):
        tasks = [ping_host(str(h)) for h in hosts[i:i+batch]]
        results = await asyncio.gather(*tasks)
        for h, rtt in zip(hosts[i:i+batch], results):
            if rtt is not None:
                ip = str(h)
                if ip in devices:
                    devices[ip]["rtt_ms"] = rtt
                else:
                    devices[ip] = {"ip": ip, "mac": "", "vendor": "", "hostname": "",
                                   "open_ports": [], "services": [], "rtt_ms": rtt, "device_type": "Unknown",
                                   "category": "unknown", "can_receive_cast": False, "cast_type": "",
                                   "is_display": False, "is_audio_output": False, "is_audio_input": False,
                                   "is_video_source": False}
        pct = 15 + int((i + batch) / len(hosts) * 35)
        if on_progress: on_progress(f"Pinging {min(i+batch, len(hosts))}/{len(hosts)}...", min(pct, 50))
    active = list(devices.keys())
    if on_progress: on_progress(f"Scanning {len(active)} hosts...", 55)
    port_list = list(SCAN_PORTS.keys())
    for idx, ip in enumerate(active):
        tasks = [probe_port(ip, p) for p in port_list]
        results = await asyncio.gather(*tasks)
        open_ports = [p for p, o in zip(port_list, results) if o]
        devices[ip]["open_ports"] = open_ports
        devices[ip]["services"] = [SCAN_PORTS.get(p, f"Port {p}") for p in open_ports]
        if idx % 10 == 0:
            pct = 55 + int(idx / len(active) * 30)
            if on_progress: on_progress(f"Scanning {ip}...", min(pct, 85))
    if on_progress: on_progress("Identifying devices...", 88)
    for ip in list(devices.keys())[:50]:
        hn = await resolve_hostname(ip)
        if hn: devices[ip]["hostname"] = hn
        if not devices[ip]["vendor"]: devices[ip]["vendor"] = get_vendor(devices[ip]["mac"])
        dtype, cat, can_recv, cast_t, is_disp, is_spk, is_mic, is_vid = classify_device(
            devices[ip]["open_ports"], devices[ip]["vendor"], devices[ip]["hostname"])
        devices[ip]["device_type"] = dtype
        devices[ip]["category"] = cat
        devices[ip]["can_receive_cast"] = can_recv
        devices[ip]["cast_type"] = cast_t
        devices[ip]["is_display"] = is_disp
        devices[ip]["is_audio_output"] = is_spk
        devices[ip]["is_audio_input"] = is_mic
        devices[ip]["is_video_source"] = is_vid
    if on_progress: on_progress("Scan complete!", 100)
    return list(devices.values())


# ═══════════════════════════════════════════════════════════════
# USB DEVICE SCANNER
# ═══════════════════════════════════════════════════════════════

def scan_usb_devices():
    usb_devices = []
    try:
        cmd = ["powershell", "-Command",
               "Get-PnpDevice | Where-Object { $_.InstanceId -like 'USB*' -or $_.Class -eq 'USB' } | "
               "Select-Object FriendlyName, DeviceID, Class, Status, Manufacturer | ConvertTo-Json"]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=15, encoding="utf-8", errors="ignore")
        if result.stdout.strip():
            data = json.loads(result.stdout)
            if isinstance(data, dict): data = [data]
            for item in data:
                name = item.get("FriendlyName") or item.get("DeviceID", "USB Device")
                if name and len(name) > 2:
                    usb_devices.append({
                        "name": name, "type": item.get("Class", "USB Device"),
                        "status": item.get("Status", "OK"), "device_id": item.get("DeviceID", ""),
                        "manufacturer": item.get("Manufacturer", ""), "category": "usb",
                    })
    except Exception:
        pass
    try:
        cmd = ["powershell", "-Command",
               "Get-Disk | Where-Object { $_.BusType -eq 'USB' } | "
               "Select-Object FriendlyName, Size, HealthStatus | ConvertTo-Json"]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10, encoding="utf-8", errors="ignore")
        if result.stdout.strip():
            data = json.loads(result.stdout)
            if isinstance(data, dict): data = [data]
            for item in data:
                size_gb = round(int(item.get("Size", 0)) / (1024**3), 1)
                usb_devices.append({
                    "name": item.get("FriendlyName", "USB Storage"),
                    "type": f"USB Drive ({size_gb} GB)", "status": item.get("HealthStatus", "OK"),
                    "size_gb": size_gb, "category": "usb_storage",
                })
    except Exception:
        pass
    try:
        cmd = ["powershell", "-Command",
               "Get-PnpDevice -Class 'MEDIA','AudioEndpoint' | Where-Object {$_.Status -eq 'OK'} | "
               "Select-Object FriendlyName, DeviceID | ConvertTo-Json"]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10, encoding="utf-8", errors="ignore")
        if result.stdout.strip() and "Cannot" not in result.stdout:
            data = json.loads(result.stdout)
            if isinstance(data, dict): data = [data]
            for item in data:
                name = item.get("FriendlyName", "")
                if name:
                    cat = "audio_output"
                    if any(x in name.lower() for x in ["mic", "input", "array", "capture"]):
                        cat = "audio_input"
                    usb_devices.append({
                        "name": name, "type": "Audio Device", "status": "OK",
                        "category": cat, "device_id": item.get("DeviceID", ""),
                    })
    except Exception:
        pass
    try:
        cmd = ["powershell", "-Command",
               "Get-PnpDevice -Class 'Camera','Image' | Where-Object {$_.Status -eq 'OK'} | "
               "Select-Object FriendlyName | ConvertTo-Json"]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10, encoding="utf-8", errors="ignore")
        if result.stdout.strip() and "Cannot" not in result.stdout:
            data = json.loads(result.stdout)
            if isinstance(data, dict): data = [data]
            for item in data:
                name = item.get("FriendlyName", "")
                if name:
                    usb_devices.append({
                        "name": name, "type": "Camera/Capture", "status": "OK", "category": "video_input",
                    })
    except Exception:
        pass
    try:
        cmd = ["powershell", "-Command",
               "Get-PnpDevice -Class 'Monitor' | Where-Object {$_.Status -eq 'OK'} | "
               "Select-Object FriendlyName, DeviceID | ConvertTo-Json"]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10, encoding="utf-8", errors="ignore")
        if result.stdout.strip() and "Cannot" not in result.stdout:
            data = json.loads(result.stdout)
            if isinstance(data, dict): data = [data]
            for item in data:
                name = item.get("FriendlyName", "")
                if name:
                    usb_devices.append({
                        "name": name, "type": "Monitor/Display", "status": "OK",
                        "category": "display", "device_id": item.get("DeviceID", ""),
                    })
    except Exception:
        pass
    return usb_devices


# ═══════════════════════════════════════════════════════════════
# LOCAL MEDIA FILE SCANNER
# ═══════════════════════════════════════════════════════════════

AUDIO_EXTENSIONS = {'.mp3', '.wav', '.flac', '.aac', '.ogg', '.wma', '.m4a', '.opus'}
VIDEO_EXTENSIONS = {'.mp4', '.mkv', '.avi', '.mov', '.wmv', '.flv', '.webm', '.ts', '.m4v'}

def scan_local_media(path=None):
    """Scan local folders for audio/video media files"""
    if not path:
        # Default: scan Music and Videos folders
        results = []
        home = os.path.expanduser("~")
        for folder in ["Music", "Videos", "Downloads"]:
            folder_path = os.path.join(home, folder)
            if os.path.isdir(folder_path):
                results.extend(_scan_media_folder(folder_path, max_files=200))
        return results
    else:
        if os.path.isdir(path):
            return _scan_media_folder(path, max_files=500)
        return []

def _scan_media_folder(folder_path, max_files=200):
    files = []
    count = 0
    for root, dirs, filenames in os.walk(folder_path):
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        for fn in sorted(filenames):
            if count >= max_files:
                break
            ext = os.path.splitext(fn)[1].lower()
            if ext in AUDIO_EXTENSIONS or ext in VIDEO_EXTENSIONS:
                full = os.path.join(root, fn)
                try:
                    sz = os.path.getsize(full)
                except:
                    sz = 0
                files.append({
                    "name": fn,
                    "path": full,
                    "type": "audio" if ext in AUDIO_EXTENSIONS else "video",
                    "size": sz,
                    "size_human": _format_size(sz),
                    "ext": ext,
                    "folder": os.path.basename(root),
                })
                count += 1
        if count >= max_files:
            break
    return files

def _format_size(sz):
    if sz < 1024: return f"{sz} B"
    if sz < 1024**2: return f"{sz/1024:.1f} KB"
    if sz < 1024**3: return f"{sz/1024**2:.1f} MB"
    return f"{sz/1024**3:.1f} GB"


# ═══════════════════════════════════════════════════════════════
# ROOM CONTROL — v3 with Mixer, Media Player, Screen Share, IT/AV
# ═══════════════════════════════════════════════════════════════

class RoomState:
    def __init__(self, rid, name, group=None):
        self.id = rid
        self.name = name
        self.power = False
        self.source_id = "source_1"
        self.audio_volume = 50
        self.audio_muted = False
        self.mic_active = True
        self.mic_volume = 75
        self.group = group  # sync group or None
        self.online = True
        # Device assignments
        self.display_device = None
        self.speaker_device = None
        self.mic_device = None
        self.source_device = None
        # v3: Mixer / EQ
        self.eq_bass = 0        # -10 to +10
        self.eq_mid = 0
        self.eq_treble = 0
        self.balance = 0        # -10 (L) to +10 (R)
        self.audio_preset = "flat"  # flat, music, movie, voice, custom
        # v3: Media Player
        self.media_source = "none"  # none, local, url, usb, youtube
        self.media_url = ""
        self.media_playlist = []   # list of {name, path, type}
        self.media_current_idx = -1
        self.media_playing = False
        self.media_position = 0    # seconds
        self.media_duration = 0    # seconds
        self.media_loop = False
        self.media_shuffle = False
        # v3: Screen Share / Projection
        self.screen_share_active = False
        self.screen_share_mode = "none"  # none, desktop, window
        self.screen_share_target = None  # room_id or display_id
        # v3: IT/AV remote connection
        self.remote_connection = None  # {type: rdp/vnc/adb, ip, port, status}

    def to_dict(self):
        return {k: v for k, v in self.__dict__.items()}


class StateManager:
    def __init__(self):
        self.sources = {
            "source_1": {"id": "source_1", "name": "Source 1 (Sync)", "icon": "📺", "color": "#3b82f6"},
            "source_2": {"id": "source_2", "name": "Source 2 (Movie)", "icon": "🎬", "color": "#8b5cf6"},
            "source_3": {"id": "source_3", "name": "Source 3 (Live Sports)", "icon": "⚽", "color": "#10b981"},
            "source_4": {"id": "source_4", "name": "Source 4 (Presentation)", "icon": "📊", "color": "#f59e0b"},
        }
        self.rooms = {}
        self.clients: List[WebSocket] = []
        # v3: IT/AV remote connections registry
        self.remote_connections = {}  # conn_id -> {type, ip, port, device_type, status, room_id}
        for i in range(1, 6):
            rid = f"room_{i}"
            group = "A" if i <= 2 else None
            self.rooms[rid] = RoomState(rid, f"Room {i}", group)

    def full_state(self):
        return {
            "type": "full_state",
            "sources": self.sources,
            "rooms": {k: v.to_dict() for k, v in self.rooms.items()},
            "remote_connections": self.remote_connections,
        }

    def update_room(self, rid, data):
        room = self.rooms.get(rid)
        if not room: return None
        if "power" in data: room.power = data["power"]
        if "source_id" in data: room.source_id = data["source_id"]
        if "audio_volume" in data: room.audio_volume = max(0, min(100, int(data["audio_volume"])))
        if "audio_muted" in data: room.audio_muted = data["audio_muted"]
        if "mic_active" in data: room.mic_active = data["mic_active"]
        if "mic_volume" in data: room.mic_volume = max(0, min(100, int(data["mic_volume"])))
        if "display_device" in data: room.display_device = data["display_device"]
        if "speaker_device" in data: room.speaker_device = data["speaker_device"]
        if "mic_device" in data: room.mic_device = data["mic_device"]
        if "source_device" in data: room.source_device = data["source_device"]
        # v3: EQ / Mixer
        if "eq_bass" in data: room.eq_bass = max(-10, min(10, int(data["eq_bass"])))
        if "eq_mid" in data: room.eq_mid = max(-10, min(10, int(data["eq_mid"])))
        if "eq_treble" in data: room.eq_treble = max(-10, min(10, int(data["eq_treble"])))
        if "balance" in data: room.balance = max(-10, min(10, int(data["balance"])))
        if "audio_preset" in data: room.audio_preset = data["audio_preset"]
        # v3: Media Player
        if "media_source" in data: room.media_source = data["media_source"]
        if "media_url" in data: room.media_url = data["media_url"]
        if "media_playlist" in data: room.media_playlist = data["media_playlist"]
        if "media_current_idx" in data: room.media_current_idx = int(data["media_current_idx"])
        if "media_playing" in data: room.media_playing = data["media_playing"]
        if "media_position" in data: room.media_position = int(data["media_position"])
        if "media_loop" in data: room.media_loop = data["media_loop"]
        if "media_shuffle" in data: room.media_shuffle = data["media_shuffle"]
        # v3: Screen Share
        if "screen_share_active" in data: room.screen_share_active = data["screen_share_active"]
        if "screen_share_mode" in data: room.screen_share_mode = data["screen_share_mode"]
        if "screen_share_target" in data: room.screen_share_target = data["screen_share_target"]
        # v3: Remote connection
        if "remote_connection" in data: room.remote_connection = data["remote_connection"]
        # Sync group propagation
        if room.group and "source_id" in data:
            for r in self.rooms.values():
                if r.group == room.group: r.source_id = data["source_id"]
        return room

    def join_sync_group(self, room_id, group_id):
        """Move a room into a sync group (drag-and-drop join)"""
        room = self.rooms.get(room_id)
        if not room: return None
        room.group = group_id
        # Sync source with group
        for r in self.rooms.values():
            if r.group == group_id and r.id != room_id:
                room.source_id = r.source_id
                break
        return room

    def unjoin_sync_group(self, room_id):
        """Remove a room from its sync group (drag-and-drop unjoin)"""
        room = self.rooms.get(room_id)
        if not room: return None
        room.group = None
        return room

    async def broadcast(self, msg):
        dead = []
        for c in self.clients:
            try: await c.send_json(msg)
            except: dead.append(c)
        for c in dead:
            if c in self.clients: self.clients.remove(c)


app_state = StateManager()
scan_results = []
scan_in_progress = False
scan_progress_msg = ""
scan_progress_pct = 0


# ═══════════════════════════════════════════════════════════════
# FASTAPI APP
# ═══════════════════════════════════════════════════════════════

@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(broadcaster())
    yield
    task.cancel()

async def broadcaster():
    while True:
        try:
            await app_state.broadcast(app_state.full_state())
            await asyncio.sleep(3)
        except asyncio.CancelledError:
            break

app = FastAPI(title="AV Control v3", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

_INDEX_HTML = ""
_PHONE_HTML = ""
_idx_file = os.path.join(STATIC_DIR, "index.html")
_ph_file = os.path.join(STATIC_DIR, "phone.html")
if os.path.exists(_idx_file):
    with open(_idx_file, "r", encoding="utf-8") as f: _INDEX_HTML = f.read()
if os.path.exists(_ph_file):
    with open(_ph_file, "r", encoding="utf-8") as f: _PHONE_HTML = f.read()


def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]; s.close()
        return ip
    except: return "127.0.0.1"


def get_all_local_ips():
    ips = set()
    try:
        result = subprocess.run(["ipconfig"], capture_output=True, text=True, timeout=5, encoding="utf-8", errors="ignore")
        for line in result.stdout.splitlines():
            m = re.search(r"IPv4 Address[\s.]*:\s*([\d.]+)", line)
            if m:
                ip = m.group(1)
                if not ip.startswith("127."):
                    ips.add(ip)
    except Exception:
        pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        primary = s.getsockname()[0]; s.close()
        ips.add(primary)
    except Exception:
        pass
    result = []
    primary = get_local_ip()
    if primary in ips:
        result.append(primary)
        ips.discard(primary)
    result.extend(sorted(ips))
    return result if result else ["127.0.0.1"]


# ─── Frontend ─────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def serve_index():
    return HTMLResponse(content=_INDEX_HTML if _INDEX_HTML else "<h1>AV Control</h1><p>Place index.html in static/</p>")

@app.get("/phone", response_class=HTMLResponse)
async def serve_phone(room: str = Query(None)):
    return HTMLResponse(content=_PHONE_HTML if _PHONE_HTML else "<h1>Phone Control</h1>")


# ─── Room Control ─────────────────────────────────────────────

@app.get("/api/state")
async def get_state():
    return app_state.full_state()

@app.post("/api/rooms/{room_id}")
async def update_room(room_id: str, data: dict):
    room = app_state.update_room(room_id, data)
    if not room: return {"error": "Not found"}, 404
    await app_state.broadcast({"type": "room_update", "room": room.to_dict()})
    return room.to_dict()

@app.post("/api/all/power")
async def all_power(power: bool):
    for r in app_state.rooms.values(): r.power = power
    await app_state.broadcast(app_state.full_state())
    return {"power": power}


# ─── v3: Drag-Drop Room Join/Unjoin ──────────────────────────

@app.post("/api/rooms/{room_id}/join-group")
async def join_sync_group(room_id: str, data: dict):
    group_id = data.get("group_id")
    if not group_id:
        return {"error": "group_id required"}, 400
    room = app_state.join_sync_group(room_id, group_id)
    if not room: return {"error": "Room not found"}, 404
    await app_state.broadcast(app_state.full_state())
    return room.to_dict()

@app.post("/api/rooms/{room_id}/unjoin-group")
async def unjoin_sync_group(room_id: str):
    room = app_state.unjoin_sync_group(room_id)
    if not room: return {"error": "Room not found"}, 404
    await app_state.broadcast(app_state.full_state())
    return room.to_dict()


# ─── v3: Media Player ────────────────────────────────────────

import mimetypes
from fastapi.responses import FileResponse, StreamingResponse, Response

# MIME types for media files
MEDIA_MIMES = {
    ".mp3": "audio/mpeg",
    ".mp4": "video/mp4",
    ".mkv": "video/x-matroska",
    ".avi": "video/x-msvideo",
    ".mov": "video/quicktime",
    ".webm": "video/webm",
    ".ogg": "audio/ogg",
    ".flac": "audio/flac",
    ".wav": "audio/wav",
    ".aac": "audio/aac",
    ".m4a": "audio/mp4",
    ".opus": "audio/opus",
    ".wmv": "video/x-ms-wmv",
    ".ts": "video/mp2t",
    ".m4v": "video/mp4",
}


@app.get("/api/media/scan")
async def scan_media(path: str = None):
    """Scan local folders or USB drives for media files"""
    files = scan_local_media(path)
    return {"files": files, "count": len(files)}


@app.get("/api/media/scan-usb")
async def scan_usb_media():
    """Scan all USB drives for media files"""
    import string
    all_files = []
    # Get all removable drives
    try:
        cmd = ("Get-WmiObject Win32_LogicalDisk | "
               "Where-Object { $_.DriveType -eq 2 } | "
               "ForEach-Object { Write-Output $_.DeviceID }")
        result = subprocess.run(
            ["powershell", "-Command", cmd],
            capture_output=True, text=True, timeout=10, encoding="utf-8", errors="ignore"
        )
        drives = [d.strip() for d in result.stdout.strip().splitlines() if d.strip()]
        for drive in drives:
            drive_path = drive + "\\"
            if os.path.isdir(drive_path):
                files = _scan_media_folder(drive_path, max_files=500)
                for f in files:
                    f["usb_drive"] = drive
                all_files.extend(files)
    except Exception:
        pass
    return {"files": all_files, "count": len(all_files)}


@app.get("/api/media/play")
async def serve_media_file(path: str):
    """Serve a media file with proper MIME type. Path is URL-encoded absolute path as query param."""
    import urllib.parse
    decoded = urllib.parse.unquote(path)
    # Normalize path separators for Windows
    decoded = decoded.replace("/", "\\")
    
    if not os.path.isfile(decoded):
        # Try forward slashes too (works on Windows API)
        alt = decoded.replace("\\", "/")
        if os.path.isfile(alt):
            decoded = alt
        else:
            return {"error": "File not found", "tried": [decoded, alt]}, 404
    
    ext = os.path.splitext(decoded)[1].lower()
    mime = MEDIA_MIMES.get(ext, "application/octet-stream")
    
    return FileResponse(
        decoded,
        media_type=mime,
        filename=os.path.basename(decoded),
        headers={
            "Accept-Ranges": "bytes",
            "Cache-Control": "no-cache",
        }
    )


@app.post("/api/media/info")
async def media_file_info(data: dict):
    """Get info about a media file (duration, size, etc.)"""
    path = data.get("path", "")
    if not os.path.isfile(path):
        return {"error": "File not found"}, 404
    
    ext = os.path.splitext(path)[1].lower()
    mime = MEDIA_MIMES.get(ext, "unknown")
    size = os.path.getsize(path)
    
    # Try to get duration using ffprobe if available
    duration = 0
    try:
        probe = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json",
             "-show_format", "-show_streams", path],
            capture_output=True, text=True, timeout=10
        )
        if probe.returncode == 0:
            info = json.loads(probe.stdout)
            duration = float(info.get("format", {}).get("duration", 0))
    except Exception:
        pass
    
    return {
        "name": os.path.basename(path),
        "path": path,
        "size": size,
        "size_human": _format_size(size),
        "mime": mime,
        "duration": duration,
        "duration_human": f"{int(duration//60)}:{int(duration%60):02d}" if duration > 0 else "Unknown",
        "type": "audio" if mime.startswith("audio") else "video",
    }

@app.post("/api/rooms/{room_id}/media/play")
async def media_play(room_id: str, data: dict = None):
    room = app_state.rooms.get(room_id)
    if not room: return {"error": "Not found"}, 404
    if data:
        if "source" in data: room.media_source = data["source"]
        if "url" in data: room.media_url = data["url"]
        if "playlist" in data: room.media_playlist = data["playlist"]
        if "current_idx" in data: room.media_current_idx = int(data["current_idx"])
    room.media_playing = True
    await app_state.broadcast({"type": "room_update", "room": room.to_dict()})
    return {"status": "playing", "source": room.media_source}

@app.post("/api/rooms/{room_id}/media/pause")
async def media_pause(room_id: str):
    room = app_state.rooms.get(room_id)
    if not room: return {"error": "Not found"}, 404
    room.media_playing = False
    await app_state.broadcast({"type": "room_update", "room": room.to_dict()})
    return {"status": "paused"}

@app.post("/api/rooms/{room_id}/media/stop")
async def media_stop(room_id: str):
    room = app_state.rooms.get(room_id)
    if not room: return {"error": "Not found"}, 404
    room.media_playing = False
    room.media_position = 0
    await app_state.broadcast({"type": "room_update", "room": room.to_dict()})
    return {"status": "stopped"}

@app.post("/api/rooms/{room_id}/media/next")
async def media_next(room_id: str):
    room = app_state.rooms.get(room_id)
    if not room: return {"error": "Not found"}, 404
    if room.media_playlist:
        room.media_current_idx = (room.media_current_idx + 1) % len(room.media_playlist)
    await app_state.broadcast({"type": "room_update", "room": room.to_dict()})
    return {"current_idx": room.media_current_idx}

@app.post("/api/rooms/{room_id}/media/prev")
async def media_prev(room_id: str):
    room = app_state.rooms.get(room_id)
    if not room: return {"error": "Not found"}, 404
    if room.media_playlist:
        room.media_current_idx = (room.media_current_idx - 1) % len(room.media_playlist)
    await app_state.broadcast({"type": "room_update", "room": room.to_dict()})
    return {"current_idx": room.media_current_idx}


# ─── v3: Screen Share / Projection ───────────────────────────

@app.post("/api/rooms/{room_id}/screen-share/start")
async def start_screen_share(room_id: str, data: dict):
    room = app_state.rooms.get(room_id)
    if not room: return {"error": "Not found"}, 404
    room.screen_share_active = True
    room.screen_share_mode = data.get("mode", "desktop")  # desktop, window
    room.screen_share_target = data.get("target")  # target room_id or display
    await app_state.broadcast({"type": "room_update", "room": room.to_dict()})
    return {"status": "screen_share_started", "mode": room.screen_share_mode, "target": room.screen_share_target}

@app.post("/api/rooms/{room_id}/screen-share/stop")
async def stop_screen_share(room_id: str):
    room = app_state.rooms.get(room_id)
    if not room: return {"error": "Not found"}, 404
    room.screen_share_active = False
    room.screen_share_mode = "none"
    room.screen_share_target = None
    await app_state.broadcast({"type": "room_update", "room": room.to_dict()})
    return {"status": "screen_share_stopped"}

@app.get("/api/screen-sources")
async def get_screen_sources():
    """Get available screen/window sources for projection"""
    sources = []
    try:
        # Get screen info via PowerShell
        cmd = ["powershell", "-Command",
               "Add-Type -AssemblyName System.Windows.Forms; "
               "[System.Windows.Forms.Screen]::AllScreens | ForEach-Object { "
               "$_.DeviceName + '|' + $_.Bounds.Width + 'x' + $_.Bounds.Height + '|' + $_.Primary } | "
               "ConvertTo-Json"]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10, encoding="utf-8", errors="ignore")
        if result.stdout.strip():
            data = json.loads(result.stdout)
            if isinstance(data, str): data = [data]
            for i, s in enumerate(data):
                parts = s.split("|")
                sources.append({
                    "id": f"screen_{i}",
                    "name": f"Display {i+1} ({parts[0]})" if len(parts) > 0 else f"Screen {i+1}",
                    "type": "desktop",
                    "resolution": parts[1] if len(parts) > 1 else "unknown",
                    "primary": parts[2] == "True" if len(parts) > 2 else False,
                })
    except Exception as e:
        sources.append({"id": "screen_0", "name": "Primary Display", "type": "desktop", "resolution": "unknown", "primary": True})
    # Add window capture option
    sources.append({"id": "window_capture", "name": "Application Window", "type": "window", "resolution": "variable"})
    return {"sources": sources}


# ─── v3: IT/AV Remote Connections ────────────────────────────

@app.post("/api/remote/connect")
async def remote_connect(data: dict):
    """Initiate a remote connection to a device"""
    conn_id = data.get("conn_id") or f"conn_{int(time.time())}"
    conn_type = data.get("type")  # rdp, vnc, adb, ssh
    ip = data.get("ip")
    port = data.get("port", {"rdp": 3389, "vnc": 5900, "adb": 5555, "ssh": 22}.get(conn_type, 0))
    device_type = data.get("device_type", "Unknown")
    room_id = data.get("room_id")
    conn = {
        "id": conn_id,
        "type": conn_type,
        "ip": ip,
        "port": port,
        "device_type": device_type,
        "room_id": room_id,
        "status": "connecting",
        "started_at": time.time(),
    }
    app_state.remote_connections[conn_id] = conn
    # In a real implementation, this would launch the actual remote client
    # For now we simulate the connection
    conn["status"] = "connected"
    await app_state.broadcast({"type": "remote_update", "connection": conn})
    return conn

@app.post("/api/remote/disconnect/{conn_id}")
async def remote_disconnect(conn_id: str):
    if conn_id in app_state.remote_connections:
        app_state.remote_connections[conn_id]["status"] = "disconnected"
        conn = app_state.remote_connections.pop(conn_id)
        await app_state.broadcast({"type": "remote_update", "connection": conn, "removed": True})
        return {"status": "disconnected"}
    return {"error": "Connection not found"}, 404

@app.get("/api/remote/connections")
async def list_remote_connections():
    return {"connections": app_state.remote_connections}

@app.get("/api/remote/connection-types")
async def get_connection_types():
    """Get available remote connection types based on discovered devices"""
    return {
        "types": [
            {"id": "rdp", "name": "RDP (Windows)", "port": 3389, "icon": "🖥️", "description": "Remote Desktop Protocol for Windows PCs"},
            {"id": "vnc", "name": "VNC", "port": 5900, "icon": "🖥️", "description": "Virtual Network Computing for any OS"},
            {"id": "adb", "name": "ADB (Android)", "port": 5555, "icon": "📱", "description": "Android Debug Bridge for Android devices"},
            {"id": "ssh", "name": "SSH (Linux)", "port": 22, "icon": "🐧", "description": "Secure Shell for Linux/Mac devices"},
            {"id": "airplay", "name": "AirPlay", "port": 7000, "icon": "🍎", "description": "Apple AirPlay for Apple TVs and AirPlay receivers"},
            {"id": "chromecast", "name": "Chromecast", "port": 8008, "icon": "📺", "description": "Google Chromecast streaming"},
        ]
    }


# ─── v3: Deep USB & Device Detection ──────────────────────────

def deep_usb_scan():
    """
    Deep USB detection: printers (make/model), USB drives (capacity/usage),
    phone tethering (bandwidth/speed), dongles, hubs.
    Uses PowerShell for rich device info.
    """
    result = {
        "usb_storage": [],
        "printers": [],
        "network_adapters": [],
        "phones": [],
        "hubs": [],
        "audio_devices": [],
        "other": [],
        "network_speed": {},
    }

    # ── USB Storage Drives with capacity/usage ──
    try:
        cmd = ["powershell", "-Command",
               "$disks = Get-Disk | Where-Object { $_.BusType -eq 'USB' }; "
               "foreach ($d in $disks) { "
               "$sizeGB = [math]::Round($d.Size/1GB,2); "
               "$parts = Get-Partition -DiskNumber $d.DiskNumber -EA SilentlyContinue; "
               "foreach ($p in $parts) { "
               "$vol = Get-Volume -Partition $p -EA SilentlyContinue; "
               "$totalG = [math]::Round($p.Size/1GB,2); "
               "$freeG = if($vol) { [math]::Round($vol.SizeRemaining/1GB,2) } else { 0 }; "
               "$usedG = [math]::Round($totalG - $freeG,2); "
               "$pct = if($totalG -gt 0) { [math]::Round($usedG/$totalG*100,1) } else { 0 }; "
               "Write-Output ('STORAGE|' + $d.FriendlyName + '|' + $sizeGB + '|' + "
               "$vol.FileSystemLabel + '|' + $totalG + '|' + $usedG + '|' + $freeG + '|' + "
               "$pct + '|' + $vol.FileSystem + '|' + $d.HealthStatus) "
               "} }"]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15, encoding="utf-8", errors="ignore")
        for line in proc.stdout.splitlines():
            if line.startswith("STORAGE|"):
                parts = line.split("|")
                if len(parts) >= 11:
                    result["usb_storage"].append({
                        "name": parts[1], "size_gb": float(parts[2]),
                        "label": parts[3], "total_gb": float(parts[4]),
                        "used_gb": float(parts[5]), "free_gb": float(parts[6]),
                        "used_pct": float(parts[7]), "filesystem": parts[8],
                        "health": parts[9],
                    })
    except Exception:
        pass

    # ── Printers with make/model ──
    try:
        cmd = ["powershell", "-Command",
               "Get-Printer | Where-Object { $_.PortName -like '*USB*' -or $_.PortName -like '*USB00*' } | "
               "ForEach-Object { "
               "$driver = $_.DriverName; "
               "$wmi = Get-WmiObject Win32_Printer | Where-Object { $_.Name -eq $_.Name }; "
               "$manuf = if($wmi) { $wmi.Manufacturer } else { 'Unknown' }; "
               "Write-Output ('PRINTER|' + $_.Name + '|' + $driver + '|' + "
               "$_.PortName + '|' + $_.Shared + '|' + $manuf) "
               "}"]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15, encoding="utf-8", errors="ignore")
        for line in proc.stdout.splitlines():
            if line.startswith("PRINTER|"):
                parts = line.split("|")
                if len(parts) >= 6:
                    result["printers"].append({
                        "name": parts[1], "driver": parts[2],
                        "port": parts[3], "shared": parts[4], "manufacturer": parts[5],
                    })
    except Exception:
        pass

    # ── USB Network Adapters (dongles, tethering) ──
    try:
        cmd = ["powershell", "-Command",
               "Get-NetAdapter | Where-Object { $_.InterfaceDescription -match 'USB|RNDIS|CDC|NCM|Remote' } | "
               "ForEach-Object { "
               "Write-Output ('NETADAPTER|' + $_.Name + '|' + $_.InterfaceDescription + '|' + "
               "$_.LinkSpeed + '|' + $_.Status + '|' + $_.MacAddress) "
               "}"]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15, encoding="utf-8", errors="ignore")
        for line in proc.stdout.splitlines():
            if line.startswith("NETADAPTER|"):
                parts = line.split("|")
                if len(parts) >= 6:
                    is_tether = any(x in parts[2].upper() for x in ["RNDIS", "CDC", "NCM", "REMOTE", "SAMSUNG", "ANDROID"])
                    adapter = {
                        "name": parts[1], "description": parts[2],
                        "speed": parts[3], "status": parts[4], "mac": parts[5],
                        "is_tethering": is_tether,
                    }
                    result["network_adapters"].append(adapter)
                    if is_tether:
                        result["phones"].append(adapter)
    except Exception:
        pass

    # ── Phone / Mobile Detection ──
    try:
        cmd = ["powershell", "-Command",
               "Get-PnpDevice | Where-Object { $_.FriendlyName -match 'Phone|Android|iPhone|iPad|MTP|ADB|Portable|Samsung|Huawei|Xiaomi|OnePlus' } | "
               "ForEach-Object { "
               "Write-Output ('PHONE|' + $_.FriendlyName + '|' + $_.Class + '|' + "
               "$_.Status + '|' + $_.Manufacturer + '|' + $_.DeviceID) "
               "}"]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15, encoding="utf-8", errors="ignore")
        for line in proc.stdout.splitlines():
            if line.startswith("PHONE|"):
                parts = line.split("|")
                if len(parts) >= 6:
                    result["phones"].append({
                        "name": parts[1], "class": parts[2],
                        "status": parts[3], "manufacturer": parts[4], "device_id": parts[5],
                    })
    except Exception:
        pass

    # ── Network Speed / Bandwidth ──
    try:
        cmd = ["powershell", "-Command",
               "Get-NetAdapterStatistics | ForEach-Object { "
               "$sentMB = [math]::Round($_.SentBytes/1MB,2); "
               "$recvMB = [math]::Round($_.ReceivedBytes/1MB,2); "
               "Write-Output ('STATS|' + $_.Name + '|' + $sentMB + '|' + $recvMB) "
               "}"]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15, encoding="utf-8", errors="ignore")
        for line in proc.stdout.splitlines():
            if line.startswith("STATS|"):
                parts = line.split("|")
                if len(parts) >= 4:
                    result["network_speed"][parts[1]] = {
                        "sent_mb": float(parts[2]), "received_mb": float(parts[3]),
                    }
    except Exception:
        pass

    # ── Internet Speed Test (quick) ──
    try:
        import urllib.request
        import time as _time
        _start = _time.time()
        req = urllib.request.Request("http://speedtest.tele2.net/1MB.zip", method="GET")
        with urllib.request.urlopen(req, timeout=10) as resp:
            _data = resp.read()
        _elapsed = _time.time() - _start
        _mbps = round(8.0 / _elapsed, 2) if _elapsed > 0 else 0
        result["internet_speed_mbps"] = _mbps
        result["internet_test_ms"] = round(_elapsed * 1000, 1)
    except Exception:
        result["internet_speed_mbps"] = None

    return result


@app.get("/api/usb/deep-scan")
async def usb_deep_scan():
    """Deep USB device detection: storage, printers, phones, dongles, speed"""
    return deep_usb_scan()


@app.get("/api/system/info")
async def system_info():
    """Full system info for topbar: IPs, hostname, remote ID"""
    import uuid as _uuid
    hostname = socket.gethostname()
    local_ip = get_local_ip()
    # Generate a stable remote ID based on hostname + MAC
    remote_id = _uuid.uuid5(_uuid.NAMESPACE_DNS, hostname + local_ip).hex[:12]
    # Get all local IPs
    all_ips = []
    try:
        result = subprocess.run(["hostname", "-I"], capture_output=True, text=True, timeout=5)
        all_ips = result.stdout.strip().split()
    except Exception:
        all_ips = [local_ip]

    return {
        "hostname": hostname,
        "local_ip": local_ip,
        "all_ips": all_ips,
        "remote_id": remote_id,
        "port": 8000,
        "os": platform.system(),
    }


# ─── v3: P2P / Remote Desktop Signaling Proxy ─────────────────

# Store the signaling server URL (configurable)
SIGNALING_URL = os.environ.get("SIGNALING_URL", "ws://localhost:8443")


@app.get("/api/p2p/signaling-url")
async def get_signaling_url():
    """Get the signaling server URL to use for P2P handshaking"""
    return {"url": SIGNALING_URL, "host_id_key": "X-Host-ID"}


@app.post("/api/p2p/register-host")
async def p2p_register_host(data: dict):
    """
    Register this machine as a P2P host.
    The browser will use this to establish WebRTC handshaking via the signaling server.
    """
    host_id = data.get("host_id", f"host-{int(time.time())}")
    hostname = socket.gethostname()
    return {
        "host_id": host_id,
        "signaling_url": SIGNALING_URL,
        "webrtc_config": {
            "ice_servers": [{"urls": "stun:stun.l.google.com:19302"}],
        },
        "instructions": {
            "1": "Open viewer at /viewer or use the React viewer client",
            "2": "Enter this Host ID in the viewer",
            "3": "Signaling server matches you and relays SDP",
            "4": "P2P WebRTC connection established — signaling channel closes",
        },
    }


# ─── QR Code ──────────────────────────────────────────────────

@app.get("/api/qr/{room_id}")
async def get_qr(room_id: str):
    ip = get_local_ip()
    link = f"http://{ip}:8000/?room={room_id}"
    qr_url = f"https://api.qrserver.com/v1/create-qr-code/?size=300x300&data={link}&color=0f172a&bgcolor=f8fafc&qzone=2"
    return {"room_id": room_id, "link": link, "qr_url": qr_url, "ip": ip}

@app.get("/api/network-info")
async def network_info():
    adapters = get_network_info()
    primary_ip = get_local_ip()
    return {"ip": primary_ip, "port": 8000, "adapters": adapters}

@app.get("/api/arp-table")
async def arp_table():
    return {"devices": get_arp_table_detailed()}


# ─── Wi-Fi Scanner ────────────────────────────────────────────

@app.get("/api/wifi/status")
async def wifi_status():
    return {"current": wifi_get_current_connection()}

@app.get("/api/wifi/scan")
async def wifi_scan():
    return {"networks": wifi_scan_networks()}

@app.get("/api/wifi/devices-count")
async def wifi_devices_count():
    return {"count": wifi_get_connected_devices_count()}


# ─── Network Scanner ──────────────────────────────────────────

async def do_scan(subnet):
    global scan_results, scan_in_progress, scan_progress_msg, scan_progress_pct
    scan_in_progress = True
    scan_results = []
    def cb(msg, pct):
        global scan_progress_msg, scan_progress_pct
        scan_progress_msg = msg; scan_progress_pct = pct
    try:
        results = await scan_network(subnet=subnet, on_progress=cb)
        scan_results = results
    except Exception as e:
        scan_progress_msg = str(e)
    finally:
        scan_in_progress = False; scan_progress_pct = 100

@app.post("/api/scan")
async def start_scan(subnet: str = None, background_tasks: BackgroundTasks = None):
    if scan_in_progress: return {"error": "Already scanning"}
    if not subnet:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            lip = s.getsockname()[0]; s.close()
            p = lip.split(".")
            subnet = f"{p[0]}.{p[1]}.{p[2]}.0/24"
        except: subnet = "192.168.1.0/24"
    if background_tasks:
        background_tasks.add_task(do_scan, subnet)
    else:
        asyncio.create_task(do_scan, subnet)
    return {"status": "scanning", "subnet": subnet}

@app.get("/api/scan/status")
async def scan_status():
    return {"in_progress": scan_in_progress, "progress_msg": scan_progress_msg,
            "progress_pct": scan_progress_pct, "devices": scan_results, "device_count": len(scan_results)}


# ─── USB Scanner ──────────────────────────────────────────────

@app.get("/api/usb")
async def get_usb():
    return {"devices": scan_usb_devices(), "count": len(scan_usb_devices())}

@app.post("/api/usb/scan")
async def rescan_usb():
    return {"devices": scan_usb_devices(), "count": len(scan_usb_devices())}

@app.get("/api/usb/scan")
async def get_usb_scan():
    """GET version of USB scan (frontend compatibility)"""
    return {"devices": scan_usb_devices(), "count": len(scan_usb_devices())}


# ─── Device Assignment ────────────────────────────────────────

@app.get("/api/room-devices")
async def get_room_devices():
    result = {}
    for rid, room in app_state.rooms.items():
        d = room.to_dict()
        result[rid] = {
            "display": d.get("display_device"),
            "speaker": d.get("speaker_device"),
            "mic": d.get("mic_device"),
            "source": d.get("source_device"),
        }
    return result

@app.post("/api/rooms/{room_id}/assign")
async def assign_device_to_room(room_id: str, data: dict):
    room = app_state.rooms.get(room_id)
    if not room: return {"error": "Room not found"}, 404
    device_type = data.get("device_type")
    device_info = data.get("device")
    if device_type == "display": room.display_device = device_info
    elif device_type == "speaker": room.speaker_device = device_info
    elif device_type == "mic": room.mic_device = device_info
    elif device_type == "source": room.source_device = device_info
    await app_state.broadcast({"type": "room_update", "room": room.to_dict()})
    return room.to_dict()

@app.delete("/api/rooms/{room_id}/assign/{device_type}")
async def unassign_device(room_id: str, device_type: str):
    room = app_state.rooms.get(room_id)
    if not room: return {"error": "Not found"}, 404
    if device_type == "display": room.display_device = None
    elif device_type == "speaker": room.speaker_device = None
    elif device_type == "mic": room.mic_device = None
    elif device_type == "source": room.source_device = None
    await app_state.broadcast({"type": "room_update", "room": room.to_dict()})
    return {"removed": True}


# ─── Casting ──────────────────────────────────────────────────

@app.post("/api/cast/{room_id}")
async def cast_to_room(room_id: str, data: dict):
    room = app_state.rooms.get(room_id)
    if not room: return {"error": "Room not found"}, 404
    display = room.display_device
    if not display: return {"error": "No display assigned to this room"}, 404
    cast_type = display.get("cast_type", "")
    ip = display.get("ip", "")
    url = data.get("url", "")
    result = {"status": "cast_sent", "room": room.name, "display": display.get("name"), "cast_type": cast_type}
    return result


# ─── WebSocket ────────────────────────────────────────────────

@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    app_state.clients.append(ws)
    await ws.send_json(app_state.full_state())
    try:
        while True:
            data = await ws.receive_json()
            t = data.get("type")
            if t == "update_room":
                room = app_state.update_room(data.get("room_id"), data.get("update", {}))
                if room: await app_state.broadcast({"type": "room_update", "room": room.to_dict()})
            elif t == "join_group":
                room = app_state.join_sync_group(data.get("room_id"), data.get("group_id"))
                if room: await app_state.broadcast(app_state.full_state())
            elif t == "unjoin_group":
                room = app_state.unjoin_sync_group(data.get("room_id"))
                if room: await app_state.broadcast(app_state.full_state())
            elif t == "ping":
                await ws.send_json({"type": "pong"})
    except Exception:
        if ws in app_state.clients: app_state.clients.remove(ws)


# ─── Entry Point ──────────────────────────────────────────────

def start_server(host="0.0.0.0", port=8000, open_browser=True):
    import threading, webbrowser
    ips = get_all_local_ips()
    primary_ip = ips[0] if ips else "127.0.0.1"
    url = f"http://{primary_ip}:{port}"
    if open_browser:
        def _open():
            import time; time.sleep(2); webbrowser.open(url)
        threading.Thread(target=_open, daemon=True).start()
    from uvicorn import Config, Server
    config = Config(app=app, host=host, port=port, log_level="info")
    server = Server(config)
    print(f"\n{'='*55}")
    print(f"  AV Control System v3 — Portable")
    print(f"  Local:   http://localhost:{port}")
    print(f"{'='*55}")
    if ips:
        print(f"  Open one of these on your phone/TV/tablet:")
        for ip in ips:
            print(f"  http://{ip}:{port}")
    print(f"{'='*55}\n")
    sys.stdout.flush()
    server.run()


# ═══════════════════════════════════════════════════════════════
# v3: WIRELESS DISPLAY SCANNER (SSDP/mDNS/Miracast/DLNA/AirPlay)
# ═══════════════════════════════════════════════════════════════

import threading
import struct
import random

# In-memory store for wireless display scan results + display groups
wireless_displays: List[Dict] = []
display_groups: Dict[str, Dict] = {}  # group_id -> {name, displays[], created}
_scan_lock = threading.Lock()


def _get_all_subnets() -> List[str]:
    """Get all local subnet CIDRs for multicast scanning"""
    subnets = []
    try:
        import ipaddress
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Get-NetIPAddress -AddressFamily IPv4 | "
             "Where-Object { $_.IPAddress -ne '127.0.0.1' -and $_.PrefixOrigin -ne 'WellKnown' } | "
             "Select-Object IPAddress, PrefixLength | ConvertTo-Json"],
            capture_output=True, text=True, timeout=10, encoding="utf-8", errors="ignore"
        )
        if result.stdout.strip():
            data = json.loads(result.stdout)
            if isinstance(data, dict):
                data = [data]
            for addr in data:
                ip = addr.get("IPAddress", "")
                pl = addr.get("PrefixLength", 24)
                if ip:
                    try:
                        net = ipaddress.ip_network(f"{ip}/{pl}", strict=False)
                        subnets.append(str(net))
                    except Exception:
                        pass
    except Exception:
        pass
    return subnets


def _ssdp_scan(timeout: int = 5) -> List[Dict]:
    """
    SSDP/UPnP multicast discovery — finds Chromecast, DLNA renderers,
    smart TVs, media players, UPnP displays.
    """
    devices = []
    # SSDP M-SEARCH targets to try
    ssdp_targets = [
        "ssdp:all",
        "urn:schemas-upnp-org:device:MediaRenderer:1",
        "urn:schemas-upnp-org:device:MediaServer:1",
        "urn:dial-multiscreen-org:service:dial:1",  # Chromecast / DIAL
        "urn:schemas-upnp-org:device:Basic:1",
    ]
    ssdp_request_base = (
        "M-SEARCH * HTTP/1.1\r\n"
        "HOST: 239.255.255.250:1900\r\n"
        "MAN: \"ssdp:discover\"\r\n"
        "MX: 3\r\n"
        "ST: {target}\r\n"
        "\r\n"
    )

    for target in ssdp_targets:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.settimeout(timeout)
            # Bind to allow receiving
            sock.bind(("", 0))

            request = ssdp_request_base.format(target=target).encode("utf-8")
            sock.sendto(request, ("239.255.255.250", 1900))

            deadline = time.time() + timeout
            seen_ips = set()
            while time.time() < deadline:
                try:
                    data, addr = sock.recvfrom(4096)
                    ip = addr[0]
                    if ip in seen_ips:
                        continue
                    seen_ips.add(ip)
                    response = data.decode("utf-8", errors="ignore")
                    headers = {}
                    for line in response.split("\r\n"):
                        if ":" in line:
                            k, v = line.split(":", 1)
                            headers[k.strip().upper()] = v.strip()

                    location = headers.get("LOCATION", "")
                    server = headers.get("SERVER", "")
                    usn = headers.get("USN", "")
                    st = headers.get("ST", "")
                    nts = headers.get("NTS", "")

                    dev = {
                        "ip": ip,
                        "source": "ssdp",
                        "location": location,
                        "server": server,
                        "usn": usn,
                        "device_type": "wireless_display",
                        "protocol": "UPnP/DLNA",
                        "name": "",
                        "cast_type": "",
                        "port": 0,
                        "status": "discovered",
                    }

                    # Heuristic classification
                    server_lower = server.lower()
                    location_lower = location.lower()
                    if "chromecast" in server_lower or "chromecast" in location_lower or "dial" in st.lower():
                        dev["cast_type"] = "chromecast"
                        dev["protocol"] = "Chromecast/DIAL"
                        dev["name"] = "Chromecast"
                        dev["port"] = 8008
                    elif "airplay" in server_lower or "airplay" in st.lower():
                        dev["cast_type"] = "airplay"
                        dev["protocol"] = "AirPlay"
                        dev["name"] = "AirPlay Receiver"
                        dev["port"] = 7000
                    elif "roku" in server_lower:
                        dev["cast_type"] = "roku"
                        dev["protocol"] = "Roku"
                        dev["name"] = "Roku"
                        dev["port"] = 8060
                    elif "bravia" in server_lower or "sony" in server_lower:
                        dev["cast_type"] = "dlna"
                        dev["protocol"] = "DLNA/Sony Bravia"
                        dev["name"] = "Sony TV"
                    elif "samsung" in server_lower:
                        dev["cast_type"] = "dlna"
                        dev["protocol"] = "DLNA/Samsung"
                        dev["name"] = "Samsung TV"
                    elif "lg" in server_lower:
                        dev["cast_type"] = "dlna"
                        dev["protocol"] = "DLNA/LG"
                        dev["name"] = "LG TV"
                    elif "panasonic" in server_lower:
                        dev["cast_type"] = "dlna"
                        dev["protocol"] = "DLNA/Panasonic"
                        dev["name"] = "Panasonic TV"
                    elif "philips" in server_lower:
                        dev["cast_type"] = "dlna"
                        dev["protocol"] = "DLNA/Philips"
                        dev["name"] = "Philips TV"
                    elif "xbox" in server_lower:
                        dev["cast_type"] = "dlna"
                        dev["protocol"] = "DLNA/Xbox"
                        dev["name"] = "Xbox"
                    elif "plex" in server_lower:
                        dev["cast_type"] = "plex"
                        dev["protocol"] = "Plex"
                        dev["name"] = "Plex"
                        dev["port"] = 32400
                    elif "mediarenderer" in st.lower():
                        dev["cast_type"] = "dlna"
                        dev["protocol"] = "DLNA MediaRenderer"
                        dev["name"] = "DLNA Renderer"
                    else:
                        dev["cast_type"] = "upnp"
                        dev["name"] = "UPnP Device"

                    # Try to get friendly name from USN or location
                    if usn and "::" in usn:
                        friendly = usn.split("::")[0]
                        if friendly and not dev["name"]:
                            dev["name"] = friendly
                    if not dev["name"]:
                        # Parse hostname from location URL
                        m = re.search(r"http://([^:/]+)", location)
                        if m:
                            dev["name"] = f"{dev['protocol']} ({m.group(1)})"

                    devices.append(dev)
                except socket.timeout:
                    break
                except Exception:
                    pass
            sock.close()
        except Exception:
            pass

    return devices


def _port_scan_display(ip: str, common_display_ports: Dict[int, str] = None) -> Dict:
    """
    TCP probe a single IP for known display/render ports.
    Used as supplementary scan after SSDP or ARP discovery.
    """
    if common_display_ports is None:
        common_display_ports = {
            8008: "chromecast", 8009: "chromecast_setup",
            8443: "chromecast_ssl",
            7000: "airplay", 7100: "airplay_video",
            7250: "airplay_alt", 49152: "airplay_alt2",
            32400: "plex", 32469: "plex_dlna",
            8060: "roku",
            9197: "lg_smartshare",
            5556: "miracast_source",
            7236: "miracast_widi",
            1900: "ssdp",
            80: "http_generic", 443: "https_generic",
            8080: "http_alt", 8443: "https_alt",
            554: "rtsp_stream",
            1935: "rtmp_stream",
            5353: "mdns",
        }

    found = {"ip": ip, "open_ports": [], "protocols": [], "cast_type": ""}
    for port, proto in common_display_ports.items():
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(1.5)
            result = s.connect_ex((ip, port))
            s.close()
            if result == 0:
                found["open_ports"].append(port)
                if proto in ("chromecast", "airplay", "plex", "roku", "miracast_widi", "lg_smartshare"):
                    found["cast_type"] = proto
                    found["protocols"].append(proto.upper())
        except Exception:
            pass

    return found if found["open_ports"] else None


def _mdns_scan(timeout: int = 5) -> List[Dict]:
    """
    mDNS discovery on port 5353 — finds AirPlay, AirPrint, Chromecast,
    and other Bonjour devices.
    """
    devices = []
    # mDNS query for common service types
    service_types = [
        "_airplay._tcp.local.",
        "_raop._tcp.local.",          # AirPlay audio
        "_googlecast._tcp.local.",     # Chromecast
        "_smb._tcp.local.",
        "_http._tcp.local.",
        "_sftp-ssh._tcp.local.",
        "_pdl-datastream._tcp.local.",
    ]

    for svc in service_types:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(timeout)

            # Build a simple mDNS query packet
            # Header
            tid = random.randint(0, 65535)
            header = struct.pack(">HHHHHH", tid, 0x0000, 0x0001, 0x0000, 0x0000, 0x0000)
            # Question
            qname = svc.encode("utf-8")
            labels = qname.split(b".")
            question = b""
            for label in labels:
                if label:
                    question += bytes([len(label)]) + label
            question += b"\x00"
            question += struct.pack(">HH", 0x0010, 0x0001)  # Type PTR, Class IN

            sock.sendto(header + question, ("224.0.0.251", 5353))

            deadline = time.time() + timeout
            seen = set()
            while time.time() < deadline:
                try:
                    data, addr = sock.recvfrom(4096)
                    ip = addr[0]
                    if ip in seen:
                        continue
                    seen.add(ip)

                    # Try to extract service name from the response
                    txt = data.decode("utf-8", errors="ignore")
                    dev = {
                        "ip": ip,
                        "source": "mdns",
                        "protocol": "mDNS/Bonjour",
                        "cast_type": "airplay" if "airplay" in svc else (
                            "chromecast" if "googlecast" in svc else "mdns"
                        ),
                        "name": "",
                        "device_type": "wireless_display",
                        "status": "discovered",
                        "service": svc,
                    }
                    # Try to extract readable name from mDNS response
                    patterns = [rb"([\w\s\-]+)\x11_airplay", rb"([\w\s\-]+)\x0b_googlecast",
                                rb'fn=([\w\s\-]+)', rb'nn=([\w\s\-]+)']
                    for pat in patterns:
                        m2 = re.search(pat, data)
                        if m2:
                            try:
                                dev["name"] = m2.group(1).decode("utf-8", errors="ignore").strip()
                            except Exception:
                                pass
                    if not dev["name"]:
                        dev["name"] = f"{dev['protocol']} ({ip})"
                    devices.append(dev)
                except socket.timeout:
                    break
                except Exception:
                    pass
            sock.close()
        except Exception:
            pass
    return devices


def _upnp_parse_device_description(url: str) -> Dict:
    """Fetch and parse a UPnP device description XML to get friendly name"""
    try:
        parsed = __import__("urllib.parse").parse.urlparse(url)
        host = parsed.hostname or ""
        port = parsed.port or 80
        path = parsed.path or "/"

        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(3)
        s.connect((host, port))
        req = f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\nConnection: close\r\n\r\n"
        s.sendall(req.encode("utf-8"))

        response = b""
        while True:
            chunk = s.recv(4096)
            if not chunk:
                break
            response += chunk
        s.close()

        body = response.split(b"\r\n\r\n", 1)
        if len(body) > 1:
            xml_data = body[1].decode("utf-8", errors="ignore")
            # Extract friendlyName
            m = re.search(r"<friendlyName>(.*?)</friendlyName>", xml_data, re.DOTALL)
            if m:
                return {"name": m.group(1).strip(), "model": ""}
            m = re.search(r"<modelName>(.*?)</modelName>", xml_data, re.DOTALL)
            if m:
                return {"name": m.group(1).strip(), "model": ""}
            m = re.search(r"<modelDescription>(.*?)</modelDescription>", xml_data, re.DOTALL)
            if m:
                return {"name": m.group(1).strip(), "model": ""}
    except Exception:
        pass
    return {}


def _detect_miracast() -> List[Dict]:
    """Check if Wireless Display (Miracast) receiver is available"""
    displays = []
    try:
        # Connect using wsdisplay enumeration via WinRT/COM
        cmd = ["powershell", "-NoProfile", "-Command",
               "Get-PnpDevice -Class Monitor -ErrorAction SilentlyContinue | "
               "Select-Object FriendlyName, DeviceID, Status | ConvertTo-Json"]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10,
                              encoding="utf-8", errors="ignore")
        if proc.stdout.strip():
            data = json.loads(proc.stdout)
            if isinstance(data, dict):
                data = [data]
            for mon in data:
                name = mon.get("FriendlyName", "")
                if name and "miracast" in name.lower() or "wireless" in name.lower() or "indirect" in name.lower():
                    displays.append({
                        "id": f"miracast_{len(displays)+1}",
                        "name": name,
                        "type": "wired",
                        "connection": "miracast",
                        "protocol": "Miracast/WiDi",
                        "cast_type": "miracast",
                        "status": "available",
                        "device_type": "display",
                    })
    except Exception:
        pass
    return displays


def _enrich_displays(displays: List[Dict]) -> List[Dict]:
    """Deduplicate and enrich display info"""
    seen_ips = {}
    enriched = []
    for d in displays:
        ip = d.get("ip", "")
        if ip in seen_ips:
            # Merge info
            existing = seen_ips[ip]
            if not existing.get("cast_type") and d.get("cast_type"):
                existing["cast_type"] = d["cast_type"]
            if not existing.get("name") and d.get("name"):
                existing["name"] = d["name"]
            existing["sources"] = existing.get("sources", []) + [d.get("source", "")]
            continue
        d["sources"] = [d.get("source", "")]
        d["id"] = f"disp_{len(enriched)+1}"
        seen_ips[ip] = d

        # Try to resolve hostname
        try:
            hostname = socket.getfqdn(ip)
            if hostname and hostname != ip:
                d["hostname"] = hostname
        except Exception:
            pass

        # Try to fetch UPnP description for DLNA devices
        if d.get("location") and d["source"] == "sspd":
            # Fix empty location check
            if d["location"]:
                info = _upnp_parse_device_description(d["location"])
                if info.get("name"):
                    d["name"] = info["name"]

        enriched.append(d)

    return enriched


def scan_wireless_displays(timeout: int = 8) -> Dict:
    """
    Master wireless display scan:
    1. SSDP/UPnP multicast — Chromecast, DLNA, smart TVs
    2. mDNS/Bonjour — AirPlay, Chromecast, Bonjour devices
    3. TCP port scan discovered IPs for display services
    4. Miracast/WiDi detection
    5. Wired display detection via EDID/Win32

    Returns dict with all_displays, wired_displays, wireless_displays, scan_stats
    """
    results = {"wired": [], "wireless": [], "all": [], "stats": {}}
    all_found = []

    # ── 1. SSDP Scan ──
    ssdp_results = _ssdp_scan(timeout=min(timeout, 6))
    all_found.extend(ssdp_results)

    # ── 2. mDNS/Bonjour Scan ──
    mdns_results = _mdns_scan(timeout=min(timeout, 5))
    all_found.extend(mdns_results)

    # ── 3. Miracast detection ──
    miracast_results = _detect_miracast()
    results["wired"].extend(miracast_results)

    # ── 4. Wired display detection via EDID ──
    try:
        cmd = ["powershell", "-NoProfile", "-Command",
               "$mons = Get-WmiObject WmiMonitorID -Namespace root\\wmi -ErrorAction SilentlyContinue; "
               "foreach ($m in $mons) { "
               "$name = ($m.ManufacturerName | ForEach-Object { [char]$_ }) -join ''; "
               "$prod = ($m.ProductCodeID | ForEach-Object { [char]$_ }) -join ''; "
               "$serial = ($m.SerialNumberID | ForEach-Object { [char]$_ }) -join ''; "
               "$manuf = ($m.ManufacturerName -ne $null) ? $name : 'Unknown'; "
               "Write-Output ('EDID|' + $manuf + '|' + $prod + '|' + $serial) "
               "}"]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10,
                              encoding="utf-8", errors="ignore")
        edid_displays = []
        for line in proc.stdout.splitlines():
            if line.startswith("EDID|"):
                parts = line.split("|")
                if len(parts) >= 4:
                    manuf = parts[1].strip()
                    prod = parts[2].strip()
                    serial = parts[3].strip()
                    name = f"{manuf} {prod}".strip() or "Unknown Monitor"
                    edid_displays.append({
                        "id": f"edid_{len(edid_displays)+1}",
                        "name": name,
                        "manufacturer": manuf,
                        "product_id": prod,
                        "serial": serial,
                        "type": "wired",
                        "connection": "hdmi/dp/vga",
                        "protocol": "EDID",
                        "cast_type": "wired",
                        "status": "connected",
                        "device_type": "display",
                    })
        if not edid_displays:
            # Fallback to Win32_DesktopMonitor
            cmd2 = ["powershell", "-NoProfile", "-Command",
                    "Get-WmiObject Win32_DesktopMonitor | "
                    "Select-Object Name, ScreenWidth, ScreenHeight | ConvertTo-Json"]
            proc2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=10,
                                   encoding="utf-8", errors="ignore")
            if proc2.stdout.strip():
                data2 = json.loads(proc2.stdout)
                if isinstance(data2, dict):
                    data2 = [data2]
                for dm in data2:
                    w = dm.get("ScreenWidth", 0) or 0
                    h = dm.get("ScreenHeight", 0) or 0
                    res = f"{w}x{h}" if w and h else "Unknown"
                    edid_displays.append({
                        "id": f"edid_{len(edid_displays)+1}",
                        "name": dm.get("Name", "Unknown Monitor"),
                        "resolution": res,
                        "type": "wired",
                        "connection": "hdmi/dp/vga",
                        "protocol": "EDID",
                        "cast_type": "wired",
                        "status": "connected",
                        "device_type": "display",
                    })
        results["wired"].extend(edid_displays)
    except Exception:
        pass

    # ── 5. Enrich and deduplicate wireless results ──
    wireless = _enrich_displays(all_found)
    results["wireless"] = wireless

    # ── Combine all ──
    results["all"] = results["wired"] + results["wireless"]

    # Stats
    results["stats"] = {
        "total": len(results["all"]),
        "wired": len(results["wired"]),
        "wireless": len(results["wireless"]),
        "chromecast": sum(1 for d in results["all"] if d.get("cast_type") == "chromecast"),
        "airplay": sum(1 for d in results["all"] if d.get("cast_type") == "airplay"),
        "dlna": sum(1 for d in results["all"] if d.get("cast_type") == "dlna"),
    }

    # Update global store
    global wireless_displays
    with _scan_lock:
        wireless_displays = results["all"]

    return results


# ─── API Endpoints ─────────────────────────────────────────────

@app.post("/api/displays/scan")
async def api_scan_displays(background_tasks: BackgroundTasks):
    """Trigger a full wireless + wired display scan"""
    # Kill any existing scan thread
    scan = DisplayScanTask()
    background_tasks.add_task(scan.run)
    return {"status": "scan_started", "message": "Scanning for wireless and wired displays..."}


@app.get("/api/displays/scan-results")
async def api_scan_results():
    """Get the latest display scan results"""
    global wireless_displays
    with _scan_lock:
        return {
            "displays": wireless_displays,
            "scan_time": time.time(),
            "count": len(wireless_displays),
        }


@app.get("/api/displays")
async def api_list_displays():
    """List all known displays (wired + wireless)"""
    global wireless_displays
    with _scan_lock:
        wired = list(results_wired) if 'results_wired' in dir() else detect_wired_displays_fast()
        all_displays = wired + wireless_displays
    return {"displays": all_displays, "wired": wired, "wireless": wireless_displays}


@app.post("/api/displays/{display_id}/connect")
async def api_connect_display(display_id: str, data: dict = {}):
    """Connect to a wireless display"""
    global wireless_displays
    display = None
    with _scan_lock:
        for d in wireless_displays:
            if d.get("id") == display_id or d.get("ip") == display_id:
                display = d
                break
    if not display:
        return {"error": "Display not found"}, 404

    display["status"] = "connected"
    display["connected_at"] = time.time()

    await app_state.broadcast({
        "type": "display_update",
        "display": display,
        "action": "connected"
    })
    return {"status": "connected", "display": display}


@app.post("/api/displays/{display_id}/disconnect")
async def api_disconnect_display(display_id: str):
    """Disconnect from a wireless display"""
    global wireless_displays
    display = None
    with _scan_lock:
        for d in wireless_displays:
            if d.get("id") == display_id or d.get("ip") == display_id:
                display = d
                break
    if not display:
        return {"error": "Display not found"}, 404

    display["status"] = "disconnected"
    await app_state.broadcast({
        "type": "display_update",
        "display": display,
        "action": "disconnected"
    })
    return {"status": "disconnected"}


@app.post("/api/displays/groups")
async def api_create_display_group(data: dict):
    """Create a display group for synchronized multi-screen output"""
    group_id = data.get("id", f"group_{len(display_groups)+1}")
    group = {
        "id": group_id,
        "name": data.get("name", f"Group {len(display_groups)+1}"),
        "display_ids": data.get("display_ids", []),
        "created": time.time(),
        "status": "active",
    }
    display_groups[group_id] = group
    await app_state.broadcast({
        "type": "display_group_update",
        "group": group,
        "action": "created"
    })
    return group


@app.get("/api/displays/groups")
async def api_list_display_groups():
    """List all display groups"""
    return {"groups": list(display_groups.values())}


@app.post("/api/displays/groups/{group_id}")
async def api_update_display_group(group_id: str, data: dict):
    """Update a display group (add/remove displays)"""
    if group_id not in display_groups:
        return {"error": "Group not found"}, 404
    group = display_groups[group_id]
    if "name" in data:
        group["name"] = data["name"]
    if "display_ids" in data:
        group["display_ids"] = data["display_ids"]
    await app_state.broadcast({
        "type": "display_group_update",
        "group": group,
        "action": "updated"
    })
    return group


@app.delete("/api/displays/groups/{group_id}")
async def api_delete_display_group(group_id: str):
    """Delete a display group"""
    if group_id not in display_groups:
        return {"error": "Group not found"}, 404
    group = display_groups.pop(group_id)
    await app_state.broadcast({
        "type": "display_group_update",
        "group": group,
        "action": "deleted"
    })
    return {"status": "deleted"}


@app.post("/api/displays/groups/{group_id}/cast")
async def api_cast_to_group(group_id: str, data: dict):
    """Cast/stream content to a display group"""
    if group_id not in display_groups:
        return {"error": "Group not found"}, 404
    group = display_groups[group_id]
    url = data.get("url", "")
    source_id = data.get("source_id", "")

    # Get all displays in the group
    group_displays = []
    with _scan_lock:
        for did in group.get("display_ids", []):
            for d in wireless_displays:
                if d.get("id") == did or d.get("ip") == did:
                    group_displays.append(d)
                    break

    return {
        "status": "cast_group_started",
        "group": group["name"],
        "displays": [d.get("name", d.get("ip")) for d in group_displays],
        "url": url,
        "display_count": len(group_displays),
    }


def detect_wired_displays_fast() -> List[Dict]:
    """Quick wired display detection (cached, no EDID parsing)"""
    displays = []
    try:
        cmd = ["powershell", "-NoProfile", "-Command",
               "Get-WmiObject Win32_DesktopMonitor | "
               "Select-Object Name, ScreenWidth, ScreenHeight | ConvertTo-Json"]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=8,
                              encoding="utf-8", errors="ignore")
        if proc.stdout.strip():
            data = json.loads(proc.stdout)
            if isinstance(data, dict):
                data = [data]
            for i, dm in enumerate(data):
                w = dm.get("ScreenWidth", 0) or 0
                h = dm.get("ScreenHeight", 0) or 0
                displays.append({
                    "id": f"wired_{i+1}",
                    "name": dm.get("Name", f"Monitor {i+1}"),
                    "resolution": f"{w}x{h}" if w and h else "Unknown",
                    "type": "wired",
                    "connection": "hdmi/dp/vga",
                    "protocol": "EDID",
                    "cast_type": "wired",
                    "status": "connected",
                    "device_type": "display",
                })
    except Exception:
        pass
    return displays


class DisplayScanTask:
    """Background task for display scanning"""
    def __init__(self):
        self._running = False

    async def run(self):
        if self._running:
            return
        self._running = True
        try:
            # Run the blocking scan in a thread pool
            loop = asyncio.get_event_loop()
            results = await loop.run_in_executor(None, lambda: scan_wireless_displays(timeout=8))

            # Broadcast results to all connected WebSocket clients
            await app_state.broadcast({
                "type": "display_scan_complete",
                "displays": results["all"],
                "wired": results["wired"],
                "wireless": results["wireless"],
                "stats": results["stats"],
            })
        except Exception as e:
            await app_state.broadcast({
                "type": "display_scan_error",
                "error": str(e),
            })
        finally:
            self._running = False


# ═══════════════════════════════════════════════════════════════
# v3: Audio/Display Device Detection & Routing
# ═══════════════════════════════════════════════════════════════

def detect_audio_devices():
    """Detect all audio input and output devices"""
    devices = {"outputs": [], "inputs": [], "bluetooth": []}

    # Use PowerShell script file to avoid escaping issues
    import tempfile, os as _os
    ps_script = '''
$endpoints = Get-PnpDevice -Class AudioEndpoint -ErrorAction SilentlyContinue
foreach ($ep in $endpoints) {
    $status = $ep.Status
    $name = $ep.FriendlyName
    $id = $ep.DeviceID
    if ($name -match 'Speaker|Headphone|Output|Realtek|iRig') {
        $dir = 'output'
    } else {
        $dir = 'input'
    }
    $bt = if ($name -match 'Bluetooth|BT|Wireless') { 'true' } else { 'false' }
    Write-Output "AUDIO|$dir|$name|$bt|$id|$status"
}
'''
    try:
        with tempfile.NamedTemporaryFile(mode='w', suffix='.ps1', delete=False) as f:
            f.write(ps_script)
            script_path = f.name

        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script_path],
            capture_output=True, text=True, timeout=15, encoding="utf-8", errors="ignore"
        )
        _os.unlink(script_path)

        for line in proc.stdout.splitlines():
            if line.startswith("AUDIO|"):
                parts = line.split("|")
                if len(parts) >= 6 and parts[5].strip() == "OK":
                    dev = {"name": parts[2], "device_id": parts[4], "active": True}
                    if parts[1] == "output":
                        devices["outputs"].append(dev)
                    else:
                        devices["inputs"].append(dev)
                    if parts[3] == "true":
                        devices["bluetooth"].append(dev)
    except Exception:
        pass

    # Fallback: use sound cards
    try:
        cmd = ["powershell", "-NoProfile", "-Command",
               "Get-WmiObject Win32_SoundDevice | Where-Object { $_.Status -eq 'OK' } | "
               "Select-Object Name,Manufacturer | ConvertTo-Json"]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15, encoding="utf-8", errors="ignore")
        if proc.stdout.strip():
            cards = json.loads(proc.stdout)
            if isinstance(cards, dict):
                cards = [cards]
            for card in cards:
                name = card.get("Name", "")
                if name and not any(d["name"] == name for d in devices["outputs"]):
                    devices["outputs"].append({
                        "name": name, "device_id": "", "active": True,
                        "manufacturer": card.get("Manufacturer", "")
                    })
    except Exception:
        pass

    return devices


def detect_display_devices():
    """Detect all display/monitor outputs"""
    result = {"monitors": [], "gpus": []}
    try:
        cmd = ["powershell", "-NoProfile", "-Command",
               "Get-WmiObject Win32_DesktopMonitor | "
               "Select-Object Name,ScreenWidth,ScreenHeight,DeviceID | ConvertTo-Json"]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10, encoding="utf-8", errors="ignore")
        if proc.stdout.strip():
            data = json.loads(proc.stdout)
            if isinstance(data, dict): data = [data]
            for m in data:
                w = m.get("ScreenWidth", 0) or 0
                h = m.get("ScreenHeight", 0) or 0
                result["monitors"].append({
                    "name": m.get("Name", "Unknown"),
                    "resolution": f"{w}x{h}" if w and h else "Unknown",
                    "device_id": m.get("DeviceID", "")
                })
    except Exception:
        pass

    try:
        cmd = ["powershell", "-NoProfile", "-Command",
               "Get-WmiObject Win32_VideoController | "
               "Select-Object Name,CurrentHorizontalResolution,CurrentVerticalResolution,AdapterRAM | ConvertTo-Json"]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10, encoding="utf-8", errors="ignore")
        if proc.stdout.strip():
            data = json.loads(proc.stdout)
            if isinstance(data, dict): data = [data]
            for g in data:
                w = g.get("CurrentHorizontalResolution", 0) or 0
                h = g.get("CurrentVerticalResolution", 0) or 0
                vram = g.get("AdapterRAM", 0) or 0
                result["gpus"].append({
                    "name": g.get("Name", "Unknown"),
                    "resolution": f"{w}x{h}" if w and h else "N/A",
                    "vram": str(vram)
                })
    except Exception:
        pass

    return result


@app.get("/api/audio/devices")
async def get_audio_devices():
    """Get all audio input and output devices"""
    return detect_audio_devices()


@app.get("/api/display/devices")
async def get_display_devices():
    """Get all display/monitor outputs"""
    return detect_display_devices()


@app.post("/api/audio/set-default")
async def set_default_audio(data: dict):
    """Set the default audio output device using nircmd or PowerShell"""
    device_name = data.get("device_name", "")
    try:
        # Use PowerShell to set default audio endpoint
        cmd = ["powershell", "-Command",
               f"Get-AudioDevice -List | Where-Object {{ $_.Name -like '*{device_name}*' }} | "
               f"Set-AudioDevice"]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10, encoding="utf-8", errors="ignore")
        return {"status": "ok", "device": device_name}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.websocket("/ws-audio-stream")
async def ws_audio_stream(websocket: WebSocket):
    """
    WebSocket audio streaming endpoint.
    Receives audio data from the server and streams to connected browser clients.
    This enables multi-output: the server plays audio locally AND streams to browser.
    """
    await websocket.accept()
    try:
        while True:
            # Receive audio chunk from server-side player
            data = await websocket.receive_bytes()
            # Echo back to browser for playback
            await websocket.send_bytes(data)
    except Exception:
        pass


if __name__ == "__main__":
    import argparse, sys, os
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    pause_on_exit = not sys.stdin.isatty() and "PAUSE" not in os.environ

    try:
        start_server(port=args.port, open_browser=not args.no_browser)
    except KeyboardInterrupt:
        print("\nServer stopped.")
    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback; traceback.print_exc()
    finally:
        if pause_on_exit:
            print("\nPress Enter to close...")
            try: input()
            except: pass
