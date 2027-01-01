# QA report — Motorcycle Run

## Scope

Check the playable slice: start/play/restart, steering, coins, collision,
best-score persistence, responsive layout, and script syntax.

## Checklist

- [ ] Start screen appears before the first run.
- [ ] Play starts and hides the start overlay.
- [ ] Keyboard steering stays inside the road.
- [ ] Pointer/touch steering moves toward the pointer.
- [ ] Coins are collectible and add score.
- [ ] Obstacles collide and end the run.
- [ ] Game over shows the final score.
- [ ] Best score persists in localStorage.
- [ ] Restart resets the board and overlays.
- [ ] Layout remains usable on narrow screens.
- [ ] `node --check` passes for game.js.
- [ ] Browser smoke test starts and plays.

The runner appends automated verification results after writing the artifacts.
Do not claim a browser pass that was not observed.

## Automated verification

- PASS — index.html loads style.css and game.js
- PASS — index.html has the game canvas
- PASS — game.js implements a render loop
- PASS — game.js handles keyboard and pointer input
- PASS — game.js stores a best score
- PASS — style.css defines the game frame and HUD
- PASS — game.js parses (node --check)
