import React from 'react';

interface VideoViewerProps {
  videoRef: React.RefObject<HTMLVideoElement | null>;
  onMouseEvent: (e: React.MouseEvent<HTMLVideoElement>) => void;
  onDisconnect: () => void;
}

export function VideoViewer({ videoRef, onMouseEvent, onDisconnect }: VideoViewerProps) {
  return (
    <div style={{
      flex: 1, display: 'flex', flexDirection: 'column',
      alignItems: 'center', justifyContent: 'center',
      background: '#000', position: 'relative', overflow: 'hidden',
    }}>
      {/* Remote desktop video — captures mouse events */}
      <video
        ref={videoRef}
        autoPlay
        playsInline
        muted
        onMouseMove={onMouseEvent}
        onMouseDown={onMouseEvent}
        onMouseUp={onMouseEvent}
        onContextMenu={e => e.preventDefault()}
        style={{
          width: '100%', height: '100%', objectFit: 'contain',
          cursor: 'crosshair',
        }}
      />
      
      {/* Floating disconnect button */}
      <button
        onClick={onDisconnect}
        style={{
          position: 'absolute', top: 12, right: 12,
          padding: '6px 14px', borderRadius: 6,
          border: '1px solid #dc2626', background: 'rgba(220,38,38,.2)',
          color: '#dc2626', fontSize: 11, fontWeight: 700, cursor: 'pointer',
        }}
      >
        Disconnect
      </button>
      
      {/* Instructions overlay */}
      <div style={{
        position: 'absolute', bottom: 12, left: '50%', transform: 'translateX(-50%)',
        padding: '6px 14px', borderRadius: 6,
        background: 'rgba(0,0,0,.7)', color: '#94a3b8', fontSize: 10,
      }}>
        Move mouse and click to control the remote machine
      </div>
    </div>
  );
}
