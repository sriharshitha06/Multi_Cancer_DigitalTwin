import React from 'react';
import { BookOpen, Database, Search } from 'lucide-react';
import { api } from '../services/api';
import { StatusBadge } from '../components/StatusBadge';

const CANCERS = ['Breast', 'Lung', 'Oral', 'Cervical', 'Colon'];

export const KnowledgeBasePage: React.FC = () => {
  const [status, setStatus] = React.useState<any>(null);
  const [selectedCancer, setSelectedCancer] = React.useState('Breast');
  const [sectionsData, setSectionsData] = React.useState<any>(null);
  const [query, setQuery] = React.useState('');
  const [searchResults, setSearchResults] = React.useState<any[]>([]);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const loadStatus = React.useCallback(async () => {
    const st = await api.getKnowledgeStatus();
    setStatus(st);
  }, []);

  React.useEffect(() => {
    loadStatus().catch((e) => setError(e.message));
  }, [loadStatus]);

  React.useEffect(() => {
    api
      .getKnowledgeSections(selectedCancer)
      .then(setSectionsData)
      .catch((e) => setError(e.message));
  }, [selectedCancer]);

  const handleIngest = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.ingestKnowledge(false);
      await loadStatus();
      const sec = await api.getKnowledgeSections(selectedCancer);
      setSectionsData(sec);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    setBusy(true);
    try {
      const res = await api.searchKnowledge(query, selectedCancer);
      setSearchResults(res.results || []);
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
          <h2 className="text-2xl font-bold text-slate-900">Cancer Knowledge Base</h2>
          <p className="text-sm text-slate-600 mt-0.5">
            Educational oncology reference indexed from <code>Data/Knowledge_base/Cancer_KB.pdf</code>. Separate from patient clinical records.
          </p>
        </div>
        <button
          type="button"
          onClick={handleIngest}
          disabled={busy}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
        >
          <Database className="w-4 h-4" />
          {busy ? 'Ingesting PDF...' : 'Ingest / Verify Cancer_KB.pdf'}
        </button>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-sm text-rose-700">
          {error}
        </div>
      )}

      {status && (
        <div className="bg-white border border-slate-200 rounded-xl p-4 flex flex-wrap items-center justify-between gap-4 text-sm">
          <div className="flex items-center gap-3">
            <BookOpen className="w-5 h-5 text-indigo-600" />
            <div>
              <div className="font-semibold text-slate-900">
                {status.document_record?.title || 'Cancer_KB.pdf'}
              </div>
              <div className="text-xs text-slate-500">
                Pages: {status.document_record?.total_pages ?? 'Not ingested'} · Chunks:{' '}
                {status.document_record?.total_chunks ?? 0} · Embeddings:{' '}
                {status.document_record?.embedding_model ?? 'all-MiniLM-L6-v2'}
              </div>
            </div>
          </div>
          <StatusBadge
            status={status.vector_store_ready ? 'ingested' : 'pending'}
            label={status.vector_store_ready ? 'FAISS Vector Store Ready' : 'Ingestion Pending'}
          />
        </div>
      )}

      {/* Search Bar */}
      <form
        onSubmit={handleSearch}
        className="bg-white border border-slate-200 rounded-xl p-4 flex flex-wrap gap-3"
      >
        <div className="relative flex-1 min-w-64">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search Cancer_KB.pdf (e.g. mammography screening, HPV vaccination, oral lesions)..."
            className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-lg"
          />
        </div>
        <button
          type="submit"
          disabled={busy}
          className="px-4 py-2 rounded-lg bg-slate-900 text-white text-sm font-medium hover:bg-slate-800"
        >
          Search Knowledge Base
        </button>
      </form>

      {searchResults.length > 0 && (
        <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-3">
          <h3 className="text-sm font-semibold text-slate-900">Retrieved Knowledge Passages</h3>
          {searchResults.map((hit, idx) => (
            <div key={idx} className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-sm space-y-1">
              <div className="text-xs font-semibold text-indigo-700">
                {hit.source} · Page {hit.page} · Topic: {hit.cancer_topic}
              </div>
              <p className="text-slate-700 text-xs leading-relaxed">{hit.content}</p>
            </div>
          ))}
        </div>
      )}

      {/* Cancer Category Tabs */}
      <div className="flex flex-wrap gap-2">
        {CANCERS.map((c) => (
          <button
            key={c}
            type="button"
            onClick={() => setSelectedCancer(c)}
            className={`px-4 py-2 rounded-lg text-sm font-medium border ${
              selectedCancer === c
                ? 'bg-teal-600 text-white border-teal-600'
                : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50'
            }`}
          >
            {c} Cancer
          </button>
        ))}
      </div>

      {sectionsData && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {sectionsData.sections.map((sec: any) => (
            <div key={sec.topic} className="bg-white border border-slate-200 rounded-xl p-4 space-y-2">
              <h4 className="text-sm font-semibold text-slate-900">{sec.topic}</h4>
              {sec.passages.length === 0 ? (
                <p className="text-xs text-slate-500">
                  Ingest Cancer_KB.pdf to populate retrieved excerpts for this section.
                </p>
              ) : (
                sec.passages.map((p: any, idx: number) => (
                  <div key={idx} className="text-xs text-slate-700 bg-slate-50 p-2.5 rounded-lg">
                    <div className="font-semibold text-slate-500 mb-1">
                      {p.source} — Page {p.page}
                    </div>
                    <p className="leading-relaxed">{p.excerpt}</p>
                  </div>
                ))
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
