// mvp/biometrics.js — Frontend behavioral-biometrics collector.
//
// Captures keystroke dwell/flight times, mouse speed, and click intervals
// during a login. The payload is posted to /risk/biometrics after sign-in,
// where the backend scores it against the user's baseline.

export function createBiometricsCollector() {
  const dwell = [];
  const flight = [];
  const speeds = [];
  const clickIntervals = [];
  const downAt = {};
  let lastUp = null;
  let lastMove = null;
  let lastClick = null;

  return {
    onKeyDown(e) {
      downAt[e.code || e.key] = performance.now();
    },
    onKeyUp(e) {
      const t = performance.now();
      const k = e.code || e.key;
      if (downAt[k] != null) { dwell.push(t - downAt[k]); delete downAt[k]; }
      if (lastUp != null) flight.push(t - lastUp);
      lastUp = t;
    },
    onMouseMove(e) {
      const t = performance.now();
      if (lastMove) {
        const dt = t - lastMove.t;
        if (dt > 0) {
          const dist = Math.hypot(e.clientX - lastMove.x, e.clientY - lastMove.y);
          speeds.push(dist / dt);
        }
      }
      lastMove = { t, x: e.clientX, y: e.clientY };
    },
    onClick() {
      const t = performance.now();
      if (lastClick != null) clickIntervals.push(t - lastClick);
      lastClick = t;
    },
    payload() {
      return {
        dwell_times: dwell.slice(-60),
        flight_times: flight.slice(-60),
        mouse_speeds: speeds.slice(-60),
        click_intervals: clickIntervals.slice(-30),
      };
    },
    hasData() {
      return dwell.length > 0 || speeds.length > 0;
    },
  };
}
