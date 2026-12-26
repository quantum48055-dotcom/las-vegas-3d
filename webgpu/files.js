// Files of the city (WebGPU version). Two ways to the same bytes: fetch() from any web server, or, when the page was opened by double click (file://, where
// browsers forbid fetch), small script files that each hand over one file as text (webgpu/build.mjs writes them). Nothing leaves the computer either way.
import * as THREE from 'three/webgpu';

const waiting = new Map();
export const traffic = { files: 0, bytes: 0 };  // what has been read so far
const packed = () => Boolean(window.LV_PACKED);
window.LV_FILE = (name, text) => { const w = waiting.get(name); waiting.delete(name); if (w) w(text); };

function decode(text) {
  if (Uint8Array.fromBase64) return Uint8Array.fromBase64(text);
  const s = atob(text), a = new Uint8Array(s.length);
  for (let k = 0; k < s.length; k += 1) a[k] = s.charCodeAt(k);
  return a;
}

function fromScript(url) {
  return new Promise((resolve, reject) => {
    const tag = document.createElement('script');
    waiting.set(url, (text) => { tag.remove(); resolve(decode(text)); });
    tag.onerror = () => { waiting.delete(url); tag.remove(); reject(new Error(`${url} is missing`)); };
    tag.src = `city/${url}.js`;
    document.head.appendChild(tag);
  });
}

export async function bytes(url) {
  let a;
  if (packed()) a = await fromScript(url);
  else {
    const r = await fetch(url);
    if (!r.ok) throw new Error(`${url}: ${r.status}`);
    a = new Uint8Array(await r.arrayBuffer());
  }
  traffic.files += 1;
  traffic.bytes += a.length;
  return a;
}
export async function json(url) { return JSON.parse(new TextDecoder().decode(await bytes(url))); }

// Tiles are stored deflated (geo/pack.py); the browser inflates them.
export async function inflated(url) {
  return new Response(new Blob([await bytes(url)]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer();
}

async function bitmap(url, options) { return createImageBitmap(new Blob([await bytes(url)], { type: 'image/webp' }), { colorSpaceConversion: 'none', premultiplyAlpha: 'none', ...options }); }

export async function imageData(url) {
  const im = await bitmap(url), c = new OffscreenCanvas(im.width, im.height), g = c.getContext('2d', { willReadFrequently: true });
  g.drawImage(im, 0, 0);
  im.close();
  return g.getImageData(0, 0, c.width, c.height);
}

// A picture as a texture, first row on top (v = 0), optionally with smaller copies for distant reads.
export async function imageTexture(url, mipmaps, colorSpace = THREE.NoColorSpace) {
  const t = new THREE.Texture(await bitmap(url));
  Object.assign(t, { flipY: false, colorSpace, generateMipmaps: mipmaps, minFilter: mipmaps ? THREE.LinearMipmapLinearFilter : THREE.LinearFilter, needsUpdate: true });
  return t;
}
