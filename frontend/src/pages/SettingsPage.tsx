import React from 'react';
import { Layers, Settings as SettingsIcon } from 'lucide-react';
import { api } from '../services/api';
import { StatusBadge } from '../components/StatusBadge';

export const SettingsPage: React.FC = () => {
  const [sys, setSys] = React.useState<any>(null);
  const [future, setFuture] = React.useState<any>(null);

  React.useEffect(() => {
    api.getSystemSettings().then(setSys).catch(() => {});
    api.getFutureEnhancements().then(setFuture).catch(() => {});
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">Settings & Future Enhancements</h2>
        <p className="text-sm text-slate-600 mt-0.5">
          Runtime configuration and preserved FE-01 through FE-05 architectural extension points.
        </p>
      </div>

      {sys && (
        <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-3">
          <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
            <SettingsIcon className="w-4 h-4 text-teal-600" />
            Runtime Configuration
          </h3>
          <dl className="grid grid-cols-1 md:grid-cols-2 gap-3 text-sm">
            <div className="p-3 bg-slate-50 rounded-lg">
              <dt className="text-xs text-slate-500">Database Backend</dt>
              <dd className="font-semibold">{sys.database_backend}</dd>
            </div>
            <div className="p-3 bg-slate-50 rounded-lg">
              <dt className="text-xs text-slate-500">BioBERT Model</dt>
              <dd className="font-mono text-xs font-semibold">{sys.biobert_model}</dd>
            </div>
            <div className="p-3 bg-slate-50 rounded-lg">
              <dt className="text-xs text-slate-500">Embedding Model</dt>
              <dd className="font-mono text-xs font-semibold">{sys.embedding_model}</dd>
            </div>
            <div className="p-3 bg-slate-50 rounded-lg">
              <dt className="text-xs text-slate-500">RAG LLM Provider</dt>
              <dd className="font-semibold">{sys.llm_provider}</dd>
            </div>
          </dl>
        </div>
      )}

      {future && (
        <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <Layers className="w-4 h-4 text-indigo-600" />
              Preserved Future Enhancements (FE-01 to FE-05)
            </h3>
            <span className="text-xs text-slate-500">Architectural Roadmaps</span>
          </div>
          <p className="text-xs text-amber-800 bg-amber-50 border border-amber-200 p-3 rounded-lg">
            {future.note}
          </p>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {future.enhancements.map((fe: any) => (
              <div key={fe.id} className="p-4 rounded-xl border border-slate-200 bg-slate-50 space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-bold text-indigo-700">{fe.id}</span>
                  <StatusBadge status="pending" label={fe.status} />
                </div>
                <div className="font-semibold text-sm text-slate-900">{fe.title}</div>
                <p className="text-xs text-slate-600 leading-relaxed">{fe.description}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
