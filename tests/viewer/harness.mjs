import { JSDOM } from "jsdom";
import * as THREE_REAL from "three";
import fs from "fs";
const [htmlPath, expPath] = process.argv.slice(2);
const html = fs.readFileSync(htmlPath, "utf8");
const mod = html.match(/<script type="module">([\s\S]*?)<\/script>/)[1];
const dom = new JSDOM(html.replace(/<script[\s\S]*?<\/script>/g, ""));
Object.assign(globalThis, { window: dom.window, document: dom.window.document, 
  innerWidth: 1200, innerHeight: 800, devicePixelRatio: 1, addEventListener: () => {} });
const THREE = { ...THREE_REAL, WebGLRenderer: class { setPixelRatio() {} setSize() {} setAnimationLoop() {} render() {} } };
class OrbitControls { constructor() { this.target = new THREE_REAL.Vector3(); } update() {} }
const code = mod.replace('import * as THREE from "three";', "").replace(/import \{ OrbitControls \}.*\n/, "")
  + "\n;globalThis.__show = show; globalThis.__meshes = meshes; globalThis.__DATA = DATA;";
new Function("THREE", "OrbitControls", code)(THREE, OrbitControls);
const exp = JSON.parse(fs.readFileSync(expPath, "utf8"));
let fails = 0;
for (const [t, [c, w]] of Object.entries(exp)) {
  __show(+t);
  const txt = document.getElementById("stats").textContent;
  const m = txt.match(/correct (\d+)\/\d+ · wrong (\d+)/);
  const vis = [...__meshes.values()].filter(x => x.visible && !x.userData.anchor).length;
  const ok = m && +m[1] === c && +m[2] === w && vis === c + w;
  if (!ok) fails++;
  console.log(`tick ${t}: viewer "${txt}" visible=${vis} | expected correct ${c} wrong ${w} -> ${ok ? "OK" : "MISMATCH"}`);
}
// poses: at the last tick each visible shard's matrix equals its last placement pose; anchors visible
const last = Math.max(...Object.keys(exp).map(Number)); __show(last);
const lastPose = new Map(); for (const e of __DATA.events) if (e.t <= last) lastPose.set(e.s, e.pose);
for (const [id, m] of __meshes) {
  if (m.userData.anchor) { if (!m.visible) { fails++; console.log("anchor hidden", id); } continue; }
  const p = lastPose.get(id);
  if (!!p !== m.visible) { fails++; console.log("visibility wrong", id); continue; }
  if (p && m.matrix.toArray().some((v, i) => Math.abs(v - p[i]) > 1e-9)) { fails++; console.log("pose wrong", id); }
}
for (const mode of ["truth", "owner", "glaze"]) { document.getElementById("mode").value = mode; __show(last); }
console.log(fails ? `FAIL ${fails}` : "ALL OK");
process.exit(fails ? 1 : 0);
