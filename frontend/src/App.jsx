import { useEffect } from "react";
import { useDispatch } from "react-redux";

import AIChatPanel from "./components/AIChatPanel";
import LogInteractionForm from "./components/LogInteractionForm";
import { fetchInteractions } from "./store/interactionSlice";

function App() {
  const dispatch = useDispatch();

  useEffect(() => {
    dispatch(fetchInteractions());
  }, [dispatch]);

  return (
    <div className="h-screen overflow-hidden px-4 py-4 md:px-6">
      <div className="grid h-full gap-4 md:grid-cols-[minmax(0,1fr)_380px]">
        <div className="min-h-0 overflow-y-auto rounded-[2rem]">
          <div className="mx-auto max-w-6xl space-y-6">
            <header className="rounded-[2rem] border border-sky-100 bg-white/80 p-6 shadow-panel backdrop-blur">
              <p className="text-sm font-semibold uppercase tracking-[0.24em] text-sky-600">
                AI-First CRM Module
              </p>
              <h1 className="mt-3 text-4xl font-extrabold tracking-tight text-slate-900">
                Log HCP Interaction
              </h1>
              <p className="mt-3 max-w-3xl text-sm leading-6 text-slate-500">
                Capture structured interaction data, use the AI assistant for fast logging, and
                keep suggested follow-up actions visible for the field team.
              </p>
            </header>

            <LogInteractionForm />
          </div>
        </div>

        <div className="min-h-0 overflow-y-auto">
          <AIChatPanel />
        </div>
      </div>
    </div>
  );
}

export default App;
