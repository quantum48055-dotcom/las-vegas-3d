// LOD crossfade (loop 17): the far city (always loaded, LOD2) and the detailed tiles (streamed) share one fade value per 500 m cell.
// A cell's fade goes 0 -> 1 over fade_s after its tile arrives; far fragments are dropped where dither < fade, tile fragments where
// dither >= fade, so the two never overlap and nothing pops. Pure state functions (eval/lod_check.mjs runs them in Node) + the GLSL.
export const CELL_M = 500;

// Grid over every cell of the streamed tiles: {i0, j0, ni, nj, cells: {tileId: [index, ...]}}.
export function buildCellGrid(tiles) {
  const own = {};
  for (const t of tiles) if (t.cells) own[t.id] = t.cells.map((q) => q.split('_').map(Number));
  const all = Object.values(own).flat();
  const i0 = Math.min(...all.map((c) => c[0])), j0 = Math.min(...all.map((c) => c[1]));
  const ni = Math.max(...all.map((c) => c[0])) - i0 + 1, nj = Math.max(...all.map((c) => c[1])) - j0 + 1;
  const cells = Object.fromEntries(Object.entries(own).map(([id, cs]) => [id, cs.map(([i, j]) => (j - j0) * ni + (i - i0))]));
  return { i0, j0, ni, nj, cells };
}

export function newFades() { return {}; }  // tileId -> {fade, target}

// Advance every fade by dt; returns the ids whose fade-out finished (the caller frees those tiles).
export function stepFades(fades, dt, fadeS) {
  const gone = [];
  for (const [id, f] of Object.entries(fades)) {
    const d = fadeS > 0 ? dt / fadeS : 1;
    f.fade = f.target > f.fade ? Math.min(f.target, f.fade + d) : Math.max(f.target, f.fade - d);
    if (f.target === 0 && f.fade === 0) { gone.push(id); delete fades[id]; }
  }
  return gone;
}

// Fade bytes per cell for the shader lookup texture.
export function writeFades(fades, grid, out) {
  out.fill(0);
  for (const [id, f] of Object.entries(fades)) for (const k of grid.cells[id] || []) out[k] = Math.round(f.fade * 255);
  return out;
}

export const LOD_PARS = `
uniform sampler2D uLodFade; uniform vec4 uLodGrid;  // i0, j0, ni, nj
varying vec2 vLodEN;
float lv_dither(vec2 p) { return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715)))); }  // interleaved gradient noise
float lv_cell_fade(vec2 en) {
  vec2 c = floor(en / ${CELL_M}.0) - uLodGrid.xy;
  if (c.x < 0.0 || c.y < 0.0 || c.x >= uLodGrid.z || c.y >= uLodGrid.w) return 0.0;
  return texelFetch(uLodFade, ivec2(c), 0).r;
}`;
