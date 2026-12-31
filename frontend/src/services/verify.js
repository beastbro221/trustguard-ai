const BASE = (process.env.REACT_APP_API_URL || "") + "/api/v1/auth";

export async function resendVerification(username, password) {
  const res = await fetch(BASE + "/resend-verification", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Could not send the link.");
  return data;
}
