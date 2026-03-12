import { useSelector } from "react-redux";

function FollowUpSuggestions() {
  const aiSuggestions = useSelector((state) => state.interaction.aiSuggestions);

  return (
    <div className="rounded-3xl border border-sky-100 bg-sky-50 p-5">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-bold text-slate-900">AI Suggested Follow-ups</h3>
          <p className="text-sm text-slate-500">Generated from recent AI interactions.</p>
        </div>
        <span className="rounded-full bg-white px-3 py-1 text-xs font-semibold text-sky-700 shadow-sm">
          {aiSuggestions.length} items
        </span>
      </div>

      {aiSuggestions.length === 0 ? (
        <div className="mt-4 rounded-2xl border border-dashed border-sky-200 bg-white/80 px-4 py-5 text-sm text-slate-500">
          Ask the assistant for follow-up ideas to populate this section.
        </div>
      ) : (
        <ul className="mt-4 space-y-3">
          {aiSuggestions.map((suggestion, index) => (
            <li
              key={`${suggestion}-${index}`}
              className="animate-fade-rise rounded-2xl bg-white px-4 py-3 text-sm text-slate-700 shadow-sm transition hover:translate-x-1"
            >
              <span className="mr-2 font-bold text-sky-600">•</span>
              {suggestion}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default FollowUpSuggestions;
