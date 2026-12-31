// Google / Microsoft sign-in.
import { TokenStore } from "./api";
import { currentLocation } from "./geo";

const BASE = (process.env.REACT_APP_API_URL || "") + "/api/v1/sso";

export const listProviders = () => fetch(BASE + "/providers").then(r => (r.ok ? r.json() : [])).catch(() => []);
export const startUrl = name => `${BASE}/${name}/start`;

export async function completeSso(ticket) {
  const send = location => fetch(BASE + "/complete", {
    method: "POST", credentials: "include", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ticket, location, timezone: Intl.DateTimeFormat().resolvedOptions().timeZone }),
  });
  let res = await send();
  if (res.status === 428) res = await send(await currentLocation());
  const data = await res.json();
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Sign-in failed.");
  if (!data.mfa_pending) TokenStore.set(data.access_token);
  return data;
}
