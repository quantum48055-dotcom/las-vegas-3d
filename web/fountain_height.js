// Height share (0..1) of jet i at time t (loop 30): four movements that fade into each other. Pure; the same expression as
// geo/fountain.py height(), compared by eval/run_eval.py fountain_check.
export function jetHeight(jets, i, t, cfg) {
  const u = jets[i][4], r = jets[i][5], tau = 2 * Math.PI, m = cfg.move_s;
  const move = [
    () => 0.25 + 0.75 * Math.max(0, Math.sin(tau * (2 * u - t / 5))) ** 2,
    () => 0.12 + 0.88 * Math.exp(-((r - (t / 4 - Math.floor(t / 4)) * 1.3) ** 2) / 0.02),
    () => 0.2 + 0.8 * (0.5 + 0.5 * Math.sin(tau * t / 3.5 + Math.PI * (i % 2))) ** 1.5,
    () => 0.72 + 0.28 * Math.sin(tau * (3 * u + t / 2.2)),
  ];
  const k = Math.floor(t / m) % 4;
  let w = Math.min(1, Math.max(0, (t / m - Math.floor(t / m)) * m / cfg.fade_s));
  w = w * w * (3 - 2 * w);
  return move[(k + 3) % 4]() * (1 - w) + move[k]() * w;
}

// Lean of jet i at time t (loop 41): how far, as a share of its height, the top swings outward from the show's middle (minus: inward).
export function jetLean(jets, i, t, cfg) {
  const g = jets[i][3], u = jets[i][4];
  return cfg.lean[g] * Math.sin(2 * Math.PI * (t / cfg.lean_s + cfg.lean_waves[g] * u));
}
