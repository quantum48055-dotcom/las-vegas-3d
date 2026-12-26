// Reads the packed prop files of a tile (geo/props.py, geo/pack.py), as web/props.js does.
const STRIDE = 8;  // floats per instance: x, y, z, type, yaw, height, radius, shade

// Inflated .props.z (geo/pack.py: byte planes per column, x as differences) -> Float32Array of world-space instances.
export function parseProps(buf, tile) {
  const b = new Uint8Array(buf), n = b.length / 10, out = new Float32Array(n * STRIDE);
  const west = tile.center[0] - tile.size_m / 2, north = tile.center[2] - tile.size_m / 2;
  const u16 = (o, k) => b[o + k] | (b[o + n + k] << 8);
  for (let k = 0, x = 0; k < n; k += 1) {
    x = (x + u16(0, k)) & 0xffff;
    const z = u16(2 * n, k), y = (u16(4 * n, k) << 16) >> 16;
    out.set([west + x / 50, y / 10, north + z / 50, b[6 * n + k], b[7 * n + k] / 256 * 2 * Math.PI, b[8 * n + k] / 5, b[9 * n + k] / 10,
      (((x * 97 + z * 57) >> 3) & 255) / 255], k * STRIDE);
  }
  return out;
}
