"""
Network Device Scanner
Discovers devices on the local network via ARP, ICMP ping sweep, and port probing.
"""
import asyncio
import ipaddress
import re
import socket
import subprocess
import platform
import time
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field, asdict


# Known MAC OUI prefixes (first 3 octets) → vendor
MAC_OUI = {
    "00:50:56": "VMware", "00:0c:29": "VMware", "00:05:69": "VMware",
    "08:00:27": "VirtualBox", "0a:00:27": "VirtualBox",
    "b8:27:eb": "Raspberry Pi", "dc:a6:32": "Raspberry Pi", "e4:5f:01": "Raspberry Pi",
    "00:1a:2b": "Cisco", "00:1b:44": "Cisco", "00:1c:58": "Cisco", "f8:66:f2": "Cisco",
    "00:17:88": "Philips Hue", "ec:b5:fa": "Philips",
    "64:69:4e": "Amazon", "fc:a1:83": "Amazon", "44:65:0d": "Amazon", "50:dc:e7": "Amazon",
    "ac:cf:23": "Espressif (ESP8266/ESP32)", "3c:71:bf": "Espressif", "24:0a:c4": "Espressif",
    "00:04:4b": "NVIDIA", "00:26:2d": "NVIDIA",
    "30:9c:23": "LG", "00:1e:75": "LG", "00:1f:e3": "LG", "58:fd:b1": "LG",
    "00:1a:22": "Samsung", "00:12:fb": "Samsung", "00:15:99": "Samsung", "00:16:32": "Samsung",
    "00:1d:25": "Samsung", "00:21:19": "Samsung", "00:23:39": "Samsung", "00:24:54": "Samsung",
    "00:25:66": "Samsung", "00:26:5f": "Samsung", "00:37:6d": "Samsung", "08:ec:a9": "Samsung",
    "0c:89:10": "Samsung", "10:1d:c0": "Samsung", "14:49:e0": "Samsung", "18:22:7e": "Samsung",
    "1c:5a:3e": "Samsung", "20:13:e0": "Samsung", "24:4b:81": "Samsung", "2c:44:01": "Samsung",
    "30:96:fb": "Samsung", "38:aa:3c": "Samsung", "3c:5a:37": "Samsung", "40:16:3e": "Samsung",
    "48:44:f7": "Samsung", "4c:66:41": "Samsung", "50:c8:e5": "Samsung", "54:88:0e": "Samsung",
    "5c:0a:5b": "Samsung", "60:af:6d": "Samsung", "64:b8:53": "Samsung", "68:eb:ae": "Samsung",
    "6c:2f:2c": "Samsung", "70:2c:1f": "Samsung", "78:47:1d": "Samsung", "7c:64:56": "Samsung",
    "80:1f:02": "Samsung", "84:25:db": "Samsung", "88:32:9b": "Samsung", "8c:71:f8": "Samsung",
    "90:18:7c": "Samsung", "94:35:0a": "Samsung", "98:52:3d": "Samsung", "9c:8c:6e": "Samsung",
    "a0:82:1f": "Samsung", "a4:18:75": "Samsung", "a8:06:00": "Samsung", "ac:5f:3e": "Samsung",
    "b0:10:41": "Samsung", "b4:79:a7": "Samsung", "b8:bb:af": "Samsung", "bc:44:86": "Samsung",
    "c0:bd:d1": "Samsung", "c4:57:6e": "Samsung", "c8:19:f7": "Samsung", "cc:07:ab": "Samsung",
    "d0:66:7b": "Samsung", "d4:87:d8": "Samsung", "d8:57:ef": "Samsung", "dc:ef:ca": "Samsung",
    "e0:99:71": "Samsung", "e4:7c:f9": "Samsung", "e8:11:32": "Samsung", "ec:1d:7f": "Samsung",
    "f0:25:b7": "Samsung", "f4:42:8f": "Samsung", "f8:04:2e": "Samsung", "fc:03:9f": "Samsung",
    "00:09:18": "Sony", "00:13:15": "Sony", "00:19:c5": "Sony", "00:1a:80": "Sony",
    "00:1d:0d": "Sony", "00:1e:45": "Sony", "00:21:91": "Sony", "00:24:8d": "Sony",
    "00:26:66": "Sony", "04:5d:4b": "Sony", "0c:fe:45": "Sony", "10:4f:a8": "Sony",
    "18:03:73": "Sony", "1c:7b:21": "Sony", "20:54:76": "Sony", "28:0d:fc": "Sony",
    "2c:cc:44": "Sony", "30:17:c8": "Sony", "34:3d:c4": "Sony", "3c:07:71": "Sony",
    "40:b8:37": "Sony", "44:d4:e0": "Sony", "4c:20:b8": "Sony", "54:42:49": "Sony",
    "58:48:22": "Sony", "5c:b5:24": "Sony", "68:27:37": "Sony", "6c:0e:0d": "Sony",
    "70:9e:29": "Sony", "78:c8:81": "Sony", "7c:46:85": "Sony", "84:c7:ea": "Sony",
    "88:e9": "Sony", "8c:64:22": "Sony", "90:c1:15": "Sony", "94:ce:2c": "Sony",
    "9c:5c:f9": "Sony", "a0:e4:53": "Sony", "a8:e3:ee": "Sony", "b0:05:94": "Sony",
    "b4:52:7d": "Sony", "bc:60:a7": "Sony", "c0:49:ef": "Sony", "c8:63:f1": "Sony",
    "d0:51:62": "Sony", "d8:bb:2c": "Sony", "dc:03:98": "Sony", "e0:4f:43": "Sony",
    "e8:91:20": "Sony", "f0:bf:97": "Sony", "f4:f5:a5": "Sony", "fc:0f:e6": "Sony",
    "00:0c:29": "VMware", "00:50:56": "VMware",
    "00:15:5d": "Microsoft Hyper-V",
    "00:03:ff": "Microsoft", "00:12:5a": "Microsoft", "00:15:17": "Microsoft",
    "00:17:fa": "Microsoft", "00:1d:d8": "Microsoft", "00:22:48": "Microsoft",
    "00:24:d7": "Microsoft", "00:25:ae": "Microsoft", "00:50:f2": "Microsoft",
    "0c:54:a5": "Microsoft", "10:77:b1": "Microsoft", "14:13:30": "Microsoft",
    "18:3d:a2": "Microsoft", "1c:98:c2": "Microsoft", "20:68:9d": "Microsoft",
    "28:18:78": "Microsoft", "2c:54:91": "Microsoft", "30:03:c8": "Microsoft",
    "38:f2:3e": "Microsoft", "3c:22:fb": "Microsoft", "40:55:82": "Microsoft",
    "48:50:73": "Microsoft", "4c:0b:be": "Microsoft", "50:1a:c5": "Microsoft",
    "58:82:a8": "Microsoft", "5c:ba:37": "Microsoft", "60:45:bd": "Microsoft",
    "68:05:71": "Microsoft", "6c:29:95": "Microsoft", "70:10:5c": "Microsoft",
    "74:e2:8c": "Microsoft", "78:0c:b8": "Microsoft", "7c:ed:8d": "Microsoft",
    "80:c5:e6": "Microsoft", "84:63:d6": "Microsoft", "88:90:8d": "Microsoft",
    "8c:a9:82": "Microsoft", "90:dd:5d": "Microsoft", "98:5f:d3": "Microsoft",
    "9c:6c:15": "Microsoft", "a0:36:bc": "Microsoft", "a4:83:e7": "Microsoft",
    "a8:66:7f": "Microsoft", "ac:7a:4d": "Microsoft", "b0:10:41": "Microsoft",
    "b4:ae:2b": "Microsoft", "b8:31:b5": "Microsoft", "bc:83:85": "Microsoft",
    "c0:33:5e": "Microsoft", "c4:9d:ed": "Microsoft", "c8:3f:26": "Microsoft",
    "cc:3a:61": "Microsoft", "d0:25:98": "Microsoft", "d4:20:00": "Microsoft",
    "d8:9e:f3": "Microsoft", "dc:b4:c4": "Microsoft", "e0:06:e6": "Microsoft",
    "e4:c7:22": "Microsoft", "e8:06:88": "Microsoft", "ec:83:50": "Microsoft",
    "f0:6e:0b": "Microsoft", "f4:63:49": "Microsoft", "f8:63:3f": "Microsoft",
    "fc:15:b4": "Microsoft",
    "00:08:22": "Infrant", "00:14:22": "Dell", "00:18:8b": "Dell", "00:1a:a0": "Dell",
    "00:1c:23": "Dell", "00:21:70": "Dell", "00:22:19": "Dell", "00:23:ae": "Dell",
    "00:25:64": "Dell", "00:26:b9": "Dell", "08:00:27": "VirtualBox",
    "18:03:73": "Dell", "18:66:da": "Dell", "18:a9:9b": "Dell", "18:fb:7b": "Dell",
    "1c:40:24": "Dell", "24:b6:fd": "Dell", "28:f1:0e": "Dell", "2c:27:d7": "Dell",
    "2c:44:fd": "Dell", "34:17:eb": "Dell", "3c:07:54": "Dell", "44:a8:42": "Dell",
    "48:4d:7e": "Dell", "4c:76:25": "Dell", "50:9a:4c": "Dell", "54:bf:64": "Dell",
    "58:8a:5a": "Dell", "5c:26:0a": "Dell", "64:00:6a": "Dell", "64:51:06": "Dell",
    "6c:2b:59": "Dell", "74:86:7a": "Dell", "78:2b:cb": "Dell", "78:45:c4": "Dell",
    "78:8c:b5": "Dell", "84:2b:2b": "Dell", "84:8f:69": "Dell", "8c:ec:4b": "Dell",
    "90:b1:1c": "Dell", "98:90:96": "Dell", "9c:93:4e": "Dell", "a4:1f:72": "Dell",
    "a4:4c:c8": "Dell", "a4:ba:db": "Dell", "a4:f1:e8": "Dell", "b0:83:fe": "Dell",
    "b4:e1:0f": "Dell", "b8:2a:72": "Dell", "b8:85:84": "Dell", "b8:ac:6f": "Dell",
    "bc:30:5b": "Dell", "c0:4a:00": "Dell", "c4:8e:8f": "Dell", "c8:1f:66": "Dell",
    "c8:f7:50": "Dell", "cc:48:3a": "Dell", "d0:67:e5": "Dell", "d4:ae:52": "Dell",
    "d4:bed:9": "Dell", "d8:9e:f3": "Dell", "dc:f4:01": "Dell", "e0:db:55": "Dell",
    "e4:43:4b": "Dell", "e8:6a:64": "Dell", "ec:f4:bb": "Dell", "f0:1f:af": "Dell",
    "f0:4d:a2": "Dell", "f0:d5:bf": "Dell", "f4:8e:38": "Dell", "f8:bc:12": "Dell",
    "f8:db:88": "Dell", "fc:15:b4": "Dell",
    "00:0c:41": "TP-Link", "00:14:78": "TP-Link", "00:1d:0f": "TP-Link",
    "00:23:cd": "TP-Link", "00:27:19": "TP-Link", "10:fe:ed": "TP-Link",
    "14:cc:20": "TP-Link", "14:cf:92": "TP-Link", "18:a6:f7": "TP-Link",
    "1c:fa:68": "TP-Link", "24:69:68": "TP-Link", "30:b5:c2": "TP-Link",
    "50:fa:84": "TP-Link", "54:c8:0f": "TP-Link", "5c:89:9a": "TP-Link",
    "60:e3:27": "TP-Link", "64:56:01": "TP-Link", "64:66:b3": "TP-Link",
    "64:70:02": "TP-Link", "6c:e8:73": "TP-Link", "74:da:88": "TP-Link",
    "78:a1:06": "TP-Link", "84:16:f9": "TP-Link", "a0:f3:c1": "TP-Link",
    "ac:84:c6": "TP-Link", "b0:48:7a": "TP-Link", "b0:95:75": "TP-Link",
    "b0:be:76": "TP-Link", "c0:25:e9": "TP-Link", "c4:6e:1f": "TP-Link",
    "c8:3a:35": "TP-Link", "cc:32:e5": "TP-Link", "d4:6e:0e": "TP-Link",
    "d8:07:b6": "TP-Link", "e4:d3:32": "TP-Link", "f4:ec:38": "TP-Link",
    "f8:1a:67": "TP-Link", "fc:f5:28": "TP-Link",
    "00:04:ed": "Netgear", "00:0f:b5": "Netgear", "00:14:6c": "Netgear",
    "00:1b:2f": "Netgear", "00:1e:2a": "Netgear", "00:1f:33": "Netgear",
    "00:22:3f": "Netgear", "00:24:b2": "Netgear", "00:26:f2": "Netgear",
    "08:bd:43": "Netgear", "0c:54:a5": "Netgear", "10:0d:7f": "Netgear",
    "10:da:43": "Netgear", "20:4e:7f": "Netgear", "2c:b0:5d": "Netgear",
    "30:46:9a": "Netgear", "4c:60:de": "Netgear", "6c:b0:ce": "Netgear",
    "74:44:01": "Netgear", "84:1b:5e": "Netgear", "9c:d3:6d": "Netgear",
    "a4:2b:8c": "Netgear", "c0:3f:0e": "Netgear", "c4:3d:c7": "Netgear",
    "e0:46:9a": "Netgear", "e0:91:f5": "Netgear", "e4:f4:c6": "Netgear",
    "00:0e:58": "Apple", "00:14:51": "Apple", "00:17:f2": "Apple",
    "00:1b:63": "Apple", "00:1c:b3": "Apple", "00:1d:4f": "Apple",
    "00:1e:52": "Apple", "00:1e:c2": "Apple", "00:1f:5b": "Apple",
    "00:1f:f3": "Apple", "00:21:e9": "Apple", "00:22:41": "Apple",
    "00:23:12": "Apple", "00:23:32": "Apple", "00:23:6c": "Apple",
    "00:23:df": "Apple", "00:24:36": "Apple", "00:25:00": "Apple",
    "00:25:4b": "Apple", "00:25:bc": "Apple", "00:26:08": "Apple",
    "00:26:4a": "Apple", "00:26:b0": "Apple", "00:26:bb": "Apple",
    "00:30:65": "Apple", "00:3e:e1": "Apple", "00:50:e4": "Apple",
    "00:56:cd": "Apple", "00:61:71": "Apple", "00:88:65": "Apple",
    "00:c6:10": "Apple", "04:0c:ce": "Apple", "04:15:52": "Apple",
    "04:1e:64": "Apple", "04:26:65": "Apple", "04:48:c9": "Apple",
    "04:4b:ed": "Apple", "04:52:f3": "Apple", "04:54:53": "Apple",
    "04:69:f8": "Apple", "04:d3:cf": "Apple", "04:db:56": "Apple",
    "04:e5:36": "Apple", "04:f1:3e": "Apple", "04:f7:e4": "Apple",
    "08:00:07": "Apple", "08:66:98": "Apple", "08:6d:41": "Apple",
    "08:70:45": "Apple", "08:74:02": "Apple", "08:e6:89": "Apple",
    "10:1c:0c": "Apple", "10:40:f3": "Apple", "10:93:e9": "Apple",
    "10:9a:dd": "Apple", "10:b0:56": "Apple", "10:ce:a9": "Apple",
    "10:dd:b1": "Apple", "14:10:9f": "Apple", "14:5a:05": "Apple",
    "14:8f:c6": "Apple", "14:99:e2": "Apple", "14:c2:13": "Apple",
    "18:20:32": "Apple", "18:34:51": "Apple", "18:65:90": "Apple",
    "18:81:0e": "Apple", "18:af:61": "Apple", "18:e7:f4": "Apple",
    "18:f6:43": "Apple", "18:fb:7b": "Apple", "1c:1a:c0": "Apple",
    "1c:36:bb": "Apple", "1c:5c:f2": "Apple", "1c:91:48": "Apple",
    "1c:9e:46": "Apple", "1c:ab:a7": "Apple", "20:78:f0": "Apple",
    "20:7d:74": "Apple", "20:a1:71": "Apple", "20:c9:d0": "Apple",
    "24:1e:eb": "Apple", "24:ab:81": "Apple", "28:0b:5c": "Apple",
    "28:37:37": "Apple", "28:6a:b8": "Apple", "28:6a:ba": "Apple",
    "28:cf:da": "Apple", "28:cf:e9": "Apple", "28:e0:2c": "Apple",
    "28:e1:4c": "Apple", "28:e7:cf": "Apple", "28:ed:6a": "Apple",
    "28:f0:76": "Apple", "2c:1f:23": "Apple", "2c:20:0b": "Apple",
    "2c:be:08": "Apple", "2c:f0:a2": "Apple", "2c:f0:ee": "Apple",
    "30:10:e4": "Apple", "30:35:ad": "Apple", "30:3a:64": "Apple",
    "30:63:6b": "Apple", "30:90:ab": "Apple", "30:d9:d9": "Apple",
    "30:f7:c5": "Apple", "34:08:bc": "Apple", "34:12:f9": "Apple",
    "34:15:13": "Apple", "34:36:3b": "Apple", "34:42:62": "Apple",
    "34:7c:25": "Apple", "34:95:db": "Apple", "34:ab:37": "Apple",
    "34:c0:59": "Apple", "34:c7:f9": "Apple", "34:e2:fd": "Apple",
    "38:0f:4a": "Apple", "38:48:4c": "Apple", "38:71:de": "Apple",
    "38:c9:86": "Apple", "38:f2:3e": "Apple", "3c:07:54": "Apple",
    "3c:15:c2": "Apple", "3c:2e:f9": "Apple", "3c:ab:8e": "Apple",
    "3c:d0:f8": "Apple", "3c:e0:72": "Apple", "40:30:04": "Apple",
    "40:33:1a": "Apple", "40:3c:fc": "Apple", "40:4d:7f": "Apple",
    "40:6c:8f": "Apple", "40:9c:28": "Apple", "40:a3:cc": "Apple",
    "40:b3:95": "Apple", "40:c7:11": "Apple", "40:d3:2d": "Apple",
    "40:f3:08": "Apple", "44:00:10": "Apple", "44:2a:60": "Apple",
    "44:4c:0c": "Apple", "44:4c:a8": "Apple", "44:5e:f3": "Apple",
    "44:6d:57": "Apple", "44:6d:6c": "Apple", "44:94:fc": "Apple",
    "44:d8:84": "Apple", "44:fb:42": "Apple", "48:43:7c": "Apple",
    "48:4b:aa": "Apple", "48:60:5f": "Apple", "48:74:6e": "Apple",
    "48:a1:95": "Apple", "48:a9:1c": "Apple", "48:bf:6b": "Apple",
    "48:d7:05": "Apple", "48:e9:f1": "Apple", "4c:32:75": "Apple",
    "4c:56:9d": "Apple", "4c:74:bf": "Apple", "4c:8d:79": "Apple",
    "4c:b1:99": "Apple", "50:32:37": "Apple", "50:3e:aa": "Apple",
    "50:7a:55": "Apple", "50:82:d5": "Apple", "50:84:74": "Apple",
    "50:8c:b1": "Apple", "50:a6:7f": "Apple", "50:d8:56": "Apple",
    "50:de:06": "Apple", "50:ea:d6": "Apple", "54:26:96": "Apple",
    "54:33:cb": "Apple", "54:4e:45": "Apple", "54:99:63": "Apple",
    "54:9f:13": "Apple", "54:e4:3a": "Apple", "54:ea:a8": "Apple",
    "58:1f:28": "Apple", "58:40:4e": "Apple", "58:55:ca": "Apple",
    "58:7f:57": "Apple", "58:b0:35": "Apple", "58:e2:8f": "Apple",
    "58:ef:68": "Apple", "5c:59:48": "Apple", "5c:8d:4e": "Apple",
    "5c:95:ae": "Apple", "5c:96:9d": "Apple", "5c:ad:cf": "Apple",
    "5c:f5:da": "Apple", "5c:f7:e6": "Apple", "5c:f9:38": "Apple",
    "60:03:08": "Apple", "60:30:d4": "Apple", "60:33:4b": "Apple",
    "60:69:44": "Apple", "60:8b:0e": "Apple", "60:8d:26": "Apple",
    "60:a3:7d": "Apple", "60:c5:47": "Apple", "60:d9:c7": "Apple",
    "60:f4:94": "Apple", "60:fa:9d": "Apple", "60:fb:42": "Apple",
    "60:fd:a6": "Apple", "64:20:0c": "Apple", "64:5a:04": "Apple",
    "64:76:ba": "Apple", "64:9a:be": "Apple", "64:a3:cb": "Apple",
    "64:a5:c3": "Apple", "64:b0:a6": "Apple", "64:b9:e8": "Apple",
    "64:c7:63": "Apple", "64:e6:82": "Apple", "68:09:27": "Apple",
    "68:5b:35": "Apple", "68:96:7b": "Apple", "68:9c:70": "Apple",
    "68:a8:6d": "Apple", "68:ae:20": "Apple", "68:d9:3c": "Apple",
    "68:db:ca": "Apple", "68:fb:7e": "Apple", "6c:19:c0": "Apple",
    "6c:3e:6d": "Apple", "6c:40:08": "Apple", "6c:70:9f": "Apple",
    "6c:72:e7": "Apple", "6c:8d:c1": "Apple", "6c:94:f8": "Apple",
    "6c:96:cf": "Apple", "6c:ab:31": "Apple", "6c:c2:6b": "Apple",
    "70:14:a6": "Apple", "70:3e:ac": "Apple", "70:48:0f": "Apple",
    "70:56:81": "Apple", "70:73:cb": "Apple", "70:81:eb": "Apple",
    "70:a2:b3": "Apple", "70:cd:60": "Apple", "70:de:e2": "Apple",
    "70:e7:2c": "Apple", "74:1b:b2": "Apple", "74:81:14": "Apple",
    "74:e1:b6": "Apple", "74:e2:f5": "Apple", "78:31:c1": "Apple",
    "78:3a:84": "Apple", "78:4f:43": "Apple", "78:6c:1c": "Apple",
    "78:7e:61": "Apple", "78:7e:d0": "Apple", "78:a3:e4": "Apple",
    "78:ca:39": "Apple", "78:d7:5f": "Apple", "78:fd:94": "Apple",
    "7c:01:91": "Apple", "7c:11:cb": "Apple", "7c:2f:80": "Apple",
    "7c:50:49": "Apple", "7c:6d:62": "Apple", "7c:6d:f8": "Apple",
    "7c:8f:de": "Apple", "7c:c3:a1": "Apple", "7c:c5:37": "Apple",
    "7c:d1:c3": "Apple", "7c:f0:5f": "Apple", "7c:fa:df": "Apple",
    "80:00:6e": "Apple", "80:49:71": "Apple", "80:82:23": "Apple",
    "80:92:9f": "Apple", "80:be:05": "Apple", "80:d6:05": "Apple",
    "80:e6:50": "Apple", "80:ea:96": "Apple", "84:29:99": "Apple",
    "84:38:35": "Apple", "84:41:67": "Apple", "84:78:8b": "Apple",
    "84:85:06": "Apple", "84:89:ad": "Apple", "84:8e:0c": "Apple",
    "84:a1:34": "Apple", "84:b1:53": "Apple", "84:b5:41": "Apple",
    "84:fc:ac": "Apple", "84:fc:fe": "Apple", "88:1f:a1": "Apple",
    "88:53:95": "Apple", "88:63:df": "Apple", "88:66:a5": "Apple",
    "88:6b:6e": "Apple", "88:c9:e8": "Apple", "88:cb:87": "Apple",
    "88:e8:7f": "Apple", "88:f0:77": "Apple", "8c:2d:aa": "Apple",
    "8c:58:77": "Apple", "8c:7b:9d": "Apple", "8c:7c:92": "Apple",
    "8c:85:90": "Apple", "8c:8e:f2": "Apple", "8c:a9:82": "Apple",
    "90:18:7c": "Apple", "90:27:e4": "Apple", "90:60:f1": "Apple",
    "90:72:40": "Apple", "90:84:0d": "Apple", "90:b0:ed": "Apple",
    "90:b2:1f": "Apple", "90:b9:31": "Apple", "90:dd:5d": "Apple",
    "90:fd:61": "Apple", "94:94:26": "Apple", "94:b0:1f": "Apple",
    "94:e9:6a": "Apple", "98:01:a7": "Apple", "98:03:d8": "Apple",
    "98:5f:d3": "Apple", "98:b8:e3": "Apple", "98:d6:bb": "Apple",
    "98:fe:94": "Apple", "9c:04:eb": "Apple", "9c:20:7b": "Apple",
    "9c:29:3f": "Apple", "9c:4f:da": "Apple", "9c:84:bf": "Apple",
    "9c:8b:a0": "Apple", "9c:f3:87": "Apple", "9c:f4:8e": "Apple",
    "a0:18:28": "Apple", "a0:99:9b": "Apple", "a0:b4:48": "Apple",
    "a0:d7:95": "Apple", "a0:ed:cd": "Apple", "a4:13:4e": "Apple",
    "a4:5e:60": "Apple", "a4:67:06": "Apple", "a4:83:e7": "Apple",
    "a4:b1:97": "Apple", "a4:b8:05": "Apple", "a4:c3:61": "Apple",
    "a4:c4:94": "Apple", "a4:d1:8c": "Apple", "a4:d1:d2": "Apple",
    "a4:e0:6a": "Apple", "a4:f1:e8": "Apple", "a8:20:66": "Apple",
    "a8:5b:78": "Apple", "a8:66:7f": "Apple", "a8:86:dd": "Apple",
    "a8:88:08": "Apple", "a8:8e:24": "Apple", "a8:96:8a": "Apple",
    "a8:bb:cf": "Apple", "a8:f9:4b": "Apple", "a8:fa:d8": "Apple",
    "ac:3c:0b": "Apple", "ac:5f:3e": "Apple", "ac:7f:3e": "Apple",
    "ac:87:a3": "Apple", "ac:88:fd": "Apple", "ac:bc:32": "Apple",
    "ac:cf:5c": "Apple", "ac:de:48": "Apple", "ac:e4:b5": "Apple",
    "ac:fd:ec": "Apple", "b0:10:41": "Apple", "b0:34:95": "Apple",
    "b0:48:1a": "Apple", "b0:65:bd": "Apple", "b0:9f:ba": "Apple",
    "b0:c5:59": "Apple", "b0:c8:ad": "Apple", "b0:d0:9c": "Apple",
    "b0:e1:7e": "Apple", "b0:ec:71": "Apple", "b4:18:d1": "Apple",
    "b4:4b:d2": "Apple", "b4:8b:19": "Apple", "b4:9c:df": "Apple",
    "b4:f0:ab": "Apple", "b4:f6:1c": "Apple", "b8:09:8a": "Apple",
    "b8:17:c2": "Apple", "b8:2d:28": "Apple", "b8:41:a4": "Apple",
    "b8:44:d9": "Apple", "b8:53:ac": "Apple", "b8:5d:0a": "Apple",
    "b8:78:2e": "Apple", "b8:8d:12": "Apple", "b8:9f:09": "Apple",
    "b8:c7:5d": "Apple", "b8:e8:56": "Apple", "b8:f6:b1": "Apple",
    "b8:ff:61": "Apple", "bc:14:01": "Apple", "bc:3b:af": "Apple",
    "bc:4c:c4": "Apple", "bc:52:b7": "Apple", "bc:54:36": "Apple",
    "bc:67:78": "Apple", "bc:6c:21": "Apple", "bc:92:6b": "Apple",
    "bc:a9:20": "Apple", "bc:d1:d3": "Apple", "bc:e4:3c": "Apple",
    "c0:63:94": "Apple", "c0:84:7a": "Apple", "c0:9f:42": "Apple",
    "c0:a5:3e": "Apple", "c0:b1:01": "Apple", "c0:ce:cd": "Apple",
    "c0:d0:12": "Apple", "c0:f2:fb": "Apple", "c4:2c:03": "Apple",
    "c4:47:3f": "Apple", "c4:98:80": "Apple", "c4:b3:01": "Apple",
    "c8:2a:14": "Apple", "c8:33:4b": "Apple", "c8:3c:85": "Apple",
    "c8:69:cd": "Apple", "c8:6f:1d": "Apple", "c8:85:50": "Apple",
    "c8:8b:d7": "Apple", "c8:8e:d1": "Apple", "c8:a8:23": "Apple",
    "c8:bc:c8": "Apple", "c8:e0:eb": "Apple", "c8:f6:50": "Apple",
    "cc:08:8d": "Apple", "cc:20:e8": "Apple", "cc:25:ef": "Apple",
    "cc:29:f5": "Apple", "cc:44:63": "Apple", "cc:78:5f": "Apple",
    "cc:96:a0": "Apple", "cc:9f:7a": "Apple", "cc:a2:23": "Apple",
    "cc:d2:81": "Apple", "cc:e0:da": "Apple", "d0:23:db": "Apple",
    "d0:4f:7e": "Apple", "d0:63:b4": "Apple", "d0:81:7a": "Apple",
    "d0:88:cb": "Apple", "d0:9f:d9": "Apple", "d0:c5:d3": "Apple",
    "d0:e1:40": "Apple", "d4:61:9d": "Apple", "d4:8f:33": "Apple",
    "d4:90:9c": "Apple", "d4:9a:20": "Apple", "d4:a3:3d": "Apple",
    "d4:a6:51": "Apple", "d4:d9:19": "Apple", "d4:f4:6f": "Apple",
    "d8:00:4d": "Apple", "d8:1d:72": "Apple", "d8:30:62": "Apple",
    "d8:5e:d3": "Apple", "d8:96:95": "Apple", "d8:9e:3f": "Apple",
    "d8:a2:5e": "Apple", "d8:bb:2c": "Apple", "d8:cf:9c": "Apple",
    "d8:d1:cb": "Apple", "dc:2b:2a": "Apple", "dc:2b:61": "Apple",
    "dc:37:14": "Apple", "dc:41:5f": "Apple", "dc:86:d8": "Apple",
    "dc:9b:9c": "Apple", "dc:a4:ca": "Apple", "dc:b5:5f": "Apple",
    "e0:5f:45": "Apple", "e0:66:78": "Apple", "e0:8e:3c": "Apple",
    "e0:98:de": "Apple", "e0:ac:cb": "Apple", "e0:b5:2d": "Apple",
    "e0:b9:a5": "Apple", "e0:b9:ba": "Apple", "e0:c7:67": "Apple",
    "e0:c9:7a": "Apple", "e0:f5:c6": "Apple", "e0:f8:47": "Apple",
    "e0:f9:be": "Apple", "e4:25:e7": "Apple", "e4:2b:34": "Apple",
    "e4:8b:7f": "Apple", "e4:98:d6": "Apple", "e4:9a:dc": "Apple",
    "e4:c6:3d": "Apple", "e4:ce:8f": "Apple", "e4:d9:68": "Apple",
    "e4:e0:a6": "Apple", "e4:e4:ab": "Apple", "e8:04:0b": "Apple",
    "e8:06:88": "Apple", "e8:2a:ea": "Apple", "e8:36:17": "Apple",
    "e8:4e:84": "Apple", "e8:50:8b": "Apple", "e8:5d:6b": "Apple",
    "e8:61:7e": "Apple", "e8:6d:52": "Apple", "e8:80:2e": "Apple",
    "e8:8d:28": "Apple", "e8:92:a4": "Apple", "e8:99:c4": "Apple",
    "e8:b2:ac": "Apple", "e8:c5:7d": "Apple", "ec:35:86": "Apple",
    "ec:5a:86": "Apple", "ec:85:2f": "Apple", "ec:ad:b8": "Apple",
    "f0:18:98": "Apple", "f0:24:75": "Apple", "f0:5c:d5": "Apple",
    "f0:6d:78": "Apple", "f0:72:8c": "Apple", "f0:99:bf": "Apple",
    "f0:b0:52": "Apple", "f0:b4:79": "Apple", "f0:c1:f1": "Apple",
    "f0:cb:81": "Apple", "f0:d5:bf": "Apple", "f0:db:e2": "Apple",
    "f0:dc:e2": "Apple", "f0:f6:1c": "Apple", "f0:f6:c1": "Apple",
    "f4:1b:a1": "Apple", "f4:37:b7": "Apple", "f4:5c:89": "Apple",
    "f4:5e:ab": "Apple", "f4:8e:38": "Apple", "f4:9f:54": "Apple",
    "f4:b7:e2": "Apple", "f4:d4:88": "Apple", "f4:f1:5a": "Apple",
    "f4:f5:a5": "Apple", "f4:f5:d8": "Apple", "f4:f9:51": "Apple",
    "f8:1e:df": "Apple", "f8:27:93": "Apple", "f8:4d:89": "Apple",
    "f8:6f:c1": "Apple", "f8:84:f2": "Apple", "f8:9e:94": "Apple",
    "f8:a9:d0": "Apple", "f8:bf:09": "Apple", "f8:c3:9e": "Apple",
    "f8:d0:bd": "Apple", "f8:e0:79": "Apple", "f8:e6:1a": "Apple",
    "fc:18:3c": "Apple", "fc:25:3f": "Apple", "fc:3f:db": "Apple",
    "fc:65:de": "Apple", "fc:a8:41": "Apple", "fc:e9:98": "Apple",
    "fc:fc:48": "Apple",
}

# Common ports to probe for device type detection
COMMON_PORTS = {
    80: "Web",
    443: "Web (SSL)",
    22: "SSH",
    23: "Telnet",
    8080: "Web (Alt)",
    8443: "Web (SSL Alt)",
    445: "SMB/Windows",
    139: "NetBIOS",
    135: "Windows RPC",
    3389: "RDP",
    5900: "VNC",
    62078: "iPhone Sync",
    7000: "AirPlay",
    7100: "AirPlay",
    554: "RTSP/Streaming",
    1935: "RTMP/Streaming",
    8000: "Streaming",
    8001: "Streaming",
    8096: "Jellyfin/Emby",
    8920: "Jellyfin SSL",
    32400: "Plex",
    32469: "Plex DLNA",
    9000: "Sonos/Streaming",
    1400: "Sonos",
    5000: "UPnP",
    1900: "UPnP/SSDP",
    5353: "mDNS",
    646: "LDP",
    2049: "NFS",
    548: "AFP",
    49152: "Windows",
}


@dataclass
class DiscoveredDevice:
    ip: str
    mac: Optional[str] = None
    hostname: Optional[str] = None
    vendor: Optional[str] = None
    device_type: str = "Unknown"
    open_ports: List[int] = field(default_factory=list)
    services: List[str] = field(default_factory=list)
    rtt_ms: Optional[float] = None
    last_seen: float = field(default_factory=time.time)

    def to_dict(self):
        d = asdict(self)
        d['last_seen'] = round(self.rtt_ms, 1) if self.rtt_ms else None
        d['open_ports'] = self.open_ports
        d['services'] = self.services
        return d


def get_vendor(mac: str) -> Optional[str]:
    """Look up vendor from MAC OUI"""
    if not mac:
        return None
    mac_upper = mac.upper().replace("-", ":")
    prefix = mac_upper[:8]
    return MAC_OUI.get(prefix)


def detect_device_type(open_ports: List[int], vendor: Optional[str], hostname: Optional[str]) -> str:
    """Guess device type from open ports, vendor, and hostname"""
    services = set()
    for p in open_ports:
        if p in COMMON_PORTS:
            services.add(COMMON_PORTS[p])

    # Check hostname hints
    hostname_lower = (hostname or "").lower()
    if any(x in hostname_lower for x in ["iphone", "ipad", "ipod"]):
        return "Apple Mobile"
    if "android" in hostname_lower:
        return "Android"
    if "samsung" in hostname_lower:
        return "Samsung Device"
    if "lg" in hostname_lower:
        return "LG Device"
    if "sony" in hostname_lower:
        return "Sony Device"
    if "roku" in hostname_lower:
        return "Roku"
    if "chromecast" in hostname_lower:
        return "Chromecast"
    if "firetv" in hostname_lower or "fire-tv" in hostname_lower:
        return "Fire TV"
    if "appletv" in hostname_lower or "apple-tv" in hostname_lower:
        return "Apple TV"
    if "nvidia" in hostname_lower or "shield" in hostname_lower:
        return "NVIDIA Shield"
    if "tv" in hostname_lower:
        return "Smart TV"
    if "speaker" in hostname_lower or "sonos" in hostname_lower:
        return "Smart Speaker"
    if "printer" in hostname_lower:
        return "Printer"
    if "nas" in hostname_lower or "synology" in hostname_lower or "qnap" in hostname_lower:
        return "NAS"
    if "pi" in hostname_lower or "raspberry" in hostname_lower:
        return "Raspberry Pi"
    if "esp" in hostname_lower:
        return "ESP Device"
    if "camera" in hostname_lower:
        return "Camera"

    # Check vendor hints
    if vendor:
        vendor_lower = vendor.lower()
        if "apple" in vendor_lower:
            if 62078 in open_ports:
                return "iPhone/iPad"
            if any(p in open_ports for p in [7000, 7100, 554]):
                return "Apple TV"
            return "Apple Device"
        if "samsung" in vendor_lower:
            return "Samsung Device"
        if "lg" in vendor_lower:
            return "LG Device"
        if "sony" in vendor_lower:
            return "Sony Device"
        if "amazon" in vendor_lower:
            return "Amazon Device"
        if "espressif" in vendor_lower:
            return "IoT Device (ESP32/ESP8266)"
        if "raspberry" in vendor_lower:
            return "Raspberry Pi"
        if "nvidia" in vendor_lower:
            return "NVIDIA Device"
        if "philips" in vendor_lower:
            return "Philips Device"
        if "vmware" in vendor_lower or "virtualbox" in vendor_lower:
            return "Virtual Machine"
        if "cisco" in vendor_lower:
            return "Cisco Device"
        if "tp-link" in vendor_lower or "netgear" in vendor_lower:
            return "Network Device"
        if "dell" in vendor_lower:
            return "Dell Device"
        if "microsoft" in vendor_lower:
            return "Microsoft Device"

    # Check port-based hints
    if 3389 in open_ports:
        return "Windows PC"
    if 32400 in open_ports:
        return "Plex Server"
    if 8096 in open_ports:
        return "Jellyfin/Emby Server"
    if 1400 in open_ports or 9000 in open_ports:
        return "Sonos Speaker"
    if 5900 in open_ports:
        return "VNC Host"
    if 445 in open_ports or 139 in open_ports:
        return "Windows/Mac/Linux PC"
    if 22 in open_ports and 80 in open_ports:
        return "Linux Server"
    if 22 in open_ports:
        return "Linux Device"
    if 80 in open_ports or 443 in open_ports or 8080 in open_ports:
        return "Web Device"
    if 554 in open_ports or 1935 in open_ports:
        return "Streaming Device"
    if 5000 in open_ports or 1900 in open_ports:
        return "UPnP Device"

    return "Unknown"


async def ping_host(ip: str, timeout: float = 0.5) -> Optional[float]:
    """Ping a host and return RTT in ms, or None if unreachable"""
    try:
        if platform.system().lower() == "windows":
            cmd = ["ping", "-n", "1", "-w", str(int(timeout * 1000)), ip]
        else:
            cmd = ["ping", "-c", "1", "-W", str(int(timeout)), ip]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout + 1)
        output = stdout.decode("utf-8", errors="ignore")

        if proc.returncode == 0:
            # Extract RTT
            match = re.search(r"time[=<](\d+\.?\d*)", output)
            if match:
                return float(match.group(1))
            return 0.1  # Reachable but couldn't parse time
        return None
    except (asyncio.TimeoutError, Exception):
        return None


async def probe_port(ip: str, port: int, timeout: float = 0.3) -> bool:
    """Check if a TCP port is open"""
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(ip, port),
            timeout=timeout
        )
        writer.close()
        await writer.wait_closed()
        return True
    except Exception:
        return False


async def get_arp_table() -> Dict[str, str]:
    """Get ARP table as {ip: mac}"""
    arp_entries = {}
    try:
        if platform.system().lower() == "windows":
            result = subprocess.run(["arp", "-a"], capture_output=True, text=True, timeout=10)
        else:
            result = subprocess.run(["arp", "-an"], capture_output=True, text=True, timeout=10)

        # Parse ARP entries
        for line in result.stdout.splitlines():
            # Windows: 192.168.1.1  00-11-22-33-44-55  dynamic
            # Linux:   ? (192.168.1.1) at 00:11:22:33:44:55 [ether] on eth0
            ip_match = re.search(r"(\d+\.\d+\.\d+\.\d+)", line)
            mac_match = re.search(r"([0-9a-fA-F]{2}[:-][0-9a-fA-F]{2}[:-][0-9a-fA-F]{2}[:-][0-9a-fA-F]{2}[:-][0-9a-fA-F]{2}[:-][0-9a-fA-F]{2})", line)
            if ip_match and mac_match:
                ip = ip_match.group(1)
                mac = mac_match.group(1).lower().replace("-", ":")
                if mac != "ff:ff:ff:ff:ff:ff":
                    arp_entries[ip] = mac
    except Exception:
        pass
    return arp_entries


async def resolve_hostname(ip: str) -> Optional[str]:
    """Reverse DNS lookup"""
    try:
        result = await asyncio.wait_for(
            asyncio.get_event_loop().run_in_executor(None, socket.gethostbyaddr, ip),
            timeout=2
        )
        return result[0]
    except Exception:
        return None


async def scan_network(
    subnet: str = None,
    max_hosts: int = 254,
    ping_timeout: float = 0.4,
    port_timeout: float = 0.25,
    on_progress=None
) -> List[DiscoveredDevice]:
    """
    Scan the local network for devices.
    1. Read ARP table for known devices
    2. Ping sweep the subnet
    3. Port probe responsive hosts
    4. Identify device types
    """
    devices: Dict[str, DiscoveredDevice] = {}

    # Step 1: ARP table
    if on_progress: on_progress("Reading ARP table...", 5)
    arp_table = await get_arp_table()
    for ip, mac in arp_table.items():
        vendor = get_vendor(mac)
        devices[ip] = DiscoveredDevice(ip=ip, mac=mac, vendor=vendor)

    # Determine subnet to scan
    if not subnet:
        # Auto-detect from local IPs
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            local_ip = s.getsockname()[0]
            s.close()
            parts = local_ip.split(".")
            subnet = f"{parts[0]}.{parts[1]}.{parts[2]}.0/24"
        except Exception:
            subnet = "192.168.1.0/24"

    if on_progress: on_progress(f"Scanning {subnet}...", 10)

    # Step 2: Ping sweep
    network = ipaddress.ip_network(subnet, strict=False)
    hosts = list(network.hosts())[:max_hosts]
    total = len(hosts)

    # Batch pings in groups of 30
    batch_size = 30
    for i in range(0, total, batch_size):
        batch = hosts[i:i + batch_size]
        tasks = [ping_host(str(h), ping_timeout) for h in batch]
        results = await asyncio.gather(*tasks)

        for host, rtt in zip(batch, results):
            ip = str(host)
            if rtt is not None:
                if ip in devices:
                    devices[ip].rtt_ms = rtt
                else:
                    devices[ip] = DiscoveredDevice(ip=ip, rtt_ms=rtt)

        progress = 10 + int((i + len(batch)) / total * 40)
        if on_progress: on_progress(f"Pinging {i+len(batch)}/{total}...", progress)

    # Step 3: Port probing on discovered hosts
    active_ips = list(devices.keys())
    if on_progress: on_progress(f"Probing ports on {len(active_ips)} hosts...", 55)

    probe_ports = [80, 443, 22, 8080, 445, 3389, 5900, 1900, 5353, 32400, 8096, 1400, 554, 1935, 5000]

    for idx, ip in enumerate(active_ips):
        tasks = [probe_port(ip, p, port_timeout) for p in probe_ports]
        results = await asyncio.gather(*tasks)
        open_ports = [p for p, open in zip(probe_ports, results) if open]
        devices[ip].open_ports = open_ports
        devices[ip].services = [COMMON_PORTS.get(p, f"Port {p}") for p in open_ports]

        if idx % 10 == 0:
            progress = 55 + int(idx / len(active_ips) * 30)
            if on_progress: on_progress(f"Probing {ip}...", progress)

    # Step 4: Hostname resolution and device type detection
    if on_progress: on_progress("Identifying devices...", 88)

    for ip in list(devices.keys())[:50]:  # Limit DNS lookups
        hostname = await resolve_hostname(ip)
        if hostname:
            devices[ip].hostname = hostname
        vendor = devices[ip].vendor or get_vendor(devices[ip].mac or "")
        devices[ip].vendor = vendor
        devices[ip].device_type = detect_device_type(
            devices[ip].open_ports, vendor, hostname
        )

    if on_progress: on_progress("Scan complete!", 100)

    return list(devices.values())


def get_local_networks() -> List[str]:
    """Get all local network subnets"""
    networks = []
    try:
        if platform.system().lower() == "windows":
            result = subprocess.run(["ipconfig"], capture_output=True, text=True, timeout=5)
            output = result.stdout
            # Find all IPv4 + subnet combinations
            ip_pattern = re.findall(r"IPv4 Address[^:]*:\s*(\d+\.\d+\.\d+\.\d+)", output)
            mask_pattern = re.findall(r"Subnet Mask[^:]*:\s*(\d+\.\d+\.\d+\.\d+)", output)
            for ip, mask in zip(ip_pattern, mask_pattern):
                if ip.startswith("127.") or ip.startswith("169.254"):
                    continue
                try:
                    net = ipaddress.IPv4Network(f"{ip}/{mask}", strict=False)
                    networks.append(str(net))
                except Exception:
                    pass
        else:
            result = subprocess.run(["ip", "addr"], capture_output=True, text=True, timeout=5)
            for line in result.stdout.splitlines():
                match = re.search(r"inet (\d+\.\d+\.\d+\.\d+/\d+)", line)
                if match:
                    net = match.group(1)
                    if not net.startswith("127."):
                        networks.append(net)
    except Exception:
        pass

    return networks or ["192.168.1.0/24"]
