# Loop 38 (P5: first minute and access)

Teacher objective: the page is black until the start view stands; a view cannot be shared; without a mouse only the tour works; the camera can sink into the ground.
Acceptance: progress bar that reaches 100 % and a readable message with a way on when loading fails; copied links bring back view, time and place (bad input ignored); arrow and zoom keys, spoken place names, no glides with reduced motion; the camera stays above streets and roofs; all in the browser test.

Student:
- `web/index.html` loading screen, status line for screen readers; `web/link.js` (`#at=...`, `#view=`, `#tour=`) with `eval/link_check.mjs`.
- `web/main.js`: `keyMove`, `stayAboveGround` (a ray down through the ground meshes), reduced motion cuts instead of glides.
