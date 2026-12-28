// A password box with a Show / Hide button.
import React, { useState } from "react";

export default function PasswordInput({ style, ...props }) {
  const [show, setShow] = useState(false);
  return (
    <span style={{ position: "relative", display: "block", ...style }}>
      <input {...props} type={show ? "text" : "password"}
             style={{ width: "100%", boxSizing: "border-box", paddingRight: 64 }} />
      <button type="button" aria-label={show ? "Hide password" : "Show password"}
              onClick={() => setShow(!show)}
              style={{ position: "absolute", right: 8, top: "50%", transform: "translateY(-50%)",
                       background: "none", border: 0, cursor: "pointer", color: "inherit", fontSize: 12 }}>
        {show ? "Hide" : "Show"}
      </button>
    </span>
  );
}
