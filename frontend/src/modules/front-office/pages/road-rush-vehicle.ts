import * as THREE from 'three';

export function createCar(vehicle: 'Car' | 'Two-wheeler') {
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

