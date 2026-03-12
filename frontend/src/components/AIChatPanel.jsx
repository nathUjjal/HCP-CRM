import { useEffect, useRef, useState } from "react";
import { useDispatch, useSelector } from "react-redux";

import {
  fetchInteractions,
  sendChatMessage,
  setAiSuggestions,
  updateCurrentInteraction
} from "../store/interactionSlice";

function AIChatPanel() {
  const dispatch = useDispatch();
  const { chatHistory, currentInteraction, loading } = useSelector(
    (state) => state.interaction
  );
  const [message, setMessage] = useState("");
  const scrollRef = useRef(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [chatHistory, loading]);

  const handleSend = async () => {
    const trimmed = message.trim();
    if (!trimmed) {
      return;
    }

    const history = [...chatHistory];
    setMessage("");

    try {
      const response = await dispatch(
        sendChatMessage({
          message: trimmed,
          history,
          interactionId: currentInteraction?.id || null
        })
      ).unwrap();

      if (response.updated_fields && Object.keys(response.updated_fields).length > 0) {
        dispatch(updateCurrentInteraction(response.updated_fields));
        if (Array.isArray(response.updated_fields.ai_suggestions)) {
          dispatch(setAiSuggestions(response.updated_fields.ai_suggestions));
        }
      }

      if (["log_interaction", "edit_interaction"].includes(response.action_taken)) {
        dispatch(fetchInteractions());
      }
    } catch (error) {
      console.error(error);
    }
  };

  const handleKeyDown = (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      handleSend();
    }
  };

  return (
    <aside className="flex h-full w-full max-w-full flex-col rounded-[2rem] border border-slate-200 bg-white p-5 shadow-panel md:w-[380px]">
      <div className="border-b border-slate-100 pb-4">
        <div className="flex items-center gap-3">
          <span className="text-2xl">🤖</span>
          <div>
            <h2 className="text-xl font-bold text-slate-900">AI Assistant</h2>
            <p className="text-sm text-slate-500">Log interaction via chat</p>
          </div>
        </div>
      </div>

      <div ref={scrollRef} className="mt-5 flex-1 space-y-4 overflow-y-auto pr-1">
        {chatHistory.length === 0 ? (
          <div className="rounded-3xl bg-sky-50 p-4 text-sm leading-6 text-slate-700">
            Log interaction details here (e.g., "Met Dr. Smith, discussed Prodo-X efficacy,
            positive sentiment, shared brochure") or ask for help.
          </div>
        ) : null}

        {chatHistory.map((chat, index) => {
          const isUser = chat.role === "user";
          return (
            <div
              key={`${chat.role}-${index}`}
              className={`flex ${isUser ? "justify-end" : "justify-start"}`}
            >
              <div
                className={`max-w-[92%] rounded-2xl px-4 py-3 text-sm leading-6 shadow-sm ${
                  isUser
                    ? "bg-sky-500 text-white"
                    : "bg-emerald-50 text-slate-800"
                }`}
              >
                {chat.content}
              </div>
            </div>
          );
        })}

        {loading ? (
          <div className="flex justify-start">
            <div className="rounded-2xl bg-emerald-50 px-4 py-3 text-sm text-slate-700">
              <span className="inline-flex items-center gap-2">
                <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-500" />
                Thinking...
              </span>
            </div>
          </div>
        ) : null}
      </div>

      <div className="mt-5 border-t border-slate-100 pt-4">
        <div className="flex items-center gap-3">
          <input
            type="text"
            value={message}
            onChange={(event) => setMessage(event.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Describe Interaction..."
            className="flex-1 rounded-full border border-slate-300 px-4 py-3 text-sm outline-none transition focus:border-sky-400 focus:ring-4 focus:ring-sky-100"
          />
          <button
            type="button"
            onClick={handleSend}
            disabled={loading}
            className="rounded-full bg-sky-500 px-5 py-3 text-sm font-semibold text-white transition hover:bg-sky-600 disabled:bg-sky-300"
          >
            🤖 Log
          </button>
        </div>
      </div>
    </aside>
  );
}

export default AIChatPanel;
