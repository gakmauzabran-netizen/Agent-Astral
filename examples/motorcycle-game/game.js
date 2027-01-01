(() => {
  "use strict";

  const canvas = document.getElementById("game");
  const ctx = canvas.getContext("2d");
  const startScreen = document.getElementById("start-screen");
  const gameOverScreen = document.getElementById("game-over-screen");
  const finalScoreEl = document.getElementById("final-score");
  const bestScoreEl = document.getElementById("best");
  const scoreEl = document.getElementById("score");
  const bestEl = document.getElementById("best");
  const speedEl = document.getElementById("speed");
  const startBtn = document.getElementById("start-btn");
  const restartBtn = document.getElementById("restart-btn");

  const WIDTH = 960;
  const HEIGHT = 540;
  const ROAD_LEFT = 230;
  const ROAD_RIGHT = 730;
  const ROAD_WIDTH = ROAD_RIGHT - ROAD_LEFT;
  const BIKE_W = 34;
  const BIKE_H = 66;
  const BIKE_Y = HEIGHT - 118;
  const BEST_KEY = "agent-astral-motor-best";

  const state = {
    mode: "start",
    score: 0,
    best: Number(localStorage.getItem(BEST_KEY) || 0),
    speed: 5,
    distance: 0,
    spawnTimer: 45,
    coinTimer: 30,
    obstacles: [],
    coins: [],
    keys: new Set(),
    lastTs: 0,
    bikeX: WIDTH / 2,
    bikeTargetX: WIDTH / 2,
    raf: 0,
  };

  function showScreen(screen) {
    startScreen.classList.toggle("hidden", screen !== "start");
    gameOverScreen.classList.toggle("hidden", screen !== "over");
  }

  function reset() {
    state.score = 0;
    state.speed = 5;
    state.distance = 0;
    state.spawnTimer = 45;
    state.coinTimer = 30;
    state.obstacles = [];
    state.coins = [];
    state.bikeX = WIDTH / 2;
    state.bikeTargetX = WIDTH / 2;
    state.keys.clear();
    scoreEl.textContent = "0";
    speedEl.textContent = "1.0x";
  }

  function start() {
    reset();
    state.mode = "playing";
    showScreen(null);
    state.lastTs = performance.now();
    if (!state.raf) state.raf = requestAnimationFrame(loop);
  }

  function gameOver() {
    state.mode = "over";
    if (state.score > state.best) {
      state.best = state.score;
      localStorage.setItem(BEST_KEY, String(state.best));
    }
    bestScoreEl.textContent = String(state.best);
    bestEl.textContent = String(state.best);
    finalScoreEl.textContent = String(state.score);
    showScreen("over");
  }

  function spawnObstacle() {
    const w = 42 + Math.random() * 26;
    const h = 28 + Math.random() * 18;
    const x = ROAD_LEFT + 12 + Math.random() * (ROAD_WIDTH - w - 24);
    state.obstacles.push({ x, y: -h, w, h });
  }

  function spawnCoin() {
    const x = ROAD_LEFT + 24 + Math.random() * (ROAD_WIDTH - 48);
    state.coins.push({ x, y: -20, r: 12, phase: Math.random() * Math.PI * 2 });
  }

  function overlaps(a, b, padX = 4, padY = 6) {
    return !(
      a.x + padX > b.x + b.w ||
      a.x + a.w - padX < b.x ||
      a.y + padY > b.y + b.h ||
      a.y + a.h - padY < b.y
    );
  }

  function update(dt) {
    state.distance += state.speed * dt * 60;
    state.speed = Math.min(24, 5 + state.distance / 900);
    speedEl.textContent = (state.speed / 5).toFixed(1) + "x";

    if (state.keys.has("ArrowLeft") || state.keys.has("a")) {
      state.bikeTargetX -= 420 * dt;
    }
    if (state.keys.has("ArrowRight") || state.keys.has("d")) {
      state.bikeTargetX += 420 * dt;
    }
    state.bikeTargetX = Math.max(
      ROAD_LEFT + BIKE_W / 2,
      Math.min(ROAD_RIGHT - BIKE_W / 2, state.bikeTargetX),
    );
    state.bikeX += (state.bikeTargetX - state.bikeX) * Math.min(1, dt * 14);

    state.spawnTimer -= dt * 60;
    if (state.spawnTimer <= 0) {
      spawnObstacle();
      state.spawnTimer = Math.max(28, 78 - state.distance / 120);
    }

    state.coinTimer -= dt * 60;
    if (state.coinTimer <= 0) {
      spawnCoin();
      state.coinTimer = 45 + Math.random() * 55;
    }

    for (const obstacle of state.obstacles) {
      obstacle.y += state.speed * dt * 60 * 1.15;
    }
    state.obstacles = state.obstacles.filter((obstacle) => obstacle.y < HEIGHT + 80);

    for (const coin of state.coins) {
      coin.y += state.speed * dt * 60 * 0.85;
      coin.phase += dt * 0.1;
    }
    state.coins = state.coins.filter((coin) => coin.y < HEIGHT + 40);

    const bike = { x: state.bikeX - BIKE_W / 2, y: BIKE_Y, w: BIKE_W, h: BIKE_H };
    for (const obstacle of state.obstacles) {
      if (overlaps(bike, obstacle)) {
        state.obstacles = state.obstacles.filter((item) => item !== obstacle);
        gameOver();
        return;
      }
    }

    for (const coin of state.coins) {
      const dx = state.bikeX - coin.x;
      const dy = BIKE_Y + BIKE_H / 2 - coin.y;
      const reach = BIKE_W * 0.9 + coin.r;
      if (dx * dx + dy * dy <= reach * reach) {
        state.coins = state.coins.filter((item) => item !== coin);
        state.score += 10;
        scoreEl.textContent = String(state.score);
      }
    }

    state.score += Math.floor(dt * 60 * state.speed * 0.35);
    scoreEl.textContent = String(state.score);
  }

  function roundRect(x, y, w, h, r) {
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, r);
  }

  function drawRoad() {
    ctx.fillStyle = "#0a1020";
    ctx.fillRect(0, 0, WIDTH, HEIGHT);
    ctx.fillStyle = "#1b2740";
    ctx.fillRect(ROAD_LEFT, 0, ROAD_WIDTH, HEIGHT);
    ctx.fillStyle = "#0b1120";
    ctx.fillRect(0, 0, ROAD_LEFT, HEIGHT);
    ctx.fillRect(ROAD_RIGHT, 0, WIDTH - ROAD_RIGHT, HEIGHT);

    ctx.strokeStyle = "rgba(255,255,255,0.16)";
    ctx.lineWidth = 2;
    ctx.strokeRect(ROAD_LEFT + 1, 1, ROAD_WIDTH - 2, HEIGHT - 2);

    const offset = state.distance * 12 % 80;
    ctx.strokeStyle = "#f6c85f";
    ctx.lineWidth = 6;
    for (let y = -80 + offset; y < HEIGHT + 80; y += 80) {
      ctx.beginPath();
      ctx.moveTo(WIDTH / 2, y);
      ctx.lineTo(WIDTH / 2, y + 40);
      ctx.stroke();
    }
  }

  function drawBike() {
    const x = state.bikeX - BIKE_W / 2;
    const y = BIKE_Y;
    ctx.save();
    ctx.shadowColor = "rgba(110, 231, 255, 0.8)";
    ctx.shadowBlur = 18;
    ctx.fillStyle = "#6ee7ff";
    roundRect(x + 6, y + 10, BIKE_W - 12, BIKE_H - 26, 12);
    ctx.fill();
    ctx.shadowBlur = 0;
    ctx.fillStyle = "#0b1120";
    roundRect(x + 2, y + 4, 10, 22, 4);
    ctx.fill();
    roundRect(x + BIKE_W - 12, y + 4, 10, 22, 4);
    ctx.fill();
    ctx.fillStyle = "#a78bfa";
    ctx.fillRect(x + BIKE_W / 2 - 5, y + 8, 10, 8);
    ctx.restore();
  }

  function drawObstacle(obstacle) {
    ctx.fillStyle = "#fb7185";
    roundRect(obstacle.x, obstacle.y, obstacle.w, obstacle.h, 8);
    ctx.fill();
    ctx.fillStyle = "#0b1120";
    ctx.fillRect(obstacle.x + 6, obstacle.y + 6, 10, 8);
    ctx.fillRect(obstacle.x + obstacle.w - 16, obstacle.y + 6, 10, 8);
  }

  function drawCoin(coin) {
    ctx.save();
    ctx.translate(coin.x, coin.y);
    ctx.rotate(Math.sin(coin.phase) * 0.25);
    ctx.fillStyle = "#f6c85f";
    ctx.beginPath();
    ctx.arc(0, 0, coin.r, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#0b1120";
    ctx.fillRect(-2, -5, 4, 10);
    ctx.restore();
  }

  function draw() {
    drawRoad();
    for (const coin of state.coins) drawCoin(coin);
    for (const obstacle of state.obstacles) drawObstacle(obstacle);
    drawBike();
  }

  function loop(ts) {
    if (!state.lastTs) state.lastTs = ts;
    const dt = Math.min(0.05, (ts - state.lastTs) / 1000);
    state.lastTs = ts;
    if (state.mode === "playing") update(dt);
    draw();
    state.raf = requestAnimationFrame(loop);
  }

  startBtn.addEventListener("click", start);
  restartBtn.addEventListener("click", start);

  window.addEventListener("keydown", (event) => {
    if (["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "a", "d", "A", "D"].includes(event.key)) {
      event.preventDefault();
    }
    state.keys.add(event.key);
    if (event.key === " " || event.key === "Enter") {
      if (state.mode !== "playing") start();
    }
  });
  window.addEventListener("keyup", (event) => state.keys.delete(event.key));

  function pointerX(event) {
    const rect = canvas.getBoundingClientRect();
    const x = ((event.clientX - rect.left) / rect.width) * WIDTH;
    return Math.max(ROAD_LEFT + BIKE_W / 2, Math.min(ROAD_RIGHT - BIKE_W / 2, x));
  }

  canvas.addEventListener("pointerdown", (event) => {
    state.bikeTargetX = pointerX(event);
  });
  canvas.addEventListener("pointermove", (event) => {
    if (state.mode === "playing") state.bikeTargetX = pointerX(event);
  });

  bestScoreEl.textContent = String(state.best);
  bestEl.textContent = String(state.best);
  showScreen("start");
  state.raf = requestAnimationFrame(loop);

  window.motorcycleGame = {
    get state() {
      return state.mode;
    },
    get score() {
      return state.score;
    },
    start,
  };
})();
