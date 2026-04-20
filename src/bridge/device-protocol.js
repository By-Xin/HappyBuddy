function encodeLine(obj) {
  return `${JSON.stringify(obj)}\n`;
}

function buildTimeSync(date = new Date()) {
  return {
    time: [Math.floor(date.getTime() / 1000), -date.getTimezoneOffset() * 60],
  };
}

function buildOwner(name) {
  return { cmd: "owner", name };
}

function parseDeviceLine(line) {
  try {
    return JSON.parse(line);
  } catch {
    return null;
  }
}

module.exports = {
  encodeLine,
  buildTimeSync,
  buildOwner,
  parseDeviceLine,
};
