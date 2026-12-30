// Passwordless sign-in with a passkey.
import { TokenStore } from "./api";
import { currentLocation } from "./geo";

const BASE = (process.env.REACT_APP_API_URL || "") + "/api/v1/webauthn/login";

const toBytes = text => Uint8Array.from(atob(text.replace(/-/g, "+").replace(/_/g, "/")), c => c.charCodeAt(0));
const toText = buffer => btoa(String.fromCharCode(...new Uint8Array(buffer)))
  .replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");

const post = (path, body) => fetch(BASE + path, {
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
});

async function attempt(username, location) {
  const begin = await post("/begin", { username });
  const options = await begin.json();
  if (!begin.ok) throw new Error(options.detail || "Passkeys are not available.");
  const found = await navigator.credentials.get({ publicKey: {
    ...options,
    challenge: toBytes(options.challenge),
    allowCredentials: options.allowCredentials.map(c => ({ ...c, id: toBytes(c.id) })),
  } });
  const r = found.response;
  return post("/complete", {
    username, location, timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
    credential: {
      id: found.id, rawId: toText(found.rawId), type: found.type,
      response: {
        authenticatorData: toText(r.authenticatorData), clientDataJSON: toText(r.clientDataJSON),
        signature: toText(r.signature), userHandle: r.userHandle ? toText(r.userHandle) : null,
      },
    },
  });
}

export async function passkeyLogin(username) {
  if (!window.PublicKeyCredential) throw new Error("This browser does not support passkeys.");
  let res;
  try {
    res = await attempt(username);
    if (res.status === 428) res = await attempt(username, await currentLocation()); // work boundary
  } catch (e) {
    if (e.name === "NotAllowedError") throw new Error("Passkey sign-in was cancelled or no passkey was found.");
    throw e;
  }
  const data = await res.json();
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Passkey sign-in failed.");
  TokenStore.set(data.access_token);
  return data;
}
