import { createAsyncThunk, createSlice } from "@reduxjs/toolkit";

import axiosClient, {
  chatWithAgent,
  editInteraction,
  fetchInteractions as fetchInteractionsApi,
  logInteraction
} from "../api/axiosClient";

const getToday = () => new Date().toISOString().split("T")[0];
const getCurrentTime = () =>
  new Date().toLocaleTimeString("en-GB", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false
  });
const GENERIC_ASSISTANT_ERROR =
  "The AI assistant is temporarily unavailable right now. Please try again.";

export const createEmptyInteraction = () => ({
  hcp_name: "",
  interaction_type: "Meeting",
  date: getToday(),
  time: getCurrentTime(),
  attendees: "",
  topics_discussed: "",
  materials_shared: "",
  samples_distributed: "",
  sentiment: "Neutral",
  outcomes: "",
  follow_up_actions: ""
});

export const fetchInteractions = createAsyncThunk(
  "interaction/fetchInteractions",
  async (filter = "", { rejectWithValue }) => {
    try {
      return await fetchInteractionsApi(filter);
    } catch (error) {
      return rejectWithValue(
        error.response?.data?.detail || "Unable to fetch interactions."
      );
    }
  }
);

export const createInteraction = createAsyncThunk(
  "interaction/createInteraction",
  async (data, { rejectWithValue }) => {
    try {
      return await logInteraction(data);
    } catch (error) {
      return rejectWithValue(
        error.response?.data?.detail || "Unable to save interaction."
      );
    }
  }
);

export const updateInteraction = createAsyncThunk(
  "interaction/updateInteraction",
  async ({ id, data }, { rejectWithValue }) => {
    try {
      return await editInteraction(id, data);
    } catch (error) {
      return rejectWithValue(
        error.response?.data?.detail || "Unable to update interaction."
      );
    }
  }
);

export const deleteInteraction = createAsyncThunk(
  "interaction/deleteInteraction",
  async (id, { rejectWithValue }) => {
    try {
      await axiosClient.delete(`/interactions/${id}`);
      return id;
    } catch (error) {
      return rejectWithValue(
        error.response?.data?.detail || "Unable to delete interaction."
      );
    }
  }
);

export const sendChatMessage = createAsyncThunk(
  "interaction/sendChatMessage",
  async ({ message, history, interactionId }, { rejectWithValue }) => {
    try {
      return await chatWithAgent(message, history, interactionId);
    } catch (error) {
      return rejectWithValue(
        error.response?.data?.detail || "Unable to contact AI assistant."
      );
    }
  }
);

const initialState = {
  interactions: [],
  currentInteraction: createEmptyInteraction(),
  chatHistory: [],
  loading: false,
  error: null,
  aiSuggestions: []
};

const upsertInteraction = (items, interaction) => {
  const index = items.findIndex((item) => item.id === interaction.id);
  if (index >= 0) {
    items[index] = interaction;
    return;
  }
  items.unshift(interaction);
};

const interactionSlice = createSlice({
  name: "interaction",
  initialState,
  reducers: {
    updateCurrentInteraction: (state, action) => {
      const payload = action.payload || {};
      state.currentInteraction = {
        ...state.currentInteraction,
        ...payload
      };
    },
    clearCurrentInteraction: (state) => {
      state.currentInteraction = createEmptyInteraction();
    },
    loadInteractionIntoForm: (state, action) => {
      const interaction = action.payload;
      state.currentInteraction = {
        ...createEmptyInteraction(),
        ...interaction
      };
      state.aiSuggestions = interaction.ai_suggestions || [];
    },
    setAiSuggestions: (state, action) => {
      state.aiSuggestions = action.payload || [];
    },
    clearAiSuggestions: (state) => {
      state.aiSuggestions = [];
    }
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchInteractions.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchInteractions.fulfilled, (state, action) => {
        state.loading = false;
        state.interactions = action.payload;
      })
      .addCase(fetchInteractions.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload;
      })
      .addCase(createInteraction.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(createInteraction.fulfilled, (state, action) => {
        state.loading = false;
        upsertInteraction(state.interactions, action.payload);
        state.currentInteraction = {
          ...createEmptyInteraction(),
          ...action.payload
        };
        state.aiSuggestions = action.payload.ai_suggestions || state.aiSuggestions;
      })
      .addCase(createInteraction.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload;
      })
      .addCase(updateInteraction.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(updateInteraction.fulfilled, (state, action) => {
        state.loading = false;
        upsertInteraction(state.interactions, action.payload);
        state.currentInteraction = {
          ...state.currentInteraction,
          ...action.payload
        };
        state.aiSuggestions = action.payload.ai_suggestions || state.aiSuggestions;
      })
      .addCase(updateInteraction.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload;
      })
      .addCase(deleteInteraction.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(deleteInteraction.fulfilled, (state, action) => {
        state.loading = false;
        state.interactions = state.interactions.filter(
          (interaction) => interaction.id !== action.payload
        );
        if (state.currentInteraction?.id === action.payload) {
          state.currentInteraction = createEmptyInteraction();
          state.aiSuggestions = [];
        }
      })
      .addCase(deleteInteraction.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload;
      })
      .addCase(sendChatMessage.pending, (state, action) => {
        state.loading = true;
        state.error = null;
        state.chatHistory.push({
          role: "user",
          content: action.meta.arg.message
        });
      })
      .addCase(sendChatMessage.fulfilled, (state, action) => {
        state.loading = false;
        const reply =
          action.payload.action_taken === "error"
            ? GENERIC_ASSISTANT_ERROR
            : action.payload.reply || GENERIC_ASSISTANT_ERROR;
        if (action.payload.action_taken === "error") {
          state.error = action.payload.reply || GENERIC_ASSISTANT_ERROR;
        }
        state.chatHistory.push({
          role: "assistant",
          content: reply
        });
      })
      .addCase(sendChatMessage.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload || GENERIC_ASSISTANT_ERROR;
        state.chatHistory.push({
          role: "assistant",
          content: GENERIC_ASSISTANT_ERROR
        });
      });
  }
});

export const {
  updateCurrentInteraction,
  clearCurrentInteraction,
  loadInteractionIntoForm,
  setAiSuggestions,
  clearAiSuggestions
} = interactionSlice.actions;

export default interactionSlice.reducer;
