var fs = require('fs');
var js = fs.readFileSync('C:\\Users\\RJ\\av-control-app\\static\\_js_v2.js', 'utf-8');

// Find and replace the loadArpTable function
var startMarker = 'async function loadArpTable(){';
var endMarker = 'async function startScan(){';

var startIdx = js.indexOf(startMarker);
var endIdx = js.indexOf(endMarker);

if (startIdx < 0 || endIdx < 0) {
  console.log('Markers not found!', startIdx, endIdx);
  process.exit(1);
}

var newFunc = `async function loadArpTable(){
  try{
    var r=await fetch("/api/arp-table");
    var d=await r.json();
    var devices=d.devices||[];
    var c=document.getElementById("arpDeviceList");
    if(!c)return;
    if(!devices.length){c.innerHTML='<div class="device-empty">No devices found</div>';return;}
    var h='<div style="font-size:9px;font-weight:700;color:var(--text-muted);text-transform:uppercase;letter-spacing:1px;margin-bottom:6px">'+devices.length+' Devices on Network</div>';
    devices.forEach(function(dev){
      if(dev.error)return;
      h+='<div class="device-card">';
      h+='<div class="device-card-icon">'+(dev.mac?'&#x1F4F6;':'?')+'</div>';
      h+='<div class="device-card-info">';
      h+='<div class="device-card-ip">'+dev.ip+'</div>';
      if(dev.mac)h+='<div class="device-card-detail" style="font-family:monospace">MAC: '+dev.mac+'</div>';
      if(dev.vendor)h+='<div class="device-card-type">'+dev.vendor+'</div>';
      h+='</div>';
      h+='<div class="device-card-actions">';
      h+='<button class="device-action-btn copy-btn" data-copy="'+dev.ip+'">Copy IP</button>';
      if(dev.mac)h+='<button class="device-action-btn copy-btn" data-copy="'+dev.mac+'">Copy MAC</button>';
      h+='</div></div>';
    });
    c.innerHTML=h;
    c.querySelectorAll(".copy-btn").forEach(function(btn){
      btn.addEventListener("click",function(){copyToClipboard(btn.getAttribute("data-copy"));});
    });
  }catch(e){}
}
`;

js = js.substring(0, startIdx) + newFunc + js.substring(endIdx);

fs.writeFileSync('C:\\Users\\RJ\\av-control-app\\static\\_js_v2.js', js, 'utf-8');
console.log('Fixed!');

// Check syntax
var {execSync} = require('child_process');
try {
  execSync('node --check _js_v2.js', {cwd: 'C:\\Users\\RJ\\av-control-app\\static'});
  console.log('SYNTAX OK!');
} catch(e) {
  console.log('STILL HAS ERRORS:', e.stderr.toString().substring(0, 500));
}
