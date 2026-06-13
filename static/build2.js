const fs = require('fs');
const path = 'C:\\Users\\RJ\\av-control-app\\static\\index2.html';

// Read the CSS/HTML head from the existing file (it was written correctly)
const head = fs.readFileSync('C:\\Users\\RJ\\av-control-app\\static\\index.html', 'utf-8');
// Get just the CSS part (everything before <script>)
const scriptStart = head.indexOf('<script>');
const htmlHead = head.substring(0, scriptStart);

// Now write the complete file with working JS
let out = htmlHead;
out += '<script>\n';

// All JS using single quotes for JS strings, double quotes for HTML attributes
out += 'var state={rooms:{},sources:{}};\n';
out += 'var selectedRoom=null,ws=null,scanPollInterval=null;\n';
out += 'var currentFilter="all",scannedDevices=[];\n';
out += 'var assignDevice=null,assignRole=null,assignRoom=null;\n';
out += 'var castSource="source_1";\n';
out += 'var currentUser=null;\n';
out += 'var serverStartTime=Date.now();\n';
out += 'var ROOM_COLORS=["#3b82f6","#3b82f6","#8b5cf6","#10b981","#f59e0b"];\n';
out += 'var USERS={"admin":{password:"admin",name:"Admin",email:"admin@avcontrol.local",role:"Administrator"}};\n';
out += 'function doLogin(){\n';
out += '  var u=document.getElementById("loginUsername").value.trim();\n';
out += '  var p=document.getElementById("loginPassword").value;\n';
out += '  document.getElementById("loginError").style.display="none";\n';
out += '  document.getElementById("loginSuccess").style.display="none";\n';
out += '  if(!u||!p){document.getElementById("loginError").textContent="Enter credentials";document.getElementById("loginError").style.display="block";return;}\n';
out += '  var user=USERS[u];\n';
out += '  if(!user||user.password!==p){document.getElementById("loginError").textContent="Invalid credentials";document.getElementById("loginError").style.display="block";return;}\n';
out += '  currentUser={username:u,name:user.name,email:user.email,role:user.role};\n';
out += '  document.getElementById("loginSuccess").textContent="Welcome, "+user.name+"!";\n';
out += '  document.getElementById("loginSuccess").style.display="block";\n';
out += '  setTimeout(function(){\n';
out += '    document.getElementById("loginPage").style.display="none";\n';
out += '    document.getElementById("mainApp").style.display="block";\n';
out += '    document.getElementById("userPillName").textContent=user.name;\n';
out += '    init();\n';
out += '  },800);\n';
out += '}\n';
out += 'function doLogout(){\n';
out += '  currentUser=null;if(ws){ws.close();ws=null;}\n';
out += '  document.getElementById("mainApp").style.display="none";\n';
out += '  document.getElementById("profilePage").classList.remove("open");\n';
out += '  document.getElementById("settingsPage").classList.remove("open");\n';
out += '  document.getElementById("loginPage").style.display="flex";\n';
out += '  document.getElementById("loginPassword").value="";\n';
out += '}\n';

// ... this is taking too long to type line by line
// Let me use a different approach: write the JS to a separate file, then concatenate

fs.writeFileSync('C:\\Users\\RJ\\av-control-app\\static\\_js_part.js', '', 'utf-8');
var js = '';

js += 'var state={rooms:{},sources:{}};\n';
js += 'var selectedRoom=null,ws=null,scanPollInterval=null;\n';
js += 'var currentFilter="all",scannedDevices=[];\n';
js += 'var assignDevice=null,assignRole=null,assignRoom=null;\n';
js += 'var castSource="source_1";\n';
js += 'var currentUser=null;\n';
js += 'var serverStartTime=Date.now();\n';
js += 'var ROOM_COLORS=["#3b82f6","#3b82f6","#8b5cf6","#10b981","#f59e0b"];\n';
js += 'var USERS={"admin":{password:"admin",name:"Admin",email:"admin@avcontrol.local",role:"Administrator"}};\n';
js += 'function doLogin(){var u=document.getElementById("loginUsername").value.trim();var p=document.getElementById("loginPassword").value;document.getElementById("loginError").style.display="none";document.getElementById("loginSuccess").style.display="none";if(!u||!p){document.getElementById("loginError").textContent="Enter credentials";document.getElementById("loginError").style.display="block";return;}var user=USERS[u];if(!user||user.password!==p){document.getElementById("loginError").textContent="Invalid credentials";document.getElementById("loginError").style.display="block";return;}currentUser={username:u,name:user.name,email:user.email,role:user.role};document.getElementById("loginSuccess").textContent="Welcome, "+user.name+"!";document.getElementById("loginSuccess").style.display="block";setTimeout(function(){document.getElementById("loginPage").style.display="none";document.getElementById("mainApp").style.display="block";document.getElementById("userPillName").textContent=user.name;init();},800);}\n';
js += 'function doLogout(){currentUser=null;if(ws){ws.close();ws=null;}document.getElementById("mainApp").style.display="none";document.getElementById("profilePage").classList.remove("open");document.getElementById("settingsPage").classList.remove("open");document.getElementById("loginPage").style.display="flex";document.getElementById("loginPassword").value="";}\n';
js += 'function changePassword(){var o=document.getElementById("chgOldPass").value;var n=document.getElementById("chgNewPass").value;var c=document.getElementById("chgConfirmPass").value;if(!o||!n||!c){alert("Fill all");return;}if(USERS[currentUser.username].password!==o){alert("Wrong password");return;}if(n!==c){alert("No match");return;}USERS[currentUser.username].password=n;document.getElementById("chgOldPass").value="";alert("Updated!");}\n';
js += 'function showProfile(){if(!currentUser)return;document.getElementById("profileAvatar").textContent=currentUser.name.charAt(0);document.getElementById("profileName").textContent=currentUser.name;document.getElementById("profileRole").textContent=currentUser.role;updateStats();document.getElementById("profilePage").classList.add("open");}\n';
js += 'function hideProfile(){document.getElementById("profilePage").classList.remove("open");}\n';
js += 'function showSettings(){renderSettingsRooms();document.getElementById("settingsPage").classList.add("open");}\n';
js += 'function hideSettings(){document.getElementById("settingsPage").classList.remove("open");}\n';
js += 'function renderSettingsRooms(){var c=document.getElementById("settingsRoomList");var rooms=Object.values(state.rooms);c.innerHTML="";rooms.forEach(function(r){var d=document.createElement("div");d.className="settings-row";d.innerHTML="<span>"+r.name+"</span>";var b=document.createElement("button");b.className="settings-btn";b.textContent="Edit";b.onclick=function(){alert("Edit "+r.name);};d.appendChild(b);c.appendChild(d);});}\n';
js += 'function exportConfig(){var d={rooms:state.rooms,sources:state.sources};var b=new Blob([JSON.stringify(d,null,2)],{type:"application/json"});var a=document.createElement("a");a.href=URL.createObjectURL(b);a.download="av-config.json";a.click();}\n';
js += 'function resetSettings(){if(confirm("Reset?"))alert("Reset!");}\n';
js += 'function updateStats(){var r=Object.values(state.rooms);var a=r.filter(function(x){return x.power;}).length;var e;e=document.getElementById("statRooms");if(e)e.textContent=r.length;e=document.getElementById("statActive");if(e)e.textContent=a;e=document.getElementById("statDevices");if(e)e.textContent=scannedDevices.length;}\n';
js += 'function connectWS(){var p=location.protocol==="https:"?"wss":"ws";ws=new WebSocket(p+"://"+location.host+"/ws");ws.onopen=function(){document.getElementById("connDot").className="status-dot connected";document.getElementById("connText").textContent="Connected";};ws.onmessage=function(evt){try{var d=JSON.parse(evt.data);if(d.rooms){state.rooms=d.rooms||state.rooms;state.sources=d.sources||state.sources;renderAll();}if(d.type==="room_update"&&d.room){state.rooms[d.room.id]=d.room;renderDiagram();if(selectedRoom===d.room.id)updateSidebarControls();updateMasterPowerBtn();}}catch(e){}};ws.onclose=function(){document.getElementById("connDot").className="status-dot error";document.getElementById("connText").textContent="Reconnecting...";setTimeout(connectWS,2000);};}\n';
js += 'function sendWS(msg){if(ws&&ws.readyState===WebSocket.OPEN)ws.send(JSON.stringify(msg));}\n';
js += 'function toggleRoomPower(id){var r=state.rooms[id];if(!r)return;sendWS({type:"update_room",room_id:id,update:{power:!r.power}});}\n';
js += 'function setSource(id,sid){sendWS({type:"update_room",room_id:id,update:{source_id:sid}});}\n';
js += 'function setVolume(id,v){sendWS({type:"update_room",room_id:id,update:{audio_volume:parseInt(v)}});}\n';
js += 'function toggleMute(id){var r=state.rooms[id];if(!r)return;sendWS({type:"update_room",room_id:id,update:{audio_muted:!r.audio_muted}});}\n';
js += 'function setMicVolume(id,v){sendWS({type:"update_room",room_id:id,update:{mic_volume:parseInt(v)}});}\n';
js += 'function toggleMic(id){var r=state.rooms[id];if(!r)return;sendWS({type:"update_room",room_id:id,update:{mic_active:!r.mic_active}});}\n';
js += 'function toggleAllPower(){var a=Object.values(state.rooms).every(function(r){return r.power;});fetch("/api/all/power?power="+(!a),{method:"POST"});}\n';
js += 'function updateMasterPowerBtn(){var b=document.getElementById("masterPowerBtn");var l=document.getElementById("masterPowerLabel");var r=Object.values(state.rooms);if(!r.length)return;var a=r.every(function(x){return x.power;});if(a){b.classList.add("all-on");l.textContent="ON";}else{b.classList.remove("all-on");l.textContent="OFF";}}\n';

// Use addEventListener pattern for ALL click handlers - no inline onclick in JS strings
js += 'function buildRoomCard(room,idx){\n';
js += '  var color=ROOM_COLORS[idx%ROOM_COLORS.length];\n';
js += '  var src=state.sources[room.source_id];\n';
js += '  var on=room.power?"on":"off";\n';
js += '  var sel=selectedRoom===room.id?"selected":"";\n';
js += '  var op=room.power?0.3:0.05;\n';
js += '  var rv=room.id;\n';
js += '  var rn=room.name;\n';
js += '  var sn=src?src.name:"-";\n';
js += '  var av=room.audio_volume;\n';
js += '  var mv=room.mic_volume;\n';
js += '  var ma=room.mic_active;\n';
js += '  var content="";\n';
js += '  if(room.source_id==="source_1")content="<text x=\\"31\\" y=\\"20\\" text-anchor=\\"middle\\" fill=\\"#fff\\" font-size=\\"7\\">4K</text>";\n';
js += '  var h=\'<div class="room-card \'+on+\' \'+sel+\'" data-rid="\'+rv+\'">\';\n';
js += '  h+=\'<div class="room-power-dot"></div><div class="room-num">\'+rn+\'</div>\';\n';
js += '  h+=\'<svg class="tv-icon" viewBox="0 0 62 40" fill="none">\';\n';
js += '  h+=\'<rect x="1" y="1" width="60" height="34" rx="3" stroke="#475569" stroke-width="1.5" fill="#0f172a"/>\';\n';
js += '  h+=\'<rect x="4" y="4" width="54" height="24" rx="1.5" fill="\'+color+\'" opacity="\'+op+\'"/>\'+content;\n';
js += '  h+=\'<rect x="26" y="35" width="10" height="2" rx="1" fill="#475569"/><rect x="20" y="37" width="22" height="1.5" rx="0.75" fill="#374151"/>\';\n';
js += '  h+=\'</svg><div class="source-display">\'+sn+\'</div>\';\n';
js += '  h+=\'<div class="mini-audio"><div class="mini-audio-item"><div class="mini-vol-bar"><div class="mini-vol-fill" style="width:\'+av+\'%"></div></div><div class="mini-audio-label">SPK</div></div>\';\n';
js += '  h+=\'<div class="mini-audio-item"><div class="mini-vol-bar"><div class="mini-vol-fill" style="width:\'+mv+\'%;background:\'+(ma?"var(--orange)":"var(--surface-3)")+\'"></div></div><div class="mini-audio-label">MIC</div></div></div></div>\';\n';
js += '  return h;\n';
js += '}\n';

js += 'function renderDiagram(){var d=document.getElementById("diagram");if(!d)return;var roomArr=Object.values(state.rooms);if(!roomArr.length){d.innerHTML=\'<div class="device-empty">No rooms</div>\';return;}var groupA=roomArr.filter(function(r){return r.group==="A";});var others=roomArr.filter(function(r){return r.group!=="A";});var gh="";if(groupA.length){gh=\'<div class="sync-group"><div class="sync-tag">Sync Group A</div>\';groupA.forEach(function(r,i){gh+=buildRoomCard(r,i);});gh+="</div>";}var ih="";if(others.length){ih=\'<div class="indie-rooms">\';others.forEach(function(r,i){ih+=buildRoomCard(r,groupA.length+i);});ih+="</div>";}d.innerHTML=\'<div class="d-section"><div class="d-section-header"><div class="d-section-tag tag-control">01 - Control</div><div class="d-section-line"></div></div><div class="d-section-body"><div class="ctrl-row"><div class="device-col"><div style="font-size:28px">&#x1F4F1;</div><div class="device-label">Controller</div></div><div class="server-box"><div class="server-info"><div class="server-name">AV Server</div><div class="server-badges"><span class="sb sb-4k">4K</span><span class="sb sb-p">5 ROOMS</span></div></div></div></div></div></div><div class="d-section"><div class="d-section-header"><div class="d-section-tag tag-rooms">02 - Rooms</div><div class="d-section-line"></div></div><div class="d-section-body"><div class="rooms-layout">\'+gh+ih+\'</div></div></div>\';d.querySelectorAll(".room-card").forEach(function(el){el.addEventListener("click",function(){selectRoom(el.getAttribute("data-rid"));});});}\n';

js += 'function selectRoom(id){selectedRoom=id;document.getElementById("roomList").style.display="none";document.getElementById("roomControls").style.display="block";document.querySelectorAll(".sidebar-tab").forEach(function(t){t.classList.remove("active");});document.querySelectorAll(".tab-panel").forEach(function(p){p.classList.remove("active");});document.getElementById("tab-rooms").classList.add("active");document.getElementById("panel-rooms").classList.add("active");renderDiagram();updateSidebarControls();}\n';
js += 'function renderRoomList(){var c=document.getElementById("roomList");if(!c)return;var rooms=Object.values(state.rooms);if(!rooms.length){c.innerHTML=\'<div class="device-empty">No rooms</div>\';return;}var h=\'<div class="control-label" style="margin-bottom:10px">All Rooms</div>\';rooms.forEach(function(room){h+=\'<div class="room-list-item" data-rid="\'+room.id+\'">\';h+=\'<div class="rli-left"><div class="rli-indicator \'+(room.power?"on":"")+\'"></div><div><div class="rli-name">\'+room.name+\'</div><div class="rli-source">\'+(state.sources[room.source_id]?state.sources[room.source_id].name:"-")+\'</div></div></div>\';h+=\'<div style="font-size:10px;font-weight:700;color:var(--cyan)">\'+(room.audio_muted?"MUTE":room.audio_volume+"%")+\'</div></div>\';});c.innerHTML=h;c.querySelectorAll(".room-list-item").forEach(function(el){el.addEventListener("click",function(){selectRoom(el.getAttribute("data-rid"));});});}\n';
js += 'function switchTab(n){document.querySelectorAll(".sidebar-tab").forEach(function(t){t.classList.remove("active");});document.querySelectorAll(".tab-panel").forEach(function(p){p.classList.remove("active");});document.getElementById("tab-"+n).classList.add("active");document.getElementById("panel-"+n).classList.add("active");if(n==="wifi")refreshWifi();if(n==="cast")renderCastPanel();if(n==="usb")scanUsb();}\n';
js += 'function showScanner(){switchTab("scan");}\n';
js += 'function closeSidebar(){selectedRoom=null;document.getElementById("roomList").style.display="block";document.getElementById("roomControls").style.display="none";renderDiagram();}\n';
js += 'function renderAll(){renderDiagram();renderRoomList();updateMasterPowerBtn();updateStats();}\n';
js += 'function updateSidebarControls(){var room=state.rooms[selectedRoom];if(!room)return;document.getElementById("sidebarTitle").textContent=room.name+" Controls";var srcs=Object.values(state.sources);var h="";if(room.group)h+=\'<div class="sync-banner"><div class="sync-banner-text">Sync Group A</div></div>\';h+=\'<div class="control-group"><div class="control-label">Power</div><div class="power-toggle"><div class="power-toggle-label">\'+(room.power?"ON":"OFF")+\'</div><div class="toggle-switch \'+(room.power?"on":"")+\'" data-action="power" data-room="\'+room.id+\'"></div></div></div>\';h+=\'<div class="control-group"><div class="control-label">Source</div><div class="source-grid">\';srcs.forEach(function(s){h+=\'<div class="source-option \'+(room.source_id===s.id?"active":"")+\'" data-action="source" data-room="\'+room.id+\'" data-source="\'+s.id+\'"><div class="source-icon">\'+s.icon+\'</div><div class="source-name">\'+s.name+\'</div></div>\';});h+=\'</div></div>\';h+=\'<div class="control-group"><div class="control-label">Volume</div><div class="slider-control"><div class="slider-header"><div class="slider-value">\'+room.audio_volume+\'%</div><button class="mute-btn \'+(room.audio_muted?"muted":"")+\'" data-action="mute" data-room="\'+room.id+\'">\'+(room.audio_muted?"MUTE":"Sound")+\'</button></div><input type="range" min="0" max="100" value="\'+room.audio_volume+\'" data-action="vol" data-room="\'+room.id+\'"></div></div>\';h+=\'<div class="control-group"><div class="control-label">Mic</div><div class="power-toggle"><div class="power-toggle-label">\'+(room.mic_active?"Active":"Off")+\'</div><div class="toggle-switch \'+(room.mic_active?"on":"")+\'" data-action="mic" data-room="\'+room.id+\'"></div></div><div class="slider-control"><div class="slider-header"><div class="slider-value">\'+room.mic_volume+\'%</div></div><input type="range" min="0" max="100" value="\'+room.mic_volume+\'" data-action="micvol" data-room="\'+room.id+\'"></div></div>\';h+=\'<div class="control-group"><div class="control-label">Phone QR</div><div class="qrcode-wrap" id="qrwrap-\'+room.id+\'"><span style="font-size:10px;color:var(--text-muted)">Loading...</span></div></div>\';document.getElementById("roomControls").innerHTML=h;document.getElementById("roomControls").querySelectorAll("[data-action]").forEach(function(el){el.addEventListener("click",function(){var a=el.getAttribute("data-action");var id=el.getAttribute("data-room");if(a==="power")toggleRoomPower(id);else if(a==="mute")toggleMute(id);else if(a==="mic")toggleMic(id);else if(a==="source")setSource(id,el.getAttribute("data-source"));});});document.getElementById("roomControls").querySelectorAll("input[data-action]").forEach(function(el){el.addEventListener("input",function(){var a=el.getAttribute("data-action");var id=el.getAttribute("data-room");var v=parseInt(el.value);if(a==="vol")setVolume(id,v);else if(a==="micvol")setMicVolume(id,v);});});(async function(){try{var r=await fetch("/api/qr/"+room.id);var d=await r.json();var w=document.getElementById("qrwrap-"+room.id);if(w)w.innerHTML=\'<img src="\'+d.qr_url+\'" class="qrcode-img" loading="lazy">\';}catch(e){}})();}\n';

js += 'async function startScan(){var b=document.getElementById("startScanBtn");b.textContent="Scanning...";b.disabled=true;document.getElementById("scannerProgress").style.display="block";try{await fetch("/api/scan",{method:"POST"});if(scanPollInterval)clearInterval(scanPollInterval);scanPollInterval=setInterval(pollScanStatus,800);}catch(e){b.textContent="Scan Again";b.disabled=false;}}\n';
js += 'async function pollScanStatus(){try{var r=await fetch("/api/scan/status");var d=await r.json();var pf=document.getElementById("scannerProgressFill");var pt=document.getElementById("scannerProgressText");if(pf)pf.style.width=(d.progress_pct||0)+"%";if(pt)pt.textContent=d.progress_msg||"Scanning...";scannedDevices=d.devices||[];renderDeviceList();if(!d.in_progress&&d.progress_pct>=100){if(scanPollInterval)clearInterval(scanPollInterval);document.getElementById("startScanBtn").textContent="Scan Again";document.getElementById("startScanBtn").disabled=false;document.getElementById("scannerProgress").style.display="none";document.getElementById("deviceFilters").style.display="flex";updateStats();}}catch(e){}}\n';
js += 'function filterDevices(cat,el){currentFilter=cat;document.querySelectorAll(".filter-chip").forEach(function(c){c.classList.remove("active");});if(el)el.classList.add("active");renderDeviceList();}\n';
js += 'function renderDeviceList(){var c=document.getElementById("deviceList");if(!c)return;var devs=scannedDevices;if(currentFilter!=="all")devs=devs.filter(function(d){return d.category===currentFilter;});if(!devs.length){c.innerHTML=\'<div class="device-empty">No devices</div>\';return;}var h="";devs.forEach(function(dev){h+=\'<div class="device-card"><div class="device-card-icon">\'+dev.category.charAt(0).toUpperCase()+\'</div><div class="device-card-info"><div class="device-card-ip">\'+dev.ip+\'</div><div class="device-card-type">\'+dev.device_type+\'</div></div><div class="device-card-actions"><button class="device-action-btn" onclick="openAssignModal(\'+JSON.stringify(dev).replace(/"/g,"&quot;")+\',event)">Assign</button></div></div>\';});c.innerHTML=h;}\n';
js += 'function openAssignModal(dev,evt){if(evt)evt.stopPropagation();assignDevice=dev;assignRole=null;assignRoom=null;document.getElementById("assignModalTitle").textContent="Assign "+(dev.device_type||"Device");document.getElementById("assignModalSubtitle").textContent=dev.ip;document.querySelectorAll(".role-option").forEach(function(r){r.classList.remove("selected");});var auto="source";if(dev.is_display)auto="display";else if(dev.is_audio_output)auto="speaker";var el=document.querySelector(\'[data-role="\'+auto+\'"]\');selectRole(auto,el);document.getElementById("assignRoomGrid").innerHTML=Object.values(state.rooms).map(function(r){return \'<div class="room-select-option" onclick="selectRoomAssign(\\\'\'+r.id+\\\'\\\',this)"><div class="room-select-name">\'+r.name+\'</div></div>\';}).join("");document.getElementById("assignModal").classList.add("open");}\n';
js += 'function selectRole(role,el){assignRole=role;document.querySelectorAll(".role-option").forEach(function(r){r.classList.remove("selected");});if(el)el.classList.add("selected");}\n';
js += 'function selectRoomAssign(id,el){assignRoom=id;document.querySelectorAll(".room-select-option").forEach(function(r){r.classList.remove("selected");});if(el)el.classList.add("selected");}\n';
js += 'function closeAssignModal(){document.getElementById("assignModal").classList.remove("open");assignDevice=null;assignRole=null;assignRoom=null;}\n';
js += 'function confirmAssign(){if(!assignDevice||!assignRole||!assignRoom){alert("Select role and room");return;}var di={ip:assignDevice.ip,name:assignDevice.hostname||assignDevice.device_type,type:assignDevice.device_type};fetch("/api/rooms/"+assignRoom+"/assign",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({device_type:assignRole,device:di})}).then(function(){closeAssignModal();pollScanStatus();});}\n';
js += 'function renderCastPanel(){var srcs=Object.values(state.sources);var el=document.getElementById("castSourceGrid");if(!el)return;el.innerHTML=srcs.map(function(s){return \'<div class="source-option \'+(castSource===s.id?"active":"")+\'" onclick="castSource=\\\'\'+s.id+\\\'\\\';renderCastPanel()"><div class="source-icon">\'+s.icon+\'</div><div class="source-name">\'+s.name+\'</div></div>\';}).join("");var rooms=Object.values(state.rooms).filter(function(r){return r.display_device;});var ct=document.getElementById("castTargetList");if(!rooms.length){ct.innerHTML=\'<div class="device-empty">No rooms with displays</div>\';return;}ct.innerHTML=rooms.map(function(r){return \'<div class="cast-target-item" onclick="doCast(\\\'\'+r.id+\\\'\\\')"><div class="cast-target-info"><div class="cast-target-name">\'+r.name+\'</div></div><div class="cast-target-status">CAST</div></div>\';}).join("");}\n';
js += 'async function doCast(roomId){var room=state.rooms[roomId];if(!room)return;if(!room.display_device){alert("No display");return;}try{await fetch("/api/cast/"+roomId,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({url:castSource,source_id:castSource})});}catch(e){alert("Cast failed: "+e.message);}}\n';
js += 'async function refreshWifi(){try{var r=await fetch("/api/wifi/status");var d=await r.json();var cur=d.current;var pill=document.getElementById("wifiPill");var txt=document.getElementById("wifiText");if(cur.connected){pill.classList.add("connected");txt.textContent=cur.ssid||"Connected";document.getElementById("wifiStatusText").textContent="Connected";}else{pill.classList.remove("connected");txt.textContent="Not Connected";document.getElementById("wifiStatusText").textContent="Not Connected";}}catch(e){}try{var r2=await fetch("/api/network-info");var d2=await r2.json();document.getElementById("serverIp").textContent=d2.ip+":"+d2.port;}catch(e){}}\n';
js += 'async function scanWifiNetworks(){var c=document.getElementById("wifiNetworkList");c.innerHTML=\'<div class="device-empty">Scanning...</div>\';try{var r=await fetch("/api/wifi/scan");var d=await r.json();var nets=d.networks||[];if(!nets.length){c.innerHTML=\'<div class="device-empty">No networks</div>\';return;}c.innerHTML=nets.map(function(n){return \'<div class="wifi-network-item"><div class="wifi-network-name">\'+n.ssid+\'</div><div class="wifi-network-signal">\'+(n.signal||"-")+\'</div></div>\';}).join("");}catch(e){c.innerHTML=\'<div class="device-empty">Error</div>\';}}\n';
js += 'async function scanUsb(){var c=document.getElementById("usbDeviceList");c.innerHTML=\'<div class="device-empty">Scanning...</div>\';try{var r=await fetch("/api/usb/scan");var d=await r.json();var devs=d.devices||[];if(!devs.length){c.innerHTML=\'<div class="device-empty">No USB devices</div>\';return;}c.innerHTML=devs.map(function(d){return \'<div class="device-card"><div class="device-card-info"><div class="device-card-ip">\'+d.name+\'</div></div></div>\';}).join("");}catch(e){c.innerHTML=\'<div class="device-empty">Error</div>\';}}\n';
js += 'function init(){connectWS();refreshWifi();renderFilterChips();}\n';
js += 'function renderFilterChips(){var c=document.getElementById("deviceFilters");if(!c)return;var f=["all","display","speaker","source","computer","phone","iot"];c.innerHTML=f.map(function(x){return \'<div class="filter-chip \'+(x==="all"?"active":"")+\'" onclick="filterDevices(\\\'\'+x+\\\'\\\',this)">\'+x.charAt(0).toUpperCase()+x.slice(1)+\'</div>\';}).join("");}\n';
js += 'document.getElementById("loginBtn").addEventListener("click",doLogin);\n';
js += 'document.getElementById("loginPassword").addEventListener("keydown",function(e){if(e.key==="Enter")doLogin();});\n';

// Write JS to file for checking
fs.writeFileSync('C:\\Users\\RJ\\av-control-app\\static\\_js_final.js', js, 'utf-8');
console.log('JS written:', js.length, 'bytes');

// Check syntax
const {execSync} = require('child_process');
try {
  execSync('node --check _js_final.js', {cwd: 'C:\\Users\\RJ\\av-control-app\\static'});
  console.log('JS SYNTAX OK!');
} catch(e) {
  console.log('JS SYNTAX ERROR:', e.stderr.toString().substring(0, 200));
}
