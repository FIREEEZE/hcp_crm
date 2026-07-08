import { useDispatch, useSelector } from "react-redux";
import { updateFormField, submitInteractionForm, resetForm } from "../store/interactionsSlice";
import { selectSelectedHCP } from "../store/hcpSlice";
import ChipInput from "./ChipInput";

const INTERACTION_TYPES = [
  ["visit", "In-person visit"],
  ["call", "Phone call"],
  ["email", "Email"],
  ["virtual_meeting", "Virtual meeting"],
  ["conference", "Conference"],
  ["sample_drop", "Sample drop"],
];

export default function InteractionForm() {
  const dispatch = useDispatch();
  const hcp = useSelector(selectSelectedHCP);
  const { formDraft, submitStatus, submitError, lastSubmitted } = useSelector((s) => s.interactions);

  const set = (field) => (value) => dispatch(updateFormField({ field, value }));

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!hcp) return;
    dispatch(
      submitInteractionForm({
        hcp_id: hcp.id,
        rep_name: "Demo Rep",
        source: "form",
        interaction_type: formDraft.interaction_type,
        date: new Date(formDraft.date).toISOString(),
        duration_minutes: formDraft.duration_minutes ? Number(formDraft.duration_minutes) : null,
        topics_discussed: formDraft.topics_discussed,
        products_discussed: formDraft.products_discussed,
        materials_shared: formDraft.materials_shared,
        raw_notes: formDraft.raw_notes,
        follow_up_required: formDraft.follow_up_required,
        follow_up_notes: formDraft.follow_up_notes || null,
        follow_up_date: formDraft.follow_up_date ? new Date(formDraft.follow_up_date).toISOString() : null,
      })
    );
  };

  return (
    <form className="chat-wrap" onSubmit={handleSubmit} style={{ overflow: "hidden" }}>
      {submitStatus === "succeeded" && lastSubmitted && (
        <div className="toast toast--success">
          Logged for {lastSubmitted.hcp?.name}.
          {lastSubmitted.ai_summary ? ` AI summary: “${lastSubmitted.ai_summary}”` : ""}
          {lastSubmitted.compliance_flag && (
            <div className="compliance-flag">⚑ Flagged for compliance review</div>
          )}
        </div>
      )}
      {submitStatus === "failed" && <div className="toast toast--error">{submitError}</div>}

      <div className="form-grid">
        <div className="field">
          <label htmlFor="interaction_type">Interaction type</label>
          <select
            id="interaction_type"
            value={formDraft.interaction_type}
            onChange={(e) => set("interaction_type")(e.target.value)}
          >
            {INTERACTION_TYPES.map(([val, lbl]) => (
              <option key={val} value={val}>
                {lbl}
              </option>
            ))}
          </select>
        </div>

        <div className="field">
          <label htmlFor="date">Date &amp; time</label>
          <input
            id="date"
            type="datetime-local"
            value={formDraft.date}
            onChange={(e) => set("date")(e.target.value)}
          />
        </div>

        <div className="field">
          <label htmlFor="duration">Duration (minutes)</label>
          <input
            id="duration"
            type="number"
            min="0"
            value={formDraft.duration_minutes}
            onChange={(e) => set("duration_minutes")(e.target.value)}
            placeholder="20"
          />
        </div>

        <div className="field checkbox-row" style={{ alignSelf: "end", paddingBottom: 9 }}>
          <input
            id="follow_up"
            type="checkbox"
            checked={formDraft.follow_up_required}
            onChange={(e) => set("follow_up_required")(e.target.checked)}
          />
          <label htmlFor="follow_up" style={{ margin: 0 }}>
            Follow-up required
          </label>
        </div>

        <div className="field--span2">
          <ChipInput
            label="Topics discussed"
            values={formDraft.topics_discussed}
            onChange={set("topics_discussed")}
            placeholder="Type a topic and press Enter"
          />
        </div>

        <div className="field--span2">
          <ChipInput
            label="Products discussed"
            values={formDraft.products_discussed}
            onChange={set("products_discussed")}
            placeholder="Type a product and press Enter"
          />
        </div>

        <div className="field--span2">
          <ChipInput
            label="Materials shared"
            values={formDraft.materials_shared}
            onChange={set("materials_shared")}
            placeholder="e.g. Drug A leave-behind"
          />
        </div>

        {formDraft.follow_up_required && (
          <>
            <div className="field">
              <label htmlFor="follow_up_date">Follow-up date</label>
              <input
                id="follow_up_date"
                type="date"
                value={formDraft.follow_up_date}
                onChange={(e) => set("follow_up_date")(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="follow_up_notes">Follow-up notes</label>
              <input
                id="follow_up_notes"
                type="text"
                value={formDraft.follow_up_notes}
                onChange={(e) => set("follow_up_notes")(e.target.value)}
                placeholder="e.g. Send Phase III reprint"
              />
            </div>
          </>
        )}

        <div className="field--span2">
          <label htmlFor="raw_notes">Notes</label>
          <textarea
            id="raw_notes"
            value={formDraft.raw_notes}
            onChange={(e) => set("raw_notes")(e.target.value)}
            placeholder="Free-text notes — the AI will generate a short summary and screen for compliance terms."
          />
        </div>
      </div>

      <div className="form-footer">
        <button type="button" className="btn btn-ghost" onClick={() => dispatch(resetForm())}>
          Clear
        </button>
        <button type="submit" className="btn btn-primary" disabled={submitStatus === "loading" || !hcp}>
          {submitStatus === "loading" ? "Saving…" : "Log interaction"}
        </button>
      </div>
    </form>
  );
}
