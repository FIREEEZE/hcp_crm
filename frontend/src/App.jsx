import { useEffect } from "react";
import { useDispatch, useSelector } from "react-redux";
import { fetchHCPs, selectHCP, selectSelectedHCP } from "./store/hcpSlice";
import { fetchInteractionsForHCP } from "./store/interactionsSlice";
import LogInteractionScreen from "./components/LogInteractionScreen";

function initials(name) {
  return name
    .replace(/^Dr\.?\s*/i, "")
    .split(" ")
    .map((p) => p[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();
}

function HCPRail() {
  const dispatch = useDispatch();
  const { items, selectedHcpId, status } = useSelector((s) => s.hcps);
  const selected = useSelector(selectSelectedHCP);
  const history = useSelector((s) => s.interactions.byHcpId[selectedHcpId] || []);

  useEffect(() => {
    if (selectedHcpId) dispatch(fetchInteractionsForHCP(selectedHcpId));
  }, [selectedHcpId, dispatch]);

  return (
    <div className="rail">
      <div className="hcp-card">
        <div className="hcp-card__eyebrow">Current HCP</div>
        {status === "loading" && <div className="history-empty">Loading HCPs…</div>}
        {selected && (
          <>
            <div className="hcp-avatar">{initials(selected.name)}</div>
            <div className="hcp-card__name">
              {selected.name}
              {selected.tier && <span className="tier-chip">Tier {selected.tier}</span>}
            </div>
            <div className="hcp-card__meta">
              {selected.specialty}
              <br />
              {selected.institution}, {selected.city}
            </div>
          </>
        )}
        <select
          className="hcp-select"
          value={selectedHcpId || ""}
          onChange={(e) => dispatch(selectHCP(e.target.value))}
        >
          {items.map((h) => (
            <option key={h.id} value={h.id}>
              {h.name}
            </option>
          ))}
        </select>
      </div>

      <div className="hcp-card">
        <div className="hcp-card__eyebrow">Recent Interactions</div>
        {history.length === 0 && <div className="history-empty">No interactions logged yet.</div>}
        <div className="history-list">
          {history.slice(0, 5).map((h) => (
            <div className="history-item" key={h.id}>
              <div className="history-item__date">
                {new Date(h.date).toLocaleDateString(undefined, {
                  month: "short",
                  day: "numeric",
                  year: "numeric",
                })}{" "}
                · {h.interaction_type.replace("_", " ")}
              </div>
              <div className="history-item__summary">
                {h.ai_summary || (h.topics_discussed || []).join(", ") || "—"}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export default function App() {
  const dispatch = useDispatch();

  useEffect(() => {
    dispatch(fetchHCPs());
  }, [dispatch]);

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar__mark">Rx</div>
        <div>
          <div className="topbar__title">AI-First CRM — HCP Module</div>
          <div className="topbar__subtitle">Log Interaction</div>
        </div>
      </header>
      <div className="layout">
        <HCPRail />
        <LogInteractionScreen />
      </div>
    </div>
  );
}
