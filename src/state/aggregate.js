const { MAX_ENTRIES, STALE_AFTER_MS } = require("../config");

class StateAggregator {
  constructor() {
    this.sessions = new Map();
    this.pendingPermission = null;
    this.totalTokens = 0;
    this.tokensToday = 0;
    this.lastCompletedAt = 0;
    this.ownerName = null;
  }

  applyStateEvent(event) {
    const now = Date.now();
    const sessionId = event.session_id || "default";
    const state = event.state || "idle";
    const message = this.#buildMessage(event, state);
    const session = this.sessions.get(sessionId) || {
      id: sessionId,
      state: "idle",
      lastEvent: null,
      updatedAt: now,
      message: "",
      title: null,
      cwd: "",
      waiting: false,
      running: false,
    };

    session.state = state;
    session.lastEvent = event.event || null;
    session.updatedAt = now;
    session.message = message;
    session.title = event.session_title || session.title || null;
    session.cwd = event.cwd || session.cwd || "";
    session.running = this.#isRunningState(state);
    if (state === "attention" || event.event === "Stop") {
      session.waiting = true;
    } else if (event.event === "PostToolUse" || event.event === "PostToolUseFailure" || event.event === "SessionEnd") {
      session.waiting = false;
    }

    if (state === "happy" || event.event === "Notification") {
      this.lastCompletedAt = now;
    }
    if (event.event === "SessionEnd") {
      session.running = false;
      session.waiting = false;
      if (state === "sleeping") {
        this.sessions.delete(sessionId);
        this.#reconcilePendingPermission(sessionId);
        return;
      }
    } else {
      this.sessions.set(sessionId, session);
    }
  }

  setPendingPermission(permission) {
    this.pendingPermission = {
      ...permission,
      createdAt: Date.now(),
      message: this.#formatToolMessage(permission.toolName, permission.toolInput),
    };

    const session = this.sessions.get(permission.sessionId || "default") || {
      id: permission.sessionId || "default",
      state: "attention",
      lastEvent: "PermissionRequest",
      updatedAt: Date.now(),
      message: "",
      title: null,
      cwd: "",
      waiting: false,
      running: false,
    };
    session.state = "attention";
    session.lastEvent = "PermissionRequest";
    session.updatedAt = Date.now();
    session.message = this.pendingPermission.message;
    session.waiting = true;
    this.sessions.set(session.id, session);
  }

  clearPendingPermission(id) {
    if (!this.pendingPermission) return;
    if (!id || this.pendingPermission.id === id) {
      const sessionId = this.pendingPermission.sessionId || "default";
      this.pendingPermission = null;
      const session = this.sessions.get(sessionId);
      if (session) {
        session.waiting = false;
        if (!session.running) session.state = "idle";
        session.updatedAt = Date.now();
      }
    }
  }

  markPermissionHandled(sessionId) {
    const session = this.sessions.get(sessionId || "default");
    if (!session) return;
    session.waiting = false;
    session.updatedAt = Date.now();
    if (session.running) session.state = "working";
    else session.state = "idle";
  }

  getHeartbeat() {
    this.#expireStaleSessions();
    const sessions = [...this.sessions.values()].sort((a, b) => b.updatedAt - a.updatedAt);
    const running = sessions.filter((session) => session.running).length;
    const waiting = this.pendingPermission ? 1 : sessions.filter((session) => session.waiting).length;
    const total = sessions.length;
    const msg = this.pendingPermission
      ? this.pendingPermission.message
      : (sessions[0] ? sessions[0].message : "No Claude connected");
    const entries = [];
    if (this.pendingPermission) entries.push(this.pendingPermission.message);
    for (const session of sessions) {
      if (entries.length >= MAX_ENTRIES) break;
      if (!session.message) continue;
      if (entries.includes(session.message)) continue;
      entries.push(session.message);
    }
    const heartbeat = {
      total,
      running,
      waiting,
      msg,
      entries,
      tokens: this.totalTokens,
      tokens_today: this.tokensToday,
      completed: Date.now() - this.lastCompletedAt < 4000,
    };
    if (this.pendingPermission) {
      heartbeat.prompt = {
        id: this.pendingPermission.id,
        tool: this.pendingPermission.toolName,
        hint: this.pendingPermission.hint,
      };
    }
    return heartbeat;
  }

  getOwnerName() {
    return this.ownerName;
  }

  setOwnerName(name) {
    if (typeof name === "string" && name.trim()) this.ownerName = name.trim();
  }

  getStatsSnapshot() {
    return {
      sessions: this.sessions.size,
      pendingPermission: this.pendingPermission ? this.pendingPermission.id : null,
      tokensToday: this.tokensToday,
    };
  }

  #reconcilePendingPermission(sessionId) {
    if (this.pendingPermission && this.pendingPermission.sessionId === sessionId) {
      this.pendingPermission = null;
    }
  }

  #expireStaleSessions() {
    const cutoff = Date.now() - STALE_AFTER_MS;
    for (const [id, session] of this.sessions.entries()) {
      if (session.updatedAt < cutoff) {
        this.sessions.delete(id);
      }
    }
    if (this.pendingPermission && this.pendingPermission.createdAt < cutoff) {
      this.pendingPermission = null;
    }
  }

  #isRunningState(state) {
    return state === "thinking" || state === "working" || state === "juggling" || state === "conducting" || state === "carrying" || state === "sweeping";
  }

  #buildMessage(event, state) {
    const title = event.session_title || "Claude Code";
    if (state === "thinking") return `${title}: thinking`;
    if (state === "working") return `${title}: working`;
    if (state === "attention") return `${title}: approval needed`;
    if (state === "juggling") return `${title}: subagent running`;
    if (state === "sweeping") return `${title}: compacting`;
    if (state === "carrying") return `${title}: worktree`;
    if (state === "notification") return `${title}: notification`;
    if (state === "error") return `${title}: tool failed`;
    if (state === "sleeping") return `${title}: ended`;
    return `${title}: idle`;
  }

  #formatToolMessage(toolName, toolInput) {
    const input = toolInput && typeof toolInput === "object" ? toolInput : {};
    if (typeof input.command === "string" && input.command.trim()) {
      return `approve: ${toolName} ${input.command.trim().slice(0, 40)}`;
    }
    return `approve: ${toolName}`;
  }
}

module.exports = {
  StateAggregator,
};
