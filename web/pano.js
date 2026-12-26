// 360 degree pictures (loop 39): a Cycles render (blender/panos.py) shown on a sphere around the camera, drawn straight to the screen
// because it already went through the same view transform as the live city. The middle of the picture looks west, u grows clockwise.
import * as THREE from 'three';

export function newPano() {
  const mesh = new THREE.Mesh(new THREE.SphereGeometry(500, 96, 48).scale(-1, 1, 1),
    new THREE.MeshBasicMaterial({ toneMapped: false, transparent: true, depthTest: false, depthWrite: false }));
  const scene = new THREE.Scene();
  scene.add(mesh);
  return { scene, mesh, id: null, fade: 0, token: 0 };
}

// Point the viewer faces first, 1 m from the eye, from a compass direction and a height above the horizon.
export function lookPoint(p) {
  const a = p.look_deg * Math.PI / 180, e = p.look_up_deg * Math.PI / 180;
  return [p.pos[0] + Math.sin(a) * Math.cos(e), p.pos[1] + Math.sin(e), p.pos[2] - Math.cos(a) * Math.cos(e)];
}

export function setPicture(pano, tex) {
  tex.colorSpace = THREE.SRGBColorSpace;
  if (pano.mesh.material.map) pano.mesh.material.map.dispose();
  pano.mesh.material.map = tex;
  pano.mesh.material.needsUpdate = true;
}

// Over the live city while it fades in, alone afterwards (the city is not drawn at all then).
export function drawPano(pano, renderer, camera) {
  pano.mesh.position.copy(camera.position);
  pano.mesh.material.opacity = pano.fade;
  const clear = renderer.autoClear;
  renderer.autoClear = pano.fade >= 1;
  renderer.setRenderTarget(null);
  renderer.render(pano.scene, camera);
  renderer.autoClear = clear;
}
