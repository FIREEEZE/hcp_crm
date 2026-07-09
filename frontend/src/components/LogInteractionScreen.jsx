import InteractionPreviewPanel from "./InteractionPreviewPanel.jsx";
import ChatPanel from "./ChatPanel.jsx";

/**
 * This screen is AI-driven only: the rep never types directly into a form
 * field. Every field on the left is a read-only reflection of the LangGraph
 * agent's current draft, built from the free-text conversation on the right
 * (see chatSlice / POST /api/chat). The left panel updates live as the agent
 * extracts more structured detail turn by turn.
 */
export default function LogInteractionScreen() {
  return (
    <div className="two-pane">
      <div className="panel form-panel">
        <InteractionPreviewPanel />
      </div>
      <div className="panel chat-panel">
        <ChatPanel />
      </div>
    </div>
  );
}
