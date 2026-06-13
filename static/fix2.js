var fs = require('fs');
var js = fs.readFileSync('C:\\Users\\RJ\\av-control-app\\static\\_js_final.js', 'utf-8');
var lines = js.split('\n');
var line = lines[74];

// Find the selectRole statement
var stmtStart = line.indexOf('selectRole(auto,');
// Find end - balanced parens
var depth = 0, stmtEnd = stmtStart;
for(var i = stmtStart; i < line.length; i++){
  if(line[i] === '(') depth++;
  else if(line[i] === ')'){ depth--; if(depth === 0){ stmtEnd = i+1; break; }}
}

var oldStmt = line.substring(stmtStart, stmtEnd);
console.log('Old:', JSON.stringify(oldStmt));

// New: use double-quoted JS string
var newStmt = 'selectRole(auto,document.querySelector("[data-role=\'"+auto+"\']\'"));';
console.log('New:', JSON.stringify(newStmt));

lines[74] = line.substring(0, stmtStart) + newStmt + line.substring(stmtEnd);
fs.writeFileSync('C:\\Users\\RJ\\av-control-app\\static\\_js_final.js', lines.join('\n'), 'utf-8');

var {execSync} = require('child_process');
try {
  execSync('node --check _js_final.js', {cwd: 'C:\\Users\\RJ\\av-control-app\\static'});
  console.log('JS SYNTAX OK!');
} catch(e) {
  console.log('ERROR:', e.stderr.toString().substring(0, 300));
}
