// While signed in, report location every minute if a work boundary applies.
import { useEffect, useRef } from "react";
import { geoStatus, geoPing, currentLocation } from "../services/geo";

export default function GeoWatch({ onOutside }) {
  const leave = useRef(onOutside);
  leave.current = onOutside;

  useEffect(() => {
    let stopped = false;
    async function check() {
      try {
        if (!(await geoStatus()).fenced) return;
        const result = await geoPing(await currentLocation());
        if (!stopped && !result.inside) leave.current();
      } catch { /* offline: try again next minute */ }
    }
    check();
    const timer = setInterval(check, 60000);
    return () => { stopped = true; clearInterval(timer); };
  }, []);
  return null;
}
