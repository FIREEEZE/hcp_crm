import { createSlice, createAsyncThunk, nanoid } from "@reduxjs/toolkit";
import { api } from "../api/client";

export const sendMessage = createAsyncThunk(
  "chat/sendMessage",
  async ({ sessionId, message, repName }) => {
    return api.sendChatMessage({ session_id: sessionId, message, rep_name: repName });
  }
);

const chatSlice = createSlice({
  name: "chat",
  initialState: {
    sessionId: nanoid(),
    messages: [], // { id, role: 'user'|'agent', content, kind: 'text'|'chart_note' }
    draftInteraction: null,
    stage: "collecting",
    requiresConfirmation: false,
    isThinking: false,
    error: null,
  },
  reducers: {
    addUserMessage(state, action) {
      state.messages.push({ id: nanoid(), role: "user", content: action.payload, kind: "text" });
    },
    resetChat(state) {
      state.sessionId = nanoid();
      state.messages = [];
      state.draftInteraction = null;
      state.stage = "collecting";
      state.requiresConfirmation = false;
      state.error = null;
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(sendMessage.pending, (state) => {
        state.isThinking = true;
        state.error = null;
      })
      .addCase(sendMessage.fulfilled, (state, action) => {
        state.isThinking = false;
        const data = action.payload;
        state.messages.push({
          id: nanoid(),
          role: "agent",
          content: data.reply,
          kind: data.stage === "confirming" ? "chart_note" : data.stage === "logged" ? "success" : "text",
          draft: data.stage === "confirming" ? data.draft_interaction : null,
          logged: data.stage === "logged" ? data.logged_interaction : null,
        });
        state.draftInteraction = data.draft_interaction;
        state.stage = data.stage;
        state.requiresConfirmation = data.requires_confirmation;
      })
      .addCase(sendMessage.rejected, (state, action) => {
        state.isThinking = false;
        state.error = action.error.message;

        // Show the real backend error message when available.
        const msg = action.error?.message || "Unknown error";
        state.messages.push({
          id: nanoid(),
          role: "agent",
          content: `AI agent request failed: ${msg}.`,
          kind: "text",
        });
      });
  },
});

export const { addUserMessage, resetChat } = chatSlice.actions;
export default chatSlice.reducer;
