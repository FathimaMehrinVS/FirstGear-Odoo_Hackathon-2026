import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

/** All vehicle geometry is authored here; no remote models or asset services are required. */
export function createShowroom(host: HTMLDivElement, onUnavailable: () => void) {
  let renderer: THREE.WebGLRenderer;
  try { renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true }); }
  catch { onUnavailable(); return { dispose() {}, replay() {} }; }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.75));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.35;
  host.appendChild(renderer.domElement);
  renderer.domElement.setAttribute('aria-hidden', 'true');
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(36, 1, .1, 100);
  const pmrem = new THREE.PMREMGenerator(renderer);
  const room = new RoomEnvironment();
  const environment = pmrem.fromScene(room, .04);
  scene.environment = environment.texture;
  room.dispose(); pmrem.dispose();
  const materials: THREE.Material[] = [];
  const textures: THREE.Texture[] = [];
  const paint = (color: string, metalness = .45, roughness = .28) => {
    const material = new THREE.MeshStandardMaterial({ color, metalness, roughness });
    materials.push(material); return material;
  };
  const ivory = paint('#ede9e4', .65, .2);
  const orange = paint('#ff781b', .55, .22);
  const dark = paint('#16171c', .3, .36);
  const rubber = paint('#111216', .05, .8);
  const chrome = paint('#b5bdc8', .95, .15);
  const glass = paint('#172737', .8, .12);
  const lamp = (color: string) => {
    const material = new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: 3 });
    materials.push(material); return material;
  };
  const glow = lamp('#ff882c'), headlight = lamp('#d6f5ff'), taillight = lamp('#ff342b');
  function mesh(parent: THREE.Object3D, geometry: THREE.BufferGeometry, material: THREE.Material, x = 0, y = 0, z = 0) {
    const object = new THREE.Mesh(geometry, material);
    object.position.set(x, y, z); object.castShadow = true; object.receiveShadow = true;
    parent.add(object); return object;
  }
  const box = (parent: THREE.Object3D, size: number[], pos: number[], material: THREE.Material, radius = .06) =>
    mesh(parent, new RoundedBoxGeometry(size[0], size[1], size[2], 3, radius), material, ...pos as [number, number, number]);
  function profile(parent: THREE.Object3D, points: number[][], width: number, material: THREE.Material, z = 0) {
    const shape = new THREE.Shape();
    points.forEach(([x, y], i) => i ? shape.lineTo(x, y) : shape.moveTo(x, y));
    shape.closePath();
    const geo = new THREE.ExtrudeGeometry(shape, { depth: width, bevelEnabled: true, bevelSegments: 3, steps: 1, bevelSize: .055, bevelThickness: .055 });
    return mesh(parent, geo, material, 0, 0, z - width / 2);
  }
  function rod(parent: THREE.Object3D, a: number[], b: number[], radius: number, material: THREE.Material) {
    const start = new THREE.Vector3(...a), end = new THREE.Vector3(...b);
    const object = mesh(parent, new THREE.CylinderGeometry(radius, radius, start.distanceTo(end), 12), material);
    object.position.copy(start.clone().add(end).multiplyScalar(.5));
    object.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), end.sub(start).normalize());
  }
  function label(parent: THREE.Object3D, text: string, width: number, height: number, position: number[], rotation = 0, learner = false) {
    const canvas = document.createElement('canvas'); canvas.width = 512; canvas.height = 192;
    const ctx = canvas.getContext('2d'); if (!ctx) return;
    ctx.fillStyle = learner ? '#f4f1ea' : '#14151a'; ctx.fillRect(0, 0, 512, 192);
    ctx.fillStyle = learner ? '#e83d29' : '#ff852b';
    ctx.font = learner ? 'bold 150px sans-serif' : 'italic bold 66px sans-serif';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(text, 256, 100);
    const texture = new THREE.CanvasTexture(canvas); texture.colorSpace = THREE.SRGBColorSpace; textures.push(texture);
    const material = new THREE.MeshBasicMaterial({ map: texture, side: THREE.DoubleSide }); materials.push(material);
    const object = mesh(parent, new THREE.PlaneGeometry(width, height), material, ...position as [number, number, number]);
    object.rotation.y = rotation;
  }
  const carWheels: THREE.Group[] = [], scooterWheels: THREE.Group[] = [];
  function wheel(parent: THREE.Object3D, x: number, y: number, z: number, radius: number, list: THREE.Group[]) {
    const group = new THREE.Group(); group.position.set(x, y, z); parent.add(group); list.push(group);
    mesh(group, new THREE.TorusGeometry(radius * .77, radius * .23, 12, 40), rubber);
    const hub = mesh(group, new THREE.CylinderGeometry(radius * .61, radius * .61, .19, 32), chrome);
    hub.rotation.x = Math.PI / 2;
    for (let i = 0; i < 5; i++) {
      const spoke = box(group, [.045, radius * 1.13, .23], [0, 0, 0], dark, .01);
      spoke.rotation.z = i * Math.PI / 5;
    }
    mesh(group, new THREE.SphereGeometry(radius * .17, 12, 8), orange, 0, 0, z >= 0 ? .13 : -.13);
  }
  const stage = mesh(scene, new THREE.CylinderGeometry(5.2, 5.35, .24, 96), paint('#29262b', .65, .25), 0, -.14, 0);
  stage.scale.z = .77;
  for (const [radius, height] of [[5.12, -.005], [5.28, -.22]]) {
    const ring = mesh(scene, new THREE.TorusGeometry(radius, .022, 8, 128), glow, 0, height, 0);
    ring.rotation.x = Math.PI / 2; ring.scale.y = .77;
  }
  const ground = mesh(scene, new THREE.PlaneGeometry(100, 100), paint('#17161c', .5, .34), 0, -.28, 0);
  ground.rotation.x = -Math.PI / 2;
  const car = new THREE.Group(); scene.add(car);
  // Sedan silhouette: hood, sloping windscreen, cabin and short rear deck.
  profile(car, [[-2.15,.53],[-2.22,.82],[-1.8,1.02],[-.85,1.09],[.88,1.1],[1.94,.96],[2.08,.7],[1.96,.5]], 1.62, ivory);
  profile(car, [[-.99,1.06],[-.42,1.77],[.7,1.77],[1.38,1.08]], 1.35, ivory);
  profile(car, [[-.81,1.14],[-.34,1.66],[.12,1.66],[.12,1.14]], .015, glass, .733);
  profile(car, [[.22,1.14],[.22,1.66],[.65,1.66],[1.17,1.14]], .015, glass, .733);
  profile(car, [[-.81,1.14],[-.34,1.66],[.12,1.66],[.12,1.14]], .015, glass, -.733);
  profile(car, [[.22,1.14],[.22,1.66],[.65,1.66],[1.17,1.14]], .015, glass, -.733);
  const windscreen = box(car, [.04, .76, 1.23], [-.70,1.42,0], glass, .015); windscreen.rotation.z = -.67;
  const rearGlass = box(car, [.035,.72,1.23], [1.02,1.42,0], glass, .015); rearGlass.rotation.z = .82;
  box(car, [.11,.23,1.12], [-2.2,.66,0], dark);
  box(car, [3.4,.07,1.72], [0,.48,0], dark, .025);
  box(car, [.08,.035,1.42], [-2.25,.51,0], orange, .01);
  for (const side of [-1, 1]) {
    wheel(car,-1.36,.47,side*.85,.46,carWheels); wheel(car,1.35,.47,side*.85,.46,carWheels);
    box(car,[.12,.07,.48],[-2.14,.9,side*.53],headlight,.02);
    box(car,[.08,.09,.42],[2.07,.86,side*.56],taillight,.02);
    box(car,[.28,.13,.18],[-.63,1.22,side*.87],ivory);
    box(car,[.19,.035,.025],[.01,1.01,side*.88],chrome,.01);
    box(car,[.19,.035,.025],[.92,1.01,side*.88],chrome,.01);
    box(car,[2.2,.035,.025],[.05,.63,side*.88],orange,.01);
  }
  label(car,'FirstGear',1.02,.3,[.25,.85,.89]);
  label(car,'FIRSTGEAR',.7,.19,[-2.27,.7,0],-Math.PI/2);
  box(car,[.48,.32,.16],[.08,1.99,0],ivory,.02);
  label(car,'L',.24,.27,[.08,2,.09],0,true);
  const scooter = new THREE.Group(); scene.add(scooter);
  wheel(scooter,-.74,.32,0,.31,scooterWheels); wheel(scooter,.72,.32,0,.31,scooterWheels);
  box(scooter,[1.25,.12,.47],[0,.4,0],dark);
  profile(scooter, [[.05,.48],[.13,.92],[.8,1.02],[1,.76],[.88,.47]], .54, orange);
  box(scooter,[.89,.16,.59],[.44,1.06,0],rubber);
  profile(scooter, [[-.86,.48],[-.94,1.27],[-.71,1.49],[-.5,1.37],[-.45,.64]], .46, orange);
  rod(scooter,[-.73,.34,0],[-.72,1.49,0],.04,chrome);
  box(scooter,[.35,.24,.68],[-.73,1.49,0],orange);
  box(scooter,[.05,.13,.38],[-.93,1.5,0],headlight,.04);
  rod(scooter,[-.71,1.5,-.53],[-.71,1.5,.53],.035,dark);
  for (const side of [-1,1]) {
    rod(scooter,[-.72,1.5,side*.4],[-.68,1.85,side*.5],.017,chrome);
    const mirror = mesh(scooter,new THREE.SphereGeometry(.12,16,12),dark,-.68,1.86,side*.51); mirror.scale.set(1,.65,.4);
  }
  label(scooter,'L',.21,.25,[-.96,1.12,0],-Math.PI/2,true);
  label(scooter,'FirstGear',.53,.18,[.43,.81,.33]);
  // Architectural showroom ribs and illuminated canopy behind the vehicles.
  for (let i = 0; i < 7; i++) {
    const x = -6 + i * 2;
    box(scene,[.07,5,.09],[x,2.2,-5],chrome,.01);
    box(scene,[1.9,4.8,.04],[x+.95,2.2,-5.08],glass,.01);
  }
  for (const y of [4.5,4.68]) {
    const canopy = mesh(scene,new THREE.TorusGeometry(7,.025,8,96,Math.PI),glow,0,y,-3);
    canopy.rotation.x = Math.PI/2;
  }
  label(scene,'FirstGear',3.1,1.15,[2.3,2.6,-4.9]);
  scene.add(new THREE.HemisphereLight('#e6eeff','#986343',3));
  const key = new THREE.DirectionalLight('#fff0de',5); key.position.set(-4,8,5); key.castShadow=true;
  key.shadow.mapSize.set(1024,1024); key.shadow.camera.left=-8; key.shadow.camera.right=8; key.shadow.camera.top=8; key.shadow.camera.bottom=-8; key.shadow.normalBias=.04; scene.add(key);
  const rim = new THREE.DirectionalLight('#ff8a32',4); rim.position.set(4,3,-4); scene.add(rim);
  const fill = new THREE.DirectionalLight('#c9e3ff',2); fill.position.set(-5,2,4); scene.add(fill);
  const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
  let start = performance.now(), frame = 0, visible = true, disposed = false;
  let pointerX = 0, pointerY = 0;
  function resize() {
    const width = host.clientWidth, height = Math.max(host.clientHeight,1);
    renderer.setSize(width,height); camera.aspect=width/height; camera.updateProjectionMatrix();
  }
  const observer = new ResizeObserver(resize); observer.observe(host); resize();
  const intersection = new IntersectionObserver(([entry]) => { visible=entry.isIntersecting; schedule(); }); intersection.observe(host);
  const ease = (value: number) => 1-Math.pow(1-THREE.MathUtils.clamp(value,0,1),3);
  function draw(now: number) {
    frame=0; if(disposed) return;
    const t=motion.matches ? 8 : (now-start)/1000;
    const carProgress=ease((t-.15)/2.6), scooterProgress=ease((t-.8)/2.5);
    car.position.set(-.9+(1-carProgress)*10,0,-.3); car.rotation.y=-.13;
    scooter.position.set(2.3+(1-scooterProgress)*9,0,1.4); scooter.rotation.y=-.35;
    carWheels.forEach(wheel => { wheel.rotation.z=-(1-carProgress)*20; });
    scooterWheels.forEach(wheel => { wheel.rotation.z=-(1-scooterProgress)*28; });
    const distance=camera.aspect<1 ? 1.4 : 1;
    camera.position.set((-7.5+pointerX*.45)*distance,(4.1+pointerY*.2)*distance,10.5*distance);
    camera.lookAt(0,1,0); renderer.render(scene,camera);
    if(visible && !document.hidden && !motion.matches && t<4) schedule();
  }
  function schedule() { if(!disposed && !frame && visible && !document.hidden) frame=requestAnimationFrame(draw); }
  function move(event: PointerEvent) {
    if(motion.matches || event.pointerType==='touch') return;
    const bounds=host.getBoundingClientRect(); pointerX=(event.clientX-bounds.left)/bounds.width-.5; pointerY=(event.clientY-bounds.top)/bounds.height-.5; schedule();
  }
  function resetPointer() { pointerX=0; pointerY=0; schedule(); }
  function contextLost(event: Event) { event.preventDefault(); onUnavailable(); if(frame) cancelAnimationFrame(frame); }
  const handleResize=() => { resize(); schedule(); };
  observer.disconnect(); observer.observe(host);
  window.addEventListener('resize',handleResize);
  host.addEventListener('pointermove',move); host.addEventListener('pointerleave',resetPointer);
  renderer.domElement.addEventListener('webglcontextlost',contextLost);
  document.addEventListener('visibilitychange',schedule); motion.addEventListener('change',schedule);
  schedule();
  return {
    replay() { start=performance.now(); schedule(); },
    dispose() {
      disposed=true; cancelAnimationFrame(frame); observer.disconnect(); intersection.disconnect();
      window.removeEventListener('resize',handleResize); host.removeEventListener('pointermove',move); host.removeEventListener('pointerleave',resetPointer);
      document.removeEventListener('visibilitychange',schedule); motion.removeEventListener('change',schedule);
      renderer.domElement.removeEventListener('webglcontextlost',contextLost);
      scene.traverse(object => { if(object instanceof THREE.Mesh) object.geometry.dispose(); });
      materials.forEach(material=>material.dispose()); textures.forEach(texture=>texture.dispose()); environment.dispose(); renderer.dispose(); renderer.domElement.remove();
    },
  };
}
