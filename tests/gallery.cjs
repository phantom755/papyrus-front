// Offline exercise of the real gallery controller in a recording canvas.
// Run with a current Node release. Browser layout is outside this test.
"use strict";
const assert = require("node:assert/strict");
const path = require("node:path");
const fs = require("node:fs");
const vm = require("node:vm");

const root = path.join(__dirname, "..", "gallery");
const read = file => fs.readFileSync(path.join(root,file), "utf8");
const html = read("index.html");
const elements = {};
let pending = [];
let calls = 0;
let lines = 0;
const context = {
  setTransform() {}, save() {}, restore() {}, translate() {}, scale() {},
  beginPath() {}, rect() {}, clip() {}, stroke() {}, fillText() {}, fillRect() {},
  moveTo(x,y) {assert(Number.isFinite(x+y));},
  lineTo(x,y) {assert(Number.isFinite(x+y));lines++;},
  drawImage(pic,x,y,w,h,dx,dy,dw,dh) {
    assert(x>=0 && y>=0 && w>0 && h>0 && x+w<=pic.naturalWidth && y+h<=pic.naturalHeight);
    assert(dx===0 && dy===0 && dw===w && dh===h);
    calls++;
  },
};
class Element {
  constructor(id) {
    this.id = id;
    this.dataset = {};
    this.style = {setProperty(){}};
    this.listeners = {};
    this.classList = {add(){},remove(){}};
    this.checked = true;
    this.value = "0";
    this.options = [];
    this.clientWidth = 520;
    this.clientHeight = 310;
  }
  add(opt) {this.options.push(opt);}
  setPointerCapture() {}
  setAttribute(key,value) {this[key]=value;}
  querySelector() {return this;}
  getContext() {return context;}
  addEventListener(key,fn) {this.listeners[key]=fn;}
  emit(key,event={}) {return this.listeners[key](event);}
}
for (const [,id] of html.matchAll(/\bid="([^"]+)"/g)) {
  assert(!elements[id]);
  elements[id]=new Element(id);
}
const modes=["both","uv","xy"].map(mode=>{
  const item=new Element(mode);
  item.dataset.mode=mode;
  return item;
});
const window={devicePixelRatio:1.25,addEventListener(){}};
const document={getElementById:id=>elements[id],querySelectorAll:()=>modes};
class Option { constructor(label,key){this.text=label;this.value=key;} }
class Image {
  async decode() {
    const entry=window.PAPYRUS_STUDIES.find(s=>this.src.startsWith(s.id+"-"));
    assert(entry && fs.statSync(path.join(root,this.src)).size>1000);
    const xy=this.src.endsWith(".png");
    this.naturalWidth=xy ? 640 : 2*entry.pixels[0];
    this.naturalHeight=xy ? 800 : 2*entry.pixels[1];
  }
}
const env=vm.createContext({window,document,Option,Image,requestAnimationFrame:fn=>pending.push(fn)});
function flush() {
  const next=pending;
  pending=[];
  next.forEach(fn=>fn());
}
async function run() {
  vm.runInContext(read("catalog.js"),env);
  vm.runInContext(read("viewer.js"),env);
  await new Promise(resolve=>setImmediate(resolve));
  flush();
  assert.equal(elements.site.options.length,7);
  assert.equal(elements.a.options.length,4);
  assert.equal(elements.b.options.length,4);
  for (let i=0;i<7;i++) {
    const item=window.PAPYRUS_STUDIES[i];
    elements.site.value=String(i);
    await elements.site.emit("change");
    assert.equal(elements.title.textContent,item.title);
    assert.equal(elements.status.dataset.error,"false");
    assert(fs.existsSync(path.join(root,elements.static.href)));
    for (const width of [170,640]) {
      for (const id of ["ua","ub","xa","xb"]) elements[id].clientWidth=width;
      for(const slice of ["0","1"]) {
        elements.slice.value=slice;
        elements.slice.emit("input");
        for (const [j,label] of ["thin","geometric","front","reference"].entries()) {
          elements.a.value=label;
          elements.b.value=["geometric","front","reference","thin"][j];
          elements.b.emit("input");
          elements.zoom.value=j%2 ? "4.3":"1.0";
          elements.zoom.emit("input");
          flush();
          assert.equal(elements.amount.textContent,elements.zoom.value+"×");
          const section=item.sections[Number(slice)];
          assert(elements.section.textContent.includes(String(section.origin[2])));
          const xy=elements.xa;
          xy.emit("pointerdown",{button:0,pointerId:1,clientX:40,clientY:83});
          xy.emit("pointermove",{pointerId:1,clientX:112,clientY:22});
          xy.emit("lostpointercapture");
          xy.emit("keydown",{key:"ArrowLeft",preventDefault(){}});
          flush();
        }
      }
    }
  }
  for(const button of modes) {
    button.emit("click");
    flush();
    assert.equal(elements.study.dataset.mode,button.dataset.mode);
  }
  elements.lines.checked=elements.reference.checked=false;
  const prior=lines;
  elements.lines.emit("input");
  flush();
  assert.equal(prior,lines);
  elements.reset.emit("click");
  flush();
  assert.equal(elements.zoom.value,"1");
  await elements.next.emit("click");
  assert.equal(elements.site.value,"0");
  await elements.prev.emit("click");
  assert.equal(elements.site.value,"6");
  flush();
  assert(calls>=896 && lines>5000);
  console.log("Seven sites, two slices, four methods and two widths.",calls,"image draws,",lines,"segments.");
}
run().catch(err=>{console.error(err);process.exitCode=1;});
