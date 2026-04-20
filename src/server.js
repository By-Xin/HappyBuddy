const http = require("http");
const { APP_ID, SERVER_HEADER, STATE_PATH, PERMISSION_PATH, DEFAULT_PORT } = require("./config");
const { getPortCandidates, writeRuntimeConfig, clearRuntimeConfig } = require("./runtime-config");

function initServer({ stateAggregator, permissionBridge, logger }) {
  let server = null;
  let activePort = null;

  function sendJson(res, statusCode, payload) {
    const body = JSON.stringify(payload);
    res.writeHead(statusCode, {
      "Content-Type": "application/json",
      [SERVER_HEADER]: APP_ID,
    });
    res.end(body);
  }

  function handleState(req, res) {
    let body = "";
    req.on("data", (chunk) => {
      body += chunk;
      if (body.length > 64 * 1024) req.destroy();
    });
    req.on("end", () => {
      let data;
      try {
        data = JSON.parse(body || "{}");
      } catch {
        sendJson(res, 400, { error: "bad json" });
        return;
      }

      stateAggregator.applyStateEvent(data);
      if (data.event === "PostToolUse" || data.event === "PostToolUseFailure" || data.event === "Stop") {
        permissionBridge.resolveAnsweredInTerminal(data.session_id || "default");
      }
      sendJson(res, 200, { ok: true, app: APP_ID, port: activePort || DEFAULT_PORT });
    });
  }

  function handlePermission(req, res) {
    let body = "";
    req.on("data", (chunk) => {
      body += chunk;
      if (body.length > 512 * 1024) req.destroy();
    });
    req.on("end", () => {
      let data;
      try {
        data = JSON.parse(body || "{}");
      } catch {
        sendJson(res, 400, { error: "bad json" });
        return;
      }

      const requestId = typeof data.request_id === "string"
        ? data.request_id
        : `req_${Date.now()}`;
      const toolName = typeof data.tool_name === "string" ? data.tool_name : "Unknown";
      const toolInput = data.tool_input && typeof data.tool_input === "object" ? data.tool_input : {};
      const sessionId = typeof data.session_id === "string" ? data.session_id : "default";
      permissionBridge.registerRequest({
        id: requestId,
        sessionId,
        toolName,
        toolInput,
        response: res,
      });
      logger.log(`HappyBuddy permission pending: ${toolName} (${requestId})`);
    });
  }

  async function start() {
    const ports = getPortCandidates();
    let index = 0;

    server = http.createServer((req, res) => {
      if (req.method === "GET" && req.url === STATE_PATH) {
        sendJson(res, 200, { ok: true, app: APP_ID, port: activePort || DEFAULT_PORT });
        return;
      }
      if (req.method === "POST" && req.url === STATE_PATH) {
        handleState(req, res);
        return;
      }
      if (req.method === "POST" && req.url === PERMISSION_PATH) {
        handlePermission(req, res);
        return;
      }
      sendJson(res, 404, { error: "not found" });
    });

    await new Promise((resolve, reject) => {
      const tryListen = () => {
        const port = ports[index] || DEFAULT_PORT;
        server.once("error", onError);
        server.listen(port, "127.0.0.1", () => {
          server.removeListener("error", onError);
          activePort = port;
          writeRuntimeConfig(port);
          logger.log(`HappyBuddy server listening on 127.0.0.1:${port}`);
          resolve();
        });
      };

      const onError = (error) => {
        server.removeListener("error", onError);
        if (error.code === "EADDRINUSE" && index < ports.length - 1) {
          index += 1;
          tryListen();
          return;
        }
        reject(error);
      };

      tryListen();
    });
  }

  async function stop() {
    clearRuntimeConfig();
    if (!server) return;
    await new Promise((resolve) => server.close(() => resolve()));
  }

  function getPort() {
    return activePort || DEFAULT_PORT;
  }

  return {
    start,
    stop,
    getPort,
  };
}

module.exports = {
  initServer,
};
