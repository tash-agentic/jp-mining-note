// One short request decides whether card lookups can run.
// Desktop leaves this on. A phone stays off unless AnkiConnect answers,
// which is how Kioku exposes the desktop add-on. AnkiDroid does not.
// Probe state lives in `jpmnAnkiConnectProbe` from `globals` so successful
// probes persist across flips while failures retry after a cooldown.
const JPMN_PROBE_RETRY_COOLDOWN_MS = 5000;

function jpmnProbeAnkiConnect(timeoutMs) {
  const limit = timeoutMs || 800;
  return new Promise((resolve) => {
    let settled = false;
    const finish = (ok) => {
      if (settled) {
        return;
      }
      settled = true;
      resolve(ok);
    };
    try {
      const xhr = new XMLHttpRequest();
      xhr.timeout = limit;
      xhr.addEventListener("abort", () => finish(false));
      xhr.addEventListener("error", () => finish(false));
      xhr.addEventListener("timeout", () => finish(false));
      xhr.addEventListener("load", () => {
        try {
          const response = JSON.parse(xhr.responseText);
          finish(!!response && response.error == null && Object.prototype.hasOwnProperty.call(response, "result"));
        } catch (e) {
          finish(false);
        }
      });
      xhr.open("POST", "http://127.0.0.1:8765");
      xhr.send(JSON.stringify({action: "version", version: 6}));
    } catch (e) {
      finish(false);
    }
  });
}

function jpmnAnkiConnectReady(configured) {
  if (configured) {
    return Promise.resolve(true);
  }
  const state = jpmnAnkiConnectProbe;
  if (state.ok) {
    return Promise.resolve(true);
  }
  if (state.inFlight !== null) {
    return state.inFlight;
  }
  if (state.lastFailureAt > 0 && (Date.now() - state.lastFailureAt) < JPMN_PROBE_RETRY_COOLDOWN_MS) {
    return Promise.resolve(false);
  }
  const probePromise = jpmnProbeAnkiConnect(800).then((ok) => {
    if (state.inFlight === probePromise) {
      state.inFlight = null;
    }
    if (ok) {
      state.ok = true;
      state.lastFailureAt = 0;
    } else {
      state.lastFailureAt = Date.now();
    }
    return ok;
  });
  state.inFlight = probePromise;
  return probePromise;
}
