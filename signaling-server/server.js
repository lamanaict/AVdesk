/**
 * AV Control v3 — WebSocket Signaling Server
 * Pure matchmaker: matches Host ID ↔ Viewer ID, relays SDP, then steps aside.
 * 
 * Protocol:
 *   register  { type:"register", role:"host"|"viewer", hostId, hostInfo }
 *   offer     { type:"offer", sdp, sdpType }
 *   answer    { type:"answer", sdp, sdpType }
 *   ice       { type:"ice", candidate }
 *   connected { type:"connected" } → server closes signaling channel
 */

const WebSocket = require('ws');
const { v4: uuidv4 } = require('uuid');
const http = require('http');
const os = require('os');

const PORT = process.env.SIGNALING_PORT || 8443;

// ── State ──
const hosts = new Map();  // hostId → { ws, clientId, hostInfo }
const clients = new Map(); // ws → { role, hostId, peerWs, clientId }

// ── Get local IPs for display ──
function getLocalIPs() {
  const ips = [];
  const ifaces = os.networkInterfaces();
  for (const name of Object.keys(ifaces)) {
    for (const iface of ifaces[name]) {
      if (iface.family === 'IPv4' && !iface.internal) ips.push(iface.address);
    }
  }
  return ips;
}

// ── HTTP server (health check) ──
const httpServer = http.createServer((req, res) => {
  res.writeHead(200, { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*' });
  if (req.url === '/health') {
    const hostList = [...hosts.keys()].map(id => ({ id, info: hosts.get(id).hostInfo }));
    res.end(JSON.stringify({ status: 'ok', uptime: process.uptime(), ips: getLocalIPs(), registeredHosts: hostList, clientCount: clients.size }));
  } else if (req.url === '/hosts') {
    const list = [...hosts.keys()].map(id => ({ id, info: hosts.get(id).hostInfo }));
    res.end(JSON.stringify({ hosts: list }));
  } else {
    res.end(JSON.stringify({ service: 'AV Signaling v3', endpoints: ['/health', '/hosts', 'WS /'] }));
  }
});

// ── WebSocket server ──
const wss = new WebSocket.Server({ server: httpServer });

wss.on('connection', (ws, req) => {
  const clientIp = req.headers['x-forwarded-for'] || req.socket.remoteAddress;
  const clientId = uuidv4().slice(0, 8);
  console.log(`[+] ${clientId} from ${clientIp}`);
  clients.set(ws, { role: null, hostId: null, peerWs: null, clientId });

  ws.send(JSON.stringify({ type: 'welcome', clientId, serverTime: Date.now() }));

  ws.on('message', raw => {
    let msg;
    try { msg = JSON.parse(raw.toString()); } catch { return; }
    const c = clients.get(ws);
    if (!c) return;

    switch (msg.type) {
      case 'register':   handleRegister(ws, c, msg); break;
      case 'offer':
      case 'answer':
      case 'ice':        handleRelay(ws, c, msg); break;
      case 'connected':  handleConnected(ws, c); break;
      case 'disconnect': handleDisconnect(ws, c); break;
      default: console.log(`[?] ${c.clientId}: ${msg.type}`);
    }
  });

  ws.on('close', () => { console.log(`[-] ${clientId}`); cleanupClient(ws); });
  ws.on('error', err => console.error(`[!] ${clientId}: ${err.message}`));
});

function handleRegister(ws, c, msg) {
  if (msg.role === 'host') {
    const id = msg.hostId || uuidv4().slice(0, 12);
    c.role = 'host'; c.hostId = id;
    c.hostInfo = msg.hostInfo || {};
    hosts.set(id, { ws, clientId: c.clientId, hostInfo: c.hostInfo });
    console.log(`[H] ${id} registered by ${c.clientId}`);
    ws.send(JSON.stringify({ type: 'registered', role: 'host', hostId: id }));
    return;
  }
  if (msg.role === 'viewer') {
    if (!msg.hostId || !hosts.has(msg.hostId)) {
      const available = [...hosts.keys()];
      ws.send(JSON.stringify({ type: 'error', message: `Host [${msg.hostId}] not found`, available }));
      return;
    }
    const host = hosts.get(msg.hostId);
    c.role = 'viewer'; c.hostId = msg.hostId; c.peerWs = host.ws;
    const hc = clients.get(host.ws);
    if (hc) hc.peerWs = ws;
    console.log(`[V] ${c.clientId} → HOST [${msg.hostId}]`);
    ws.send(JSON.stringify({ type: 'registered', role: 'viewer', hostId: msg.hostId }));
    host.ws.send(JSON.stringify({ type: 'viewer-joining', viewerId: c.clientId, hostInfo: host.hostInfo }));
    return;
  }
  ws.send(JSON.stringify({ type: 'error', message: 'role must be "host" or "viewer"' }));
}

function handleRelay(ws, c, msg) {
  if (!c.peerWs || c.peerWs.readyState !== WebSocket.OPEN) {
    ws.send(JSON.stringify({ type: 'error', message: 'No peer connected' }));
    return;
  }
  const relay = { type: msg.type };
  if (msg.sdp) relay.sdp = msg.sdp;
  if (msg.sdpType) relay.sdpType = msg.sdpType;
  if (msg.candidate) relay.candidate = msg.candidate;
  c.peerWs.send(JSON.stringify(relay));
  console.log(`[→] ${c.clientId} relayed ${msg.type}`);
}

function handleConnected(ws, c) {
  console.log(`[✓] ${c.clientId} P2P complete`);
  if (c.peerWs?.readyState === WebSocket.OPEN) {
    c.peerWs.send(JSON.stringify({ type: 'peer-connected' }));
  }
  ws.send(JSON.stringify({ type: 'signaling-complete', message: 'P2P established' }));
  setTimeout(() => { try { ws.close(1000, 'P2P ok'); } catch {} }, 500);
}

function handleDisconnect(ws, c) {
  if (c.peerWs?.readyState === WebSocket.OPEN) {
    c.peerWs.send(JSON.stringify({ type: 'peer-disconnected' }));
  }
  cleanupClient(ws);
}

function cleanupClient(ws) {
  const c = clients.get(ws);
  if (!c) return;
  if (c.role === 'host' && c.hostId) { hosts.delete(c.hostId); console.log(`[H] ${c.hostId} removed`); }
  if (c.peerWs?.readyState === WebSocket.OPEN) {
    try { c.peerWs.send(JSON.stringify({ type: 'peer-disconnected' })); } catch {}
    const p = clients.get(c.peerWs);
    if (p) p.peerWs = null;
  }
  clients.delete(ws);
}

// ── Start ──
httpServer.listen(PORT, '0.0.0.0', () => {
  console.log('\n=======================================================');
  console.log('  AV Signaling Server v3');
  console.log(`  WS: ws://0.0.0.0:${PORT}`);
  console.log(`  IPs: ${getLocalIPs().join(', ')}`);
  console.log('=======================================================\n');
});

process.on('SIGINT', () => { console.log('\nShutting down...'); wss.clients.forEach(ws => ws.close(1000)); httpServer.close(() => process.exit(0)); });
