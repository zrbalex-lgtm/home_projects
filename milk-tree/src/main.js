import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import data from './data.json';

const $ = s => document.querySelector(s);
const canvas = $('#view');
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
const small = Math.min(innerWidth, innerHeight) < 640;
const byId = Object.fromEntries(data.products.map(p => [p.id, p]));
const colorOf = p => (p.fam ? data.families[p.fam].color : '#3F78B5');
const TARGET = new THREE.Vector3(0, 8.3, 0);

const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, small ? 1.75 : 2));
renderer.toneMapping = THREE.NeutralToneMapping;
renderer.toneMappingExposure = 1.12;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.shadowMap.autoUpdate = false;

const scene = new THREE.Scene();
scene.fog = new THREE.Fog('#d3dcc0', 62, 190);
const camera = new THREE.PerspectiveCamera(34, 1, 0.5, 400);
const controls = new OrbitControls(camera, canvas);
Object.assign(controls, { enableDamping: true, dampingFactor: 0.06, minDistance: 6, maxDistance: 135, minPolarAngle: 0.35, maxPolarAngle: 1.62, zoomToCursor: true, autoRotate: !still, autoRotateSpeed: 0.45, rotateSpeed: 0.7 });

const sun = new THREE.DirectionalLight('#ffe9c6', 2.7);
sun.position.set(-15, 44, 25);
sun.target.position.copy(TARGET);
sun.castShadow = true;
sun.shadow.mapSize.setScalar(small ? 2048 : 4096);
Object.assign(sun.shadow.camera, { left: -19, right: 19, top: 19, bottom: -19, near: 5, far: 100 });
sun.shadow.bias = -0.0006;
sun.shadow.normalBias = 0.04;
const rim = new THREE.DirectionalLight('#a9d3ff', 0.9);
rim.position.set(20, 14, -26);
scene.add(sun, sun.target, rim, new THREE.HemisphereLight('#eaf4ff', '#a89a78', 1.35));

/* ---------- shader additions: procedural grain, dimming, wind ---------- */
const time = { value: 0 };
const NOISE = `
float h31(vec3 p){p=fract(p*.1031);p+=dot(p,p.zyx+31.32);return fract((p.x+p.y)*p.z);}
float vn(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
 return mix(mix(mix(h31(i),h31(i+vec3(1,0,0)),f.x),mix(h31(i+vec3(0,1,0)),h31(i+vec3(1,1,0)),f.x),f.y),
  mix(mix(h31(i+vec3(0,0,1)),h31(i+vec3(1,0,1)),f.x),mix(h31(i+vec3(0,1,1)),h31(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fbm(vec3 p){return vn(p)*.5+vn(p*2.03)*.28+vn(p*4.1)*.15+vn(p*8.3)*.07;}`;

function dress(material, dim, { noise, wind } = {}) {
  const m = material.clone();
  const u = { uDim: dim, uTime: time };
  if (noise) Object.assign(u, { uScale: { value: noise.nscale }, uBump: { value: noise.nbump }, uCol2: { value: new THREE.Color(noise.col2) } });
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u);
    s.vertexShader = s.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vW;uniform float uTime;')
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        vW=(modelMatrix*vec4(position,1.)).xyz;`)
      .replace('#include <project_vertex>', `${wind ? `
        vec3 sway=vec3(sin(uTime*1.7+vW.x*2.1+vW.y*3.),sin(uTime*2.3+vW.z*2.7),cos(uTime*1.4+vW.y*2.3))*.035;
        vec4 mvPosition=viewMatrix*vec4(vW+sway,1.);gl_Position=projectionMatrix*mvPosition;` : '#include <project_vertex>'}`);
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', `#include <common>\nvarying vec3 vW;uniform float uDim;${noise ? 'uniform float uScale,uBump;uniform vec3 uCol2;' + NOISE : ''}`)
      .replace('#include <color_fragment>', `#include <color_fragment>
        ${noise ? 'float gr=fbm(vW*uScale);diffuseColor.rgb=mix(uCol2,diffuseColor.rgb,smoothstep(.26,.6,gr));' : ''}
        ${wind ? 'diffuseColor.rgb*=.65+.7*h1(floor(vW.xz*3.)+floor(vW.y*3.));' : ''}`)
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
        ${noise ? `vec3 sx=dFdx(-vViewPosition),sy=dFdy(-vViewPosition),r1=cross(sy,normal),r2=cross(normal,sx);
        float det=dot(sx,r1),hh=gr*uBump*.38/uScale;vec3 gg=sign(det)*(dFdx(hh)*r1+dFdy(hh)*r2);
        normal=normalize(abs(det)*normal-gg);` : ''}`)
      .replace('#include <opaque_fragment>', `float lum=dot(outgoingLight,vec3(.3,.55,.15));
        outgoingLight=mix(outgoingLight,vec3(.17,.23,.22)+lum*.16,uDim);
        #include <opaque_fragment>`);
    if (wind) s.fragmentShader = s.fragmentShader.replace('varying vec3 vW;', 'varying vec3 vW;float h1(vec2 p){return fract(sin(dot(p,vec2(12.9,78.2)))*43758.5);}');
  };
  m.customProgramCacheKey = () => `milk-${!!noise}-${!!wind}`;
  return m;
}

/* ---------- surroundings ---------- */
const texLoader = new THREE.TextureLoader();
const billboards = [];
async function surroundings() {
  const [pano, trees] = await Promise.all([texLoader.loadAsync('assets/forest.jpg'), texLoader.loadAsync('assets/trees.webp')]);
  pano.mapping = THREE.EquirectangularReflectionMapping;
  pano.colorSpace = trees.colorSpace = THREE.SRGBColorSpace;
  scene.background = pano;
  const pm = new THREE.PMREMGenerator(renderer);
  scene.environment = pm.fromEquirectangular(pano).texture;
  scene.environmentIntensity = 1.1;
  scene.backgroundIntensity = 1.15;

  // Deterministic scatter, so the forest is the same on every visit
  let seed = 11;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  for (let i = 0; i < 46; i++) {
    const geo = new THREE.PlaneGeometry(1, 1).translate(0, 0.455, 0);
    const k = Math.floor(rnd() * 4), flip = rnd() < 0.5;
    const uv = geo.attributes.uv;
    for (let j = 0; j < 4; j++) uv.setX(j, (k + (flip ? 1 - uv.getX(j) : uv.getX(j))) / 4);
    const mat = new THREE.MeshBasicMaterial({ map: trees, transparent: true, depthWrite: false, opacity: 0 });
    const t = new THREE.Mesh(geo, mat);
    const a = ((i + rnd() * 0.9) / 46) * Math.PI * 2, r = 30 + rnd() * 44;
    t.position.set(Math.cos(a) * r, -1.6, Math.sin(a) * r);
    t.scale.setScalar(15 + rnd() * 11);
    billboards.push(t);
    scene.add(t);
  }

  // Ground dissolves into the panorama at its rim
  const groundMat = new THREE.MeshStandardMaterial({ color: '#6b8a48', roughness: 1, transparent: true });
  groundMat.onBeforeCompile = s => {
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vW;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvW=(modelMatrix*vec4(position,1.)).xyz;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 vW;${NOISE}`)
      .replace('#include <color_fragment>', `float g=fbm(vW*.5);diffuseColor.rgb*=.62+.75*g;diffuseColor.a*=1.-smoothstep(45.,110.,length(vW.xz));`);
  };
  const ground = new THREE.Mesh(new THREE.CircleGeometry(112, 64).rotateX(-Math.PI / 2), groundMat);
  ground.position.y = -1.62;
  ground.receiveShadow = true;
  ground.renderOrder = -1;
  scene.add(ground);

  const n = small ? 14000 : 34000;
  const blade = new THREE.BufferGeometry();
  blade.setAttribute('position', new THREE.Float32BufferAttribute([-0.03, 0, 0, 0.03, 0, 0, 0.05, 1, 0.1], 3));
  blade.setAttribute('normal', new THREE.Float32BufferAttribute([0, 1, 0, 0, 1, 0, 0, 1, 0], 3));
  const grass = new THREE.InstancedMesh(blade, new THREE.MeshStandardMaterial({ color: '#ffffff', roughness: 0.9, side: THREE.DoubleSide }), n);
  const o = new THREE.Object3D(), c = new THREE.Color();
  for (let i = 0; i < n; i++) {
    const a = rnd() * 6.2832, r = 24 * Math.pow(rnd(), 0.75);
    o.position.set(Math.cos(a) * r, -1.64, Math.sin(a) * r);
    o.rotation.set((rnd() - 0.5) * 0.5, rnd() * 6.28, (rnd() - 0.5) * 0.5);
    o.scale.set(1, (0.2 + rnd() * 0.36) * (1 - 0.7 * (r / 24) ** 3), 1);
    o.updateMatrix();
    grass.setMatrixAt(i, o.matrix);
    grass.setColorAt(i, c.setHSL(0.24 + rnd() * 0.05, 0.4, 0.24 + rnd() * 0.14));
  }
  grass.receiveShadow = true;
  scene.add(grass);
}

/* ---------- the tree ---------- */
const groups = {}; // key -> { dim uniform, goal }
const pickable = [];
const groupFor = key => (groups[key] ??= { dim: { value: 0 }, goal: 0 });
async function tree() {
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  const { scene: root } = await loader.loadAsync('assets/tree.glb');
  scene.add(root);
  const glass = new THREE.MeshStandardMaterial({ color: '#f2fbff', roughness: 0.06, metalness: 0, transparent: true, opacity: 0.2, depthWrite: false, envMapIntensity: 1.6 });
  root.traverse(o => {
    if (!o.isMesh) return;
    let key = o;
    while (key && !key.name.includes('|')) key = key.parent;
    const name = key.name.split('|');
    const isGlass = o.material.name === 'glass', isLeaf = o.material.name === 'leaf';
    const g = groupFor(name[0] === 'e' ? name.join('|') : name[0] === 'l' ? `l|${name[1]}|${name[2]}` : `p|${name[1]}`);
    const extra = o.material.userData;
    o.material = dress(isGlass ? glass : o.material, g.dim, { noise: extra.nscale ? extra : null, wind: isLeaf });
    if (isLeaf) o.material.side = THREE.DoubleSide;
    o.castShadow = !isGlass;
    o.receiveShadow = !isGlass;
    if (name[0] === 'p') { o.userData.id = name[1]; pickable.push(o); }
  });
}

/* ---------- lineage ---------- */
const parentsOf = {};
data.edges.forEach(([a, b]) => (parentsOf[b] ??= []).push(a));
let selected = null, family = null;

function applyFocus() {
  const nodes = new Set(), edges = new Set();
  if (selected) {
    const walk = k => { if (nodes.has(k)) return; nodes.add(k); (parentsOf[k] || []).forEach(p => { edges.add(`${p}|${k}`); walk(p); }); };
    walk(selected);
  }
  for (const [key, g] of Object.entries(groups)) {
    const [type, a, b, f] = key.split('|');
    let lit = true;
    if (selected) lit = type === 'p' ? nodes.has(a) : edges.has(`${a}|${b}`);
    else if (family) lit = type === 'p' ? a === 'milk' || byId[a].fam === family : type === 'e' ? f === family : familyOfEdge(a, b) === family;
    g.goal = lit ? 0 : 1;
  }
  for (const l of labels) {
    l.lit = selected ? nodes.has(l.p.id) : family ? l.p.id === 'milk' || l.p.fam === family : true;
    l.el.classList.toggle('on', l.p.id === selected);
  }
  document.querySelectorAll('#families button').forEach(b => b.setAttribute('aria-pressed', b.dataset.f === family));
  dirty = true;
}
const familyOfEdge = (a, b) => Object.keys(groups).find(k => k.startsWith(`e|${a}|${b}|`))?.split('|')[3];

function chips(box, ids) {
  box.hidden = !ids.length;
  box.lastElementChild.replaceChildren(...ids.map(id => {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = byId[id].name;
    b.style.setProperty('--c', colorOf(byId[id]));
    b.onclick = () => select(id);
    return b;
  }));
}
function select(id) {
  selected = id;
  family = null;
  const card = $('#card');
  card.hidden = !id;
  document.body.classList.toggle('open', !!id);
  if (id) {
    const p = byId[id];
    card.style.setProperty('--c', colorOf(p));
    card.querySelector('h2').textContent = p.name;
    card.querySelector('.sub').textContent = p.sub;
    card.querySelector('.info').textContent = p.info;
    chips($('#from'), p.parents);
    chips($('#to'), p.children);
    touched();
  }
  fitCard();
  applyFocus();
}

/* ---------- labels ---------- */
let dirty = true;
const labels = data.products.map(p => {
  const el = document.createElement('button');
  el.type = 'button';
  el.textContent = p.name;
  el.style.setProperty('--c', colorOf(p));
  if (p.id === 'milk') el.className = 'root';
  el.onclick = () => select(selected === p.id ? null : p.id);
  $('#labels').append(el);
  return { p, el, lit: true, at: new THREE.Vector3(...p.at).add(new THREE.Vector3(0, -0.42, 0)), v: new THREE.Vector3(), w: 0, h: 0 };
});
let frame = 0;
function layoutLabels() {
  const W = innerWidth, H = innerHeight, ref = camera.position.distanceTo(controls.target);
  const pxPerUnit = H / (2 * Math.tan((camera.fov * Math.PI) / 360));
  for (const l of labels) {
    if (!l.w) { l.w = l.el.offsetWidth; l.h = l.el.offsetHeight; }
    l.v.copy(l.at).applyMatrix4(camera.matrixWorldInverse);
    l.depth = -l.v.z;
    l.v.applyMatrix4(camera.projectionMatrix);
    l.s = Math.min(1.35, Math.max(small ? 0.62 : 0.68, ((pxPerUnit / l.depth) * 2.5) / 118));
    l.x = (l.v.x * 0.5 + 0.5) * W;
    l.y = (0.5 - l.v.y * 0.5) * H;
    l.el.style.transform = `translate(${(l.x - l.w / 2).toFixed(1)}px,${l.y.toFixed(1)}px) scale(${l.s.toFixed(3)})`;
  }
  if (frame++ % 5 && !dirty) return;
  dirty = false;
  // Nearer labels win; those they cover fade out
  const placed = [];
  const order = [...labels].sort((a, b) => (b.p.id === selected) - (a.p.id === selected) || b.lit - a.lit || a.depth - b.depth);
  order.forEach((l, i) => {
    const hw = (l.w * l.s) / 2, h = l.h * l.s;
    const hidden = l.depth < 1 || placed.some(q => Math.abs(q.x - l.x) < q.hw + hw && l.y < q.y + q.h && q.y < l.y + h);
    if (!hidden) placed.push({ x: l.x, y: l.y, hw, h });
    const far = THREE.MathUtils.clamp((l.depth - ref - 1) / 11, 0, 1);
    const o = hidden ? 0 : l.lit ? 1 - far * 0.5 : 0.18;
    l.el.style.opacity = o;
    l.el.style.pointerEvents = o > 0.1 ? 'auto' : 'none';
    l.el.style.zIndex = 100 - i;
  });
}

/* ---------- controls ---------- */
function homeDistance() {
  const t = Math.tan((camera.fov * Math.PI) / 360);
  return Math.min(130, Math.max(11.1 / t, (camera.aspect < 1 ? 14.8 : 13.2) / (t * camera.aspect)) + 2);
}
let flight = null;
function home(instant) {
  const d = homeDistance(), p = new THREE.Vector3(0, 0.15, 1).normalize().multiplyScalar(d).add(TARGET);
  if (instant || still) { camera.position.copy(p); controls.target.copy(TARGET); }
  else flight = { t: 0, p0: camera.position.clone(), g0: controls.target.clone(), p1: p };
}
const say = text => { $('#hint').textContent = text || ''; $('#hint').style.opacity = text ? 1 : 0; };
function touched() {
  controls.autoRotate = false;
  if (!family) $('#hint').style.opacity = 0;
  $('#reset').hidden = false;
}
$('#reset').onclick = () => { select(null); home(); $('#reset').hidden = true; };
$('#close').onclick = () => select(null);
addEventListener('keydown', e => e.key === 'Escape' && select(null));
controls.addEventListener('start', () => { flight = null; touched(); });

for (const [k, f] of Object.entries(data.families)) {
  const b = document.createElement('button');
  const short = f.name.split(':')[0];
  b.type = 'button';
  b.dataset.f = k;
  b.style.setProperty('--c', f.color);
  b.append(document.createElement('i'), short);
  b.onclick = () => { const next = family === k ? null : k; select(null); family = next; applyFocus(); say(next && (f.name.includes(':') ? f.name : `${f.name}: сепаратор забрал жир, белок остался`)); };
  $('#families').append(b);
}

const ray = new THREE.Raycaster(), ptr = new THREE.Vector2();
const hit = e => {
  ptr.set((e.clientX / innerWidth) * 2 - 1, 1 - (e.clientY / innerHeight) * 2);
  ray.setFromCamera(ptr, camera);
  return ray.intersectObjects(pickable, false)[0]?.object.userData.id ?? null;
};
let down = null;
canvas.addEventListener('pointerdown', e => { down = [e.clientX, e.clientY]; canvas.classList.add('drag'); });
addEventListener('pointerup', e => {
  canvas.classList.remove('drag');
  if (down && e.target === canvas && Math.hypot(e.clientX - down[0], e.clientY - down[1]) < 6) select(hit(e));
  down = null;
});
let moveAt = 0;
canvas.addEventListener('pointermove', e => {
  if (down || e.pointerType !== 'mouse' || performance.now() - moveAt < 60) return;
  moveAt = performance.now();
  canvas.classList.toggle('hit', !!hit(e));
});

// On phones the open card covers the bottom, so the picture moves up
function fitCard() {
  const shift = innerWidth <= 640 && selected ? innerHeight * 0.2 : 0;
  camera.setViewOffset(innerWidth, innerHeight, 0, shift, innerWidth, innerHeight);
}
function resize() {
  renderer.setSize(innerWidth, innerHeight, false);
  camera.aspect = innerWidth / innerHeight;
  fitCard();
  if ($('#reset').hidden) home(true);
  dirty = true;
}
addEventListener('resize', resize);

/* ---------- loop ---------- */
const look = new THREE.Vector3();
function render(dt) {
  time.value += still ? 0 : dt;
  if (flight) {
    flight.t = Math.min(1, flight.t + dt / 1.1);
    const k = 1 - (1 - flight.t) ** 3;
    camera.position.lerpVectors(flight.p0, flight.p1, k);
    controls.target.lerpVectors(flight.g0, TARGET, k);
    if (flight.t === 1) flight = null;
  }
  // Keep the pivot near the tree even after zooming to the cursor
  controls.target.clamp(new THREE.Vector3(-13, 0, -9), new THREE.Vector3(13, 18, 9));
  controls.update(dt);
  if (camera.position.y < 0) camera.position.y = 0;
  camera.updateMatrixWorld();
  const dist = camera.position.distanceTo(TARGET);
  scene.fog.near = dist + 14;
  scene.fog.far = dist + 150;
  for (const g of Object.values(groups)) g.dim.value += (g.goal * 0.86 - g.dim.value) * Math.min(1, dt * 7);
  look.copy(camera.position).setY(0).normalize();
  for (const b of billboards) {
    // Only trees on the far side are shown, so nothing blocks the view
    b.material.opacity = THREE.MathUtils.smoothstep(-b.position.dot(look), 4, 22);
    b.visible = b.material.opacity > 0.01;
    b.rotation.y = Math.atan2(camera.position.x - b.position.x, camera.position.z - b.position.z);
  }
  renderer.render(scene, camera);
  layoutLabels();
}
let last = 0;
function loop(now) {
  const dt = Math.min(0.05, (now - last) / 1000);
  last = now;
  render(dt);
}

if (matchMedia('(pointer: coarse)').matches) $('#hint').textContent = 'Крутите пальцем, приближайте двумя, нажимайте на продукты';
resize();
Promise.all([surroundings(), tree()]).then(() => {
  renderer.shadowMap.needsUpdate = true;
  applyFocus();
  render(0);
  $('#load').classList.add('done');
  if (new URLSearchParams(location.search).has('still')) window.milk = { camera, controls, render, select, renderer, TARGET };
  else renderer.setAnimationLoop(loop);
}).catch(err => {
  console.error(err);
  $('#load span').textContent = 'Не получилось загрузить дерево. Обновите страницу.';
});
