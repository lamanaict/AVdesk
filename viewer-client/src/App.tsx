import { useState, useRef, useEffect, useCallback } from 'react';
import { SignalingClient } from './signaling';
import { ViewerWebRTC } from './viewer-webrtc';
import { TopBar } from './components/TopBar';
import { ConnectPanel } from './components/ConnectPanel';
import { VideoViewer } from './components/VideoViewer';
import { StatusBar } from './components/StatusBar';

export default function App() {
  const [hostId, setHostId] = useState('');
  const [connected, setConnected] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [localIPs, setLocalIPs] = useState<string[]>([]);
  const [remoteId, setRemoteId] = useState('');
  const [error, setError] = useState('');

  const sigRef = useRef<SignalingClient | null>(null);
  const webrtcRef = useRef<ViewerWebRTC | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);

  // Get local IPs via WebRTC ICE
  useEffect(() => {
    const pc = new RTCPeerConnection();
    pc.createDataChannel('ip-test');
    pc.createOffer().then(offer => pc.setLocalDescription(offer));
    pc.onicecandidate = (e) => {
      if (e.candidate && e.candidate.candidate) {
        const match = e.candidate.candidate.match(/(\d+\.\d+\.\d+\.\d+)/);
        if (match) setLocalIPs(prev => [...new Set([...prev, match[1])]);
      }
    };
    pc.close();
    // Generate unique remote ID
    setRemoteId('viewer-' + Math.random().toString(36).slice(2, 10));
  }, []);

  const handleConnect = useCallback(async () => {
    if (!hostId.trim()) { setError('Enter a Host ID'); return; }
    setConnecting(true);
    setError('');

    try {
      const sig = new SignalingClient('ws://localhost:8443');
      sigRef.current = sig;

      sig.on('registered', async () => {
        const webrtc = new ViewerWebRTC(sig);
        webrtcRef.current = webrtc;
        
        webrtc.on('track', (stream: MediaStream) => {
          if (videoRef.current) {
            videoRef.current.srcObject = stream;
            videoRef.current.play();
          }
          setConnected(true);
          setConnecting(false);
        });

        webrtc.on('disconnected', () => {
          setConnected(false);
          setConnecting(false);
        });

        await webrtc.start();
      });

      sig.on('error', (msg: string) => {
        setError(msg);
        setConnecting(false);
      });

      await sig.connect(hostId.trim(), remoteId);
    } catch (e: any) {
      setError(e.message);
      setConnecting(false);
    }
  }, [hostId, remoteId]);

  const handleDisconnect = useCallback(() => {
    webrtcRef.current?.close();
    sigRef.current?.close();
    setConnected(false);
  }, []);

  // Mouse event handler — sends percentage coordinates to host
  const handleMouseEvent = useCallback((e: React.MouseEvent<HTMLVideoElement>) => {
    if (!connected) return;
    const rect = e.currentTarget.getBoundingClientRect();
    if (rect.width === 0) return;
    const x = (e.clientX - rect.left) / rect.width;
    const y = (e.clientY - rect.top) / rect.height;
    
    const msg = {
      type: e.type.replace('mouse', ''),
      x: Math.max(0, Math.min(1, x)),
      y: Math.max(0, Math.min(1, y)),
      button: e.button === 0 ? 'left' : e.button === 2 ? 'right' : undefined,
    };
    webrtcRef.current?.sendInput(msg);
  }, [connected]);

  return (
    <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
      <TopBar localIPs={localIPs} remoteId={remoteId} connected={connected} />
      
      {!connected ? (
        <ConnectPanel
          hostId={hostId}
          setHostId={setHostId}
          onConnect={handleConnect}
          connecting={connecting}
          error={error}
        />
      ) : (
        <>
          <VideoViewer
            videoRef={videoRef}
            onMouseEvent={handleMouseEvent}
            onDisconnect={handleDisconnect}
          />
          <StatusBar hostId={hostId} remoteId={remoteId} />
        </>
      )}
    </div>
  );
}
