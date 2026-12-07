import React from 'react';
import { Cpu, Plus, Search, UserCheck } from 'lucide-react';
import { api } from '../services/api';
import { PatientSummary } from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

const CANCER_FILTERS = ['All', 'Breast', 'Lung', 'Oral', 'Cervical', 'Colon'];

export const PatientsPage: React.FC<{
  initialSearch: string;
  onOpenTwin: (patientId: string) => void;
  onPatientsChanged: () => Promise<void>;
}> = ({ initialSearch, onOpenTwin, onPatientsChanged }) => {
  const [patients, setPatients] = React.useState<PatientSummary[]>([]);
  const [search, setSearch] = React.useState(initialSearch);
  const [cancerFilter, setCancerFilter] = React.useState('All');
  const [loading, setLoading] = React.useState(true);
  const [showAdd, setShowAdd] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const [form, setForm] = React.useState({
    patient_id: '',
    age: 50,
    sex: 'Female',
    cancer_type: 'Breast',
    diagnosis_date: new Date().toISOString().slice(0, 10),
    stage: '',
    site: '',
    histology: '',
  });

  React.useEffect(() => {
    setSearch(initialSearch);
  }, [initialSearch]);

  const load = React.useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.listPatients({ search, cancer_type: cancerFilter });
      setPatients(data);
      setError(null);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [search, cancerFilter]);

  React.useEffect(() => {
    load();
  }, [load]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await api.createPatient({
        ...form,
        age: Number(form.age),
        is_synthetic: false,
      });
      setShowAdd(false);
      setForm({
        patient_id: '',
        age: 50,
        sex: 'Female',
        cancer_type: 'Breast',
        diagnosis_date: new Date().toISOString().slice(0, 10),
        stage: '',
        site: '',
        histology: '',
      });
      await load();
      await onPatientsChanged();
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Patient Registry</h2>
          <p className="text-sm text-slate-600 mt-0.5">
            Search by Patient ID, filter by cancer category, add new patients, or open an independent Digital Twin.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowAdd(!showAdd)}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-teal-600 text-white text-sm font-medium hover:bg-teal-700"
        >
          <Plus className="w-4 h-4" />
          Add New Patient
        </button>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-sm text-rose-700">
          {error}
        </div>
      )}

      {/* Add Patient Form */}
      {showAdd && (
        <form
          onSubmit={handleCreate}
          className="bg-white border border-slate-200 rounded-xl p-5 grid grid-cols-1 md:grid-cols-4 gap-4"
        >
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Patient ID *</label>
            <input
              required
              value={form.patient_id}
              onChange={(e) => setForm({ ...form, patient_id: e.target.value })}
              placeholder="e.g. PAT-BR-003"
              className="w-full text-sm border border-slate-300 rounded-lg px-3 py-2"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Cancer Category *</label>
            <select
              value={form.cancer_type}
              onChange={(e) => setForm({ ...form, cancer_type: e.target.value })}
              className="w-full text-sm border border-slate-300 rounded-lg px-3 py-2 bg-white"
            >
              <option>Breast</option>
              <option>Lung</option>
              <option>Oral</option>
              <option>Cervical</option>
              <option>Colon</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Age *</label>
            <input
              type="number"
              min={0}
              max={120}
              required
              value={form.age}
              onChange={(e) => setForm({ ...form, age: Number(e.target.value) })}
              className="w-full text-sm border border-slate-300 rounded-lg px-3 py-2"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Sex *</label>
            <select
              value={form.sex}
              onChange={(e) => setForm({ ...form, sex: e.target.value })}
              className="w-full text-sm border border-slate-300 rounded-lg px-3 py-2 bg-white"
            >
              <option>Female</option>
              <option>Male</option>
              <option>Other</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Diagnosis Date *</label>
            <input
              type="date"
              required
              value={form.diagnosis_date}
              onChange={(e) => setForm({ ...form, diagnosis_date: e.target.value })}
              className="w-full text-sm border border-slate-300 rounded-lg px-3 py-2"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Stage</label>
            <input
              value={form.stage}
              onChange={(e) => setForm({ ...form, stage: e.target.value })}
              placeholder="e.g. IIA"
              className="w-full text-sm border border-slate-300 rounded-lg px-3 py-2"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Tumour Site</label>
            <input
              value={form.site}
              onChange={(e) => setForm({ ...form, site: e.target.value })}
              placeholder="e.g. Left breast"
              className="w-full text-sm border border-slate-300 rounded-lg px-3 py-2"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Histology</label>
            <input
              value={form.histology}
              onChange={(e) => setForm({ ...form, histology: e.target.value })}
              placeholder="e.g. Adenocarcinoma"
              className="w-full text-sm border border-slate-300 rounded-lg px-3 py-2"
            />
          </div>
          <div className="md:col-span-4 flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowAdd(false)}
              className="px-4 py-2 rounded-lg border border-slate-300 text-sm text-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-4 py-2 rounded-lg bg-teal-600 text-white text-sm font-medium hover:bg-teal-700"
            >
              Create Patient & Digital Twin
            </button>
          </div>
        </form>
      )}

      {/* Search & Filter Controls */}
      <div className="bg-white border border-slate-200 rounded-xl p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="relative flex-1 min-w-60">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter by Patient ID..."
            className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-lg"
          />
        </div>
        <div className="flex flex-wrap gap-1.5">
          {CANCER_FILTERS.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setCancerFilter(cat)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium border ${
                cancerFilter === cat
                  ? 'bg-slate-900 text-white border-slate-900'
                  : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50'
              }`}
            >
              {cat}
            </button>
          ))}
        </div>
      </div>

      {/* Patients Table */}
      <div className="bg-white border border-slate-200 rounded-xl overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Patient ID</th>
              <th className="px-4 py-3">Cancer Type</th>
              <th className="px-4 py-3">Demographics</th>
              <th className="px-4 py-3">Stage & Site</th>
              <th className="px-4 py-3">Linked Records</th>
              <th className="px-4 py-3">Origin</th>
              <th className="px-4 py-3 text-right">Digital Twin</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {loading ? (
              <tr>
                <td colSpan={7} className="px-4 py-6 text-center text-slate-500">
                  Loading patients...
                </td>
              </tr>
            ) : patients.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-6 text-center text-slate-500">
                  No patients matched your search criteria.
                </td>
              </tr>
            ) : (
              patients.map((p) => (
                <tr key={p.patient_id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3 font-mono font-semibold text-slate-900">
                    {p.patient_id}
                  </td>
                  <td className="px-4 py-3">
                    <span className="px-2.5 py-1 rounded-md bg-teal-50 text-teal-800 text-xs font-semibold">
                      {p.cancer_type}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-slate-700">
                    {p.age} yrs · {p.sex}
                    <div className="text-xs text-slate-400">Dx: {p.diagnosis_date}</div>
                  </td>
                  <td className="px-4 py-3 text-slate-700">
                    <div>{p.stage || 'Not recorded'}</div>
                    <div className="text-xs text-slate-500">{p.site || 'N/A'}</div>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">
                    {p.report_count} reports · {p.wearable_count} wearable · {p.alert_count} alerts
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge
                      status={p.is_synthetic ? 'pending' : 'approved'}
                      label={p.is_synthetic ? 'Synthetic Demo' : 'Custom Entry'}
                    />
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={() => onOpenTwin(p.patient_id)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-medium hover:bg-teal-700 transition-colors"
                    >
                      <Cpu className="w-3.5 h-3.5" />
                      Open Digital Twin
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
