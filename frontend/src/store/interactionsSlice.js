import { createSlice, createAsyncThunk } from "@reduxjs/toolkit";
import { api } from "../api/client";

export const fetchInteractionsForHCP = createAsyncThunk(
  "interactions/fetchForHCP",
  async (hcpId) => {
    return { hcpId, items: await api.listInteractions(hcpId) };
  }
);

export const submitInteractionForm = createAsyncThunk(
  "interactions/submitForm",
  async (payload) => {
    return api.createInteraction(payload);
  }
);

export const editInteraction = createAsyncThunk(
  "interactions/edit",
  async ({ id, payload }) => {
    return api.updateInteraction(id, payload);
  }
);

const initialFormState = {
  interaction_type: "visit",
  date: new Date().toISOString().slice(0, 16),
  duration_minutes: "",
  topics_discussed: [],
  products_discussed: [],
  materials_shared: [],
  raw_notes: "",
  follow_up_required: false,
  follow_up_notes: "",
  follow_up_date: "",
};

const interactionsSlice = createSlice({
  name: "interactions",
  initialState: {
    byHcpId: {}, // { [hcpId]: Interaction[] }
    formDraft: initialFormState,
    submitStatus: "idle", // idle | loading | succeeded | failed
    submitError: null,
    lastSubmitted: null,
  },
  reducers: {
    updateFormField(state, action) {
      const { field, value } = action.payload;
      state.formDraft[field] = value;
    },
    resetForm(state) {
      state.formDraft = initialFormState;
      state.submitStatus = "idle";
      state.submitError = null;
      state.lastSubmitted = null;
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchInteractionsForHCP.fulfilled, (state, action) => {
        state.byHcpId[action.payload.hcpId] = action.payload.items;
      })
      .addCase(submitInteractionForm.pending, (state) => {
        state.submitStatus = "loading";
        state.submitError = null;
      })
      .addCase(submitInteractionForm.fulfilled, (state, action) => {
        state.submitStatus = "succeeded";
        state.lastSubmitted = action.payload;
        const hcpId = action.payload.hcp_id;
        state.byHcpId[hcpId] = [action.payload, ...(state.byHcpId[hcpId] || [])];
        state.formDraft = initialFormState;
      })
      .addCase(submitInteractionForm.rejected, (state, action) => {
        state.submitStatus = "failed";
        state.submitError = action.error.message;
      })
      .addCase(editInteraction.fulfilled, (state, action) => {
        const updated = action.payload;
        const list = state.byHcpId[updated.hcp_id] || [];
        state.byHcpId[updated.hcp_id] = list.map((i) => (i.id === updated.id ? updated : i));
      });
  },
});

export const { updateFormField, resetForm } = interactionsSlice.actions;
export default interactionsSlice.reducer;
