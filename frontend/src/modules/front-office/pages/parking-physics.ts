export type ParkingPose = { x: number; z: number; heading: number; speed: number };
export type ParkingInput = { forward: boolean; reverse: boolean; brake: boolean; steer: number };
export type ParkingTelemetry = { x: number; z: number; heading: number; speed_kmh: number; held_seconds: number; collisions: number; elapsed_seconds: number };
export const BAY = { x: 0, z: -10, halfWidth: 1.8, halfDepth: 3.25 };
export const CONES = [
  [-2.4, -13.8], [2.4, -13.8], [-2.4, -10], [2.4, -10],
  [-2.4, -6.2], [2.4, -6.2], [-8, -5], [7, 1],
] as const;
export const START: ParkingPose = { x: -6, z: 6, heading: 0, speed: 0 };

export function advanceParking(pose: ParkingPose, input: ParkingInput, dt: number): ParkingPose {
  const direction = Number(input.forward) - Number(input.reverse);
  let speed = pose.speed;
  if (input.brake || direction === 0) {
    const amount = (input.brake ? 6 : 1.2) * dt;
    speed = Math.sign(speed) * Math.max(0, Math.abs(speed) - amount);
  } else {
    speed = Math.max(-2, Math.min(3, speed + direction * 2.3 * dt));
  }
  const angle = pose.heading - input.steer * speed * 0.36 * dt;
  const heading = Math.atan2(Math.sin(angle), Math.cos(angle));
  return { x: pose.x - Math.sin(heading) * speed * dt,
    z: pose.z - Math.cos(heading) * speed * dt, heading, speed };
}

function footprint(pose: ParkingPose) {
  const sin = Math.abs(Math.sin(pose.heading)), cos = Math.abs(Math.cos(pose.heading));
  return { width: 1.1 * cos + 2.2 * sin, depth: 1.1 * sin + 2.2 * cos };
}
export function isParked(pose: ParkingPose) {
  const extent = footprint(pose);
  return Math.abs(pose.x - BAY.x) + extent.width <= BAY.halfWidth
    && Math.abs(pose.z - BAY.z) + extent.depth <= BAY.halfDepth
    && Math.abs(Math.cos(pose.heading)) >= Math.cos(12 * Math.PI / 180)
    && Math.abs(pose.speed) * 3.6 <= 0.5;
}
export function hasContact(pose: ParkingPose) {
  const extent = footprint(pose);
  if (pose.x - extent.width < -12 || pose.x + extent.width > 12
      || pose.z - extent.depth < -18 || pose.z + extent.depth > 12) return true;
  const cos = Math.cos(pose.heading), sin = Math.sin(pose.heading);
  return CONES.some(([x,z]) => {
    const dx = x-pose.x, dz = z-pose.z;
    const localX = cos*dx-sin*dz, localZ = sin*dx+cos*dz;
    const nearestX = Math.max(-1.1, Math.min(1.1, localX));
    const nearestZ = Math.max(-2.2, Math.min(2.2, localZ));
    return Math.hypot(localX-nearestX, localZ-nearestZ) < 0.32;
  });
}
