var fs = require('fs');
var js = fs.readFileSync('C:\\Users\\RJ\\av-control-app\\static\\_js_final.js', 'utf-8');

// Fix line 75: the querySelector call
// Current (broken): selectRole(auto,document.querySelector('[data-role="'+auto+'"]'));
// The issue: "]]') -- the "]] is parsed as " (ends string), ] (outside), ' (new string start), ] (inside), ) (outside)
// We need: selectRole(auto,document.querySelector('[data-role="'+auto+'"]'));
// In JS: '[data-role="' is a string containing [data-role="
//        + auto +
//        + '"]' is a string containing "]
//        + ')' closes querySelector
//        + ')' closes selectRole

// The correct JS is:
// selectRole(auto,document.querySelector('[data-role="'+auto+'"]'));
// But in the file, the " before ]' is being treated as ending the string

// Let me check what's actually in the file
var lines = js.split('\n');
var line75 = lines[74];
console.log('Line 75:', JSON.stringify(line75));

// The fix: replace the entire selectRole call on this line
// Find: selectRole(auto,document.querySelector('[data-role=\"'+auto+'\"']'));
// Replace with: selectRole(auto,document.querySelector("[data-role='"+auto+"']"));

// Use double-quoted JS string with single-quoted HTML attribute
js = js.replace(
  "selectRole(auto,document.querySelector('[data-role=\"'+auto+'\"']'));",
  'selectRole(auto,document.querySelector("[data-role=\'"+auto+"\']"));'
);

// Verify the fix
var newLines = js.split('\n');
console.log('Fixed line 75:', JSON.stringify(newLines[74]));

fs.writeFileSync('C:\\Users\\RJ\\av-control-app\\static\\_js_final.js', js, 'utf-8');

// Check syntax
var {execSync} = require('child_process');
try {
  execSync('node --check _js_final.js', {cwd: 'C:\\Users\\RJ\\av-control-app\\static'});
  console.log('SYNTAX OK!');
} catch(e) {
  console.log('ERROR:', e.stderr.toString().substring(0, 500));
}
