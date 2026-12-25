// Web tile optimiser (loop 15): raw GLBs -> quantised + meshopt-compressed GLBs, all tiles in one Node process.
// Positions 14 bit over the tile, normals 8 bit; facade UVs (metres) stay float; COLOR_0 (seed, type, tint) becomes 16-bit normalised,
// which keeps the window hash equal to Blender's (the raw GLBs, build/raw/, are what Blender loads).
// Usage: node geo/optimize.mjs <jobs.json>   jobs: [{raw, out}]; prints OPT_JSON {...}
import fs from 'fs';
import path from 'path';
import { createRequire } from 'module';
import { pathToFileURL } from 'url';
const tools = process.env.LV_TOOLS || path.join(process.env.HOME, '.lv3d_tools');
const require = createRequire(path.join(tools, 'node_modules', 'x.js'));
const load = (m) => import(pathToFileURL(require.resolve(m)).href);
const { NodeIO } = await load('@gltf-transform/core');
const { ALL_EXTENSIONS, EXTMeshoptCompression, KHRMeshQuantization } = await load('@gltf-transform/extensions');
const { quantize, reorder } = await load('@gltf-transform/functions');
const { MeshoptEncoder, MeshoptDecoder } = await load('meshoptimizer');
await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const jobs = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
let bytes = 0;
for (const j of jobs) {
  const doc = await io.read(j.raw);
  doc.setLogger({ debug() {}, info() {}, warn() {}, error: console.error });
  await doc.transform(reorder({ encoder: MeshoptEncoder, target: 'size' }),
    quantize({ pattern: /^(POSITION|NORMAL)$/, quantizePosition: 14, quantizeNormal: 8, quantizationVolume: 'scene' }),
    quantize({ pattern: /^COLOR_0$/, quantizeColor: 16 }));
  doc.createExtension(KHRMeshQuantization).setRequired(true);
  doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.FILTER });
  const glb = await io.writeBinary(doc);
  fs.writeFileSync(j.out, glb);
  bytes += glb.byteLength;
}
console.log('OPT_JSON ' + JSON.stringify({ tiles: jobs.length, bytes }));
