import React from 'react';

interface TopBarProps {
  localIPs: string[];
  remoteId: string;
  connected: boolean;
}

export function TopBar({ localIPs, remoteId, connected }: TopBarProps) {
  return (
    <div style={{
      display: 'flex', alignItems: 'center', justifyContent: 'space-between',
      padding: '10px 24px', background: '#111827', borderBottom: '1px solid #1e293b',
      fontSize: '11px', color: '#94a3b8', flexWrap: 'wrap', gap: 8,
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, fontWeight: 700, color: '#f1f5f9', fontSize: '14px' }}>
        <span>AV<span style={{ color: '#2563eb' }}>Viewer</span> v3</span>
      </div>
      <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap' }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
          <span style={{ fontSize: 8, color: '#64748b', textTransform: 'uppercase', letterSpacing: 1 }}>Your IPs</span>
          <span style={{ fontFamily: 'monospace', color: '#06b6d4' }}>
            {localIPs.length ? localIPs.join(' | ') : 'Detecting...'}
          </span>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
          <span style={{ fontSize: 8, color: '#64748b', textTransform: 'uppercase', letterSpacing: 1 }}>Remote ID</span>
          <span style={{ fontFamily: 'monospace', color: '#7c3aed' }}>{remoteId || 'Generating...'}</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <div style={{
            width: 7, height: 7, borderRadius: '50%',
            background: connected ? '#059669' : '#64748b',
            boxShadow: connected ? '0 0 6px rgba(5,150,105,.5)' : 'none',
          }} />
          <span style={{ color: connected ? '#059669' : '#64748b' }}>{connected ? 'Connected' : 'Disconnected'}</span>
        </div>
      </div>
    </div>
  );
}
