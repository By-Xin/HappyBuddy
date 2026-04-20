class PermissionBridge {
  constructor({ stateAggregator, logger }) {
    this.stateAggregator = stateAggregator;
    this.logger = logger || console;
    this.pending = new Map();
  }

  registerRequest({ id, sessionId, toolName, toolInput, response }) {
    const hint = this.#buildHint(toolInput);
    const entry = {
      id,
      sessionId,
      toolName,
      toolInput,
      response,
      hint,
      createdAt: Date.now(),
      settled: false,
    };

    response.on("close", () => {
      if (entry.settled) return;
      this.pending.delete(id);
      this.stateAggregator.clearPendingPermission(id);
    });

    this.pending.set(id, entry);
    this.stateAggregator.setPendingPermission({
      id,
      sessionId,
      toolName,
      toolInput,
      hint,
    });
    return entry;
  }

  resolveFromDevice(id, decision) {
    const entry = this.pending.get(id);
    if (!entry) return false;
    const behavior = decision === "deny" ? "deny" : "allow";
    this.#sendDecision(entry, { behavior });
    return true;
  }

  fallbackToTerminal(id) {
    const entry = this.pending.get(id);
    if (!entry) return false;
    try {
      entry.response.destroy();
    } catch {}
    this.pending.delete(id);
    this.stateAggregator.clearPendingPermission(id);
    return true;
  }

  resolveAnsweredInTerminal(sessionId) {
    for (const [id, entry] of this.pending.entries()) {
      if (entry.sessionId !== sessionId) continue;
      entry.settled = true;
      this.pending.delete(id);
      this.stateAggregator.clearPendingPermission(id);
      if (!entry.response.writableEnded && !entry.response.destroyed) {
        try {
          entry.response.end();
        } catch {}
      }
    }
    this.stateAggregator.markPermissionHandled(sessionId);
  }

  getPendingPrompt() {
    return [...this.pending.values()][0] || null;
  }

  #sendDecision(entry, decision) {
    if (entry.settled) return;
    entry.settled = true;
    this.pending.delete(entry.id);
    this.stateAggregator.clearPendingPermission(entry.id);
    this.stateAggregator.markPermissionHandled(entry.sessionId);

    const payload = JSON.stringify({
      hookSpecificOutput: {
        hookEventName: "PermissionRequest",
        decision,
      },
    });

    if (entry.response.writableEnded || entry.response.destroyed) return;
    entry.response.writeHead(200, { "Content-Type": "application/json" });
    entry.response.end(payload);
  }

  #buildHint(toolInput) {
    if (!toolInput || typeof toolInput !== "object") return "";
    if (typeof toolInput.command === "string") return toolInput.command.slice(0, 43);
    if (typeof toolInput.file_path === "string") return toolInput.file_path.slice(0, 43);
    return JSON.stringify(toolInput).slice(0, 43);
  }
}

module.exports = {
  PermissionBridge,
};
