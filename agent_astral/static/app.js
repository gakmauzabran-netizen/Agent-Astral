const state = {
  config: null,
  presets: [],
  preset: null,
  board: {},
  events: [],
  running: false,
};

const $ = (id) => document.getElementById(id);
const STORAGE_KEY = "agent-astral.crew.v1";

function setStatus(text, kind = "") {
  const status = $("status");
  status.textContent = text;
  status.className = `status ${kind}`.trim();
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  }[char]));
}

function short(value, max = 180) {
  const text = typeof value === "string" ? value : JSON.stringify(value ?? "");
  return text.length > max ? `${text.slice(0, max)}…` : text;
}

function updateModeBadge() {
  const live = $("mode").value === "live";
  $("modeBadge").textContent = live ? "LIVE CLAUDE" : "MOCK DEMO";
  $("modeBadge").className = `badge ${live ? "live" : "mock"}`;
}

function loadPreset(id) {
  const preset = state.presets.find((candidate) => candidate.id === id) || state.presets[0];
  if (!preset) return;
  const saved = readSaved();
  if (saved && saved.presetId === id && Array.isArray(saved.crew) && saved.crew.length) {
    const leaderKey = saved.leaderKey || preset.leader_key;
    state.preset = {
      ...preset,
      agents: saved.crew.map((agent) => ({
        ...agent,
        skills: agent.skills || [],
        max_steps: 4,
      })),
      leader_key: preset.agents.some((agent) => agent.key === leaderKey)
        ? leaderKey
        : preset.leader_key,
    };
    $("mission").value = saved.mission ?? preset.mission;
    $("mode").value = saved.mode || "mock";
  } else {
    state.preset = preset;
    $("mission").value = preset.mission;
    $("mode").value = "mock";
  }
  $("preset").value = state.preset.id;
  $("leader").value = state.preset.leader_key;
  renderCrew();
  syncLeaderSelect();
  setStatus("Idle");
  saveUiState();
}

function readSaved() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
  } catch {
    return null;
  }
}

function saveUiState() {
  if (!state.preset) return;
  const payload = {
    presetId: state.preset.id,
    mission: $("mission").value,
    mode: $("mode").value,
    leaderKey: $("leader").value,
    crew: collectCrew(),
  };
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
  } catch {
    // Private mode or storage disabled: the UI still works for this session.
  }
}

function resetCrew() {
  try {
    localStorage.removeItem(STORAGE_KEY);
  } catch {
    // ignore storage errors
  }
  const preset = state.presets.find((candidate) => candidate.id === state.preset.id) || state.preset;
  state.preset = preset;
  $("preset").value = preset.id;
  $("leader").value = preset.leader_key;
  $("mission").value = preset.mission;
  $("mode").value = "mock";
  renderCrew();
  syncLeaderSelect();
  updateModeBadge();
  setStatus("Idle");
  saveUiState();
}

function renderCrew() {
  const preset = state.preset;
  $("crew").innerHTML = preset.agents
    .map((agent) => {
      const checkedSkills = agent.skills || [];
      return `
        <article class="crew-card" data-key="${escapeHtml(agent.key)}">
          <div class="crew-top">
            <input class="name" value="${escapeHtml(agent.name)}" aria-label="Agent name" />
            <label class="leader-flag">
              <input type="radio" name="leader" value="${escapeHtml(agent.key)}" ${agent.key === preset.leader_key ? "checked" : ""} />
              <span>Leader</span>
            </label>
          </div>
          <input class="role" value="${escapeHtml(agent.role)}" aria-label="Agent role" />
          <label class="mini-field">Model <input class="model" value="${escapeHtml(agent.model)}" autocomplete="off" /></label>
          <label class="mini-field">Task <textarea class="task" rows="2">${escapeHtml(agent.task || "")}</textarea></label>
          <label class="mini-field">Instructions <textarea class="instructions" rows="3">${escapeHtml(agent.instructions || "")}</textarea></label>
          <div class="skill-list">
            <span class="mini-label">Skills</span>
            ${state.config.skills
              .map(
                (skill) => `
                  <label class="skill-pill">
                    <input type="checkbox" value="${escapeHtml(skill.id)}" ${checkedSkills.includes(skill.id) ? "checked" : ""} />
                    ${escapeHtml(skill.name)}
                  </label>`
              )
              .join("")}
          </div>
        </article>`;
    })
    .join("");
}

function syncLeaderSelect() {
  const selected = $("leader").value || state.preset.leader_key;
  $("leader").innerHTML = state.preset.agents
    .map((agent) => `<option value="${escapeHtml(agent.key)}">${escapeHtml(agent.name)}</option>`)
    .join("");
  $("leader").value = selected;
  document.querySelectorAll('input[name="leader"]').forEach((radio) => {
    radio.checked = radio.value === selected;
  });
  document.querySelectorAll(".crew-card").forEach((card) => {
    card.classList.toggle("leader", card.dataset.key === selected);
  });
}

function collectCrew() {
  return [...document.querySelectorAll(".crew-card")].map((card) => ({
    key: card.dataset.key,
    name: card.querySelector(".name").value.trim(),
    role: card.querySelector(".role").value.trim(),
    model: card.querySelector(".model").value.trim(),
    task: card.querySelector(".task").value.trim(),
    instructions: card.querySelector(".instructions").value.trim(),
    skills: [...card.querySelectorAll('input[type="checkbox"]:checked')].map((input) => input.value),
    max_steps: 4,
  }));
}

function boardCard(agent) {
  return `
    <article class="agent ${agent.status}" data-agent="${escapeHtml(agent.key)}">
      <div class="agent-top">
        <div>
          <h3>${escapeHtml(agent.name)}</h3>
          <p>${escapeHtml(agent.role)}</p>
        </div>
        <div class="agent-badges">
          ${agent.isLeader ? '<span class="mini-badge">leader</span>' : ""}
          <span class="state">${escapeHtml(agent.status)}</span>
        </div>
      </div>
      <p class="current">${escapeHtml(agent.current)}</p>
      ${agent.task || agent.instructions ? `
        <div class="agent-task">
          ${agent.task ? `<p><b>Task</b> ${escapeHtml(short(agent.task, 220))}</p>` : ""}
          ${agent.instructions ? `<p><b>Instructions</b> ${escapeHtml(short(agent.instructions, 220))}</p>` : ""}
        </div>
      ` : ""}
      <div class="agent-meta">
        <span><b>${agent.steps}</b> steps</span>
        <span><b>${agent.toolCalls}</b> tools</span>
      </div>
      <div class="agent-foot">
        <code>${escapeHtml(agent.model || "model")}</code>
        <div class="chips">
          ${(agent.skills || []).map((skill) => `<span class="skill-chip">${escapeHtml(skill)}</span>`).join("")}
        </div>
      </div>
      <div class="chips">
        ${(agent.toolsUsed || []).map((tool) => `<code>${escapeHtml(tool)}</code>`).join("")}
      </div>
    </article>`;
}

function renderBoard() {
  $("agentBoard").innerHTML = Object.values(state.board).map(boardCard).join("");
  const done = Object.values(state.board).filter((agent) => agent.status === "done").length;
  const total = Object.keys(state.board).length;
  $("agentCount").textContent = `${done}/${total} done`;
}

function resetBoard(crew) {
  state.board = {};
  crew.forEach((agent) => {
    state.board[agent.key] = {
      ...agent,
      status: "idle",
      steps: 0,
      toolCalls: 0,
      current: "waiting",
      toolsUsed: [],
    };
  });
  renderBoard();
}

function patchBoard(key, changes) {
  const agent = state.board[key];
  if (!agent) return;
  if (changes.tool) {
    agent.toolsUsed = agent.toolsUsed.includes(changes.tool)
      ? agent.toolsUsed
      : [...agent.toolsUsed, changes.tool];
  }
  Object.assign(agent, changes);
  renderBoard();
}

function eventLabel(event) {
  switch (event.type) {
    case "run.started":
      return "run started";
    case "agent.started":
      return `${event.name} started`;
    case "tool.call":
      return `${event.tool} called`;
    case "tool.result":
      return `${event.tool} returned`;
    case "agent.completed":
      return `${event.name} completed`;
    case "agent.final":
      return `${event.agent} summary`;
    case "run.completed":
      return "run completed";
    case "run.error":
      return "run error";
    default:
      return event.type;
  }
}

function eventDetail(event) {
  if (event.type === "tool.call") return JSON.stringify(event.arguments, null, 2);
  if (event.type === "tool.result") return short(event.output, 700);
  if (event.type === "agent.completed") {
    return `steps: ${event.steps} • tool calls: ${event.tool_calls}${
      event.isLeader ? " • leader" : ""
    }`;
  }
  if (event.type === "agent.started") {
    const task = event.task ? `\ntask: ${short(event.task, 220)}` : "";
    const instructions = event.instructions
      ? `\ninstructions: ${short(event.instructions, 220)}`
      : "";
    return `model: ${event.model}\nskills: ${(event.skills || []).join(", ") || "none"}${
      task
    }${instructions}${event.isLeader ? "\nleader: yes" : ""}`;
  }
  if (event.type === "run.started") {
    return `leader: ${event.leader_key}\nagents: ${event.agent_count}\nmode: ${
      event.mock ? "mock" : "live"
    }`;
  }
  if (event.type === "run.completed") {
    return `leader: ${event.leader_key}\ntool calls: ${event.tool_calls}\nelapsed: ${event.elapsed_s}s`;
  }
  return "";
}

function renderEvents() {
  const box = $("events");
  if (state.events.length === 0) {
    box.innerHTML = `<p class="empty">No events yet. Run the crew to see the trail.</p>`;
    return;
  }
  box.innerHTML = state.events
    .map((event) => {
      const detail = eventDetail(event);
      return `
        <article class="event ${event.type}">
          <div class="event-top">
            <span class="event-dot"></span>
            <time>${new Date(event.ts * 1000).toLocaleTimeString()}</time>
            <code>${escapeHtml(eventLabel(event))}</code>
            ${event.agent ? `<span class="pill">${escapeHtml(event.agent)}</span>` : ""}
          </div>
          ${detail ? `<pre>${escapeHtml(detail)}</pre>` : ""}
        </article>`;
    })
    .join("");
}

function addEvent(event) {
  state.events.unshift(event);
  if (state.events.length > 80) state.events.length = 80;
  renderEvents();
}

function inlineMarkdown(text) {
  return text
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
}

function renderMarkdown(markdown) {
  const safe = escapeHtml(markdown).replace(/\r/g, "");
  const blocks = safe.split(/\n{2,}/);
  return blocks
    .map((block) => {
      const lines = block.split("\n");
      if (lines.every((line) => /^\s*[-*]\s+/.test(line))) {
        return `<ul>${lines
          .map((line) => `<li>${inlineMarkdown(line.replace(/^\s*[-*]\s+/, ""))}</li>`)
          .join("")}</ul>`;
      }
      const heading = lines.length === 1 ? lines[0].match(/^(#{1,3})\s+(.*)$/) : null;
      if (heading) {
        const level = heading[1].length;
        return `<h${level}>${inlineMarkdown(heading[2])}</h${level}>`;
      }
      return `<p>${inlineMarkdown(block.replace(/\n/g, " "))}</p>`;
    })
    .join("");
}

function handleEvent(event) {
  switch (event.type) {
    case "agent.started":
      patchBoard(event.agent, {
        status: "running",
        current: `${event.name} • starting`,
        model: event.model,
        skills: event.skills || state.board[event.agent]?.skills || [],
        instructions: event.instructions || state.board[event.agent]?.instructions || "",
        task: event.task || state.board[event.agent]?.task || "",
        isLeader: Boolean(event.is_leader),
      });
      break;
    case "tool.call":
      patchBoard(event.agent, {
        status: "running",
        current: `${event.tool}(${short(JSON.stringify(event.arguments), 110)})`,
        toolCalls: (state.board[event.agent]?.toolCalls || 0) + 1,
        tool: event.tool,
      });
      break;
    case "tool.result":
      patchBoard(event.agent, {
        current: `${event.tool} done • ${short(String(event.output).split("\n")[0], 120)}`,
      });
      break;
    case "agent.completed":
      patchBoard(event.agent, {
        status: "done",
        steps: event.steps,
        toolCalls: event.tool_calls,
        current: `completed in ${event.steps} step(s)`,
      });
      break;
    case "run.completed":
      state.running = false;
      $("run").disabled = false;
      setStatus("Complete", "ok");
      $("runMeta").textContent = `${event.agents} agents • leader ${event.leader_key} • ${
        event.tool_calls
      } tool calls • ${event.elapsed_s}s`;
      $("result").innerHTML = renderMarkdown(event.final_answer);
      break;
    case "run.error":
      state.running = false;
      $("run").disabled = false;
      setStatus("Error", "bad");
      $("result").innerHTML = `<p class="error">${escapeHtml(event.message)}</p>`;
      break;
    default:
      break;
  }
  addEvent(event);
}

async function startRun() {
  if (state.running) return;
  const mission = $("mission").value.trim();
  if (!mission) {
    setStatus("Add a mission first", "bad");
    return;
  }

  const crew = collectCrew();
  const leaderKey = $("leader").value;
  if (!crew.length) {
    setStatus("No agents configured", "bad");
    return;
  }

  const payload = {
    preset: state.preset.id,
    mission,
    leader_key: leaderKey,
    agents: crew,
    workspace: state.config.workspace,
    mock: $("mode").value === "mock",
  };

  state.running = true;
  $("run").disabled = true;
  setStatus("Running crew…", "run");
  $("result").innerHTML = `<p class="muted">The crew is running. Watch the event stream for tool calls.</p>`;
  $("runMeta").textContent = "";
  state.events = [];
  renderEvents();
  resetBoard(crew);

  try {
    const response = await fetch("/api/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!response.ok || !response.body) {
      const text = await response.text();
      let message = text;
      try {
        message = JSON.parse(text).error || text;
      } catch {
        // keep the server message
      }
      state.running = false;
      $("run").disabled = false;
      setStatus("Error", "bad");
      $("result").innerHTML = `<p class="error">${escapeHtml(message)}</p>`;
      return;
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let separator;
      while ((separator = buffer.indexOf("\n\n")) >= 0) {
        const raw = buffer.slice(0, separator);
        buffer = buffer.slice(separator + 2);
        const dataLine = raw.split("\n").find((line) => line.startsWith("data: "));
        if (!dataLine) continue;
        try {
          handleEvent(JSON.parse(dataLine.slice(6)));
        } catch {
          // Ignore malformed keep-alive frames.
        }
        if (state.running === false && $("status").textContent === "Complete") {
          await reader.cancel();
          return;
        }
      }
    }
  } catch (error) {
    state.running = false;
    $("run").disabled = false;
    setStatus("Stream interrupted", "bad");
    $("result").innerHTML = `<p class="error">${escapeHtml(error.message)}</p>`;
  }
}

async function loadConfig() {
  const response = await fetch("/api/config");
  if (!response.ok) throw new Error("config unavailable");
  state.config = await response.json();
  state.presets = state.config.presets || [];
  $("preset").innerHTML = state.presets
    .map((preset) => `<option value="${escapeHtml(preset.id)}">${escapeHtml(preset.name)}</option>`)
    .join("");
  $("preset").addEventListener("change", (event) => loadPreset(event.target.value));
  $("mode").addEventListener("change", () => {
    updateModeBadge();
    saveUiState();
  });
  $("leader").addEventListener("change", () => {
    syncLeaderSelect();
    saveUiState();
  });

  const saved = readSaved();
  const defaultPreset =
    state.presets.find((preset) => preset.id === "motorcycle_game") || state.presets[0];
  loadPreset(saved?.presetId || defaultPreset.id);
  updateModeBadge();
}

$("run").addEventListener("click", startRun);
$("reset").addEventListener("click", resetCrew);
$("mission").addEventListener("input", saveUiState);
$("mission").addEventListener("keydown", (event) => {
  if ((event.metaKey || event.ctrlKey) && event.key === "Enter") startRun();
});
$("crew").addEventListener("input", saveUiState);
$("crew").addEventListener("change", (event) => {
  if (event.target.name === "leader") {
    $("leader").value = event.target.value;
    syncLeaderSelect();
  }
  saveUiState();
});

loadConfig().catch(() => {
  $("modeBadge").textContent = "UI ERROR";
  $("modeBadge").className = "badge bad";
  setStatus("Config unavailable", "bad");
});