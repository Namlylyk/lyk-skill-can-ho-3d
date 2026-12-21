// Căn hộ 3D tương tác có ánh sáng (three.js r170) – giao diện dùng chung, dữ liệu trong canh.json
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RectAreaLightUniformsLib } from 'three/addons/lights/RectAreaLightUniformsLib.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { GTAOPass } from 'three/addons/postprocessing/GTAOPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { CSS2DRenderer, CSS2DObject } from 'three/addons/renderers/CSS2DRenderer.js';

const $ = id => document.getElementById(id);
// Blender (x, y, z-up) -> three (x, z, -y)
const B = (x, y, z = 0) => new THREE.Vector3(x, z, -y);
// Mọi thứ riêng của từng căn hộ (vùng, phòng, kịch bản, góc nhìn) nằm trong canh.json -> cau_hinh,
// do xuat_web.py sinh ra từ cau_hinh_web.json. File này dùng chung cho mọi căn hộ.
const data = await (await fetch('canh.json')).json();
const CFG = data.cau_hinh;
const CENTER = B(CFG.tam[0], CFG.tam[1], 0);
const BIEN = CFG.bien;
// Mỗi đèn chỉ chiếu trong vùng (phòng) của nó, để ánh sáng không xuyên tường. Vùng 0 = khu chung.
const ZONES = CFG.vung.map(v => [v[0], v[1]]);
const ROOMS = CFG.phong.map(r => ({ ...r }));
const ROOM = Object.fromEntries(ROOMS.map(r => [r.id, r]));
const GROUPS = CFG.nhom_den;
const zoneOf = (bx, by) => { // toạ độ Blender
  if (bx < BIEN[0] || bx > BIEN[2] || by < BIEN[1] || by > BIEN[3]) return -1;
  for (const [z, r] of ZONES) if (bx >= r[0] && bx <= r[2] && by >= r[1] && by <= r[3]) return z;
  return 0;
};

// ---------------------------------------------------------------- màu theo nhiệt độ K
function kelvin(k) {
  const t = k / 100; let r, g, b;
  r = t <= 66 ? 255 : 329.7 * Math.pow(t - 60, -0.1332);
  g = t <= 66 ? 99.47 * Math.log(t) - 161.12 : 288.12 * Math.pow(t - 60, -0.0755);
  b = t >= 66 ? 255 : t <= 19 ? 0 : 138.52 * Math.log(t - 10) - 305.04;
  const c = v => Math.min(255, Math.max(0, v)) / 255;
  return new THREE.Color().setRGB(c(r), c(g), c(b), THREE.SRGBColorSpace);
}

document.title = CFG.tieu_de;
$('tieude').firstChild.textContent = CFG.tieu_de;
$('phude').textContent = `${CFG.phu_de} · ${data.lights.filter(l => !l.day).length} đèn`;

// ---------------------------------------------------------------- renderer
const stage = $('stage');
const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75));
renderer.setSize(innerWidth, innerHeight);
renderer.toneMapping = THREE.AgXToneMapping;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.shadowMap.autoUpdate = false;
stage.appendChild(renderer.domElement);
RectAreaLightUniformsLib.init();

const labelR = new CSS2DRenderer({ element: $('labels') });
labelR.setSize(innerWidth, innerHeight);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(50, innerWidth / innerHeight, 0.05, 200);
camera.rotation.order = 'YXZ';
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

const composer = new EffectComposer(renderer);
composer.addPass(new RenderPass(scene, camera));
const gtao = new GTAOPass(scene, camera, innerWidth, innerHeight);
gtao.updateGtaoMaterial({ radius: 0.45, distanceExponent: 1.5, thickness: 1, scale: 1 });
gtao.blendIntensity = 0.85;
composer.addPass(gtao);
const bloom = new UnrealBloomPass(new THREE.Vector2(innerWidth, innerHeight), 0.25, 0.45, 0.9);
composer.addPass(bloom);
composer.addPass(new OutputPass());
if (innerWidth < 900) { gtao.enabled = false; $('optAO').classList.remove('on'); }

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.08;
controls.maxPolarAngle = Math.PI * 0.47;
controls.minDistance = 3; controls.maxDistance = 30;
controls.target.copy(CENTER);

// ---------------------------------------------------------------- vùng sáng trong shader
const U = { spotZone: { value: [] }, pointZone: { value: [] }, rectZone: { value: [] }, zoneRects: { value: [] }, zoneIds: { value: [] } };
for (const [z, r] of ZONES) { U.zoneRects.value.push(new THREE.Vector4(r[0], r[1], r[2], r[3])); U.zoneIds.value.push(z); }
function patch(mat) {
  mat.onBeforeCompile = sh => {
    Object.assign(sh.uniforms, U);
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vZP;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvZP = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    const nS = '#if NUM_SPOT_LIGHTS > 0\nuniform float spotZone[NUM_SPOT_LIGHTS];\n#endif\n';
    const nP = '#if NUM_POINT_LIGHTS > 0\nuniform float pointZone[NUM_POINT_LIGHTS];\n#endif\n';
    const nR = '#if NUM_RECT_AREA_LIGHTS > 0\nuniform float rectZone[NUM_RECT_AREA_LIGHTS];\n#endif\n';
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>
varying vec3 vZP; uniform vec4 zoneRects[${ZONES.length}]; uniform float zoneIds[${ZONES.length}];
${nS}${nP}${nR}
float zoneAt(vec3 wp){ vec2 b = vec2(wp.x, -wp.z);
  if (b.x < ${BIEN[0].toFixed(3)} || b.x > ${BIEN[2].toFixed(3)} || b.y < ${BIEN[1].toFixed(3)} || b.y > ${BIEN[3].toFixed(3)}) return -1.0;
  for (int i = 0; i < ${ZONES.length}; i++){ vec4 r = zoneRects[i]; if (b.x >= r.x && b.x <= r.z && b.y >= r.y && b.y <= r.w) return zoneIds[i]; }
  return 0.0; }
float fragZone;
float zm(float z){ return (z < -0.5 || abs(z - fragZone) < 0.5) ? 1.0 : 0.0; }`)
      .replace('#include <lights_fragment_begin>', `{ vec3 wn = normalize((vec4(normal, 0.0) * viewMatrix).xyz); fragZone = zoneAt(vZP + wn * 0.12); }
#include <lights_fragment_begin>`);
  };
  mat.customProgramCacheKey = () => 'zone';
}
// chèn hệ số vùng vào vòng lặp đèn
THREE.ShaderChunk.lights_fragment_begin = THREE.ShaderChunk.lights_fragment_begin
  .replace('getSpotLightInfo( spotLight, geometryPosition, directLight );', 'getSpotLightInfo( spotLight, geometryPosition, directLight );\n\t\t#ifdef USE_ZONE\n\t\tdirectLight.color *= zm( spotZone[ i ] );\n\t\t#endif')
  .replace('getPointLightInfo( pointLight, geometryPosition, directLight );', 'getPointLightInfo( pointLight, geometryPosition, directLight );\n\t\t#ifdef USE_ZONE\n\t\tdirectLight.color *= zm( pointZone[ i ] );\n\t\t#endif')
  .replace('rectAreaLight = rectAreaLights[ i ];', 'rectAreaLight = rectAreaLights[ i ];\n\t\t#ifdef USE_ZONE\n\t\trectAreaLight.color *= zm( rectZone[ i ] );\n\t\t#endif');

// ---------------------------------------------------------------- vật liệu
const tl = new THREE.TextureLoader();
const tex = (f, srgb, rep) => { const t = tl.load(f, () => dirty(3)); t.wrapS = t.wrapT = THREE.RepeatWrapping; if (srgb) t.colorSpace = THREE.SRGBColorSpace; t.repeat.set(rep, rep); t.anisotropy = 8; return t; };
function tileTex(px, grout, jitter) {
  const c = document.createElement('canvas'); c.width = c.height = 256; const g = c.getContext('2d');
  g.fillStyle = '#eeeeec'; g.fillRect(0, 0, 256, 256);
  const im = g.getImageData(0, 0, 256, 256);
  for (let i = 0; i < im.data.length; i += 4) { const n = (Math.random() - .5) * jitter; im.data[i] += n; im.data[i + 1] += n; im.data[i + 2] += n; }
  g.putImageData(im, 0, 0);
  g.fillStyle = grout; g.fillRect(0, 0, 256, px); g.fillRect(0, 0, px, 256);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; return t;
}
const lin = a => new THREE.Color().setRGB(a[0], a[1], a[2], THREE.LinearSRGBColorSpace);
const MATS = {
  Tuong_son_trang_am: [.74, .70, .64, .9], Tran_trang: [.80, .79, .77, .9], Son_trang_mo: [.85, .84, .81, .45],
  Cua_trang: [.88, .87, .84, .4], Da_mat_bep: [.88, .87, .85, .2], Su_trang: [.92, .92, .91, .1],
  Chau_gom: [.78, .74, .68, .7], Dat: [.20, .22, .19, 1], Ga_trai_giuong: [.74, .72, .68, 1],
  Rem_vai_be: [.60, .52, .42, 1], Tham_coi: [.62, .55, .45, 1], Tranh: [.75, .68, .58, .8],
  Vai_be: [.66, .61, .54, 1], Vai_kem: [.60, .54, .46, 1], Vai_xam_nhat: [.42, .41, .39, 1],
  Xam_dam: [.18, .18, .18, .5], May_dan: [.62, .46, .28, .6], La_cay: [.035, .10, .03, .45],
  Chan_soc_xam: [.66, .65, .62, 1], Man_hinh_TV: [.01, .01, .012, .25],
};
function makeMat(name) {
  let m;
  const std = (c, r, extra = {}) => new THREE.MeshStandardMaterial({ color: lin(c), roughness: r, ...extra });
  if (MATS[name]) { const a = MATS[name]; m = std(a, a[3]); }
  else switch (name) {
    case 'San_go_soi_dam': m = std([.56, .5, .58], 1, { map: tex('tex/san_go.jpg', 1, .55), roughnessMap: tex('tex/san_go_rough.jpg', 0, .55), bumpMap: tex('tex/san_go_bump.jpg', 0, .55), bumpScale: .6 }); break;
    case 'Go_soi_sang': m = std([1.35, .95, .58], .45, { map: tex('tex/van_go.jpg', 1, 1.2) }); break;
    case 'Go_soi_nhat': m = std([1.75, 1.45, 1.12], .45, { map: tex('tex/van_go.jpg', 1, 1.2) }); break;
    case 'Gach_xam_600': { const t = tileTex(2, '#9a9893', 10); t.repeat.set(1 / .6, 1 / .6); m = std([.62, .62, .60], .18, { map: t }); break; }
    case 'Gach_ve_sinh_300': { const t = tileTex(3, '#8a8884', 12); t.repeat.set(1 / .3, 1 / .3); m = std([.50, .49, .47], .45, { map: t }); break; }
    case 'Gach_ngoai_troi': { const t = tileTex(4, '#6d6a66', 22); t.repeat.set(1 / .4, 1 / .4); m = std([.42, .40, .37], .7, { map: t }); break; }
    case 'Guong': m = std([.95, .95, .95], .02, { metalness: 1 }); break;
    case 'Inox': m = std([.8, .8, .8], .18, { metalness: 1 }); break;
    case 'Choa_den': m = std([.6, .6, .6], .25, { metalness: 1 }); break;
    case 'Khung_nhom_xam': m = std([.12, .12, .13], .35, { metalness: .7 }); break;
    case 'Kim_loai_den': m = std([.03, .03, .03], .4, { metalness: .6 }); break;
    case 'Kinh': m = new THREE.MeshStandardMaterial({ color: 0xdfe8ea, roughness: .05, metalness: .1, transparent: true, opacity: .14, depthWrite: false }); break;
    case 'Rem_voan': m = std([.92, .90, .86], 1, { transparent: true, opacity: .55, side: THREE.DoubleSide, depthWrite: false }); break;
    case 'Mat_LED_3000K': m = std([0, 0, 0], .5, { emissive: kelvin(3000), emissiveIntensity: 0 }); m.userData.em = 14; break;
    case 'Mat_LED_4000K': m = std([0, 0, 0], .5, { emissive: kelvin(4000), emissiveIntensity: 0 }); m.userData.em = 14; break;
    case 'Chao_den_vai': m = std([1, .8, .58], .6, { emissive: kelvin(2700), emissiveIntensity: 0, side: THREE.DoubleSide }); m.userData.em = 2.2; break;
    default: m = std([.7, .7, .7], .6);
  }
  m.name = name; patch(m); m.defines = { USE_ZONE: '' };
  return m;
}
const matCache = {};
const getMat = n => matCache[n] || (matCache[n] = makeMat(n));

// ---------------------------------------------------------------- trạng thái
let dirtyN = 3; const dirty = (n = 2) => { dirtyN = Math.max(dirtyN, n); };
const S = { day: false, walk: false, codes: false, ceil: false };
const lights = [];            // {name, code, desc, room, group, obj, base, lv, cur, ems:[mat], kcol}
const dayLights = [];          // {obj, base}
const roomDim = Object.fromEntries(ROOMS.map(r => [r.id, 1]));
const fixtureOf = {};         // tên object -> light
let ceilingMeshes = [], doors = [], floorMeshes = [], pickables = [];
let sun, hemi, dayK = 0, dayT = 0;

const MO_TA = Object.entries(CFG.mo_ta_den || {}).map(([p, t]) => [new RegExp(p), t]);
const NHAN = Object.entries(CFG.nhan_den || {}).map(([p, t]) => [new RegExp(p), t]);
function desc(n) { for (const [rx, t] of MO_TA) if (rx.test(n)) return t; return 'Đèn'; }
function code(n) { for (const [rx, t] of NHAN) { const m = n.match(rx); if (m) return t.replace(/\$(\d)/g, (_, k) => m[+k] || ''); } return n.split('_')[0]; }

// ---------------------------------------------------------------- dựng đèn
function buildLights(data) {
  const fixName = l => l.fixture || (l.name.startsWith('LED_gam') ? 'LED_gam_tu_bep_day' : l.name.replace('_LED', '_day_LED'));
  const spotZ = [], pointZ = [], rectZ = [];
  for (const l of data.lights) {
    const pos = new THREE.Vector3(...l.pos), dir = new THREE.Vector3(...l.dir);
    const col = kelvin(l.day ? 6000 : l.kelvin);
    let o;
    if (l.type === 'SUN') {
      sun = new THREE.DirectionalLight(kelvin(5200), 0);
      sun.position.copy(CENTER).addScaledVector(dir, -30); sun.target.position.copy(CENTER);
      sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
      Object.assign(sun.shadow.camera, { left: -9, right: 9, top: 9, bottom: -9, near: 5, far: 60 });
      sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.03;
      scene.add(sun, sun.target); continue;
    }
    if (l.type === 'SPOT') {
      o = new THREE.SpotLight(col, 0, 0, l.angle, Math.min(1, l.blend + .15), 2);
      o.position.copy(pos); o.target.position.copy(pos).add(dir); scene.add(o.target);
    } else if (l.type === 'POINT') {
      o = new THREE.PointLight(col, 0, 0, 2); o.position.copy(pos);
    } else {
      o = new THREE.RectAreaLight(col, 0, l.sx, l.sy);
      const X = new THREE.Vector3(...l.xaxis), Z = dir.clone().negate(), Y = new THREE.Vector3().crossVectors(Z, X);
      o.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(X, Y, Z)); o.position.copy(pos);
    }
    scene.add(o);
    const area = (l.sx || 1) * (l.sy || 1);
    const base = l.type === 'AREA' ? l.energy / (Math.PI * area) : l.energy / (4 * Math.PI);
    const z = l.zone ?? 0;
    (l.type === 'SPOT' ? spotZ : l.type === 'POINT' ? pointZ : rectZ).push(z);
    if (l.day) { dayLights.push({ obj: o, base }); continue; }
    const L = { name: l.name, code: code(l.fixture || l.name), desc: desc(l.fixture || l.name), room: l.room, group: l.group, obj: o, base, lv: 1, cur: 0, ems: [], kcol: '#' + kelvin(l.kelvin).getHexString(), fix: fixName(l) };
    lights.push(L);
  }
  U.spotZone.value = spotZ; U.pointZone.value = pointZ; U.rectZone.value = rectZ;
  hemi = new THREE.HemisphereLight(0xe6eef6, 0x8a7560, 0); scene.add(hemi);
}

// ---------------------------------------------------------------- tải mô hình
const loading = $('loading');
const setProg = (a, b) => { const p = b ? a / b : 0; $('prog').style.width = (p * 100).toFixed(0) + '%'; $('progt').textContent = (a / 1048576).toFixed(1) + ' / ' + (b / 1048576 || 3.3).toFixed(1) + ' MB'; };
buildLights(data);
// mô hình lưu dạng glTF JSON (bộ đệm base64); ghép lại thành GLB trong bộ nhớ rồi đọc
async function loadModel(url) {
  const res = await fetch(url);
  const total = +res.headers.get('content-length') || 4.6e6;
  const rd = res.body.getReader(), parts = []; let got = 0;
  for (;;) { const { done, value } = await rd.read(); if (done) break; parts.push(value); got += value.length; setProg(got, Math.max(total, got)); }
  const gl = JSON.parse(await new Blob(parts).text());
  const uri = gl.buffers[0].uri; delete gl.buffers[0].uri;
  const bin = Uint8Array.from(atob(uri.slice(uri.indexOf(',') + 1)), c => c.charCodeAt(0));
  let js = new TextEncoder().encode(JSON.stringify(gl));
  const pad = n => (4 - n % 4) % 4, jl = js.length + pad(js.length), bl = bin.length + pad(bin.length);
  const out = new Uint8Array(12 + 8 + jl + 8 + bl), dv = new DataView(out.buffer);
  dv.setUint32(0, 0x46546C67, true); dv.setUint32(4, 2, true); dv.setUint32(8, out.length, true);
  dv.setUint32(12, jl, true); dv.setUint32(16, 0x4E4F534A, true); out.fill(0x20, 20, 20 + jl); out.set(js, 20);
  const o2 = 20 + jl; dv.setUint32(o2, bl, true); dv.setUint32(o2 + 4, 0x004E4942, true); out.set(bin, o2 + 8);
  return new GLTFLoader().parseAsync(out.buffer, '');
}
const gltf = await loadModel('can_ho.gltf.json');
const root = gltf.scene; scene.add(root);

root.traverse(o => {
  if (!o.isMesh) return;
  const mats = Array.isArray(o.material) ? o.material : [o.material];
  const nm = mats.map(m => getMat(m.name));
  o.material = Array.isArray(o.material) ? nm : nm[0];
  o.castShadow = o.receiveShadow = true;
  let p = o; while (p && !p.userData.nhom) p = p.parent;
  const g = p ? p.userData.nhom : '';
  if (g === 'Tran') ceilingMeshes.push(o);
  if (g === 'San') floorMeshes.push(o);
});
for (const m of ceilingMeshes) { m.material = m.material.clone(); m.material.colorWrite = false; m.material.depthWrite = false; patch(m.material); }

// gắn vật liệu phát sáng riêng cho từng bộ đèn
for (const L of lights) {
  const f = root.getObjectByName(L.fix); if (!f) continue;
  L.fixObj = f; fixtureOf[f.name] = L;
  f.traverse(o => {
    if (!o.isMesh) return;
    const arr = Array.isArray(o.material) ? o.material : [o.material];
    const out = arr.map(m => { if (m.userData.em === undefined) return m; const c = m.clone(); c.userData.em = m.userData.em; patch(c); c.defines = { USE_ZONE: '' }; L.ems.push(c); return c; });
    o.material = Array.isArray(o.material) ? out : out[0];
  });
  pickables.push(f);
  const d = document.createElement('div'); d.className = 'lab'; d.textContent = L.code;
  const lab = new CSS2DObject(d); const bb = new THREE.Box3().setFromObject(f); bb.getCenter(lab.position); lab.position.y -= 0.12;
  lab.visible = false; scene.add(lab); L.lab = lab;
}
// cửa đi: bấm để mở/đóng, xoay quanh bản lề
root.traverse(o => {
  if (!/_canh$/.test(o.name)) return;
  const bb = new THREE.Box3().setFromObject(o), mid = bb.getCenter(new THREE.Vector3());
  const v = mid.clone().sub(o.position); v.y = 0;
  let best = 1, score = -9;
  for (const s of [1, -1]) {
    const r = v.clone().applyAxisAngle(new THREE.Vector3(0, 1, 0), s * 1.4).add(o.position);
    const z = zoneOf(r.x, -r.z), sc = z > 0 ? 2 : z === 0 ? 1 : 0;
    if (sc > score) { score = sc; best = s; }
  }
  doors.push({ o, r0: o.rotation.y, s: best, open: false, t: 0 });
  pickables.push(o);
});
// nhãn phòng
for (const r of ROOMS) {
  const d = document.createElement('div'); d.className = 'rlab'; d.textContent = r.ten;
  d.addEventListener('click', () => flyOrbit(B(r.c[0], r.c[1], 0), 6.5));
  const lab = new CSS2DObject(d); lab.position.copy(B(r.c[0], r.c[1], 0.9)); scene.add(lab); r.lab = lab;
}
renderer.shadowMap.needsUpdate = true;
setProg(1, 1);
loading.style.opacity = 0; setTimeout(() => loading.remove(), 700);

// ---------------------------------------------------------------- điều khiển đèn
const target = L => S.day && !L.forceDay ? L.lv * roomDim[L.room] : L.lv * roomDim[L.room];
function applyLights(dt) {
  let moving = false;
  const k = dt ? Math.min(1, dt * 7) : 1;
  for (const L of lights) {
    const t = target(L);
    if (Math.abs(L.cur - t) > 0.002) { L.cur += (t - L.cur) * k; moving = true; } else L.cur = t;
    L.obj.intensity = L.base * L.cur;
    for (const m of L.ems) m.emissiveIntensity = m.userData.em * L.cur;
    if (L.lab) L.lab.element.classList.toggle('off', L.lv === 0);
  }
  const td = S.day ? 1 : 0;
  if (Math.abs(dayT - td) > 0.002) { dayT += (td - dayT) * k; moving = true; } else dayT = td;
  sun.intensity = 3.5 * dayT;
  for (const d of dayLights) d.obj.intensity = d.base * 0.3 * dayT;
  hemi.intensity = 0.04 + 0.25 * dayT;
  scene.environmentIntensity = 0.05 + 0.2 * dayT;
  scene.background = bgNight.clone().lerp(bgDay, dayT);
  renderer.toneMappingExposure = Math.pow(2, +$('exp').value + 0.15 - 1.05 * dayT);
  bloom.strength = +$('bloom').value * (1 - 0.85 * dayT);
  for (const d of doors) {
    const tt = d.open ? 1 : 0;
    if (Math.abs(d.t - tt) > 0.002) { d.t += (tt - d.t) * k; moving = true; } else d.t = tt;
    d.o.rotation.y = d.r0 + d.s * 1.4 * d.t;
  }
  return moving;
}
const bgNight = new THREE.Color(0x070a14), bgDay = new THREE.Color(0xe4eef6).multiplyScalar(2.2);

const PRESETS = CFG.kich_ban.map(k => [k.ten, L => {
  if (k.ma && L.code in k.ma) return k.ma[L.code];
  if (k.tien_to) for (const [p, v] of Object.entries(k.tien_to)) if (L.code.startsWith(p)) return v;
  if (k.phong) return k.phong.includes(L.room) ? 1 : (k.con_lai ?? 0);
  return k.con_lai ?? 0;
}]);
let presetOn = 0;
function setPreset(i) {
  presetOn = i;
  for (const L of lights) L.lv = PRESETS[i][1](L);
  for (const r of ROOMS) roomDim[r.id] = 1;
  ui(); dirty(60);
}

// ---------------------------------------------------------------- giao diện
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
$('presets').innerHTML = PRESETS.map((p, i) => `<button class="chip" data-p="${i}">${esc(p[0])}</button>`).join('');
$('groups').innerHTML = Object.entries(GROUPS).map(([g, t]) => `<button class="chip" data-g="${g}"><i></i>${esc(t)}</button>`).join('');
$('rooms').innerHTML = ROOMS.map(r => {
  const ls = lights.filter(L => L.room === r.id);
  return `<div class="room" data-r="${r.id}"><div class="hd"><button class="nm">${esc(r.ten)}<span>${ls.length} đèn</span></button><button class="sw" role="switch" aria-label="Bật tắt ${esc(r.ten)}"></button></div>
  <input type="range" min="0" max="1" step="0.05" value="1" aria-label="Độ sáng ${esc(r.ten)}">
  <div class="ls chips">${ls.map(L => `<button class="chip" data-l="${esc(L.name)}" title="${esc(L.desc)}" style="--k:${L.kcol}"><i></i>${esc(L.code)}</button>`).join('')}</div></div>`;
}).join('');

function ui() {
  document.querySelectorAll('#presets .chip').forEach((b, i) => b.classList.toggle('on', i === presetOn));
  document.querySelectorAll('#groups .chip').forEach(b => b.classList.toggle('on', lights.some(L => L.group === b.dataset.g && L.lv > 0)));
  document.querySelectorAll('.room').forEach(el => {
    const id = el.dataset.r, ls = lights.filter(L => L.room === id);
    el.querySelector('.sw').classList.toggle('on', ls.some(L => L.lv > 0) && roomDim[id] > 0);
    el.querySelector('.sw').setAttribute('aria-checked', ls.some(L => L.lv > 0));
    el.querySelector('input').value = roomDim[id];
    el.querySelectorAll('.ls .chip').forEach(b => b.classList.toggle('on', lights.find(L => L.name === b.dataset.l).lv > 0));
  });
  $('segTime').querySelectorAll('button').forEach(b => b.classList.toggle('on', (b.dataset.v === 'day') === S.day));
  $('segMode').querySelectorAll('button').forEach(b => b.classList.toggle('on', (b.dataset.v === 'walk') === S.walk));
  $('optCodes').classList.toggle('on', S.codes);
  $('optCeil').classList.toggle('on', S.ceil || S.walk);
  $('optAO').classList.toggle('on', gtao.enabled);
  for (const L of lights) if (L.lab) L.lab.visible = S.codes;
  for (const r of ROOMS) r.lab.visible = !S.walk;
  const show = S.ceil || S.walk;
  for (const m of ceilingMeshes) { m.material.colorWrite = show; m.material.depthWrite = show; }
  $('hint').textContent = S.walk
    ? 'Kéo chuột để nhìn quanh · W A S D hoặc phím mũi tên để đi · bấm xuống sàn để đi tới đó · bấm vào đèn để bật tắt, bấm cửa để mở'
    : 'Kéo để xoay · cuộn để phóng to · bấm tên phòng để tới gần · bấm vào đèn để bật tắt, bấm cửa để mở';
  $('pad').style.display = S.walk && matchMedia('(pointer:coarse)').matches ? 'grid' : 'none';
  dirty(60);
}
const custom = () => { presetOn = -1; };
$('presets').addEventListener('click', e => { const b = e.target.closest('[data-p]'); if (b) setPreset(+b.dataset.p); });
$('groups').addEventListener('click', e => {
  const b = e.target.closest('[data-g]'); if (!b) return;
  const ls = lights.filter(L => L.group === b.dataset.g), on = ls.some(L => L.lv > 0);
  ls.forEach(L => L.lv = on ? 0 : 1); custom(); ui();
});
$('rooms').addEventListener('click', e => {
  const el = e.target.closest('.room'); if (!el) return; const id = el.dataset.r;
  if (e.target.closest('.nm')) { el.classList.toggle('open'); return; }
  if (e.target.closest('.sw')) {
    const ls = lights.filter(L => L.room === id), on = ls.some(L => L.lv > 0) && roomDim[id] > 0;
    ls.forEach(L => L.lv = on ? 0 : 1); if (!on && roomDim[id] === 0) roomDim[id] = 1; custom(); ui(); return;
  }
  const c = e.target.closest('[data-l]'); if (c) { const L = lights.find(x => x.name === c.dataset.l); L.lv = L.lv > 0 ? 0 : 1; custom(); ui(); }
});
$('rooms').addEventListener('input', e => { const el = e.target.closest('.room'); if (el && e.target.type === 'range') { roomDim[el.dataset.r] = +e.target.value; custom(); ui(); } });
$('exp').addEventListener('input', () => dirty(2));
$('bloom').addEventListener('input', () => dirty(2));
$('optCodes').addEventListener('click', () => { S.codes = !S.codes; ui(); });
$('optAO').addEventListener('click', () => { gtao.enabled = !gtao.enabled; ui(); });
$('optCeil').addEventListener('click', () => { S.ceil = !S.ceil; ui(); });
$('togglePanel').addEventListener('click', () => { const up = $('panel').classList.toggle('up'); $('togglePanel').textContent = up ? 'Thu gọn' : 'Mở bảng đèn'; });
$('segTime').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return; const day = b.dataset.v === 'day'; if (day === S.day) return;
  S.day = day;
  if (day) setPreset(PRESETS.length - 1); else if (lights.every(L => L.lv === 0)) setPreset(0);
  renderer.shadowMap.needsUpdate = true; ui();
});
$('segMode').addEventListener('click', e => { const b = e.target.closest('button'); if (b) b.dataset.v === 'walk' ? goView(WALK_VIEW) : goView(VIEWS[0]); });

// ---------------------------------------------------------------- góc nhìn
const cam = Object.fromEntries(data.cams.map(c => [c.name, c]));
const VIEWS = CFG.goc_nhin.map(g => {
  if (g.kieu === 'toan_canh') {
    const p = cam[g.cam] ? new THREE.Vector3(...cam[g.cam].pos).sub(CENTER).multiplyScalar(.85).add(CENTER) : CENTER.clone().add(new THREE.Vector3(6, 12, 9));
    return { t: g.ten, orbit: true, pos: p, tgt: CENTER };
  }
  if (g.kieu === 'mat_bang') return { t: g.ten, orbit: true, pos: CENTER.clone().add(new THREE.Vector3(0, 17, 1.2)), tgt: CENTER };
  return cam[g.cam] ? { t: g.ten, c: cam[g.cam] } : null;
}).filter(Boolean);
const WALK_VIEW = VIEWS.find(v => !v.orbit) || VIEWS[0];
$('views').innerHTML = VIEWS.map((v, i) => `<button data-i="${i}">${esc(v.t)}</button>`).join('');
$('views').addEventListener('click', e => { const b = e.target.closest('button'); if (b) goView(VIEWS[+b.dataset.i]); });

let fly = null; // {t, p0, p1, q0, q1 | tg0, tg1}
const walk = { yaw: 0, pitch: 0 };
function dirToYP(d) { walk.yaw = Math.atan2(-d.x, -d.z); walk.pitch = Math.asin(THREE.MathUtils.clamp(d.y, -1, 1)); }
function goView(v) {
  document.querySelectorAll('#views button').forEach(b => b.classList.toggle('on', VIEWS[+b.dataset.i] === v));
  if (v.orbit) {
    S.walk = false; controls.enabled = true;
    const k = Math.max(1, 0.9 / camera.aspect);
    fly = { t: 0, p0: camera.position.clone(), p1: v.pos.clone().sub(v.tgt).multiplyScalar(k).add(v.tgt), g0: controls.target.clone(), g1: v.tgt.clone(), fov0: camera.fov, fov1: 45 };
  } else {
    const wasWalk = S.walk; S.walk = true; controls.enabled = false;
    const p1 = new THREE.Vector3(...v.c.pos); p1.y = 1.55;
    const d = new THREE.Vector3(...v.c.dir); d.y = Math.max(-0.25, d.y); d.normalize();
    const q0 = camera.quaternion.clone();
    dirToYP(d); const e = new THREE.Euler(walk.pitch, walk.yaw, 0, 'YXZ');
    fly = { t: wasWalk ? 0 : 0, p0: camera.position.clone(), p1, q0, q1: new THREE.Quaternion().setFromEuler(e), fov0: camera.fov, fov1: Math.min(72, Math.max(55, v.c.fov)) };
  }
  ui();
}
function flyOrbit(p, dist) {
  const dir = camera.position.clone().sub(controls.target).normalize();
  fly = { t: 0, p0: camera.position.clone(), p1: p.clone().addScaledVector(dir, dist), g0: controls.target.clone(), g1: p.clone(), fov0: camera.fov, fov1: camera.fov };
}
function stepFly(dt) {
  if (!fly) return false;
  fly.t = Math.min(1, fly.t + dt / 1.1); const e = fly.t < .5 ? 4 * fly.t ** 3 : 1 - (-2 * fly.t + 2) ** 3 / 2;
  camera.position.lerpVectors(fly.p0, fly.p1, e);
  camera.fov = THREE.MathUtils.lerp(fly.fov0, fly.fov1, e); camera.updateProjectionMatrix();
  if (fly.g1) { controls.target.lerpVectors(fly.g0, fly.g1, e); camera.lookAt(controls.target); }
  else camera.quaternion.slerpQuaternions(fly.q0, fly.q1, e);
  if (fly.t >= 1) fly = null;
  return true;
}

// ---------------------------------------------------------------- chuột, chạm, phím
const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
const tip = $('tip');
function pick(x, y) {
  ndc.set(x / innerWidth * 2 - 1, -(y / innerHeight) * 2 + 1); ray.setFromCamera(ndc, camera);
  const objs = [root];
  const hits = ray.intersectObjects(objs, true).filter(h => h.object.visible && (h.object.material.colorWrite !== false) && !(h.object.material.transparent && h.object.material.opacity < .3));
  if (!hits.length) return null;
  const h = hits[0];
  for (const hh of hits) {
    if (hh.distance > h.distance + 0.06) break;
    let o = hh.object;
    while (o && o !== root) { if (fixtureOf[o.name]) return { L: fixtureOf[o.name], h }; const d = doors.find(d => d.o === o); if (d) return { door: d, h }; o = o.parent; }
  }
  return { h };
}
let down = null;
const el = renderer.domElement;
el.addEventListener('pointerdown', e => { down = { x: e.clientX, y: e.clientY, t: performance.now(), yaw: walk.yaw, pitch: walk.pitch }; if (S.walk) el.setPointerCapture(e.pointerId); });
el.addEventListener('pointermove', e => {
  if (down && S.walk) {
    walk.yaw = down.yaw + (e.clientX - down.x) * 0.004; walk.pitch = THREE.MathUtils.clamp(down.pitch + (e.clientY - down.y) * 0.004, -1.2, 1.2);
    camera.quaternion.setFromEuler(new THREE.Euler(walk.pitch, walk.yaw, 0, 'YXZ')); fly = null; dirty(2);
  }
  if (e.pointerType === 'mouse' && !down) {
    const p = pick(e.clientX, e.clientY);
    const txt = p?.L ? `${p.L.code} · ${p.L.desc} · ${ROOM[p.L.room].ten} — bấm để ${p.L.lv > 0 ? 'tắt' : 'bật'}` : p?.door ? `Cửa — bấm để ${p.door.open ? 'đóng' : 'mở'}` : '';
    tip.style.display = txt ? 'block' : 'none'; tip.textContent = txt;
    tip.style.left = Math.max(8, Math.min(e.clientX + 14, innerWidth - tip.offsetWidth - 8)) + 'px'; tip.style.top = (e.clientY + 16) + 'px';
    el.style.cursor = txt ? 'pointer' : S.walk ? 'grab' : '';
  }
});
el.addEventListener('pointerup', e => {
  if (!down) return; const moved = Math.hypot(e.clientX - down.x, e.clientY - down.y); const quick = performance.now() - down.t < 450; down = null;
  if (moved > 6 || !quick) return;
  const p = pick(e.clientX, e.clientY); if (!p) return;
  if (p.L) { p.L.lv = p.L.lv > 0 ? 0 : 1; custom(); ui(); return; }
  if (p.door) { p.door.open = !p.door.open; renderer.shadowMap.needsUpdate = true; dirty(60); return; }
  if (S.walk && p.h.face && p.h.face.normal.y > 0.5 && p.h.point.y < 0.3) {
    const to = p.h.point.clone(); to.y = 1.55;
    const d = to.clone().sub(camera.position); d.y = 0; const len = d.length();
    if (len > 0.3) { to.addScaledVector(d.normalize(), -0.4); fly = { t: 0, p0: camera.position.clone(), p1: to, q0: camera.quaternion.clone(), q1: camera.quaternion.clone(), fov0: camera.fov, fov1: camera.fov }; }
  }
});
el.addEventListener('pointerleave', () => { tip.style.display = 'none'; });
el.addEventListener('wheel', e => { if (!S.walk) return; e.preventDefault(); const f = new THREE.Vector3(); camera.getWorldDirection(f); f.y = 0; f.normalize(); camera.position.addScaledVector(f, -e.deltaY * 0.004); dirty(2); }, { passive: false });
controls.addEventListener('change', () => dirty(2));

const keys = new Set();
addEventListener('keydown', e => { if (e.target.closest('input,button')) { if (!/^Arrow/.test(e.key) || e.target.type === 'range') return; } keys.add(e.key.toLowerCase()); if (S.walk && /^arrow/i.test(e.key)) e.preventDefault(); });
addEventListener('keyup', e => keys.delete(e.key.toLowerCase()));
addEventListener('blur', () => keys.clear());
const padK = new Set();
$('pad').addEventListener('pointerdown', e => { const b = e.target.closest('button'); if (b) { padK.add(b.dataset.k); b.setPointerCapture(e.pointerId); } });
$('pad').addEventListener('pointerup', e => { const b = e.target.closest('button'); if (b) padK.delete(b.dataset.k); });
$('pad').addEventListener('pointercancel', () => padK.clear());
function stepWalk(dt) {
  if (!S.walk) return false;
  const f = (keys.has('w') || keys.has('arrowup') || padK.has('f')) - (keys.has('s') || keys.has('arrowdown') || padK.has('b'));
  const r = (keys.has('d') || padK.has('r')) - (keys.has('a') || padK.has('l'));
  const turn = keys.has('arrowright') - keys.has('arrowleft');
  if (!f && !r && !turn) return false;
  if (turn) { walk.yaw -= turn * dt * 1.6; camera.quaternion.setFromEuler(new THREE.Euler(walk.pitch, walk.yaw, 0, 'YXZ')); }
  const sp = (keys.has('shift') ? 4 : 2) * dt;
  const fw = new THREE.Vector3(-Math.sin(walk.yaw), 0, -Math.cos(walk.yaw)), rt = new THREE.Vector3(-fw.z, 0, fw.x);
  camera.position.addScaledVector(fw, f * sp).addScaledVector(rt, r * sp);
  fly = null; return true;
}

addEventListener('resize', () => {
  camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight); composer.setSize(innerWidth, innerHeight); labelR.setSize(innerWidth, innerHeight); dirty(3);
});

// ---------------------------------------------------------------- vòng vẽ
camera.position.copy(VIEWS[0].pos).add(new THREE.Vector3(4, 6, 6)); camera.fov = 45; camera.updateProjectionMatrix();
camera.lookAt(CENTER);
setPreset(0); goView(VIEWS[0]);
const clock = new THREE.Clock();
function frame() {
  const dt = Math.min(0.05, clock.getDelta());
  let busy = stepFly(dt);
  if (!S.walk && controls.enabled) controls.update();
  else if (S.walk && !fly) { /* hướng nhìn giữ nguyên */ }
  busy = stepWalk(dt) || busy;
  busy = applyLights(dt) || busy;
  if (S.walk && !fly) { walk._ = 0; }
  if (fly && S.walk === false) dirty(2);
  if (busy) dirty(2);
  if (dirtyN > 0) { composer.render(); labelR.render(scene, camera); dirtyN--; }
  requestAnimationFrame(frame);
}
window.__app = { scene, camera, renderer, lights, goView, VIEWS, setPreset, S, ui, composer, finish: () => { stepFly(100); applyLights(0); dirty(3); }, render: () => { applyLights(0); composer.render(); labelR.render(scene, camera); } };
frame();
