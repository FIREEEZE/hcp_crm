import { useState } from "react";

export default function ChipInput({ label, values, onChange, placeholder }) {
  const [draft, setDraft] = useState("");

  const addChip = () => {
    const val = draft.trim();
    if (val && !values.includes(val)) {
      onChange([...values, val]);
    }
    setDraft("");
  };

  const removeChip = (val) => {
    onChange(values.filter((v) => v !== val));
  };

  return (
    <div className="field">
      <label>{label}</label>
      <div className="chip-input">
        {values.map((v) => (
          <span className="chip" key={v}>
            {v}
            <button type="button" aria-label={`Remove ${v}`} onClick={() => removeChip(v)}>
              ×
            </button>
          </span>
        ))}
        <input
          type="text"
          value={draft}
          placeholder={placeholder}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === ",") {
              e.preventDefault();
              addChip();
            }
          }}
          onBlur={addChip}
        />
      </div>
    </div>
  );
}
