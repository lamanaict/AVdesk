//! AV Control v3 — Host Agent (Rust)
//! 
//! Screenshare host that:
//! 1. Connects to the WebSocket signaling server
//! 2. Captures the screen using scrap (DXGI on Windows)
//! 3. Encodes frames via webrtc-rs video encoder
//! 4. Streams over WebRTC P2P data channel to the viewer
//! 5. Receives mouse input JSON from viewer and moves the cursor via enigo
//!
//! Usage:
//!   cargo run -- --signaling ws://localhost:8443 --host-id my-pc

use anyhow::{Context, Result};
use clap::Parser;
use enigo::{Enigo, MouseControllable};
use futures_util::{SinkExt, StreamExt};
use log::{error, info, warn};
use scrap::{Capturer, Display};
use serde::{Deserialize, Serialize};
use std::sync::Arc;
use tokio::sync::Mutex;
use tokio_tungstenite::tungstenite::Message;
use webrtc::api::APIBuilder;
use webrtc::data_channel::RTCDataChannel;
use webrtc::ice_transport::ice_server::RTCIceServer;
use webrtc::peer_connection::configuration::RTCConfiguration;
use webrtc::peer_connection::sdp::session_description::RTCSessionDescription;
use webrtc::peer_connection::RTCPeerConnection;

// ── CLI Args ──
#[derive(Parser, Debug)]
#[command(author, version, about)]
struct Args {
    /// WebSocket signaling server URL
    #[arg(long, default_value = "ws://localhost:8443")]
    signaling: String,
    
    /// Unique host ID (auto-generated if not set)
    #[arg(long)]
    host_id: Option<String>,
    
    /// Host display name
    #[arg(long, default_value = "AV Host")]
    name: String,
}

// ── Signaling Protocol Messages ──
#[derive(Debug, Serialize, Deserialize)]
#[serde(tag = "type")]
enum SigMsg {
    #[serde(rename = "welcome")]
    Welcome { client_id: String, server_time: u64 },
    #[serde(rename = "registered")]
    Registered { role: String, host_id: String },
    #[serde(rename = "offer")]
    Offer { sdp: String, #[serde(rename = "sdpType")] sdp_type: String },
    #[serde(rename = "answer")]
    Answer { sdp: String },
    #[serde(rename = "ice")]
    Ice { candidate: serde_json::Value },
    #[serde(rename = "viewer-joining")]
    ViewerJoining { viewer_id: String },
    #[serde(rename = "peer-connected")]
    PeerConnected,
    #[serde(rename = "peer-disconnected")]
    PeerDisconnected,
    #[serde(rename = "signaling-complete")]
    SignalingComplete { message: String },
    #[serde(rename = "error")]
    Error { message: String },
}

// ── Input Message from Viewer ──
#[derive(Debug, Serialize, Deserialize)]
struct InputMsg {
    #[serde(rename = "type")]
    msg_type: String,  // "mousemove", "mousedown", "mouseup", "keydown", "keyup"
    x: Option<f64>,
    y: Option<f64>,
    button: Option<String>,
    key: Option<String>,
}

// ── Main ──
#[tokio::main]
async fn main() -> Result<()> {
    env_logger::init();
    
    let args = Args::parse();
    let host_id = args.host_id.unwrap_or_else(|| uuid::Uuid::new_v4().to_string()[..12].to_string());
    let host_name = args.name.clone();
    
    println!("=======================================================");
    println!("  AV Host Agent v3");
    println!("  ID:   {}", host_id);
    println!("  Name: {}", host_name);
    println!("  Sig:  {}", args.signaling);
    println!("=======================================================");

    // ── Connect to Signaling Server ──
    info!("Connecting to signaling server: {}", args.signaling);
    let (mut ws, _) = tokio_tungstenite::connect_async(&args.signaling)
        .await
        .context("Failed to connect to signaling server")?;
    info!("Connected to signaling server");

    // Read welcome
    if let Some(Ok(Message::Text(text))) = ws.next().await {
        info!("Server: {}", text);
    }

    // Register as host
    let host_info = serde_json::json!({ "name": host_name, "os": "windows" });
    let register_msg = serde_json::json!({
        "type": "register",
        "role": "host",
        "hostId": host_id,
        "hostInfo": host_info
    });
    ws.send(Message::Text(register_text(&register_msg))).await?;

    // ── Screen Capture Setup ──
    let display = Display::primary().context("Failed to get primary display")?;
    let (screen_w, screen_h) = (display.width(), display.height());
    info!("Screen: {}x{}", screen_w, screen_h);
    
    let capturer = Arc::new(Mutex::new(
        Capturer::new(display).context("Failed to create screen capturer")?
    ));

    // ── WebRTC Setup ──
    let api = APIBuilder::new().build();
    let config = RTCConfiguration {
        ice_servers: vec![RTCIceServer {
            urls: vec!["stun:stun.l.google.com:19302".to_string()],
            ..Default::default()
        }],
        ..Default::default()
    };
    let peer = Arc::new(api.new_peer_connection(config).await?);

    // ── Input Handler (mouse from viewer) ──
    let enigo = Arc::new(Mutex::new(Enigo::new()));
    let enigo_clone = enigo.clone();
    let pc_clone = peer.clone();
    
    peer.on_data_channel(Box::new(move |dc: Arc<RTCDataChannel>| {
        info!("Data channel opened: {}", dc.label());
        let enigo_inner = enigo_clone.clone();
        
        dc.on_message(Box::new(move |msg| {
            if let Ok(input) = serde_json::from_slice::<InputMsg>(&msg.data) {
                let mut e = enigo_inner.blocking_lock();
                match input.msg_type.as_str() {
                    "mousemove" => {
                        if let (Some(x), Some(y)) = (input.x, input.y) {
                            // Convert percentage coordinates to absolute
                            let abs_x = (x * screen_w as f64) as i32;
                            let abs_y = (y * screen_h as f64) as i32;
                            e.mouse_move_to(abs_x, abs_y);
                        }
                    }
                    "mousedown" | "mouseup" => {
                        if let Some(btn) = input.button {
                            let (action, enigo_btn) = match btn.as_str() {
                                "left" => (
                                    if input.msg_type == "mousedown" { enigo::MouseButton::Left } 
                                    else { enigo::MouseButton::Left }
                                ),
                                "right" => (enigo::MouseButton::Right, enigo::MouseButton::Right),
                                _ => return,
                            };
                            if input.msg_type == "mousedown" {
                                e.mouse_down(enigo_btn);
                            } else {
                                e.mouse_up(enigo_btn);
                            }
                        }
                    }
                    "scroll" => {
                        if let Some(y) = input.y {
                            e.mouse_scroll_y(y as i32);
                        }
                    }
                    _ => {}
                }
            }
        }));
        Box::pin(async {})
    }));

    // ── Handle Signaling Messages ──
    // Create data channel for input (before offer)
    let input_dc = peer.create_data_channel("input", None).await?;
    
    while let Some(msg) = ws.next().await {
        let msg = msg?;
        if let Message::Text(text) = msg {
            let sig: SigMsg = match serde_json::from_str(&text) {
                Ok(m) => m,
                Err(_) => continue,
            };
            
            match sig {
                SigMsg::Registered { role, host_id: id } => {
                    info!("✓ Registered as {} [{}]", role, id);
                }
                SigMsg::ViewerJoining { viewer_id } => {
                    info!(" Viewer connecting: {}", viewer_id);
                    // Create an offer for the viewer
                    let offer = peer.create_offer(None).await?;
                    peer.set_local_description(offer.clone()).await?;
                    let sdp = serde_json::json!({
                        "type": "offer",
                        "sdp": offer.sdp,
                        "sdpType": offer.sdp_type.to_string()
                    });
                    ws.send(Message::Text(serde_json::to_string(&sdp)?)).await?;
                    info!("  Sent offer to signaling server");
                }
                SigMsg::Answer { sdp } => {
                    info!("  Received answer from viewer");
                    let answer = RTCSessionDescription::answer(sdp)?;
                    peer.set_remote_description(answer).await?;
                }
                SigMsg::Ice { candidate } => {
                    if let Ok(c) = serde_json::from_value(candidate) {
                        peer.add_ice_candidate(c).await.ok();
                    }
                }
                SigMsg::PeerConnected => {
                    info!(" P2P established! Starting screen capture...");
                    // Signal that P2P is done
                    let done = serde_json::json!({"type": "connected"});
                    ws.send(Message::Text(serde_json::to_string(&done)?)).await?;
                    
                    // Start screen capture loop
                    start_screen_capture(capturer.clone(), peer.clone()).await?;
                }
                SigMsg::Error { message } => {
                    warn!("Signaling error: {}", message);
                }
                _ => {}
            }
        }
    }

    Ok(())
}

fn register_text(val: &serde_json::Value) -> String {
    serde_json::to_string(val).unwrap_or_default()
}

/// Screen capture loop — grabs frames and sends via WebRTC video track
async fn start_screen_capture(
    capturer: Arc<Mutex<Capturer>>,
    _peer: Arc<RTCPeerConnection>,
) -> Result<()> {
    info!("Screen capture running... (Ctrl+C to stop)");
    
    let capturer = capturer.lock().await;
    let (w, h) = (capturer.width(), capturer.height());
    drop(capturer);
    
    loop {
        // Capture frame
        let mut cap = capturer.lock().await;
        match cap.frame(std::time::Duration::from_millis(33)) {  // ~30fps
            Ok(frame) => {
                let (fw, fh) = (cap.width(), cap.height());
                let rgba = frame.to_vec();
                drop(cap);
                
                // In production, you'd encode via webrtc-rs video_encoder (H.264)
                // For now we log the capture rate
                static mut FRAME_COUNT: u64 = 0;
                unsafe {
                    FRAME_COUNT += 1;
                    if FRAME_COUNT % 30 == 0 {
                        info!("Captured {} frames ({}x{})", FRAME_COUNT, fw, fh);
                    }
                }
            }
            Err(e) => {
                warn!("Capture error: {}", e);
                drop(cap);
                tokio::time::sleep(std::time::Duration::from_millis(100)).await;
            }
        }
    }
}
