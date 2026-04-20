#!/usr/bin/env node
const http = require("http");
const { buildStateUrl, readHostPrefix } = require("./server-config");

const EVENT_TO_STATE = {
  SessionStart: "idle",
  SessionEnd: "sleeping",
  UserPromptSubmit: "thinking",
  PreToolUse: "working",
  PostToolUse: "working",
  PostToolUseFailure: "error",
  Stop: "attention",
  StopFailure: "error",
  SubagentStart: "juggling",
  SubagentStop: "working",
  PreCompact: "sweeping",
  PostCompact: "attention",
  Notification: "notification",
  Elicitation: "notification",
  WorktreeCreate: "carrying",
};

function readStdinJson() {
  return new Promise((resolve) => {
    let data = "";
    process.stdin.setEncoding("utf8");
    process.stdin.on("data", (chunk) => { data += chunk; });
    process.stdin.on("end", () => {
      try {
        resolve(JSON.parse(data || "{}"));
      } catch {
        resolve({});
      }
    });
    process.stdin.resume();
  });
}

function postJson(url, body) {
  const parsed = new URL(url);
  const payload = JSON.stringify(body);
  const req = http.request({
    hostname: parsed.hostname,
    port: parsed.port,
    path: parsed.pathname,
    method: "POST",
    timeout: 150,
    headers: {
      "Content-Type": "application/json",
      "Content-Length": Buffer.byteLength(payload),
    },
  }, (res) => {
    res.resume();
    res.on("end", () => process.exit(0));
  });
  req.on("error", () => process.exit(0));
  req.on("timeout", () => {
    req.destroy();
    process.exit(0);
  });
  req.end(payload);
}

async function main() {
  const event = process.argv[2];
  const state = EVENT_TO_STATE[event];
  if (!state) process.exit(0);

  const payload = await readStdinJson();
  const body = {
    agent_id: "claude-code",
    event,
    state,
    session_id: payload.session_id || "default",
    session_title: payload.session_title || null,
    cwd: payload.cwd || "",
    host: readHostPrefix(),
  };
  postJson(buildStateUrl(), body);
}

main();
