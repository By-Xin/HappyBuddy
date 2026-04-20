const fs = require("fs");
const path = require("path");
const { PORTS, RUNTIME_DIR, RUNTIME_PATH, DEFAULT_PORT } = require("./config");

function normalizePort(value) {
  const port = Number(value);
  return Number.isInteger(port) && PORTS.includes(port) ? port : null;
}

function readRuntimeConfig() {
  try {
    const parsed = JSON.parse(fs.readFileSync(RUNTIME_PATH, "utf8"));
    const port = normalizePort(parsed && parsed.port);
    return port ? { port } : null;
  } catch {
    return null;
  }
}

function readRuntimePort() {
  const config = readRuntimeConfig();
  return config ? config.port : null;
}

function writeRuntimeConfig(port) {
  const safePort = normalizePort(port);
  if (!safePort) return false;
  fs.mkdirSync(RUNTIME_DIR, { recursive: true });
  const tmpPath = path.join(RUNTIME_DIR, `.runtime.${process.pid}.${Date.now()}.tmp`);
  fs.writeFileSync(tmpPath, JSON.stringify({ port: safePort }, null, 2), "utf8");
  fs.renameSync(tmpPath, RUNTIME_PATH);
  return true;
}

function clearRuntimeConfig() {
  try {
    fs.unlinkSync(RUNTIME_PATH);
    return true;
  } catch {
    return false;
  }
}

function getPortCandidates(preferredPort) {
  const seen = new Set();
  const ports = [];
  const add = (value) => {
    const port = normalizePort(value);
    if (!port || seen.has(port)) return;
    seen.add(port);
    ports.push(port);
  };

  add(preferredPort);
  add(readRuntimePort());
  PORTS.forEach(add);
  return ports.length ? ports : [DEFAULT_PORT];
}

module.exports = {
  normalizePort,
  readRuntimeConfig,
  readRuntimePort,
  writeRuntimeConfig,
  clearRuntimeConfig,
  getPortCandidates,
};
