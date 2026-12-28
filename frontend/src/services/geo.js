import { TokenStore } from "./api";

const BASE = (process.env.REACT_APP_API_URL || "") + "/api/v1/geo";

async function call(path, method = "GET", body) {
  const res = await fetch(BASE + path, {
    method,
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${TokenStore.get()}` },
    body: body && JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : `HTTP ${res.status}`);
  return data;
}

export const listFences = () => call("/fences");
export const createFence = (name, points) => call("/fences", "POST", { name, points });
export const deleteFence = (id) => call(`/fences/${id}`, "DELETE");
export const listAssignments = () => call("/assignments");
export const assignFences = (userId, fenceIds) => call(`/assignments/${userId}`, "PUT", { fence_ids: fenceIds });
export const listRequests = () => call("/requests");
export const decideRequest = (id, approve, hours) => call(`/requests/${id}`, "POST", { approve, hours });
export const geoStatus = () => call("/me");
export const geoPing = (location) => call("/ping", "POST", { location });

/** Resolves to {latitude, longitude, accuracy}, or null if unavailable or refused. */
export function currentLocation() {
  return new Promise(resolve => {
    if (!navigator.geolocation) return resolve(null);
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => resolve({ latitude: coords.latitude, longitude: coords.longitude, accuracy: coords.accuracy }),
      () => resolve(null),
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 30000 },
    );
  });
}
