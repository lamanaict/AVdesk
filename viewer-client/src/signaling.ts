// WebSocket Signaling Client
// Connects to the matchmaker, exchanges SDP with the host

export type SigCallback = (...args: any[]) => void;

export class SignalingClient {
  private ws: WebSocket | null = null;
  private handlers: Map<string, SigCallback[]> = new Map();
  private hostId: string = '';
  private clientId: string = '';

  constructor(private url: string) {}

  get id() { return this.clientId; }

  async connect(hostId: string, viewerId: string, name?: string): Promise<void> {
    return new Promise((resolve, reject) => {
      this.ws = new WebSocket(this.url);
      this.hostId = hostId;

      this.ws.onopen = () => {
        // Register as viewer targeting this host
        this.send({
          type: 'register',
          role: 'viewer',
          hostId: this.hostId,
        });
      };

      this.ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data);
          this.handleMessage(msg, resolve, reject);
        } catch {}
      };

      this.ws.onerror = () => reject(new Error('WebSocket connection failed'));
    });
  }

  private handleMessage(msg: any, resolve: Function, reject: Function) {
    switch (msg.type) {
      case 'welcome':
        this.clientId = msg.client_id;
        break;
      case 'registered':
        this.emit('registered', msg);
        resolve();
        break;
      case 'offer':
        this.emit('offer', msg);
        break;
      case 'ice':
        this.emit('ice', msg.candidate);
        break;
      case 'peer-connected':
        this.emit('connected');
        break;
      case 'peer-disconnected':
        this.emit('disconnected');
        break;
      case 'error':
        this.emit('error', msg.message);
        reject(new Error(msg.message));
        break;
    }
  }

  send(msg: object) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(msg));
    }
  }

  sendAnswer(sdp: string) { this.send({ type: 'answer', sdp, sdpType: 'answer' }); }
  sendIce(candidate: RTCIceCandidate) { this.send({ type: 'ice', candidate: candidate.toJSON() ?? candidate }); }
  sendConnected() { this.send({ type: 'connected' }); }

  on(event: string, cb: SigCallback) {
    if (!this.handlers.has(event)) this.handlers.set(event, []);
    this.handlers.get(event)!.push(cb);
  }

  private emit(event: string, ...args: any[]) {
    (this.handlers.get(event) || []).forEach(cb => cb(...args));
  }

  close() {
    try { this.ws?.close(1000); } catch {}
  }
}
