// Draw premises boundaries, assign employees, approve people who are outside.
import React, { useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import * as geo from "../../services/geo";

const PAGES = [["map", "Boundaries"], ["assign", "Assign Employees"], ["requests", "Requests"]];

function MapEditor({ fences, reload, say }) {
  const box = useRef(null);
  const map = useRef(null);
  const saved = useRef(null);
  const drawing = useRef(null);
  const [points, setPoints] = useState([]);
  const [name, setName] = useState("");

  useEffect(() => {
    const m = L.map(box.current).setView([31.34, 76.76], 13);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19, attribution: "&copy; OpenStreetMap contributors",
    }).addTo(m);
    saved.current = L.layerGroup().addTo(m);
    drawing.current = L.layerGroup().addTo(m);
    m.on("click", e => setPoints(p => [...p, [e.latlng.lat, e.latlng.wrap().lng]]));
    map.current = m;
    return () => m.remove();
  }, []);

  useEffect(() => {
    saved.current.clearLayers();
    fences.forEach(f => L.polygon(f.points, { color: "#22c55e" })
      .bindTooltip(document.createTextNode(f.name).textContent).addTo(saved.current));
  }, [fences]);

  useEffect(() => {
    drawing.current.clearLayers();
    if (points.length > 1) L.polygon(points, { color: "#7c6cff" }).addTo(drawing.current);
    points.forEach(p => L.circleMarker(p, { radius: 4, color: "#7c6cff" }).addTo(drawing.current));
  }, [points]);

  async function save() {
    try {
      await geo.createFence(name.trim(), points);
      setPoints([]); setName(""); say("Boundary saved"); reload();
    } catch (e) { say(e.message); }
  }

  async function findMe() {
    const here = await geo.currentLocation();
    if (here) map.current.setView([here.latitude, here.longitude], 17);
    else say("Location is not available in this browser");
  }

  return (
    <div className="mvp-card">
      <p className="mvp-sub">Click the map to place corners (3 or more), name the premises, then save. Repeat for each one.</p>
      <div ref={box} style={{ height: 420, borderRadius: 8, zIndex: 0 }} />
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 10 }}>
        <input className="input-inline" aria-label="Premises name" placeholder="Premises name" value={name}
               onChange={e => setName(e.target.value)} />
        <button className="admin-btn" disabled={points.length < 3 || !name.trim()} onClick={save}>Save boundary</button>
        <button className="admin-btn admin-btn--ghost" disabled={!points.length} onClick={() => setPoints(points.slice(0, -1))}>Undo corner</button>
        <button className="admin-btn admin-btn--ghost" disabled={!points.length} onClick={() => setPoints([])}>Clear</button>
        <button className="admin-btn admin-btn--ghost" onClick={findMe}>Go to my location</button>
        <span className="mvp-sub">{points.length} corners</span>
      </div>
      {fences.map(f => (
        <div key={f.id} style={{ display: "flex", gap: 8, marginTop: 8, alignItems: "center" }}>
          <strong style={{ minWidth: 160 }}>{f.name}</strong>
          <button className="admin-btn admin-btn--ghost" onClick={() => map.current.fitBounds(f.points)}>Show</button>
          <button className="admin-btn admin-btn--ghost"
                  onClick={() => window.confirm(`Delete ${f.name}?`) && geo.deleteFence(f.id).then(reload).catch(e => say(e.message))}>
            Delete
          </button>
        </div>
      ))}
    </div>
  );
}

export default function GeoFencing() {
  const [page, setPage] = useState("map");
  const [fences, setFences] = useState([]);
  const [people, setPeople] = useState([]);
  const [requests, setRequests] = useState([]);
  const [message, setMessage] = useState("");

  const reload = () => Promise.all([geo.listFences(), geo.listAssignments(), geo.listRequests()])
    .then(([f, a, r]) => { setFences(f); setPeople(a); setRequests(r); })
    .catch(e => setMessage(e.message));

  useEffect(() => {
    reload();
    const timer = setInterval(() => geo.listRequests().then(setRequests).catch(() => {}), 15000);
    return () => clearInterval(timer);
  }, []);

  const toggle = (person, id) => {
    const ids = person.fence_ids.includes(id) ? person.fence_ids.filter(x => x !== id) : [...person.fence_ids, id];
    geo.assignFences(person.user_id, ids)
      .then(() => { setMessage(`Saved for ${person.username}`); reload(); })
      .catch(e => setMessage(e.message));
  };

  const decide = (r, approve) => geo.decideRequest(r.id, approve, 8).then(reload).catch(e => setMessage(e.message));
  const waiting = requests.filter(r => r.status === "pending").length;

  return (
    <div>
      <div className="admin-tabs">
        {PAGES.map(([id, label]) => (
          <button key={id} className={page === id ? "active" : ""} onClick={() => setPage(id)}>
            {label}{id === "requests" && waiting ? ` (${waiting})` : ""}
          </button>
        ))}
      </div>
      {message && <div className="mvp-banner mvp-banner--mfa">{message}</div>}

      {page === "map" && <MapEditor fences={fences} reload={reload} say={setMessage} />}

      {page === "assign" && (
        <div className="mvp-card">
          <p className="mvp-sub">Tick where each person may work. No ticks means no location restriction.</p>
          {!fences.length && <p>Draw a boundary first.</p>}
          {people.map(p => (
            <div key={p.user_id} style={{ display: "flex", gap: 14, flexWrap: "wrap", marginBottom: 8 }}>
              <strong style={{ minWidth: 140 }}>{p.username}</strong>
              {fences.map(f => (
                <label key={f.id}>
                  <input type="checkbox" checked={p.fence_ids.includes(f.id)} onChange={() => toggle(p, f.id)} /> {f.name}
                </label>
              ))}
            </div>
          ))}
        </div>
      )}

      {page === "requests" && (
        <div className="mvp-card">
          {!requests.length && <p>No requests.</p>}
          {requests.map(r => (
            <div key={r.id} style={{ display: "flex", gap: 10, flexWrap: "wrap", marginBottom: 8, alignItems: "center" }}>
              <strong style={{ minWidth: 140 }}>{r.username}</strong>
              <span>{new Date(r.created_at).toLocaleString()}</span>
              {r.latitude != null
                ? <a href={`https://www.openstreetmap.org/?mlat=${r.latitude}&mlon=${r.longitude}#map=17/${r.latitude}/${r.longitude}`}
                     target="_blank" rel="noreferrer">See location</a>
                : <span className="mvp-sub">location not shared</span>}
              {r.status === "pending" ? (
                <>
                  <button className="admin-btn" onClick={() => decide(r, true)}>Allow 8 hours</button>
                  <button className="admin-btn admin-btn--ghost" onClick={() => decide(r, false)}>Deny</button>
                </>
              ) : <span className="mvp-sub">{r.status}</span>}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
