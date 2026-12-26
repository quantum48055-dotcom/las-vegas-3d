// Lanes of the traffic file (geo/traffic.py), as web/traffic.js reads them.
export const hash = (x) => { const v = Math.sin(x * 127.1 + 311.7) * 43758.5453; return v - Math.floor(v); };

// traffic.json lanes -> {cls, pts: Float32Array(x, y, z ...), n, len, box}.
export function parseLanes(data) {
  return data.lanes.map((l, id) => {
    const n = (l.length - 1) / 3, pts = new Float32Array(n * 3), a = [0, 0, 0];
    const box = [1e9, 1e9, -1e9, -1e9];
    for (let k = 0; k < n; k += 1) {
      for (let q = 0; q < 3; q += 1) { a[q] += l[1 + k * 3 + q]; pts[k * 3 + q] = a[q] / 10; }
      box[0] = Math.min(box[0], pts[k * 3]); box[2] = Math.max(box[2], pts[k * 3]);
      box[1] = Math.min(box[1], pts[k * 3 + 2]); box[3] = Math.max(box[3], pts[k * 3 + 2]);
    }
    const c = data.classes[l[0]], len = (n - 1) * data.step_m;
    return { id, pts, n, len, box, gap: c.gap_m, speed: c.speed * (0.9 + 0.2 * hash(id + 0.5)), cars: Math.max(1, Math.floor(len / c.gap_m)) };
  });
}
