import { useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from 'react';
import * as THREE from 'three';

export type RoadRushCheckpoint = 'speed' | 'stop';

type RoadRushSceneProps = {
  vehicle: 'Car' | 'Two-wheeler';
  started: boolean;
  paused: boolean;
  resumeToken: number;
  onSpeed: (speed: number) => void;
  onProgress: (progress: number) => void;
  onCheckpoint: (checkpoint: RoadRushCheckpoint, speed: number) => void;
  onComplete: () => void;
};

type Inputs = { throttle: boolean; brake: boolean; steer: number };

function makeLabelTexture(text: string, kind: 'stop' | 'speed') {
  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = 512;
  const context = canvas.getContext('2d');
  if (!context) return new THREE.CanvasTexture(canvas);
  context.clearRect(0, 0, 512, 512);
  context.save();
  context.translate(256, 256);
  if (kind === 'stop') {
    context.beginPath();
    for (let i = 0; i < 8; i += 1) {
      const angle = Math.PI / 8 + i * Math.PI / 4;
      const x = Math.cos(angle) * 224;
      const y = Math.sin(angle) * 224;
      i === 0 ? context.moveTo(x, y) : context.lineTo(x, y);
    }
    context.closePath();
    context.fillStyle = '#d62f27';
    context.fill();
    context.lineWidth = 18;
    context.strokeStyle = '#fff8e9';
    context.stroke();
    context.fillStyle = '#fff';
    context.font = '900 118px Arial, sans-serif';
  } else {
    context.beginPath();
    context.arc(0, 0, 222, 0, Math.PI * 2);
    context.fillStyle = '#fffaf0';
    context.fill();
    context.lineWidth = 28;
    context.strokeStyle = '#d6332b';
    context.stroke();
    context.fillStyle = '#292b31';
    context.font = '900 150px Arial, sans-serif';
  }
  context.textAlign = 'center';
  context.textBaseline = 'middle';
  context.fillText(text, 0, kind === 'speed' ? -8 : 3);
  if (kind === 'speed') {
    context.font = '700 42px Arial, sans-serif';
    context.fillText('km/h', 0, 117);
  }
  context.restore();
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

function createCar(vehicle: 'Car' | 'Two-wheeler') {
  const root = new THREE.Group();
  const paint = new THREE.MeshStandardMaterial({ color: vehicle === 'Car' ? 0xd84b2c : 0xf28a34, roughness: 0.28, metalness: 0.32 });
  const darkPaint = new THREE.MeshStandardMaterial({ color: 0x191b20, roughness: 0.35, metalness: 0.25 });
  const glass = new THREE.MeshStandardMaterial({ color: 0x263b49, roughness: 0.18, metalness: 0.25, transparent: true, opacity: 0.92 });
  const rubber = new THREE.MeshStandardMaterial({ color: 0x101115, roughness: 0.92 });
  const alloy = new THREE.MeshStandardMaterial({ color: 0xb6bcc1, roughness: 0.29, metalness: 0.78 });
  const lamp = new THREE.MeshStandardMaterial({ color: 0xffdb9a, emissive: 0xff9b41, emissiveIntensity: 2.1 });
  const tailLamp = new THREE.MeshStandardMaterial({ color: 0xff3830, emissive: 0xf42119, emissiveIntensity: 1.6 });
  const addBox = (size: [number, number, number], position: [number, number, number], material: THREE.Material, parent = root) => {
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(...size), material);
    mesh.position.set(...position);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    parent.add(mesh);
    return mesh;
  };

  if (vehicle === 'Car') {
    addBox([2.05, 0.62, 4.05], [0, 0.72, 0], paint);
    const silhouette = new THREE.Shape();
    silhouette.moveTo(-2.02, 0.38);
    silhouette.quadraticCurveTo(-2.08, 0.86, -1.72, 0.91);
    silhouette.lineTo(-1.06, 0.93);
    silhouette.lineTo(-0.48, 1.46);
    silhouette.quadraticCurveTo(-0.29, 1.59, 0.02, 1.59);
    silhouette.lineTo(0.78, 1.54);
    silhouette.quadraticCurveTo(1.04, 1.49, 1.19, 1.19);
    silhouette.lineTo(1.43, 0.98);
    silhouette.quadraticCurveTo(2.05, 0.93, 2.08, 0.52);
    silhouette.lineTo(2.02, 0.37);
    silhouette.closePath();
    const shellGeometry = new THREE.ExtrudeGeometry(silhouette, { depth: 1.76, bevelEnabled: true, bevelSegments: 3, steps: 1, bevelSize: 0.065, bevelThickness: 0.045 });
    shellGeometry.translate(0, 0, -0.88);
    const shell = new THREE.Mesh(shellGeometry, paint);
    shell.rotation.y = Math.PI / 2;
    shell.castShadow = true;
    shell.receiveShadow = true;
    root.add(shell);
    addBox([1.93, 0.24, 1.08], [0, 1.1, -1.42], paint);
    addBox([1.56, 0.76, 1.82], [0, 1.24, 0.02], paint);
    addBox([1.42, 0.54, 1.52], [0, 1.31, 0.04], glass);
    addBox([1.78, 0.12, 3.42], [0, 1.08, 0.05], darkPaint);
    addBox([2.12, 0.13, 0.14], [0, 0.88, 2.03], darkPaint);
    addBox([0.48, 0.16, 0.08], [-0.68, 0.77, 2.13], tailLamp);
    addBox([0.48, 0.16, 0.08], [0.68, 0.77, 2.13], tailLamp);
    addBox([0.42, 0.1, 0.07], [-0.65, 0.78, -2.06], lamp);
    addBox([0.42, 0.1, 0.07], [0.65, 0.78, -2.06], lamp);
    addBox([0.68, 0.24, 0.06], [0, 0.58, 2.12], darkPaint);
    const plateCanvas = document.createElement('canvas');
    plateCanvas.width = 512;
    plateCanvas.height = 128;
    const plateContext = plateCanvas.getContext('2d');
    if (plateContext) {
      plateContext.fillStyle = '#f3eee3';
      plateContext.fillRect(0, 0, 512, 128);
      plateContext.fillStyle = '#18191c';
      plateContext.font = '800 62px Arial, sans-serif';
      plateContext.textAlign = 'center';
      plateContext.textBaseline = 'middle';
      plateContext.fillText('FIRSTGEAR', 256, 66);
    }
    const plateTexture = new THREE.CanvasTexture(plateCanvas);
    plateTexture.colorSpace = THREE.SRGBColorSpace;
    const plate = new THREE.Mesh(new THREE.PlaneGeometry(0.62, 0.15), new THREE.MeshBasicMaterial({ map: plateTexture }));
    plate.position.set(0, 0.58, 2.157);
    root.add(plate);

    const wheels: THREE.Group[] = [];
    for (const x of [-1.02, 1.02]) {
      for (const z of [-1.36, 1.36]) {
        const wheel = new THREE.Group();
        wheel.position.set(x, 0.48, z);
        const tire = new THREE.Mesh(new THREE.CylinderGeometry(0.4, 0.4, 0.22, 20), rubber);
        tire.rotation.z = Math.PI / 2;
        tire.castShadow = true;
        wheel.add(tire);
        const rim = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.235, 12), alloy);
        rim.rotation.z = Math.PI / 2;
        wheel.add(rim);
        root.add(wheel);
        wheels.push(wheel);
      }
    }
    root.userData.wheels = wheels;
  } else {
    const chassis = new THREE.Group();
    chassis.position.y = 0.43;
    root.add(chassis);
    const body = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.5, 1.42), paint);
    body.position.set(0, 0.38, 0.02);
    chassis.add(body);
    const seat = new THREE.Mesh(new THREE.BoxGeometry(0.48, 0.18, 0.55), darkPaint);
    seat.position.set(0, 0.72, 0.26);
    chassis.add(seat);
    const wheels: THREE.Group[] = [];
    for (const z of [-0.55, 0.62]) {
      const wheel = new THREE.Group();
      wheel.position.set(0, 0.2, z);
      const tire = new THREE.Mesh(new THREE.CylinderGeometry(0.27, 0.27, 0.14, 18), rubber);
      tire.rotation.z = Math.PI / 2;
      wheel.add(tire);
      const rim = new THREE.Mesh(new THREE.CylinderGeometry(0.13, 0.13, 0.15, 12), alloy);
      rim.rotation.z = Math.PI / 2;
      wheel.add(rim);
      chassis.add(wheel);
      wheels.push(wheel);
    }
    const fork = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.64, 0.12), alloy);
    fork.position.set(0, 0.42, -0.47);
    chassis.add(fork);
    const handle = new THREE.Mesh(new THREE.BoxGeometry(0.8, 0.07, 0.08), darkPaint);
    handle.position.set(0, 0.82, -0.56);
    chassis.add(handle);
    const headlight = new THREE.Mesh(new THREE.SphereGeometry(0.15, 12, 10), lamp);
    headlight.position.set(0, 0.66, -0.73);
    chassis.add(headlight);
    root.userData.wheels = wheels;
    root.userData.chassis = chassis;
  }

  root.position.set(-2.5, 0, 1.4);
  return root;
}

function createRoadSign(text: string, kind: 'stop' | 'speed') {
  const group = new THREE.Group();
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.1, 3.3, 8), new THREE.MeshStandardMaterial({ color: 0xb5b3b2, metalness: 0.72, roughness: 0.32 }));
  pole.position.y = 1.65;
  group.add(pole);
  const backing = kind === 'stop'
    ? new THREE.Mesh(new THREE.CylinderGeometry(0.82, 0.82, 0.16, 8), new THREE.MeshStandardMaterial({ color: 0xf6e9d2, roughness: 0.5 }))
    : new THREE.Mesh(new THREE.CylinderGeometry(0.82, 0.82, 0.16, 32), new THREE.MeshStandardMaterial({ color: 0xf6e9d2, roughness: 0.5 }));
  backing.rotation.x = Math.PI / 2;
  backing.position.y = 3.4;
  group.add(backing);
  const faceTexture = makeLabelTexture(text, kind);
  const face = new THREE.Mesh(new THREE.PlaneGeometry(1.48, 1.48), new THREE.MeshBasicMaterial({ map: faceTexture, transparent: true, side: THREE.DoubleSide }));
  face.position.set(0, 3.4, 0.09);
  group.add(face);
  const foot = new THREE.Mesh(new THREE.BoxGeometry(0.56, 0.12, 0.54), new THREE.MeshStandardMaterial({ color: 0x554a43 }));
  foot.position.y = 0.08;
  group.add(foot);
  group.position.set(-5.6, 0, kind === 'stop' ? -75 : -31);
  return group;
}

function createBuilding(side: -1 | 1, seed: number) {
  const group = new THREE.Group();
  const height = 12 + (seed % 5) * 3.2;
  const width = 6 + (seed % 3) * 1.2;
  const depth = 8 + (seed % 4) * 1.5;
  const palette = [0x55434a, 0x48434c, 0x63534e, 0x3b404a, 0x6a4c46];
  const building = new THREE.Mesh(new THREE.BoxGeometry(width, height, depth), new THREE.MeshStandardMaterial({ color: palette[seed % palette.length], roughness: 0.9 }));
  building.position.y = height / 2;
  building.castShadow = true;
  group.add(building);
  const windowMaterial = new THREE.MeshStandardMaterial({ color: 0xf4ae68, emissive: 0xd46b38, emissiveIntensity: 0.48, roughness: 0.5 });
  for (let floor = 1; floor < Math.floor(height / 2.5); floor += 1) {
    for (let column = 0; column < 3; column += 1) {
      const window = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.85, 0.6), windowMaterial);
      window.position.set(side === -1 ? width / 2 + 0.05 : -width / 2 - 0.05, floor * 2.2, (column - 1) * (depth / 3));
      group.add(window);
    }
  }
  group.position.set(side * (10 + width / 2), 0, -190 + seed * 24);
  return group;
}

function createTree(x: number, z: number, scale: number) {
  const group = new THREE.Group();
  const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.18 * scale, 0.28 * scale, 2.8 * scale, 7), new THREE.MeshStandardMaterial({ color: 0x49352e, roughness: 1 }));
  trunk.position.y = 1.35 * scale;
  group.add(trunk);
  const leavesMaterial = new THREE.MeshStandardMaterial({ color: 0x334a42, roughness: 1 });
  for (const [y, radius] of [[2.5, 1.15], [3.35, 0.9], [4.0, 0.65]] as const) {
    const leaves = new THREE.Mesh(new THREE.IcosahedronGeometry(radius * scale, 1), leavesMaterial);
    leaves.position.set(0, y * scale, 0);
    leaves.castShadow = true;
    group.add(leaves);
  }
  group.position.set(x, 0, z);
  return group;
}

export function RoadRushScene({ vehicle, started, paused, resumeToken, onSpeed, onProgress, onCheckpoint, onComplete }: RoadRushSceneProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const inputRef = useRef<Inputs>({ throttle: false, brake: false, steer: 0 });
  const stateRef = useRef({ started, paused });
  const resumeRef = useRef(resumeToken);
  const callbacksRef = useRef({ onSpeed, onProgress, onCheckpoint, onComplete });
  const [webglError, setWebglError] = useState(false);
  stateRef.current = { started, paused };
  resumeRef.current = resumeToken;
  callbacksRef.current = { onSpeed, onProgress, onCheckpoint, onComplete };

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
    } catch {
      setWebglError(true);
      return;
    }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.6));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.05;
    renderer.shadowMap.enabled = false;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x65515d);
    scene.fog = new THREE.Fog(0x76606a, 90, 245);
    const camera = new THREE.PerspectiveCamera(53, 1, 0.1, 380);
    const cameraLook = new THREE.Vector3(-2.5, 1.1, -19);
    camera.position.set(-2.5, 5.2, 8.6);
    camera.lookAt(cameraLook);

    const hemi = new THREE.HemisphereLight(0xffdfc5, 0x28242d, 2.15);
    scene.add(hemi);
    const sun = new THREE.DirectionalLight(0xffb77a, 3.5);
    sun.position.set(-34, 55, 36);
    scene.add(sun);
    const fill = new THREE.PointLight(0xff7c38, 100, 110, 2);
    fill.position.set(2, 9, -26);
    scene.add(fill);

    const skyCanvas = document.createElement('canvas');
    skyCanvas.width = 8;
    skyCanvas.height = 512;
    const skyContext = skyCanvas.getContext('2d');
    if (skyContext) {
      const gradient = skyContext.createLinearGradient(0, 0, 0, 512);
      gradient.addColorStop(0, '#282937');
      gradient.addColorStop(0.42, '#65505f');
      gradient.addColorStop(0.76, '#ed986d');
      gradient.addColorStop(1, '#f2bd83');
      skyContext.fillStyle = gradient;
      skyContext.fillRect(0, 0, 8, 512);
    }
    const sky = new THREE.Mesh(new THREE.SphereGeometry(300, 24, 14), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(skyCanvas), side: THREE.BackSide }));
    scene.add(sky);

    const asphalt = new THREE.MeshStandardMaterial({ color: 0x29292e, roughness: 0.95, metalness: 0.02 });
    const ground = new THREE.Mesh(new THREE.PlaneGeometry(360, 650), new THREE.MeshStandardMaterial({ color: 0x35383a, roughness: 1 }));
    ground.rotation.x = -Math.PI / 2;
    ground.position.set(0, -0.17, -140);
    scene.add(ground);
    const road = new THREE.Mesh(new THREE.PlaneGeometry(12, 420), asphalt);
    road.rotation.x = -Math.PI / 2;
    road.position.set(0, -0.08, -155);
    scene.add(road);
    const sidewalks: THREE.Mesh[] = [];
    for (const side of [-1, 1]) {
      const sidewalk = new THREE.Mesh(new THREE.BoxGeometry(1.15, 0.22, 420), new THREE.MeshStandardMaterial({ color: 0xaaa096, roughness: 0.95 }));
      sidewalk.position.set(side * 6.55, -0.02, -155);
      scene.add(sidewalk);
      sidewalks.push(sidewalk);
      const curb = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.38, 420), new THREE.MeshStandardMaterial({ color: 0xe7d2b8, roughness: 0.8 }));
      curb.position.set(side * 6.08, 0.01, -155);
      scene.add(curb);
    }

    const laneDashes: THREE.Mesh[] = [];
    const dashMaterial = new THREE.MeshBasicMaterial({ color: 0xf4e5ca });
    for (let i = 0; i < 26; i += 1) {
      const dash = new THREE.Mesh(new THREE.PlaneGeometry(0.12, 4.4), dashMaterial);
      dash.userData.index = i;
      dash.rotation.x = -Math.PI / 2;
      dash.position.set(0, 0.005, -i * 10 - 5);
      scene.add(dash);
      laneDashes.push(dash);
    }
    const roadEdges: THREE.Mesh[] = [];
    const edgeMaterial = new THREE.MeshBasicMaterial({ color: 0xf2e8d6 });
    for (const x of [-5.55, 5.55]) {
      const edge = new THREE.Mesh(new THREE.PlaneGeometry(0.12, 420), edgeMaterial);
      edge.rotation.x = -Math.PI / 2;
      edge.position.set(x, 0.006, -155);
      scene.add(edge);
      roadEdges.push(edge);
    }

    const dynamicWorld = new THREE.Group();
    scene.add(dynamicWorld);
    const buildingGroups: THREE.Group[] = [];
    for (let i = 0; i < 16; i += 1) {
      const side = i % 2 === 0 ? -1 : 1;
      const building = createBuilding(side, i + 3);
      dynamicWorld.add(building);
      buildingGroups.push(building);
    }
    const treeGroups: THREE.Group[] = [];
    for (let i = 0; i < 16; i += 1) {
      const side = i % 2 === 0 ? -1 : 1;
      const tree = createTree(side * (7.8 + (i % 3) * 0.55), -178 + i * 16, 0.75 + (i % 3) * 0.15);
      dynamicWorld.add(tree);
      treeGroups.push(tree);
    }

    const lampGroups: THREE.Group[] = [];
    const lampMaterial = new THREE.MeshStandardMaterial({ color: 0xffd49a, emissive: 0xff8a43, emissiveIntensity: 2.2 });
    for (let i = 0; i < 8; i += 1) {
      const group = new THREE.Group();
      const x = i % 2 === 0 ? -7.4 : 7.4;
      const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.09, 6.6, 8), new THREE.MeshStandardMaterial({ color: 0x444148, metalness: 0.6, roughness: 0.45 }));
      pole.position.y = 3.3;
      group.add(pole);
      const arm = new THREE.Mesh(new THREE.BoxGeometry(1.25, 0.1, 0.1), pole.material);
      arm.position.set(i % 2 === 0 ? 0.52 : -0.52, 6.45, 0);
      group.add(arm);
      const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.18, 10, 8), lampMaterial);
      bulb.position.set(i % 2 === 0 ? 1 : -1, 6.35, 0);
      group.add(bulb);
      group.position.set(x, 0, -165 + i * 38);
      dynamicWorld.add(group);
      lampGroups.push(group);
    }

    const speedSign = createRoadSign('30', 'speed');
    const stopSign = createRoadSign('STOP', 'stop');
    dynamicWorld.add(speedSign, stopSign);
    const signBaseZ = { speed: -34, stop: -75 };
    speedSign.position.z = signBaseZ.speed;
    stopSign.position.z = signBaseZ.stop;

    const crosswalk = new THREE.Group();
    const stripeMaterial = new THREE.MeshBasicMaterial({ color: 0xf7ecdc });
    for (let i = 0; i < 8; i += 1) {
      const stripe = new THREE.Mesh(new THREE.PlaneGeometry(4.2, 0.48), stripeMaterial);
      stripe.rotation.x = -Math.PI / 2;
      stripe.position.set(-4.25 + i * 1.2, 0.012, 0);
      crosswalk.add(stripe);
    }
    crosswalk.position.z = -57;
    dynamicWorld.add(crosswalk);

    const stopLine = new THREE.Mesh(new THREE.PlaneGeometry(5.2, 0.48), new THREE.MeshBasicMaterial({ color: 0xfff1dc }));
    stopLine.rotation.x = -Math.PI / 2;
    stopLine.position.set(-2.5, 0.014, -96);
    dynamicWorld.add(stopLine);

    const car = createCar(vehicle);
    scene.add(car);
    const wheels = car.userData.wheels as THREE.Group[];
    const trafficCars: { root: THREE.Group; speed: number }[] = [];
    for (let i = 0; i < 3; i += 1) {
      const traffic = createCar('Car');
      traffic.scale.setScalar(0.76);
      traffic.position.set(2.5, 0, -105 - i * 57);
      scene.add(traffic);
      trafficCars.push({ root: traffic, speed: 8 + i * 2 });
    }

    let speedValue = 0;
    let travelled = 0;
    let laneX = -2.5;
    let lastSpeed = -1;
    let lastProgress = -1;
    let speedGateSeen = false;
    let stopGateSeen = false;
    let routeEnded = false;
    let waitingForContinue = false;
    let lastResumeToken = resumeRef.current;
    let lastTime = performance.now();
    const clock = new THREE.Clock();
    const resize = () => {
      const width = canvas.clientWidth || canvas.parentElement?.clientWidth || 900;
      const height = canvas.clientHeight || canvas.parentElement?.clientHeight || 520;
      renderer.setSize(width, height, false);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
    };
    resize();
    const observer = new ResizeObserver(resize);
    if (canvas.parentElement) observer.observe(canvas.parentElement);

    const keyControl = (event: KeyboardEvent, pressed: boolean) => {
      const key = event.key.toLowerCase();
      if (!['w', 'a', 's', 'd', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright', ' '].includes(key)) return;
      if (stateRef.current.started && !stateRef.current.paused) event.preventDefault();
      if (key === 'w' || key === 'arrowup') inputRef.current.throttle = pressed;
      if (key === 's' || key === 'arrowdown' || key === ' ') inputRef.current.brake = pressed;
      if (key === 'a' || key === 'arrowleft') inputRef.current.steer = pressed ? -1 : inputRef.current.steer === -1 ? 0 : inputRef.current.steer;
      if (key === 'd' || key === 'arrowright') inputRef.current.steer = pressed ? 1 : inputRef.current.steer === 1 ? 0 : inputRef.current.steer;
    };
    const keyDown = (event: KeyboardEvent) => keyControl(event, true);
    const keyUp = (event: KeyboardEvent) => keyControl(event, false);
    const blur = () => { inputRef.current = { throttle: false, brake: false, steer: 0 }; };
    window.addEventListener('keydown', keyDown, { passive: false });
    window.addEventListener('keyup', keyUp);
    window.addEventListener('blur', blur);

    let frame = 0;
    const animate = () => {
      frame = requestAnimationFrame(animate);
      const now = performance.now();
      const dt = Math.min((now - lastTime) / 1000, 0.05);
      lastTime = now;
      const delta = clock.getDelta();
      if (waitingForContinue && resumeRef.current !== lastResumeToken) {
        lastResumeToken = resumeRef.current;
        waitingForContinue = false;
      }
      if (stateRef.current.started && !stateRef.current.paused && !waitingForContinue && !routeEnded) {
        const inputs = inputRef.current;
        if (inputs.throttle) speedValue = Math.min(42, speedValue + 9.2 * dt);
        else speedValue = Math.max(0, speedValue - 1.8 * dt);
        if (inputs.brake) speedValue = Math.max(0, speedValue - 25 * dt);
        laneX = THREE.MathUtils.clamp(laneX + inputs.steer * dt * (1.7 + speedValue * 0.024), -4.65, -0.38);
        travelled += (speedValue / 3.6) * dt;
        car.position.x = THREE.MathUtils.damp(car.position.x, laneX, 7, dt);
        car.rotation.y = THREE.MathUtils.damp(car.rotation.y, -inputs.steer * 0.08, 5, dt);
        for (const wheel of wheels) wheel.rotation.x -= (speedValue / 3.6) * dt / 0.4;
        const chassis = car.userData.chassis as THREE.Group | undefined;
        if (chassis) chassis.rotation.z = THREE.MathUtils.damp(chassis.rotation.z, -inputs.steer * 0.11, 5, dt);
        for (const dash of laneDashes) {
          dash.position.z = -((travelled * 1.12 + Math.abs(dash.userData.index ?? 0) * 10) % 255);
        }
        for (const group of [...buildingGroups, ...treeGroups, ...lampGroups]) {
          group.position.z += speedValue / 3.6 * dt;
          if (group.position.z > 38) group.position.z -= 300;
        }
        speedSign.position.z = signBaseZ.speed + travelled;
        stopSign.position.z = signBaseZ.stop + travelled;
        crosswalk.position.z = -56 + travelled;
        stopLine.position.z = -96 + travelled;
        for (const traffic of trafficCars) {
          traffic.root.position.z += (speedValue / 3.6 - traffic.speed / 3.6) * dt;
          if (traffic.root.position.z > 16) traffic.root.position.z -= 230;
        }
        if (!speedGateSeen && travelled >= 42) {
          speedGateSeen = true;
          waitingForContinue = true;
          callbacksRef.current.onCheckpoint('speed', speedValue);
        }
        if (speedGateSeen && !stopGateSeen && travelled >= 92) {
          stopGateSeen = true;
          waitingForContinue = true;
          callbacksRef.current.onCheckpoint('stop', speedValue);
        }
        if (travelled >= 155 && !routeEnded) {
          routeEnded = true;
          waitingForContinue = true;
          speedValue = 0;
          callbacksRef.current.onComplete();
        }
      }
      const speed = Math.round(speedValue);
      if (speed !== lastSpeed) {
        lastSpeed = speed;
        callbacksRef.current.onSpeed(speed);
      }
      const progress = Math.min(100, Math.round((travelled / 155) * 100));
      if (progress !== lastProgress) {
        lastProgress = progress;
        callbacksRef.current.onProgress(progress);
      }
      const bob = Math.sin(now * 0.006) * 0.008 + (inputRef.current.throttle ? Math.sin(now * 0.018) * 0.006 : 0);
      car.position.y = bob;
      const cameraTarget = new THREE.Vector3(car.position.x, 1.15, -19);
      camera.position.x = THREE.MathUtils.damp(camera.position.x, car.position.x, 3.4, delta);
      camera.lookAt(cameraTarget);
      renderer.render(scene, camera);
    };
    animate();

    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
      window.removeEventListener('keydown', keyDown);
      window.removeEventListener('keyup', keyUp);
      window.removeEventListener('blur', blur);
      inputRef.current = { throttle: false, brake: false, steer: 0 };
      scene.traverse((object) => {
        if (object instanceof THREE.Mesh) {
          object.geometry.dispose();
          const materials = Array.isArray(object.material) ? object.material : [object.material];
          for (const material of materials) {
            for (const value of Object.values(material)) {
              if (value instanceof THREE.Texture) value.dispose();
            }
            material.dispose();
          }
        }
      });
      renderer.dispose();
    };
  }, [vehicle]);

  const setControl = (key: 'throttle' | 'brake' | 'left' | 'right', pressed: boolean) => {
    const inputs = inputRef.current;
    if (key === 'throttle') inputs.throttle = pressed;
    if (key === 'brake') inputs.brake = pressed;
    if (key === 'left') inputs.steer = pressed ? -1 : inputs.steer === -1 ? 0 : inputs.steer;
    if (key === 'right') inputs.steer = pressed ? 1 : inputs.steer === 1 ? 0 : inputs.steer;
  };
  const bind = (key: 'throttle' | 'brake' | 'left' | 'right') => ({
    onPointerDown: (event: ReactPointerEvent<HTMLButtonElement>) => { event.currentTarget.setPointerCapture(event.pointerId); setControl(key, true); },
    onPointerUp: () => setControl(key, false),
    onPointerCancel: () => setControl(key, false),
    onLostPointerCapture: () => setControl(key, false),
  });

  return <div className="rr-world">
    <canvas ref={canvasRef} className="rr-world-canvas" aria-label="Interactive 3D Road Rush driving scene" />
    {webglError && <div className="rr-webgl-fallback">This browser could not start the 3D scene. Try enabling WebGL or use a recent desktop browser.</div>}
    {started && <div className="rr-touch-controls" aria-label="Driving controls">
      <div className="rr-steering-controls"><button type="button" aria-label="Steer left" {...bind('left')}>←</button><button type="button" aria-label="Steer right" {...bind('right')}>→</button></div>
      <div className="rr-pedal-controls"><button type="button" aria-label="Brake" className="rr-brake-control" {...bind('brake')}>BRAKE</button><button type="button" aria-label="Accelerate" className="rr-accelerate-control" {...bind('throttle')}>GO</button></div>
    </div>}
  </div>;
}
