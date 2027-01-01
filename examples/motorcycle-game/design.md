# Game design brief

Build a playable motorcycle endless-run game with a canvas, steering, traffic, coins, score, best score, restart, and a QA report. Use four agents: a director/lead, an engineer, an art director, and a QA engineer. The lead coordinates; the engineer produces game.js, the art director produces style.css, and QA verifies the slice.

Game Director (Lead planning, scope, and acceptance criteria) — task: Define the motorcycle game loop, scope, controls, scoring, art direction, and acceptance criteria for a four-agent build. — instructions: You are the lead. Coordinate the crew, define the core loop and acceptance criteria, and make sure the engineer and art director have a clear brief. Do not write the final game code. — skills: game-design

Engineer (Implement the playable canvas game) — task: Implement the playable canvas game in game.js: start/play/restart, steering, traffic, coins, scoring, best score, collision, and a responsive canvas. — instructions: You are the engineer. Produce a complete, self-contained game.js with a game loop, keyboard and pointer steering, traffic, coins, score, best score, collision, and restart. Use no external assets or build step. Return the code in one javascript code fence. — skills: javascript, canvas-game

Art Director (Visual direction, CSS, HUD, and overlays) — task: Create the visual direction and complete style.css: night neon palette, HUD, start/game-over overlays, motorcycle/road styling, and responsive layout. — instructions: You are the art director. Produce a complete style.css with a coherent night palette, neon accents, a clear HUD, start/game-over overlays, and responsive layout. Do not include external images. Return the CSS in one css code fence. — skills: art-direction, ui-craft

QA Engineer (Verify the build and report acceptance) — task: Review the generated motorcycle game and produce a QA report covering start/play/restart, steering, coins, collision, best score, responsive layout, and syntax/play smoke checks. — instructions: You are the QA engineer. Review the generated slice and produce a concrete QA report. Separate static checks, automated checks, and manual playtest observations. The runner will append automated verification results; do not claim a browser pass that was not observed. — skills: qa-playtest, code-review

## Direction

Make a short, readable endless runner: one road, one motorcycle, traffic,
coins, score, best score, and restart. The player fantasy is quick, slightly
dangerous city commuting. Keep the first playable slice complete rather than
expanding scope.

## Acceptance criteria

- Start, play, and restart all work from the page.
- Steering works with keyboard and pointer/touch.
- Coins increase score; traffic collision ends the run.
- Best score persists locally.
- The game runs without a build step or external assets.
- The QA report records checks and any residual risk.
