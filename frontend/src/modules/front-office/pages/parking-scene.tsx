import { useEffect, useRef, useState, type PointerEvent } from 'react';
import * as THREE from 'three';
import { createCar } from './road-rush-vehicle';
import { advanceParking, BAY, CONES, hasContact, isParked, START, type ParkingTelemetry } from './parking-physics';

type Props = { onUpdate: (value: ParkingTelemetry) => void; onComplete: (value: ParkingTelemetry) => void };

export function ParkingScene({ onUpdate, onComplete }: Props) {
  const hostRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const keys = useRef(new Set<string>());
  const callbacks = useRef({ onUpdate, onComplete });
  callbacks.current = { onUpdate, onComplete };
  const [unavailable, setUnavailable] = useState(false);
  const [focused, setFocused] = useState(true);

  useEffect(() => {
    const canvas = canvasRef.current, host = hostRef.current;
    if (!canvas || !host) return;
    let renderer: THREE.WebGLRenderer;
    try { renderer = new THREE.WebGLRenderer({ canvas, antialias: true }); }
    catch { setUnavailable(true); return; }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.6));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    const scene = new THREE.Scene();
    scene.background = new THREE.Color('#29232d');
    scene.add(new THREE.HemisphereLight(0xffe4c4, 0x303847, 2.8));
    const light = new THREE.DirectionalLight(0xffbd85, 3);
    light.position.set(-10, 20, 10); scene.add(light);
    const camera = new THREE.OrthographicCamera(-20, 20, 20, -20, 0.1, 120);
    camera.position.set(0, 30, 23); camera.lookAt(0, 0, -3);
    const asphalt = new THREE.MeshStandardMaterial({ color: 0x35343b, roughness: 1 });
    const floor = new THREE.Mesh(new THREE.BoxGeometry(24, 0.2, 30), asphalt);
    floor.position.set(0, -0.15, -3); scene.add(floor);
    const lineMaterial = new THREE.MeshBasicMaterial({ color: 0xffb061 });
    const curbMaterial = new THREE.MeshStandardMaterial({ color: 0x958b87 });
    const box = (w: number, h: number, d: number, x: number, y: number, z: number, material: THREE.Material) => {
      const mesh = new THREE.Mesh(new THREE.BoxGeometry(w,h,d), material);
      mesh.position.set(x,y,z); scene.add(mesh); return mesh;
    };
    for (const x of [-12.15,12.15]) box(.3,.4,30.6,x,.1,-3,curbMaterial);
    for (const z of [-18.15,12.15]) box(24.6,.4,.3,0,.1,z,curbMaterial);
    for (const x of [-BAY.halfWidth,BAY.halfWidth]) box(.1,.025,BAY.halfDepth*2,x,.025,BAY.z,lineMaterial);
    for (const z of [BAY.z-BAY.halfDepth,BAY.z+BAY.halfDepth]) box(BAY.halfWidth*2,.025,.1,0,.025,z,lineMaterial);
    const bayFloor = new THREE.Mesh(new THREE.PlaneGeometry(3.5,6.4), new THREE.MeshBasicMaterial({ color: 0xff9140, transparent: true, opacity: .09 }));
    bayFloor.rotation.x = -Math.PI/2; bayFloor.position.set(0,.012,BAY.z); scene.add(bayFloor);
    const labelCanvas = document.createElement('canvas'); labelCanvas.width = labelCanvas.height = 128;
    const ctx = labelCanvas.getContext('2d');
    if (ctx) { ctx.fillStyle = '#ffca89'; ctx.font = 'bold 100px sans-serif'; ctx.textAlign = 'center'; ctx.fillText('P',64,100); }
    const label = new THREE.Mesh(new THREE.PlaneGeometry(1.7,1.7), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(labelCanvas), transparent: true }));
    label.rotation.x = -Math.PI/2; label.position.set(0,.04,BAY.z); scene.add(label);
    const orange = new THREE.MeshStandardMaterial({ color: 0xff7227 });
    const white = new THREE.MeshStandardMaterial({ color: 0xfff0d8 });
    for (const [x,z] of CONES) {
      box(.6,.08,.6,x,.04,z,orange);
      const cone = new THREE.Mesh(new THREE.ConeGeometry(.3,.8,12),orange);
      cone.position.set(x,.46,z); scene.add(cone);
      const band = new THREE.Mesh(new THREE.CylinderGeometry(.13,.18,.15,12),white);
      band.position.set(x,.49,z); scene.add(band);
    }
    const car = createCar('Car'); car.position.set(START.x,0,START.z); scene.add(car);
    let pose = { ...START }, held = 0, collisions = 0, elapsed = 0, contact = false, done = false;
    let impactX = START.x, impactZ = START.z;
    let previous = performance.now(), lastReport = 0, frame = 0;
    const telemetry = (): ParkingTelemetry => ({ x: pose.x, z: pose.z, heading: pose.heading,
      speed_kmh: Math.abs(pose.speed)*3.6, held_seconds: held, collisions, elapsed_seconds: elapsed });
    const resize = new ResizeObserver(() => {
      const width = host.clientWidth, height = host.clientHeight;
      if (!width || !height) return;
      const aspect = width/height, span = Math.max(19,15/aspect);
      camera.left = -span*aspect; camera.right = span*aspect; camera.top = span; camera.bottom = -span;
      camera.updateProjectionMatrix(); renderer.setSize(width,height,false);
    });
    resize.observe(host);
    const active = () => host.contains(document.activeElement) && document.hasFocus() && !document.hidden;
    const supported = new Set(['KeyW','KeyS','KeyA','KeyD','ArrowUp','ArrowDown','ArrowLeft','ArrowRight','Space']);
    const keyDown = (event: KeyboardEvent) => {
      if (!active() || !supported.has(event.code)) return;
      event.preventDefault(); keys.current.add(event.code);
    };
    const keyUp = (event: KeyboardEvent) => { keys.current.delete(event.code); };
    const clear = () => { keys.current.clear(); };
    const lostContext = (event: Event) => { event.preventDefault(); done = true; clear(); setUnavailable(true); };
    canvas.addEventListener('webglcontextlost', lostContext);
    window.addEventListener('keydown',keyDown); window.addEventListener('keyup',keyUp);
    window.addEventListener('blur',clear); document.addEventListener('visibilitychange',clear);
    host.focus({ preventScroll: true });
    const tick = (now: number) => {
      const dt = Math.min((now-previous)/1000,.04); previous = now;
      if (!done && active()) {
        elapsed += dt;
        const pressed = keys.current;
        const candidate = advanceParking(pose, {
          forward: pressed.has('KeyW') || pressed.has('ArrowUp'), reverse: pressed.has('KeyS') || pressed.has('ArrowDown'),
          brake: pressed.has('Space'), steer: Number(pressed.has('KeyD') || pressed.has('ArrowRight')) - Number(pressed.has('KeyA') || pressed.has('ArrowLeft')),
        },dt);
        const touching = hasContact(candidate);
        if (touching) {
          if (!contact) { collisions += 1; impactX = pose.x; impactZ = pose.z; }
          contact = true;
          pose.speed = 0; held = 0;
        } else {
          pose = candidate;
          if (Math.hypot(pose.x-impactX,pose.z-impactZ) > 0.4) contact = false;
        }
        held = isParked(pose) && !touching ? Math.min(2.1,held+dt) : 0;
        car.position.set(pose.x,0,pose.z); car.rotation.y = pose.heading;
        lineMaterial.color.set(held > 0 ? 0x6de2ae : 0xffb061);
        if (now-lastReport > 100) { callbacks.current.onUpdate(telemetry()); lastReport = now; }
        if (held >= 2) { done = true; clear(); callbacks.current.onComplete(telemetry()); }
      }
      renderer.render(scene,camera); frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(frame); resize.disconnect(); clear();
      canvas.removeEventListener('webglcontextlost',lostContext);
      window.removeEventListener('keydown',keyDown); window.removeEventListener('keyup',keyUp);
      window.removeEventListener('blur',clear); document.removeEventListener('visibilitychange',clear);
      const geometries = new Set<THREE.BufferGeometry>(), materials = new Set<THREE.Material>(), textures = new Set<THREE.Texture>();
      scene.traverse(object => { if (object instanceof THREE.Mesh) {
        geometries.add(object.geometry);
        for (const material of Array.isArray(object.material) ? object.material : [object.material]) {
          materials.add(material);
          for (const value of Object.values(material)) if (value instanceof THREE.Texture) textures.add(value);
        }
      }});
      geometries.forEach(item=>item.dispose()); materials.forEach(item=>item.dispose()); textures.forEach(item=>item.dispose()); renderer.dispose();
    };
  }, []);

  const press = (event: PointerEvent<HTMLButtonElement>, code: string) => {
    event.preventDefault(); hostRef.current?.focus({ preventScroll: true });
    event.currentTarget.setPointerCapture(event.pointerId); keys.current.add(code);
  };
  return <div className="parking-canvas" ref={hostRef} tabIndex={0} role="group" aria-label="Parking practice driving area. W forward, S reverse, A and D steer, Space brakes."
    onFocus={()=>setFocused(true)} onBlur={event=>{ if (!event.currentTarget.contains(event.relatedTarget as Node | null)) { keys.current.clear(); setFocused(false); } }}>
    <canvas ref={canvasRef} aria-label="3D parking bay and car" />
    {unavailable ? <div className="parking-scene-message" role="alert">3D rendering is unavailable. Enable hardware acceleration, then restart the exercise.</div> : <>
      {!focused && <button className="parking-focus" onClick={()=>hostRef.current?.focus()}>Click to resume driving</button>}
      <div className="parking-touch" aria-label="Driving controls">{[['KeyA','← Left'],['KeyD','Right →'],['KeyW','Forward'],['KeyS','Reverse'],['Space','Brake']].map(([code,label])=><button key={code} type="button"
        onPointerDown={event=>press(event,code)} onPointerUp={()=>keys.current.delete(code)} onPointerCancel={()=>keys.current.delete(code)} onLostPointerCapture={()=>keys.current.delete(code)}
        onKeyDown={event=>{ if (event.key==='Enter' || event.key===' ') { event.preventDefault(); event.stopPropagation(); keys.current.add(code); } }}
        onKeyUp={event=>{ if (event.key==='Enter' || event.key===' ') { event.preventDefault(); event.stopPropagation(); keys.current.delete(code); } }}>{label}</button>)}</div>
    </>}
  </div>;
}
