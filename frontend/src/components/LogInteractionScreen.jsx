import { useState } from "react";
import InteractionForm from "./InteractionForm";
import ChatPanel from "./ChatPanel";

export default function LogInteractionScreen() {
  const [mode, setMode] = useState("form"); // 'form' | 'chat'

  return (
    <div className="main-panel">
      <div className="panel-header">
        <div>
          <div className="panel-header__title">Log Interaction</div>
          <div className="panel-header__desc">
            Capture a field visit, call, or meeting — by form or by talking it through.
          </div>
        </div>
        <div className="mode-toggle" role="tablist" aria-label="Log interaction mode">
          <button
            role="tab"
            aria-selected={mode === "form"}
            className={`mode-toggle__btn ${mode === "form" ? "mode-toggle__btn--active" : ""}`}
            onClick={() => setMode("form")}
          >
            📋 Form
          </button>
          <button
            role="tab"
            aria-selected={mode === "chat"}
            className={`mode-toggle__btn mode-toggle__btn--chat ${
              mode === "chat" ? "mode-toggle__btn--active" : ""
            }`}
            onClick={() => setMode("chat")}
          >
            ✦ Chat with AI
          </button>
        </div>
      </div>
      <div className="panel-body">{mode === "form" ? <InteractionForm /> : <ChatPanel />}</div>
    </div>
  );
}
