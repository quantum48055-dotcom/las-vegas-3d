# Loop 36 (P5: loading and frame time)

Teacher objective: the stress lap showed 2.56 % of visible tiles late and 12 quick reloads; nothing protects a slow graphics chip from a fixed resolution.
Acceptance: with one shared 48 Mbit/s line in the simulation (before: 4 MB/s for every load) tour late tiles <= 0.5 %, stress <= 2 %, reloads fewer than 12;
resolution control settles under 24 ms without pumping, never under 0.6, and pictures for the evaluation always at full size.

Student:
- `web/stream.js aheadViews`: tiles load for four points of the coming 6 s of the tour instead of one; 14 loads in flight.
- `web/quality.js` + `data/quality.json`: drawing resolution follows the averaged frame time; `eval/quality_check.mjs` runs it against modelled chips.
- A hidden tab no longer makes the tour and the traffic jump.

Measured: tour late tiles 0.41 %, stress 1.99 % and 7 quick reloads (before 2.52 % and 12) with a stricter line model; resolution control passes all six cases. The packing of loop 35 is back with it: start load 7.36 MB.
