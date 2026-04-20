const os = require("os");
const path = require("path");

const APP_ID = "happybuddy";
const SERVER_HEADER = "x-happybuddy-server";
const DEFAULT_PORT = 23421;
const PORT_COUNT = 5;
const PORTS = Array.from({ length: PORT_COUNT }, (_, i) => DEFAULT_PORT + i);
const RUNTIME_DIR = path.join(os.homedir(), ".happybuddy");
const RUNTIME_PATH = path.join(RUNTIME_DIR, "runtime.json");
const STATE_PATH = "/state";
const PERMISSION_PATH = "/permission";
const HEARTBEAT_INTERVAL_MS = 5000;
const STALE_AFTER_MS = 30000;
const MAX_ENTRIES = 8;
const DEFAULT_OWNER_NAME = process.env.HAPPYBUDDY_OWNER || os.userInfo().username || "Owner";

module.exports = {
  APP_ID,
  SERVER_HEADER,
  DEFAULT_PORT,
  PORTS,
  RUNTIME_DIR,
  RUNTIME_PATH,
  STATE_PATH,
  PERMISSION_PATH,
  HEARTBEAT_INTERVAL_MS,
  STALE_AFTER_MS,
  MAX_ENTRIES,
  DEFAULT_OWNER_NAME,
};
