import React from 'react';
import { Bot, Send, ShieldAlert } from 'lucide-react';
import { api } from '../services/api';
import { ChatResponse, PatientSummary } from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

export const ChatbotPage: React.FC<{
  patients: PatientSummary[];
  selectedPatientId: string;
}> = ({ patients, selectedPatientId }) => {
  const [contextPatient, setContextPatient] = React.useState<string>(selectedPatientId);
  const [query, setQuery] = React.useState('');
  const [messages, setMessages] = React.useState<ChatResponse[]>([]);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    setContextPatient(selectedPatientId);
  }, [selectedPatientId]);

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.sendChat({
        query,
        patient_id: contextPatient === 'GENERAL_ONLY' ? null : contextPatient,
        session_id: `main-chat-${contextPatient}`,
      });
      setMessages((prev) => [...prev, res]);
      setQuery('');
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Dual-Source LangChain RAG Chatbot</h2>
          <p className="text-sm text-slate-600 mt-0.5">
            Routes queries across Source A (<code>Cancer_KB.pdf</code>) and Source B (strictly selected patient Digital Twin).
          </p>
        </div>
        <select
          value={contextPatient}
          onChange={(e) => setContextPatient(e.target.value)}
          className="text-sm border border-slate-300 rounded-lg px-3 py-2 bg-white font-medium"
        >
          <option value="GENERAL_ONLY">General Knowledge Only (No Patient)</option>
          {patients.map((p) => (
            <option key={p.patient_id} value={p.patient_id}>
              Patient Context: {p.patient_id} ({p.cancer_type})
            </option>
          ))}
        </select>
      </div>

      <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900 flex items-center gap-2">
        <ShieldAlert className="w-4 h-4 shrink-0 text-amber-700" />
        <span>
          Decision-support prototype only. Does not diagnose or prescribe treatment. Patient retrieval is strictly isolated to the selected Patient ID.
        </span>
      </div>

      {error && <div className="p-3 bg-rose-50 text-rose-700 rounded-lg text-sm">{error}</div>}

      <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4 min-h-80">
        {messages.length === 0 ? (
          <div className="text-center py-12 text-sm text-slate-500 space-y-2">
            <Bot className="w-8 h-8 text-teal-600 mx-auto" />
            <p>
              Ask a general cancer question (e.g., <em>"What screening methods are discussed for cervical cancer?"</em>) or a patient-specific question (e.g., <em>"Summarize this patient's biomarkers and wearable readings"</em>).
            </p>
          </div>
        ) : (
          messages.map((m, idx) => (
            <div key={idx} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="font-semibold text-sm text-slate-900">{m.query}</div>
                <div className="flex items-center gap-2">
                  <StatusBadge status="processed" label={`Route: ${m.query_route}`} />
                  {m.patient_id && (
                    <span className="text-xs font-mono px-2 py-0.5 rounded bg-teal-50 text-teal-800">
                      Isolated: {m.patient_id}
                    </span>
                  )}
                </div>
              </div>
              <pre className="whitespace-pre-wrap text-sm text-slate-800 font-sans leading-relaxed">
                {m.generated_answer}
              </pre>
              <div className="border-t border-slate-200 pt-2">
                <div className="text-xs font-semibold text-slate-600 mb-1">
                  Retrieved Evidence Sources ({m.retrieved_sources.length})
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                  {m.retrieved_sources.map((src, sIdx) => (
                    <div key={sIdx} className="p-2 rounded bg-white border border-slate-200 text-xs">
                      <div className="font-semibold text-indigo-700">{src.label}</div>
                      <div className="text-slate-600 mt-0.5 line-clamp-2">{src.excerpt}</div>
                    </div>
                  ))}
                </div>
              </div>
              <div className="text-[11px] text-slate-500">{m.disclaimer}</div>
            </div>
          ))
        )}
      </div>

      <form onSubmit={handleSend} className="flex gap-2">
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Type your clinical research or cancer knowledge question..."
          className="flex-1 text-sm border border-slate-300 rounded-xl px-4 py-3 bg-white"
        />
        <button
          type="submit"
          disabled={busy}
          className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-teal-600 text-white text-sm font-medium hover:bg-teal-700 disabled:opacity-50"
        >
          <Send className="w-4 h-4" />
          {busy ? 'Retrieving...' : 'Send'}
        </button>
      </form>
    </div>
  );
};
