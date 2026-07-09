import { useEffect, useRef, useState } from "react";
import { useDispatch, useSelector } from "react-redux";
import { sendMessage, addUserMessage, resetChat } from "../store/chatSlice";

const FIELD_LABELS = {
  hcp_name_resolved: "HCP",
  interaction_type: "Type",
  date: "Date",
  duration_minutes: "Duration",
  topics_discussed: "Topics",
  products_discussed: "Products",
  materials_shared: "Materials",
  samples_dropped: "Samples",
  sentiment: "Sentiment",
  follow_up_required: "Follow-up",
  follow_up_notes: "Follow-up notes",
  follow_up_date: "Follow-up date",
};

function ChartNote({ draft }) {
  if (!draft) return null;
  const rows = Object.entries(FIELD_LABELS)
    .map(([key, label]) => [label, draft[key]])
    .filter(([, val]) => val !== undefined && val !== null && val !== "" && !(Array.isArray(val) && val.length === 0));

  return (
    <div className="chart-note">
      <div className="chart-note__eyebrow">Draft interaction record</div>
      {rows.map(([label, val]) => (
        <div className="chart-note__row" key={label}>
          <div className="chart-note__key">{label}</div>
          <div className="chart-note__value">
            {Array.isArray(val)
              ? val.map((v) => (typeof v === "object" ? `${v.product} ×${v.qty}` : v)).join(", ")
              : String(val)}
          </div>
        </div>
      ))}
    </div>
  );
}

function LogIcon() {
  return (
    <svg width="12" height="12" viewBox="0 0 24 24" fill="none">
      <path
        d="M5 12l5 5L20 7"
        stroke="currentColor"
        strokeWidth="2.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export default function ChatPanel() {
  const dispatch = useDispatch();
  const { sessionId, messages, isThinking, stage } = useSelector((s) => s.chat);
  const [input, setInput] = useState("");
  const scrollRef = useRef(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, isThinking]);

  const submit = (text) => {
    const trimmed = text.trim();
    if (!trimmed) return;
    dispatch(addUserMessage(trimmed));
    dispatch(sendMessage({ sessionId, message: trimmed, repName: "Demo Rep" }));
    setInput("");
  };

  return (
    <>
      <div className="chat-panel__header">
        <div className="chat-panel__title">🤖 AI Assistant</div>
        <div className="chat-panel__subtitle">Log Interaction details here via chat</div>
      </div>

      <div className="chat-scroll" ref={scrollRef}>
        {messages.length === 0 && (
          <div className="chat-hint">
            Log interaction details here (e.g., "Met Dr. Smith, discussed Prodo-X efficacy, positive
            sentiment, shared brochure") or ask for help.
          </div>
        )}

        {messages.map((m) =>
          m.kind === "chart_note" ? (
            <div key={m.id}>
              <div className="msg msg--agent" style={{ marginBottom: 8 }}>
                {m.content.split("\n\n")[0]}
              </div>
              <ChartNote draft={m.draft} />
            </div>
          ) : (
            <div key={m.id} className={`msg msg--${m.kind === "success" ? "success" : m.role}`}>
              {m.content}
              {m.logged?.compliance_flag && (
                <div className="compliance-flag">⚑ Flagged for compliance review</div>
              )}
            </div>
          )
        )}

        {isThinking && (
          <div className="typing-dots" aria-label="AI agent is thinking">
            <span />
            <span />
            <span />
          </div>
        )}
      </div>

      <div className="chat-input-row">
        <input
          type="text"
          placeholder={
            stage === "confirming" ? 'Say "yes" to log it, or tell me what to change…' : "Describe Interaction..."
          }
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && submit(input)}
        />
        {messages.length > 0 && (
          <button className="new-session-btn" type="button" onClick={() => dispatch(resetChat())}>
            New
          </button>
        )}
        <button className="log-btn" onClick={() => submit(input)} disabled={isThinking}>
          <span className="log-btn__icon">
            <LogIcon />
          </span>
          Log
        </button>
      </div>
    </>
  );
}
