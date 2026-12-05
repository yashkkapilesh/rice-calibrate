const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const root = process.argv[2];
class Element {
  constructor() { this.children = []; this.listeners = {}; this.value = ''; this.disabled = false; this.textContent = ''; }
  setAttribute(name, value) { this[name] = value; }
  appendChild(child) { this.children.push(child); return child; }
  removeChild(child) { this.children.splice(this.children.indexOf(child), 1); }
  get firstChild() { return this.children[0]; }
  addEventListener(type, fn) { this.listeners[type] = fn; }
  click() { if (!this.disabled) this.listeners.click?.(); }
  remove() {}
}
const elements = new Map();
const get = id => { if (!elements.has(id)) elements.set(id, new Element()); return elements.get(id); };
get('tolerance').value = '80'; get('minN').value = '3';
const document = {getElementById:get, createElement:()=>new Element(), createElementNS:()=>new Element(), createTextNode:text=>({textContent:text}), body:new Element()};
let exportCount = 0;
const window = {RICE_EXAMPLE:{estimates:fs.readFileSync(path.join(root,'src/rice_calibrate/demo/estimates.csv'),'utf8'),outcomes:fs.readFileSync(path.join(root,'src/rice_calibrate/demo/outcomes.csv'),'utf8')}};
const context = vm.createContext({window,document,Blob,URL:{createObjectURL(){ exportCount++; return 'blob:report'; },revokeObjectURL(){}},setTimeout(){}});
vm.runInContext(fs.readFileSync(path.join(root,'src/rice_calibrate/viewer/engine.js'),'utf8'),context);
window.RiceCalibrate = context.RiceCalibrate;
vm.runInContext(fs.readFileSync(path.join(root,'src/rice_calibrate/viewer/app.js'),'utf8'),context);
assert.equal(get('error').hidden,true);
get('download').click(); assert.equal(exportCount,1,'valid example exportCount');
get('tolerance').value='999'; get('tolerance').listeners.input();
assert.equal(get('error').hidden,false);
const before=exportCount;get('download').click();
assert.equal(exportCount,before,'invalid inputs cannot export stale report');
assert.equal(get('download').disabled,true,'invalid-state download is disabled');
get('tolerance').value='80';get('tolerance').listeners.input();
assert.equal(get('error').hidden,true);assert.equal(get('download').disabled,false);
get('download').click();assert.equal(exportCount,before+1,'valid input recovers export');
