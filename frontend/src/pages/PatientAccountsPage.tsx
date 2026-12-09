import React from 'react';
import { KeyRound, RefreshCw, ShieldCheck } from 'lucide-react';
import { api } from '../services/api';
import { PatientAccountStatus } from '../types/api';

export const PatientAccountsPage: React.FC = () => {
  const [accounts, setAccounts] = React.useState<PatientAccountStatus[]>([]);
  const [passwords, setPasswords] = React.useState<Record<string, string>>({});
  const [busy, setBusy] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);

  const load = React.useCallback(async () => {
    try {
      setAccounts(await api.listPatientAccounts());
      setError(null);
    } catch (err: any) {
      setError(err.message || 'Unable to load patient logins.');
    }
  }, []);

  React.useEffect(() => { load(); }, [load]);

  const save = async (patientId: string) => {
    const password = passwords[patientId] || '';
    if (password.length < 2) {
      setError('Passwords must have at least 2 characters.');
      return;
    }
    setBusy(patientId);
    setError(null);
    setNotice(null);
    try {
      await api.setPatientAccount(patientId, password);
      setPasswords((current) => ({ ...current, [patientId]: '' }));
      setNotice(`Login access is ready for ${patientId}. Give the password to the patient securely.`);
      await load();
    } catch (err: any) {
      setError(err.message || 'Unable to save this login.');
    } finally {
      setBusy(null);
    }
  };

  return (
    <section className="space-y-5">
      <header>
        <div className="flex items-center gap-2 text-teal-800"><KeyRound className="h-5 w-5" /><span className="text-sm font-semibold">Admin access management</span></div>
        <h2 className="mt-2 text-2xl font-bold text-slate-900">Patient logins</h2>
        <p className="mt-1 text-sm text-slate-600">Each patient signs in with their patient ID and their own password. New development demo accounts use the patient ID as the initial password. Set or reset passwords here; passwords are stored as salted hashes.</p>
      </header>
      {error && <div role="alert" className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-sm text-rose-700">{error}</div>}
      {notice && <div role="status" className="rounded-lg bg-emerald-50 border border-emerald-200 px-3 py-2 text-sm text-emerald-800">{notice}</div>}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
          <p className="text-sm font-semibold text-slate-800">{accounts.length} patient records</p>
          <button type="button" onClick={load} className="inline-flex items-center gap-1.5 text-sm text-slate-600 hover:text-teal-700"><RefreshCw className="h-4 w-4" /> Refresh</button>
        </div>
        <div className="divide-y divide-slate-100">
          {accounts.map((account) => (
            <div key={account.patient_id} className="grid gap-3 p-4 md:grid-cols-[1fr_1fr_auto] md:items-center">
              <div>
                <div className="font-mono text-sm font-semibold text-slate-900">{account.username}</div>
                <div className="mt-1 flex items-center gap-1 text-xs text-slate-500"><ShieldCheck className="h-3.5 w-3.5" />{account.is_active ? 'Login active' : 'No login set up'}</div>
              </div>
              <label className="text-xs font-medium text-slate-600">{account.is_active ? 'Set a new password' : 'Create password'}
                <input
                  type="password"
                  minLength={2}
                  autoComplete="new-password"
                  value={passwords[account.patient_id] || ''}
                  onChange={(event) => setPasswords((current) => ({ ...current, [account.patient_id]: event.target.value }))}
                  placeholder="At least 2 characters"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </label>
              <button type="button" onClick={() => save(account.patient_id)} disabled={busy === account.patient_id} className="rounded-lg bg-teal-700 px-4 py-2 text-sm font-medium text-white hover:bg-teal-800 disabled:opacity-50">
                {busy === account.patient_id ? 'Saving…' : account.is_active ? 'Reset password' : 'Create login'}
              </button>
            </div>
          ))}
          {accounts.length === 0 && <p className="p-6 text-sm text-slate-500">No patient records found.</p>}
        </div>
      </div>
      <p className="text-xs leading-relaxed text-slate-500">Share passwords directly with patients through your approved secure process. Do not send passwords in chat or email.</p>
    </section>
  );
};
