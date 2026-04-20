const os = require("os");
const { DEFAULT_PORT, PERMISSION_PATH, STATE_PATH } = require("../config");
const { readRuntimePort } = require("../runtime-config");

function getPort() {
  return readRuntimePort() || DEFAULT_PORT;
}

function buildStateUrl() {
  return `http://127.0.0.1:${getPort()}${STATE_PATH}`;
}

function buildPermissionUrl() {
  return `http://127.0.0.1:${getPort()}${PERMISSION_PATH}`;
}

function readHostPrefix() {
  return os.hostname().split(".")[0];
}

module.exports = {
  getPort,
  buildStateUrl,
  buildPermissionUrl,
  readHostPrefix,
};
