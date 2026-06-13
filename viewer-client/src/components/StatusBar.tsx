import React from 'react';

interface StatusBarProps {
  hostId: string;
  remoteId: string;
}

export function StatusBar({ hostId, remoteId }: StatusBarProps) {
  return (
    <div style={{
      display: 'flex', alignItems: 'center', justifyContent: 'space-between',
      padding: '8px 24px', background: '#111827', borderTop: '1px solid #1e293b',
      fontSize: 10, color: '#64748b', fontFamily: 'monospace',
    }}>
      <span>Host: {hostId}</span>
      <span>ID: {remoteId}</span>
      <span>P2P Active</span>
    </div>
  );
}
