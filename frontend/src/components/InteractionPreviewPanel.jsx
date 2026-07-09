import { useSelector } from "react-redux";

const TYPE_LABELS = {
  visit: "In-Person Visit",
  call: "Call",
  email: "Email",
  virtual_meeting: "Meeting",
  conference: "Conference",
  sample_drop: "Sample Drop",
};

const SENTIMENT_OPTIONS = [
  { value: "positive", label: "Positive", emoji: "😊" },
  { value: "neutral", label: "Neutral", emoji: "😐" },
  { value: "negative", label: "Negative", emoji: "😞" },
];

function Chevron() {
  return (
    <svg className="field-box__chevron" width="14" height="14" viewBox="0 0 24 24" fill="none">
      <path d="M6 9l6 6 6-6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

function MicIcon() {
  return (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none">
      <path
        d="M12 15a3 3 0 003-3V6a3 3 0 10-6 0v6a3 3 0 003 3zm5-3a5 5 0 01-10 0M12 19v3"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function SearchIcon() {
  return (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none">
      <circle cx="11" cy="11" r="7" stroke="currentColor" strokeWidth="2" />
      <path d="M21 21l-4.3-4.3" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}

function PlusIcon() {
  return (
    <svg width="12" height="12" viewBox="0 0 24 24" fill="none">
      <path d="M12 5v14M5 12h14" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" />
    </svg>
  );
}

function formatDate(iso) {
  if (!iso) return null;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return null;
  return d.toLocaleDateString("en-US", { month: "2-digit", day: "2-digit", year: "numeric" });
}

function formatTime(iso) {
  if (!iso) return null;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return null;
  return d.toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit", hour12: true });
}

/** A disabled, AI-populated field -- reps never type into these directly. */
function ReadOnlyField({ label, value, placeholder, chevron, textarea }) {
  const hasValue = value !== null && value !== undefined && value !== "";
  return (
    <div className="field">
      {label && <label className="field-label">{label}</label>}
      <div
        className={`field-box ${textarea ? "field-box--textarea" : ""} ${!hasValue ? "field-box--empty" : ""}`}
      >
        <span>{hasValue ? value : placeholder}</span>
        {chevron && <Chevron />}
      </div>
    </div>
  );
}

/** A "Materials / Samples / Follow-up" style row: plain-text value on the left, a
 * disabled add/search affordance on the right -- populated by the AI, not typed. */
function ListRow({ valueText, emptyText, buttonLabel, buttonTitle, icon }) {
  return (
    <div className="list-row">
      <div className={valueText ? "list-row__value" : "list-row__empty"}>{valueText || emptyText}</div>
      <button type="button" className="search-add-btn" disabled title={buttonTitle}>
        {icon} {buttonLabel}
      </button>
    </div>
  );
}

export default function InteractionPreviewPanel() {
  const draft = useSelector((s) => s.chat.draftInteraction) || {};
  const stage = useSelector((s) => s.chat.stage);
  const logged = useSelector((s) => s.chat.messages.find((m) => m.logged)?.logged);

  const hcpName = draft.hcp_name_resolved || draft.hcp_name_mentioned || null;
  const interactionType = draft.interaction_type ? TYPE_LABELS[draft.interaction_type] || draft.interaction_type : null;
  const dateVal = formatDate(draft.date);
  const timeVal = formatTime(draft.date);
  const topics = (draft.topics_discussed || []).join(", ");
  const materials = draft.materials_shared || [];
  const samples = draft.samples_dropped || [];
  const attendees = [hcpName, "You (Rep)"].filter(Boolean).join(", ");
  const sentiment = draft.sentiment && draft.sentiment !== "unknown" ? draft.sentiment : null;
  const outcomes = draft.key_outcomes || null;
  const followUpText =
    draft.follow_up_required && (draft.follow_up_notes || draft.follow_up_date)
      ? [draft.follow_up_notes, draft.follow_up_date ? `by ${formatDate(draft.follow_up_date) || draft.follow_up_date}` : null]
          .filter(Boolean)
          .join(" — ")
      : null;

  return (
    <>
      <div className="ai-badge-row">
        <span className="ai-dot" />
        {stage === "logged" ? "Saved to CRM" : "Populated live from the chat on the right"}
      </div>
      <h1 className="form-panel__title">Log HCP Interaction</h1>

      <div className="section-label">Interaction Details</div>

      <div className="field-row">
        <ReadOnlyField label="HCP Name" value={hcpName} placeholder="Search or select HCP..." />
        <ReadOnlyField label="Interaction Type" value={interactionType} placeholder="Meeting" chevron />
      </div>

      <div className="field-row">
        <ReadOnlyField label="Date" value={dateVal} placeholder="mm/dd/yyyy" />
        <ReadOnlyField label="Time" value={timeVal} placeholder="--:-- --" />
      </div>

      <div className="field-row" style={{ gridTemplateColumns: "1fr" }}>
        <ReadOnlyField label="Attendees" value={hcpName ? attendees : null} placeholder="Enter names or search..." />
      </div>

      <div className="field-row" style={{ gridTemplateColumns: "1fr" }}>
        <ReadOnlyField
          label="Topics Discussed"
          value={topics || null}
          placeholder="Enter key discussion points..."
          textarea
        />
      </div>

      <button type="button" className="voice-note-link" disabled title="Voice capture is not enabled in this demo">
        <MicIcon /> Summarize from Voice Note (Requires Consent)
      </button>

      <div className="section-label">Materials Shared / Samples Distributed</div>
      <div className="field-label" style={{ marginBottom: 10 }}>
        Materials Shared
      </div>
      <ListRow
        valueText={materials.join(", ")}
        emptyText="No materials added."
        buttonLabel="Search/Add"
        buttonTitle="Add materials by mentioning them in chat"
        icon={<SearchIcon />}
      />

      <div className="field-label" style={{ margin: "20px 0 10px" }}>
        Samples Distributed
      </div>
      <ListRow
        valueText={samples.map((s) => `${s.product} ×${s.qty}`).join(", ")}
        emptyText="No samples added."
        buttonLabel="Add Sample"
        buttonTitle="Add samples by mentioning them in chat"
        icon={<PlusIcon />}
      />

      <div className="section-label">Observed/Inferred HCP Sentiment</div>
      <div className="radio-row">
        {SENTIMENT_OPTIONS.map((opt) => (
          <label className="radio-option" key={opt.value}>
            <input type="radio" name="sentiment" disabled checked={sentiment === opt.value} readOnly />
            <span className="radio-dot" aria-hidden="true" />
            {opt.emoji} {opt.label}
          </label>
        ))}
      </div>

      <div className="section-label">Outcomes</div>
      <ReadOnlyField value={outcomes} placeholder="Key outcomes or agreements..." textarea />

      <div className="section-label">Follow-up Actions</div>
      <ListRow
        valueText={followUpText}
        emptyText="No follow-up actions added."
        buttonLabel="Add Follow-up"
        buttonTitle="Add a follow-up by mentioning it in chat"
        icon={<PlusIcon />}
      />

      {logged?.compliance_flag && <div className="compliance-flag">⚑ Flagged for compliance review</div>}
    </>
  );
}
