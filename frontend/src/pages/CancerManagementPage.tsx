import React from 'react';
import { Cpu, FolderKanban } from 'lucide-react';
import { api } from '../services/api';

export const CancerManagementPage: React.FC<{ onOpenTwin: (pid: string) => void }> = ({
  onOpenTwin,
}) => {
  const [data, setData] = React.useState<any>(null);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    api
      .getCancerManagement()
      .then(setData)
      .catch((e) => setError(e.message));
  }, []);

  if (error) return <div className="p-4 bg-rose-50 text-rose-700 rounded-xl">{error}</div>;
  if (!data) return <div className="text-sm text-slate-500">Loading cancer categories...</div>;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">Cancer Classification & Management</h2>
        <p className="text-sm text-slate-600 mt-0.5">{data.categorization_method}</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
        {data.categories.map((cat: any) => (
          <div key={cat.category} className="bg-white border border-slate-200 rounded-xl p-5 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 font-semibold text-slate-900">
                <FolderKanban className="w-4 h-4 text-teal-600" />
                {cat.category} Cancer
              </div>
              <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-teal-50 text-teal-800">
                {cat.count} patients
              </span>
            </div>
            <div className="space-y-2">
              {cat.patients.map((p: any) => (
                <div
                  key={p.patient_id}
                  className="p-3 rounded-lg bg-slate-50 border border-slate-200 flex items-center justify-between gap-2"
                >
                  <div>
                    <div className="font-mono text-xs font-bold text-slate-900">{p.patient_id}</div>
                    <div className="text-xs text-slate-600">
                      {p.age} yrs · {p.sex} · {p.stage || 'Stage N/A'}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => onOpenTwin(p.patient_id)}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-900 text-white text-xs hover:bg-teal-700"
                  >
                    <Cpu className="w-3 h-3" />
                    Twin
                  </button>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
