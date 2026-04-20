const { StateAggregator } = require("./state/aggregate");
const { PermissionBridge } = require("./bridge/permissions");
const { initServer } = require("./server");
const { SerialBridge } = require("./transports/serial");

async function main() {
  const stateAggregator = new StateAggregator();
  const permissionBridge = new PermissionBridge({ stateAggregator, logger: console });
  const server = initServer({ stateAggregator, permissionBridge, logger: console });
  const serial = new SerialBridge({ stateAggregator, permissionBridge, logger: console });

  await server.start();
  await serial.start();

  const cleanup = async () => {
    clearInterval(debugTimer);
    await serial.stop();
    await server.stop();
    process.exit(0);
  };

  process.on("SIGINT", cleanup);
  process.on("SIGTERM", cleanup);

  const debugTimer = setInterval(() => {
    const snapshot = stateAggregator.getStatsSnapshot();
    console.log("HappyBuddy stats:", JSON.stringify(snapshot));
  }, 15000);
}

main().catch((error) => {
  console.error("HappyBuddy failed:", error);
  process.exit(1);
});
