"""
AV Control System — FastAPI Backend
Multi-room 4K video/audio streaming control server
"""
import asyncio
import json
import os
import socket
from contextlib import asynccontextmanager
from typing import Dict, List, Optional
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

from scanner import scan_network, get_local_networks, get_vendor


def get_local_ip():
    """Get the local network IP for QR code links"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


# ─── Models ───────────────────────────────────────────────────

class Source(BaseModel):
    id: str
    name: str
    type: str  # "sync", "movie", "sports", "presentation"
    icon: str
    color: str

class AudioState(BaseModel):
    volume: int = 50       # 0-100
    muted: bool = False
    mic_active: bool = True
    mic_volume: int = 75

class RoomState(BaseModel):
    id: str
    name: str
    power: bool = False
    source_id: str = "source_1"
    audio: AudioState = AudioState()
    group: Optional[str] = None  # "A" for sync group, None for independent
    online: bool = True

class RoomUpdate(BaseModel):
    power: Optional[bool] = None
    source_id: Optional[str] = None
    audio_volume: Optional[int] = None
    audio_muted: Optional[bool] = None
    mic_active: Optional[bool] = None
    mic_volume: Optional[int] = None

class SyncGroupUpdate(BaseModel):
    source_id: str


# ─── State Manager ───────────────────────────────────────────

class StateManager:
    def __init__(self):
        self.sources: Dict[str, Source] = {
            "source_1": Source(id="source_1", name="Source 1 (Sync)", type="sync", icon="📺", color="#3b82f6"),
            "source_2": Source(id="source_2", name="Source 2 (Movie)", type="movie", icon="🎬", color="#8b5cf6"),
            "source_3": Source(id="source_3", name="Source 3 (Live Sports)", type="sports", icon="⚽", color="#10b981"),
            "source_4": Source(id="source_4", name="Source 4 (Presentation)", type="presentation", icon="📊", color="#f59e0b"),
        }
        self.rooms: Dict[str, RoomState] = {}
        self.connected_clients: List[WebSocket] = []
        self._init_rooms()

    def _init_rooms(self):
        for i in range(1, 6):
            room_id = f"room_{i}"
            group = "A" if i <= 2 else None
            self.rooms[room_id] = RoomState(
                id=room_id,
                name=f"Room {i}",
                source_id="source_1",
                group=group,
            )

    def get_full_state(self) -> dict:
        return {
            "type": "full_state",
            "sources": {k: v.model_dump() for k, v in self.sources.items()},
            "rooms": {k: v.model_dump() for k, v in self.rooms.items()},
            "sync_groups": {
                "A": {
                    "rooms": ["room_1", "room_2"],
                    "source_id": self.rooms["room_1"].source_id
                }
            }
        }

    def update_room(self, room_id: str, update: RoomUpdate) -> Optional[RoomState]:
        if room_id not in self.rooms:
            return None
        room = self.rooms[room_id]

        if update.power is not None:
            room.power = update.power
        if update.source_id is not None:
            room.source_id = update.source_id
        if update.audio_volume is not None:
            room.audio.volume = max(0, min(100, update.audio_volume))
        if update.audio_muted is not None:
            room.audio.muted = update.audio_muted
        if update.mic_active is not None:
            room.audio.mic_active = update.mic_active
        if update.mic_volume is not None:
            room.audio.mic_volume = max(0, min(100, update.mic_volume))

        return room

    def update_sync_group(self, group_id: str, source_id: str):
        """Update source for all rooms in a sync group"""
        for room_id, room in self.rooms.items():
            if room.group == group_id:
                room.source_id = source_id

    async def broadcast(self, message: dict):
        """Send state update to all connected WebSocket clients"""
        disconnected = []
        for client in self.connected_clients:
            try:
                await client.send_json(message)
            except Exception:
                disconnected.append(client)
        for client in disconnected:
            if client in self.connected_clients:
                self.connected_clients.remove(client)


state = StateManager()


# ─── App ─────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start background broadcaster
    task = asyncio.create_task(state_broadcaster())
    yield
    task.cancel()

async def state_broadcaster():
    """Periodically broadcast full state to all clients"""
    while True:
        try:
            await state.broadcast(state.get_full_state())
            await asyncio.sleep(2)
        except asyncio.CancelledError:
            break

app = FastAPI(title="AV Control System", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# ─── REST API ─────────────────────────────────────────────────

@app.get("/api/state")
async def get_state():
    return state.get_full_state()

@app.get("/api/rooms")
async def list_rooms():
    return {k: v.model_dump() for k, v in state.rooms.items()}

@app.get("/api/rooms/{room_id}")
async def get_room(room_id: str):
    if room_id not in state.rooms:
        return {"error": "Room not found"}, 404
    return state.rooms[room_id].model_dump()

@app.post("/api/rooms/{room_id}")
async def update_room(room_id: str, update: RoomUpdate):
    room = state.update_room(room_id, update)
    if not room:
        return {"error": "Room not found"}, 404
    # If this room is in a sync group and source changed, update group
    if room.group and update.source_id:
        state.update_sync_group(room.group, update.source_id)
    event = {"type": "room_update", "room": room.model_dump()}
    await state.broadcast(event)
    return room.model_dump()

@app.post("/api/sync/{group_id}")
async def update_sync_group(group_id: str, update: SyncGroupUpdate):
    state.update_sync_group(group_id, update.source_id)
    rooms_in_group = {k: v.model_dump() for k, v in state.rooms.items() if v.group == group_id}
    event = {"type": "sync_update", "group_id": group_id, "source_id": update.source_id, "rooms": rooms_in_group}
    await state.broadcast(event)
    return {"group_id": group_id, "source_id": update.source_id, "rooms": rooms_in_group}

@app.post("/api/all/power")
async def all_power(power: bool):
    for room_id in state.rooms:
        state.rooms[room_id].power = power
    event = {"type": "full_state", **state.get_full_state()}
    await state.broadcast(event)
    return {"power": power}

@app.get("/api/sources")
async def list_sources():
    return {k: v.model_dump() for k, v in state.sources.items()}


@app.get("/api/qr/{room_id}")
async def get_room_qr(room_id: str):
    """Get QR code URL and direct link for a room"""
    ip = get_local_ip()
    port = 8000
    link = f"http://{ip}:{port}/phone?room={room_id}"
    # Use a free QR code API
    qr_url = f"https://api.qrserver.com/v1/create-qr-code/?size=300x300&data={link}&color=0f172a&bgcolor=f8fafc&qzone=2"
    return {
        "room_id": room_id,
        "link": link,
        "qr_url": qr_url,
        "local_ip": ip,
    }


@app.get("/api/network-info")
async def network_info():
    """Get network info for QR codes"""
    ip = get_local_ip()
    return {"ip": ip, "port": 8000, "full_url": f"http://{ip}:8000"}


# ─── Network Scanner ─────────────────────────────────────────

# Store scan results in memory
scan_results: list = []
scan_in_progress: bool = False
scan_progress_msg: str = ""
scan_progress_pct: int = 0


async def _do_scan(subnet: str):
    """Background scan task"""
    global scan_results, scan_in_progress, scan_progress_msg, scan_progress_pct
    scan_in_progress = True
    scan_results = []

    def on_progress(msg, pct):
        global scan_progress_msg, scan_progress_pct
        scan_progress_msg = msg
        scan_progress_pct = pct

    try:
        results = await scan_network(subnet=subnet, on_progress=on_progress)
        scan_results = [r.to_dict() for r in results]
    except Exception as e:
        scan_progress_msg = f"Error: {e}"
    finally:
        scan_in_progress = False
        scan_progress_pct = 100


@app.post("/api/scan")
async def start_scan(subnet: str = None, background_tasks: BackgroundTasks = None):
    """Start a network scan"""
    global scan_in_progress
    if scan_in_progress:
        return {"error": "Scan already in progress", "progress": scan_progress_msg}
    if not subnet:
        networks = get_local_networks()
        subnet = networks[0] if networks else "192.168.1.0/24"
    if background_tasks:
        background_tasks.add_task(_do_scan, subnet)
    else:
        asyncio.create_task(_do_scan, subnet)
    return {"status": "scanning", "subnet": subnet}


@app.get("/api/scan/status")
async def scan_status():
    """Get scan status and results"""
    return {
        "in_progress": scan_in_progress,
        "progress_msg": scan_progress_msg,
        "progress_pct": scan_progress_pct,
        "devices": scan_results,
        "device_count": len(scan_results),
    }


@app.get("/api/networks")
async def list_networks():
    """List local network subnets"""
    return {"networks": get_local_networks()}


# ─── Room Device Assignment ──────────────────────────────────

class DeviceAssignment(BaseModel):
    ip: str
    room_id: str
    device_type: str = "Unknown"
    name: str = ""

room_device_map: Dict[str, DeviceAssignment] = {}


@app.get("/api/room-devices")
async def get_room_devices():
    """Get all room-device assignments"""
    return {k: v.model_dump() for k, v in room_device_map.items()}


@app.post("/api/room-devices")
async def assign_device(assignment: DeviceAssignment):
    """Assign a discovered device to a room"""
    room_device_map[assignment.room_id] = assignment
    return assignment.model_dump()


@app.delete("/api/room-devices/{room_id}")
async def unassign_device(room_id: str):
    """Remove device assignment from a room"""
    if room_id in room_device_map:
        del room_device_map[room_id]
        return {"status": "removed"}
    return {"error": "No device assigned to this room"}, 404


# ─── WebSocket ───────────────────────────────────────────────

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    state.connected_clients.append(websocket)
    # Send initial state
    await websocket.send_json(state.get_full_state())
    try:
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type")
            if msg_type == "update_room":
                room_id = data.get("room_id")
                update = RoomUpdate(**data.get("update", {}))
                room = state.update_room(room_id, update)
                if room:
                    if room.group and update.source_id:
                        state.update_sync_group(room.group, update.source_id)
                    await state.broadcast({"type": "room_update", "room": room.model_dump()})
            elif msg_type == "update_sync":
                group_id = data.get("group_id")
                source_id = data.get("source_id")
                state.update_sync_group(group_id, source_id)
                rooms_in_group = {k: v.model_dump() for k, v in state.rooms.items() if v.group == group_id}
                await state.broadcast({"type": "sync_update", "group_id": group_id, "source_id": source_id, "rooms": rooms_in_group})
            elif msg_type == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        if websocket in state.connected_clients:
            state.connected_clients.remove(websocket)


# ─── Static Files ────────────────────────────────────────────

import os
STATIC_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")

app.mount("/assets", StaticFiles(directory=STATIC_DIR), name="assets")

@app.get("/")
async def serve_frontend():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.get("/phone")
async def phone_control(room: str = Query(None)):
    """Mobile-friendly single-room control page"""
    return FileResponse(os.path.join(STATIC_DIR, "phone.html"))
