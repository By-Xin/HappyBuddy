#!/usr/bin/env node
const fs = require("fs");
const os = require("os");
const path = require("path");
const { buildPermissionUrl } = require("./server-config");

const SETTINGS_PATH = path.join(os.homedir(), ".claude", "settings.json");
const MARKER = "HappyBuddy cc-hook.js";
const CORE_HOOKS = [
  "SessionStart",
  "SessionEnd",
  "UserPromptSubmit",
  "PreToolUse",
  "PostToolUse",
  "PostToolUseFailure",
  "Stop",
  "StopFailure",
  "SubagentStart",
  "SubagentStop",
  "Notification",
  "Elicitation",
  "PreCompact",
  "PostCompact",
];

function readSettings() {
  try {
    return JSON.parse(fs.readFileSync(SETTINGS_PATH, "utf8"));
  } catch {
    return {};
  }
}

function writeSettings(settings) {
  fs.mkdirSync(path.dirname(SETTINGS_PATH), { recursive: true });
  fs.writeFileSync(SETTINGS_PATH, JSON.stringify(settings, null, 2), "utf8");
}

function commandEntry(command) {
  return {
    matcher: "",
    hooks: [{ type: "command", command }],
  };
}

function ensureArrayHooks(settings, event) {
  if (!settings.hooks) settings.hooks = {};
  if (!Array.isArray(settings.hooks[event])) settings.hooks[event] = [];
}

function hasCommandMarker(entry) {
  const hooks = Array.isArray(entry && entry.hooks) ? entry.hooks : [];
  return hooks.some((hook) => hook && hook.type === "command" && typeof hook.command === "string" && hook.command.includes(MARKER));
}

function hasHappyBuddyPermissionHook(entry) {
  const hooks = Array.isArray(entry && entry.hooks) ? entry.hooks : [];
  return hooks.some((hook) => hook && hook.type === "http" && typeof hook.url === "string" && hook.url === buildPermissionUrl());
}

function isPermissionHook(entry) {
  const hooks = Array.isArray(entry && entry.hooks) ? entry.hooks : [];
  return hooks.some((hook) => hook && hook.type === "http" && typeof hook.url === "string" && hook.url.includes("/permission"));
}

function main() {
  const settings = readSettings();
  const hookScript = path.resolve(__dirname, "cc-hook.js").replace(/\\/g, "/");
  const nodeBin = process.execPath.replace(/\\/g, "/");
  const command = `\"${nodeBin}\" \"${hookScript}\" $CLAUDE_HOOK_EVENT # ${MARKER}`;

  for (const event of CORE_HOOKS) {
    ensureArrayHooks(settings, event);
    const already = settings.hooks[event].some(hasCommandMarker);
    if (!already) settings.hooks[event].push(commandEntry(command.replace("$CLAUDE_HOOK_EVENT", event)));
  }

  ensureArrayHooks(settings, "PermissionRequest");
  const desiredPermissionEntry = {
    matcher: "",
    hooks: [{
      type: "http",
      url: buildPermissionUrl(),
      timeout: 600,
    }],
  };
  const permissionHooks = settings.hooks.PermissionRequest;
  const already = permissionHooks.some(hasHappyBuddyPermissionHook);
  if (!already) {
    permissionHooks.unshift(desiredPermissionEntry);
  } else {
    const existingIndex = permissionHooks.findIndex(hasHappyBuddyPermissionHook);
    if (existingIndex > 0) {
      const [entry] = permissionHooks.splice(existingIndex, 1);
      permissionHooks.unshift(entry);
    }
  }
  const firstPermissionIndex = permissionHooks.findIndex(isPermissionHook);
  if (firstPermissionIndex > 0) {
    const [entry] = permissionHooks.splice(firstPermissionIndex, 1);
    permissionHooks.unshift(entry);
  }

  writeSettings(settings);
  console.log(`HappyBuddy hooks installed at ${SETTINGS_PATH}`);
}

main();
