// Viewer WebRTC — receives host screen stream, sends mouse input
import { SignalingClient } from './signaling';

export class ViewerWebRTC {
  private pc: RTCPeerConnection;
  private dc: RTCDataChannel | null = null;
  private handlers: Map<string, ((...args: any[]) => void)[]> = new Map();

  constructor(private sig: SignalingClient) {
    this.pc = new RTCPeerConnection({
      iceServers: [{ urls: 'stun:stun.l.google.com:19302' }],
    });

    // Receive video track from host
    this.pc.ontrack = (e) => {
      if (e.streams?.[0]) this.emit('track', e.streams[0]);
    };

    // ICE candidate → send to host via signaling
    this.pc.onicecandidate = (e) => {
      if (e.candidate) this.sig.sendIce(e.candidate);
    };

    // Receive data channel (for bidirectional input)
    this.pc.ondatachannel = (e) => {
      this.dc = e.channel;
      this.dc.onopen = () => console.log('Input data channel open');
    };

    // Listen for offer from signaling server
    this.sig.on('offer', async (msg: any) => {
      await this.pc.setRemoteDescription(new RTCSessionDescription({
        type: 'offer',
        sdp: msg.sdp,
      }));
      // Create data channel for input BEFORE creating answer
      this.dc = this.pc.createDataChannel('input');
      this.dc.onopen = () => console.log('Input channel ready');
      
      const answer = await this.pc.createAnswer();
      await this.pc.setLocalDescription(answer);
      this.sig.sendAnswer(answer.sdp);
    });

    this.sig.on('ice', (candidate: any) => {
      if (candidate) this.pc.addIceCandidate(new RTCIceCandidate(candidate)).catch(() => {});
    });

    this.sig.on('connected', () => {
      this.sig.sendConnected();
      this.emit('connected');
    });

    this.sig.on('disconnected', () => this.emit('disconnected'));
  }

  async start() {
    // Wait for offer — handled by sig.on('offer') above
  }

  sendInput(msg: object) {
    if (this.dc?.readyState === 'open') {
      this.dc.send(JSON.stringify(msg));
    }
  }

  on(event: string, cb: (...args: any[]) => void) {
    if (!this.handlers.has(event)) this.handlers.set(event, []);
    this.handlers.get(event)!.push(cb);
  }

  private emit(event: string, ...args: any[]) {
    (this.handlers.get(event) || []).forEach(cb => cb(...args));
  }

  close() {
    this.dc?.close();
    this.pc.close();
  }
}
