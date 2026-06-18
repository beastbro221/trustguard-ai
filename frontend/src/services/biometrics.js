// services/biometrics.js — Frontend behavioral biometrics collectors.
// Captures keystroke cadence, mouse dynamics, and device fingerprint.
// Sends snapshots to backend every 60s during active sessions.

// ── Keystroke Tracker ────────────────────────────────────────────────────────

export class KeystrokeTracker {
  constructor() {
    this.dwellTimes = [];
    this.flightTimes = [];
    this._lastKeyUp = 0;
    this._keyDownTimes = {};
    this._onKeyDown = this._handleKeyDown.bind(this);
    this._onKeyUp = this._handleKeyUp.bind(this);
  }

  start() {
    document.addEventListener("keydown", this._onKeyDown);
    document.addEventListener("keyup", this._onKeyUp);
  }

  stop() {
    document.removeEventListener("keydown", this._onKeyDown);
    document.removeEventListener("keyup", this._onKeyUp);
  }

  _handleKeyDown(e) {
    if (!this._keyDownTimes[e.code]) {
      this._keyDownTimes[e.code] = performance.now();
    }
  }

  _handleKeyUp(e) {
    const downTime = this._keyDownTimes[e.code];
    if (downTime) {
      const dwell = performance.now() - downTime;
      this.dwellTimes.push(Math.round(dwell));
      delete this._keyDownTimes[e.code];

      if (this._lastKeyUp > 0) {
        const flight = performance.now() - this._lastKeyUp;
        this.flightTimes.push(Math.round(flight));
      }
      this._lastKeyUp = performance.now();
    }
  }

  getSnapshot() {
    const data = {
      dwell_times: this.dwellTimes.slice(-50),
      flight_times: this.flightTimes.slice(-50),
    };
    this.dwellTimes = [];
    this.flightTimes = [];
    return data;
  }
}

// ── Mouse Tracker ────────────────────────────────────────────────────────────

export class MouseTracker {
  constructor() {
    this.speeds = [];
    this.clickIntervals = [];
    this._lastPos = null;
    this._lastMoveTime = 0;
    this._lastClickTime = 0;
    this._onMove = this._handleMove.bind(this);
    this._onClick = this._handleClick.bind(this);
  }

  start() {
    document.addEventListener("mousemove", this._onMove);
    document.addEventListener("click", this._onClick);
  }

  stop() {
    document.removeEventListener("mousemove", this._onMove);
    document.removeEventListener("click", this._onClick);
  }

  _handleMove(e) {
    const now = performance.now();
    if (this._lastPos && this._lastMoveTime) {
      const dx = e.clientX - this._lastPos.x;
      const dy = e.clientY - this._lastPos.y;
      const dist = Math.sqrt(dx * dx + dy * dy);
      const dt = now - this._lastMoveTime;
      if (dt > 10) {
        this.speeds.push(Math.round((dist / dt) * 1000) / 1000);
      }
    }
    this._lastPos = { x: e.clientX, y: e.clientY };
    this._lastMoveTime = now;
  }

  _handleClick() {
    const now = performance.now();
    if (this._lastClickTime > 0) {
      this.clickIntervals.push(Math.round(now - this._lastClickTime));
    }
    this._lastClickTime = now;
  }

  getSnapshot() {
    const data = {
      speeds: this.speeds.slice(-30),
      click_intervals: this.clickIntervals.slice(-20),
    };
    this.speeds = [];
    this.clickIntervals = [];
    return data;
  }
}

// ── Device Fingerprint ───────────────────────────────────────────────────────

export class DeviceFingerprint {
  static async collect() {
    let canvasHash = "";
    try {
      const c = document.createElement("canvas");
      const ctx = c.getContext("2d");
      ctx.textBaseline = "top";
      ctx.font = "14px Arial";
      ctx.fillText("TrustGuard FP", 2, 2);
      canvasHash = c.toDataURL().slice(-32);
    } catch (_) {}

    let webglRenderer = "", webglVendor = "";
    try {
      const c = document.createElement("canvas");
      const gl = c.getContext("webgl");
      if (gl) {
        const dbg = gl.getExtension("WEBGL_debug_renderer_info");
        if (dbg) {
          webglRenderer = gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) || "";
          webglVendor = gl.getParameter(dbg.UNMASKED_VENDOR_WEBGL) || "";
        }
      }
    } catch (_) {}

    return {
      user_agent: navigator.userAgent,
      screen_width: window.screen.width,
      screen_height: window.screen.height,
      color_depth: window.screen.colorDepth,
      timezone_offset: new Date().getTimezoneOffset(),
      language: navigator.language,
      platform: navigator.platform || "",
      hardware_concurrency: navigator.hardwareConcurrency || 0,
      canvas_hash: canvasHash,
      webgl_renderer: webglRenderer,
      webgl_vendor: webglVendor,
      touch_support: "ontouchstart" in window,
    };
  }
}

// ── Session Biometrics Manager ───────────────────────────────────────────────

export class BiometricsManager {
  constructor(sendFn) {
    this.keystroke = new KeystrokeTracker();
    this.mouse = new MouseTracker();
    this._sendFn = sendFn;
    this._interval = null;
  }

  start() {
    this.keystroke.start();
    this.mouse.start();
    // Send snapshot every 60 seconds
    this._interval = setInterval(() => this._sendSnapshot(), 60000);
  }

  stop() {
    this.keystroke.stop();
    this.mouse.stop();
    if (this._interval) clearInterval(this._interval);
  }

  async _sendSnapshot() {
    try {
      const data = {
        keystroke: this.keystroke.getSnapshot(),
        mouse: this.mouse.getSnapshot(),
        device: await DeviceFingerprint.collect(),
      };
      // Only send if we have meaningful data
      if (data.keystroke.dwell_times.length > 3 || data.mouse.speeds.length > 3) {
        this._sendFn(data);
      }
    } catch (_) {}
  }
}
