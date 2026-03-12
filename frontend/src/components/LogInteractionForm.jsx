import { useMemo } from "react";
import { useDispatch, useSelector } from "react-redux";
import toast from "react-hot-toast";

import FollowUpSuggestions from "./FollowUpSuggestions";
import InteractionList from "./InteractionList";
import {
  clearAiSuggestions,
  clearCurrentInteraction,
  createInteraction,
  fetchInteractions,
  updateCurrentInteraction,
  updateInteraction
} from "../store/interactionSlice";

const interactionTypes = ["Meeting", "Call", "Email", "Conference", "Other"];
const sentiments = [
  { label: "Positive", emoji: "😊" },
  { label: "Neutral", emoji: "😐" },
  { label: "Negative", emoji: "😟" }
];

function LogInteractionForm() {
  const dispatch = useDispatch();
  const { currentInteraction, loading, aiSuggestions } = useSelector(
    (state) => state.interaction
  );

  const formData = useMemo(
    () => ({
      ...currentInteraction,
      sentiment: currentInteraction.sentiment || "Neutral"
    }),
    [currentInteraction]
  );

  const setField = (field, value) => {
    dispatch(updateCurrentInteraction({ [field]: value }));
  };

  const promptForField = (field, title) => {
    const value = window.prompt(title, formData[field] || "");
    if (value !== null) {
      setField(field, value);
    }
  };

  const handleSave = async () => {
    const payload = {
      hcp_name: formData.hcp_name,
      interaction_type: formData.interaction_type,
      date: formData.date,
      time: formData.time,
      attendees: formData.attendees,
      topics_discussed: formData.topics_discussed,
      materials_shared: formData.materials_shared,
      samples_distributed: formData.samples_distributed,
      sentiment: formData.sentiment,
      outcomes: formData.outcomes,
      follow_up_actions: formData.follow_up_actions,
      ai_suggestions: aiSuggestions
    };

    if (!payload.hcp_name.trim()) {
      toast.error("HCP Name is required.");
      return;
    }

    try {
      if (formData.id) {
        await dispatch(updateInteraction({ id: formData.id, data: payload })).unwrap();
        toast.success("Interaction updated successfully.");
      } else {
        await dispatch(createInteraction(payload)).unwrap();
        toast.success("Interaction saved successfully.");
      }
      dispatch(fetchInteractions());
    } catch (error) {
      toast.error(typeof error === "string" ? error : "Unable to save interaction.");
    }
  };

  const handleClear = () => {
    dispatch(clearCurrentInteraction());
    dispatch(clearAiSuggestions());
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 rounded-[2rem] border border-slate-200 bg-white p-6 shadow-panel md:flex-row md:items-center md:justify-between">
        <div>
          <p className="text-sm font-semibold uppercase tracking-[0.22em] text-sky-600">
            Interaction Workspace
          </p>
          <h2 className="mt-2 text-2xl font-extrabold text-slate-900">
            Capture and enrich each HCP touchpoint
          </h2>
        </div>
        <InteractionList />
      </div>

      <div className="rounded-[2rem] border border-slate-200 bg-white p-6 shadow-panel">
        <div className="space-y-8">
          <section className="space-y-4">
            <h3 className="text-lg font-bold text-slate-900">Interaction Details</h3>
            <div className="grid gap-4 md:grid-cols-2">
              <label className="space-y-2">
                <span className="text-sm font-semibold text-slate-700">HCP Name</span>
                <input
                  type="text"
                  value={formData.hcp_name || ""}
                  onChange={(event) => setField("hcp_name", event.target.value)}
                  placeholder="Search or select HCP..."
                  className="w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm outline-none transition focus:border-sky-400 focus:bg-white focus:ring-4 focus:ring-sky-100"
                />
              </label>

              <label className="space-y-2">
                <span className="text-sm font-semibold text-slate-700">Interaction Type</span>
                <select
                  value={formData.interaction_type || "Meeting"}
                  onChange={(event) => setField("interaction_type", event.target.value)}
                  className="w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm outline-none transition focus:border-sky-400 focus:bg-white focus:ring-4 focus:ring-sky-100"
                >
                  {interactionTypes.map((type) => (
                    <option key={type} value={type}>
                      {type}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <div className="grid gap-4 md:grid-cols-2">
              <label className="space-y-2">
                <span className="text-sm font-semibold text-slate-700">Date</span>
                <input
                  type="date"
                  value={formData.date || ""}
                  onChange={(event) => setField("date", event.target.value)}
                  className="w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm outline-none transition focus:border-sky-400 focus:bg-white focus:ring-4 focus:ring-sky-100"
                />
              </label>

              <label className="space-y-2">
                <span className="text-sm font-semibold text-slate-700">Time</span>
                <input
                  type="time"
                  value={formData.time || ""}
                  onChange={(event) => setField("time", event.target.value)}
                  className="w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm outline-none transition focus:border-sky-400 focus:bg-white focus:ring-4 focus:ring-sky-100"
                />
              </label>
            </div>

            <label className="space-y-2">
              <span className="text-sm font-semibold text-slate-700">Attendees</span>
              <input
                type="text"
                value={formData.attendees || ""}
                onChange={(event) => setField("attendees", event.target.value)}
                placeholder="Enter names or search..."
                className="w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm outline-none transition focus:border-sky-400 focus:bg-white focus:ring-4 focus:ring-sky-100"
              />
            </label>
          </section>

          <section className="space-y-3">
            <h3 className="text-lg font-bold text-slate-900">Topics Discussed</h3>
            <textarea
              value={formData.topics_discussed || ""}
              onChange={(event) => setField("topics_discussed", event.target.value)}
              placeholder="Enter key discussion points..."
              rows={5}
              className="w-full rounded-3xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm outline-none transition focus:border-sky-400 focus:bg-white focus:ring-4 focus:ring-sky-100"
            />
            <button
              type="button"
              disabled
              className="rounded-full border border-slate-200 bg-slate-100 px-4 py-2 text-sm font-medium text-slate-400"
            >
              🎤 Summarize from Voice Note (Requires Consent)
            </button>
          </section>

          <section className="space-y-4">
            <h3 className="text-lg font-bold text-slate-900">Materials Shared / Samples Distributed</h3>
            <div className="grid gap-4 md:grid-cols-2">
              <div className="rounded-3xl border border-slate-200 bg-slate-50 p-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-sm font-semibold text-slate-700">Materials Shared</p>
                    <p className="mt-3 text-sm text-slate-500">
                      {formData.materials_shared || "No materials added"}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      promptForField("materials_shared", "Enter materials shared")
                    }
                    className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:border-sky-300 hover:text-sky-700"
                  >
                    🔍 Search/Add
                  </button>
                </div>
              </div>

              <div className="rounded-3xl border border-slate-200 bg-slate-50 p-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-sm font-semibold text-slate-700">Samples Distributed</p>
                    <p className="mt-3 text-sm text-slate-500">
                      {formData.samples_distributed || "No samples added"}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      promptForField("samples_distributed", "Enter samples distributed")
                    }
                    className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:border-sky-300 hover:text-sky-700"
                  >
                    + Add Sample
                  </button>
                </div>
              </div>
            </div>
          </section>

          <section className="space-y-4">
            <h3 className="text-lg font-bold text-slate-900">Observed/Inferred HCP Sentiment</h3>
            <div className="flex flex-wrap gap-3">
              {sentiments.map((sentiment) => {
                const selected = formData.sentiment === sentiment.label;
                return (
                  <label
                    key={sentiment.label}
                    className={`flex cursor-pointer items-center gap-2 rounded-full border px-4 py-3 text-sm font-semibold transition ${
                      selected
                        ? "border-sky-400 bg-sky-50 text-sky-700"
                        : "border-slate-200 bg-white text-slate-600 hover:border-slate-300"
                    }`}
                  >
                    <input
                      type="radio"
                      name="sentiment"
                      className="hidden"
                      checked={selected}
                      onChange={() => setField("sentiment", sentiment.label)}
                    />
                    <span>{sentiment.emoji}</span>
                    <span>{sentiment.label}</span>
                  </label>
                );
              })}
            </div>
          </section>

          <section className="space-y-3">
            <h3 className="text-lg font-bold text-slate-900">Outcomes</h3>
            <textarea
              value={formData.outcomes || ""}
              onChange={(event) => setField("outcomes", event.target.value)}
              placeholder="Key outcomes or agreements..."
              rows={4}
              className="w-full rounded-3xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm outline-none transition focus:border-sky-400 focus:bg-white focus:ring-4 focus:ring-sky-100"
            />
          </section>

          <section className="space-y-3">
            <h3 className="text-lg font-bold text-slate-900">Follow-up Actions</h3>
            <textarea
              value={formData.follow_up_actions || ""}
              onChange={(event) => setField("follow_up_actions", event.target.value)}
              placeholder="Enter next steps or tasks..."
              rows={4}
              className="w-full rounded-3xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm outline-none transition focus:border-sky-400 focus:bg-white focus:ring-4 focus:ring-sky-100"
            />
          </section>

          <section className="space-y-3">
            <h3 className="text-lg font-bold text-slate-900">AI Suggested Follow-ups</h3>
            <FollowUpSuggestions />
          </section>
        </div>

        <div className="mt-8 flex flex-col gap-3 border-t border-slate-100 pt-6 sm:flex-row">
          <button
            type="button"
            onClick={handleSave}
            disabled={loading}
            className="rounded-full bg-sky-500 px-6 py-3 text-sm font-semibold text-white shadow-lg shadow-sky-200 transition hover:bg-sky-600 disabled:bg-sky-300"
          >
            {loading ? "Saving..." : "Save Interaction"}
          </button>
          <button
            type="button"
            onClick={handleClear}
            className="rounded-full border border-slate-200 bg-white px-6 py-3 text-sm font-semibold text-slate-700 transition hover:border-slate-300 hover:bg-slate-50"
          >
            Clear Form
          </button>
        </div>
      </div>
    </div>
  );
}

export default LogInteractionForm;
