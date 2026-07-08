import { createSlice, createAsyncThunk } from "@reduxjs/toolkit";
import { api } from "../api/client";

export const fetchHCPs = createAsyncThunk("hcps/fetchAll", async () => {
  return api.listHCPs();
});

const hcpSlice = createSlice({
  name: "hcps",
  initialState: {
    items: [],
    selectedHcpId: null,
    status: "idle", // idle | loading | succeeded | failed
    error: null,
  },
  reducers: {
    selectHCP(state, action) {
      state.selectedHcpId = action.payload;
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchHCPs.pending, (state) => {
        state.status = "loading";
      })
      .addCase(fetchHCPs.fulfilled, (state, action) => {
        state.status = "succeeded";
        state.items = action.payload;
        if (!state.selectedHcpId && action.payload.length > 0) {
          state.selectedHcpId = action.payload[0].id;
        }
      })
      .addCase(fetchHCPs.rejected, (state, action) => {
        state.status = "failed";
        state.error = action.error.message;
      });
  },
});

export const { selectHCP } = hcpSlice.actions;
export default hcpSlice.reducer;

export const selectSelectedHCP = (state) =>
  state.hcps.items.find((h) => h.id === state.hcps.selectedHcpId) || null;
