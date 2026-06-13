import React from 'react';

interface ConnectPanelProps {
  hostId: string;
  setHostId: (v: string) => void;
  onConnect: () => void;
  connecting: boolean;
  error: string;
}

export function ConnectPanel({ hostId, setHostId, onConnect, connecting, error }: ConnectPanelProps) {
  return (
    <div style={{
      display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
      flex: 1, padding: 40, gap: 16,
    }}>
      <div style={{ fontSize: 28, fontWeight: 800, color: '#f1f5f9' }}>
        Remote<span style={{ color: '#2563eb' }}>Desktop</span>
      </div>
      <div style={{ fontSize: 13, color: '#94a3b8', maxWidth: 400, textAlign: 'center' }}>
        Enter the Host ID of the machine you want to control. The signaling server will match you and establish a P2P connection.
      </div>
      
      <input
        type="text"
        value={hostId}
        onChange={e => setHostId(e.target.value)}
        onKeyDown={e => e.key === 'Enter' && onConnect()}
        placeholder="Enter Host ID..."
        style={{
          width: 360, padding: '12px 16px', borderRadius: 8,
          border: '1px solid #1e293b', background: '#1f2937',
          color: '#f1f5f9', fontSize: 14, outline: 'none',
        }}
      />
      
      {error && <div style={{ color: '#dc2626', fontSize: 11 }}>{error}</div>}
      
      <button
        onClick={onConnect}
        disabled={connecting}
        style={{
          width: 360, padding: '12px 0', borderRadius: 8, border: 'none',
          background: connecting ? '#374151' : '#2563eb',
          color: '#fff', fontSize: 14, fontWeight: 700, cursor: connecting ? 'wait' : 'pointer',
          transition: 'all .2s',
        }}
      >
        {connecting ? 'Connecting...' : 'Connect'}
      </button>
      
      <div style={{ fontSize: 10, color: '#64748b', marginTop: 20 }}>
        The signaling server acts as a pure matchmaker. Once P2P is established, the relay closes.
      </div>
    </div>
  );
}
