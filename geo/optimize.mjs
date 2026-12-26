// Web tile optimiser (loop 15): raw GLBs -> quantised + meshopt-compressed GLBs, all tiles in one Node process.
// Positions 14 bit over the tile, normals 8 bit; facade UVs become 16-bit decimetres; COLOR_0 (seed, type, tint) becomes 16-bit normalised,
// which keeps the window hash equal to Blender's (the raw GLBs, build/raw/, are what Blender loads).
// Usage: node geo/optimize.mjs <jobs.json>   jobs: [{raw, out, join}]; prints OPT_JSON {...}
import fs from 'fs';
import os from 'os';
import path from 'path';
import zlib from 'zlib';
import { createRequire } from 'module';
import { pathToFileURL } from 'url';
const tools = process.env.LV_TOOLS || path.join(os.homedir(), '.lv3d_tools');
const require = createRequire(path.join(tools, 'node_modules', 'x.js'));
const load = (m) => import(pathToFileURL(require.resolve(m)).href);
const { NodeIO } = await load('@gltf-transform/core');
const { ALL_EXTENSIONS, EXTMeshoptCompression, KHRMeshQuantization } = await load('@gltf-transform/extensions');
const { quantize, reorder, join, flatten } = await load('@gltf-transform/functions');
const { MeshoptEncoder, MeshoptDecoder } = await load('meshoptimizer');
await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const jobs = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
let bytes = 0;
for (const j of jobs) {
  const doc = await io.read(j.raw);
  doc.setLogger({ debug() {}, info() {}, warn() {}, error: console.error });
  // Facade UVs (meshes with COLOR_0) become whole decimetres in signed 16 bit (web/main.js multiplies by 0.1): bays stay exact.
  for (const a of new Set(doc.getRoot().listMeshes().flatMap((m) => m.listPrimitives()).filter((p) => p.getAttribute('COLOR_0')).map((p) => p.getAttribute('TEXCOORD_0')))) {
    const src = a.getArray(), out = new Int16Array(src.length);
    for (let i = 0; i < src.length; i += 1) out[i] = Math.max(-32768, Math.min(32767, Math.round(src[i] * 10)));
    a.setArray(out).setNormalized(false);
  }
  // Ground, roofs and pavements: the texture coordinate is the position over the tile, so the viewer computes it (web/main.js groundUV).
  for (const p of doc.getRoot().listMeshes().flatMap((m) => m.listPrimitives())) {
    if (/^lidar_ground/.test(p.getMaterial()?.getName() || '')) { const a = p.getAttribute('TEXCOORD_0'); p.setAttribute('TEXCOORD_0', null); a.dispose(); }
  }
  if (j.join) await doc.transform(flatten(), join({ keepMeshes: false, keepNamed: false }));  // far city: one mesh per material
  await doc.transform(reorder({ encoder: MeshoptEncoder, target: 'size' }),
    quantize({ pattern: /^(POSITION|NORMAL)$/, quantizePosition: j.join ? 16 : 14, quantizeNormal: 8, quantizationVolume: 'scene' }),
    quantize({ pattern: /^COLOR_0$/, quantizeColor: 16 }));
  doc.createExtension(KHRMeshQuantization).setRequired(true);
  doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.FILTER });
  const glb = zlib.deflateSync(await io.writeBinary(doc), { level: 9 });  // meshopt streams still halve; the viewer inflates (geo/pack.py)
  fs.writeFileSync(j.out, glb);
  bytes += glb.byteLength;
}
console.log('OPT_JSON ' + JSON.stringify({ tiles: jobs.length, bytes }));
