const { SerialPort } = require("serialport");
const { ReadlineParser } = require("@serialport/parser-readline");
const { encodeLine, buildTimeSync, buildOwner, parseDeviceLine } = require("../bridge/device-protocol");
const { HEARTBEAT_INTERVAL_MS, DEFAULT_OWNER_NAME } = require("../config");

class SerialBridge {
  constructor({ stateAggregator, permissionBridge, logger }) {
    this.stateAggregator = stateAggregator;
    this.permissionBridge = permissionBridge;
    this.logger = logger || console;
    this.port = null;
    this.parser = null;
    this.heartbeatTimer = null;
    this.portPath = process.env.HAPPYBUDDY_SERIAL_PORT || null;
    this.baudRate = Number(process.env.HAPPYBUDDY_BAUD_RATE || 115200);
    this.ownerName = process.env.HAPPYBUDDY_OWNER || DEFAULT_OWNER_NAME;
    this.name = process.env.HAPPYBUDDY_DEVICE_NAME || "HappyBuddy";
  }

  async start() {
    const selectedPath = this.portPath || await this.#discoverPortPath();
    if (!selectedPath) {
      this.logger.log("HappyBuddy: no serial device found; bridge will stay server-only.");
      return false;
    }

    await this.#open(selectedPath);
    return true;
  }

  async stop() {
    if (this.heartbeatTimer) {
      clearInterval(this.heartbeatTimer);
      this.heartbeatTimer = null;
    }
    if (!this.port || !this.port.isOpen) return;
    await new Promise((resolve) => this.port.close(() => resolve()));
  }

  async #discoverPortPath() {
    const ports = await SerialPort.list();
    const preferred = ports.find((port) => /usb|serial|wch|cp210|ch340|tty/i.test([port.path, port.friendlyName, port.manufacturer].filter(Boolean).join(" ")));
    return preferred ? preferred.path : (ports[0] ? ports[0].path : null);
  }

  async #open(path) {
    this.port = new SerialPort({ path, baudRate: this.baudRate, autoOpen: false });
    this.parser = this.port.pipe(new ReadlineParser({ delimiter: "\n" }));
    this.parser.on("data", (line) => this.#handleLine(line.trim()));
    this.port.on("error", (error) => this.logger.error("HappyBuddy serial error:", error.message));
    this.port.on("close", () => {
      this.logger.log("HappyBuddy serial disconnected.");
      if (this.heartbeatTimer) {
        clearInterval(this.heartbeatTimer);
        this.heartbeatTimer = null;
      }
    });

    await new Promise((resolve, reject) => {
      this.port.open((error) => error ? reject(error) : resolve());
    });

    this.logger.log(`HappyBuddy serial connected: ${path}`);
    this.#send(buildTimeSync());
    this.#send(buildOwner(this.ownerName));
    this.#send({ cmd: "name", name: this.name });
    this.#sendHeartbeat();
    this.heartbeatTimer = setInterval(() => this.#sendHeartbeat(), HEARTBEAT_INTERVAL_MS);
  }

  #sendHeartbeat() {
    if (!this.port || !this.port.isOpen) return;
    this.#send(this.stateAggregator.getHeartbeat());
  }

  #send(obj) {
    if (!this.port || !this.port.isOpen) return;
    this.port.write(encodeLine(obj));
  }

  #handleLine(line) {
    if (!line) return;
    const msg = parseDeviceLine(line);
    if (!msg) return;

    if (msg.cmd === "permission" && typeof msg.id === "string") {
      const decision = msg.decision === "deny" ? "deny" : "once";
      this.permissionBridge.resolveFromDevice(msg.id, decision);
      return;
    }

    if (msg.ack === "status") {
      this.logger.log("HappyBuddy status ack:", JSON.stringify(msg.data || {}));
      return;
    }

    if (msg.cmd === "status") {
      this.#send({
        ack: "status",
        ok: true,
        data: {
          name: this.name,
          sec: false,
          sys: { up: Math.floor(process.uptime()), heap: Math.round(process.memoryUsage().heapUsed / 1024) },
        },
      });
      return;
    }

    if (msg.cmd === "owner" && typeof msg.name === "string") {
      this.ownerName = msg.name;
      this.#send({ ack: "owner", ok: true, n: 0 });
      return;
    }

    if (msg.cmd === "name" && typeof msg.name === "string") {
      this.name = msg.name;
      this.#send({ ack: "name", ok: true, n: 0 });
    }
  }
}

module.exports = {
  SerialBridge,
};
