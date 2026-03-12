import { useState } from "react";
import { useDispatch, useSelector } from "react-redux";

import { loadInteractionIntoForm } from "../store/interactionSlice";

const badgeStyles = {
  Positive: "bg-emerald-100 text-emerald-700",
  Neutral: "bg-slate-100 text-slate-700",
  Negative: "bg-rose-100 text-rose-700"
};

function InteractionList() {
  const dispatch = useDispatch();
  const { interactions } = useSelector((state) => state.interaction);
  const [isOpen, setIsOpen] = useState(false);

  const handleLoad = (interaction) => {
    dispatch(loadInteractionIntoForm(interaction));
    setIsOpen(false);
  };

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setIsOpen((open) => !open)}
        className="rounded-full border border-sky-200 bg-white px-4 py-2 text-sm font-semibold text-sky-700 shadow-sm transition hover:border-sky-300 hover:bg-sky-50"
      >
        {isOpen ? "Close History" : "Past Interactions"}
      </button>

      {isOpen ? (
        <div className="absolute right-0 top-14 z-20 w-[min(28rem,90vw)] overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-panel">
          <div className="border-b border-slate-100 px-5 py-4">
            <h3 className="text-base font-bold text-slate-900">Interaction History</h3>
            <p className="text-sm text-slate-500">Select a record to load it into the form.</p>
          </div>
          <div className="max-h-[28rem] overflow-y-auto">
            {interactions.length === 0 ? (
              <div className="px-5 py-8 text-sm text-slate-500">No interactions logged yet.</div>
            ) : (
              interactions.map((interaction) => (
                <button
                  key={interaction.id}
                  type="button"
                  onClick={() => handleLoad(interaction)}
                  className="block w-full border-b border-slate-100 px-5 py-4 text-left transition hover:bg-sky-50"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="font-semibold text-slate-900">{interaction.hcp_name}</p>
                      <p className="text-sm text-slate-500">{interaction.date || "No date"}</p>
                    </div>
                    <span
                      className={`rounded-full px-3 py-1 text-xs font-semibold ${
                        badgeStyles[interaction.sentiment] || badgeStyles.Neutral
                      }`}
                    >
                      {interaction.sentiment}
                    </span>
                  </div>
                  <p className="mt-3 text-sm text-slate-600">
                    {interaction.topics_discussed || "No topics captured yet."}
                  </p>
                </button>
              ))
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}

export default InteractionList;
