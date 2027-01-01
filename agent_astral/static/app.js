const state = {
  config: null,
  agents: {},
  events: [],
  running: false,
  source: null,
};

const $ = (id) => document.getElementById(id);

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

function renderTools(tools) {
  $("toolList").innerHTML = tools
    .map(
      (tool) => `
        <div class="tool">
          <code>${escapeHtml(tool.name)}</code>
          <span>${escapeHtml(tool.description)}</span>
          <span class="risk ${escapeHtml(tool.risk)}">${escapeHtml(tool.risk)}</span>
        </div>`
    )
    .join("");
}

function agentCard(key) {
  const agent = state.agents[key];
  if (!agent) return "";
  return `
    <article class="agent ${agent.status}" data-agent="${key}">
      <div class="agent-top">
        <div>
          <h3>${escapeHtml(agent.name)}</h3>
          <p>${escapeHtml(agent.role)}</p>
        </div>
        <span class="state">${escapeHtml(agent.status)}</span>
      </div>
      <p class="current">${escapeHtml(agent.current)}</p>
      <div class="agent-meta">
        <span><b>${agent.steps}</b> steps</span>
        <span><b>${agent.toolCalls}</b> tools</span>
      </div>
      <div class="chips">
        ${agent.toolsUsed.map((tool) => `<code>${escapeHtml(tool)}</code>`).join("")}
      </div>
    </article>`;
}

function renderAgents() {
  $("agentBoard").innerHTML = Object.values(state.agents).map(agentCard).join("");
  const done = Object.values(state.agents).filter((agent) => agent.status === "done").length;
  const total = Object.keys(state.agents).length;
  $("agentCount").textContent = `${done}/${total} done`;
}

function patchAgent(key, changes) {
  const agent = state.agents[key];
  if (!agent) return;
  if (changes.tool) {
    agent.toolsUsed = agent.toolsUsed.includes(changes.tool)
      ? agent.toolsUsed
      : [...agent.toolsUsed, changes.tool];
  }
  Object.assign(agent, changes);
  renderAgents();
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
    return `steps: ${event.steps} • tool calls: ${event.tool_calls}`;
  }
  if (event.type === "run.started") {
    return `model: ${event.model}\nmode: ${event.mock ? "mock" : "live"}`;
  }
  if (event.type === "run.completed") {
    return `tool calls: ${event.tool_calls}\nelapsed: ${event.elapsed_s}s`;
  }
  return "";
}

function renderEvents() {
  const box = $("events");
  if (state.events.length === 0) {
    box.innerHTML = `<p class="empty">No events yet. Run the board to see tool calls.</p>`;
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
  if (state.events.length > 60) state.events.length = 60;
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
      patchAgent(event.agent, {
        status: "running",
        current: `${event.name} • starting`,
      });
      break;
    case "tool.call":
      patchAgent(event.agent, {
        status: "running",
        current: `${event.tool}(${short(JSON.stringify(event.arguments), 110)})`,
        toolCalls: state.agents[event.agent].toolCalls + 1,
        tool: event.tool,
      });
      break;
    case "tool.result":
      patchAgent(event.agent, {
        current: `${event.tool} done • ${short(String(event.output).split("\n")[0], 120)}`,
      });
      break;
    case "agent.completed":
      patchAgent(event.agent, {
        status: "done",
        steps: event.steps,
        toolCalls: event.tool_calls,
        current: `completed in ${event.steps} step(s)`,
      });
      break;
    case "run.completed":
      state.running = false;
      if (state.source) state.source.close();
      state.source = null;
      $("run").disabled = false;
      setStatus("Complete", "ok");
      $("runMeta").textContent = `${event.agents} agents • ${event.tool_calls} tool calls • ${event.elapsed_s}s`;
      $("result").innerHTML = renderMarkdown(event.final_answer);
      break;
    case "run.error":
      state.running = false;
      if (state.source) state.source.close();
      state.source = null;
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
  const task = $("task").value.trim();
  if (!task) {
    setStatus("Add a task first", "bad");
    return;
  }

  state.running = true;
  $("run").disabled = true;
  setStatus("Running agents…", "run");
  $("result").innerHTML = `<p class="muted">The board is running. Watch the event stream for tool calls.</p>`;
  $("runMeta").textContent = "";
  state.events = [];
  renderEvents();

  Object.values(state.agents).forEach((agent) => {
    agent.status = "idle";
    agent.steps = 0;
    agent.toolCalls = 0;
    agent.current = "waiting";
    agent.toolsUsed = [];
  });
  renderAgents();

  const params = new URLSearchParams({
    task,
    model: $("model").value,
    mock: "auto",
  });
  const source = new EventSource(`/api/stream?${params.toString()}`);
  state.source = source;
  source.onmessage = (message) => {
    let event;
    try {
      event = JSON.parse(message.data);
    } catch {
      return;
    }
    handleEvent(event);
  };
  source.onerror = () => {
    if (state.running) {
      state.running = false;
      $("run").disabled = false;
      setStatus("Stream interrupted", "bad");
      state.source = null;
    }
  };
}

async function loadConfig() {
  const response = await fetch("/api/config");
  if (!response.ok) throw new Error("config unavailable");
  state.config = await response.json();
  $("model").value = state.config.model;
  $("modeBadge").textContent = state.config.mock ? "MOCK MODEL" : "LIVE CLAUDE";
  $("modeBadge").className = `badge ${state.config.mock ? "mock" : "live"}`;
  $("modelBadge").textContent = state.config.model;
  renderTools(state.config.tools);

  state.agents = {};
  state.config.agents.forEach((agent) => {
    state.agents[agent.key] = {
      ...agent,
      status: "idle",
      steps: 0,
      toolCalls: 0,
      current: "waiting",
      toolsUsed: [],
    };
  });
  renderAgents();
}

$("run").addEventListener("click", startRun);
$("task").addEventListener("keydown", (event) => {
  if ((event.metaKey || event.ctrlKey) && event.key === "Enter") startRun();
});

loadConfig().catch(() => {
  $("modeBadge").textContent = "UI ERROR";
  $("modeBadge").className = "badge bad";
  setStatus("Config unavailable", "bad");
});