const net = require("net");

console.log("Mock device helper placeholder.");
console.log("Set HAPPYBUDDY_SERIAL_PORT to a real serial port for hardware tests.");
console.log("For now validate via HTTP hooks and server logs.");

const server = net.createServer();
server.listen(0, "127.0.0.1", () => {
  const address = server.address();
  console.log(`Mock helper running on ${address.address}:${address.port}`);
});
