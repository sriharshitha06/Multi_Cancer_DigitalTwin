import React from 'react';
import { CheckCircle2, Eye, FileUp, Play, RefreshCw, Sparkles } from 'lucide-react';
import { api } from '../services/api';
import { MedicalReport, ReportExtraction } from '../types/api';
import { StatusBadge } from './StatusBadge';

interface ReportWorkflowProps {
  patientId: string;
  reports: MedicalReport[];
  onRefresh: () => Promise<void> | void;
  isAdmin: boolean;
}

export const ReportWorkflowPanel: React.FC<ReportWorkflowProps> = ({
  patientId,
  reports,
  onRefresh,
  isAdmin,
}) => {
  const [selectedReportId, setSelectedReportId] = React.useState<number | null>(
    reports[0]?.report_id ?? null
  );
  const [detail, setDetail] = React.useState<{
    report: MedicalReport;
    latest_extraction: ReportExtraction | null;
    preview_url: string;
  } | null>(null);
  const [previewUrl, setPreviewUrl] = React.useState<string | null>(null);
  const [structuredJson, setStructuredJson] = React.useState<string>('');
  const [reviewer, setReviewer] = React.useState<string>('researcher');
  const [busy, setBusy] = React.useState<string | null>(null);
  const [feedback, setFeedback] = React.useState<{ type: 'ok' | 'err'; msg: string } | null>(null);

  // Upload state
  const [uploadType, setUploadType] = React.useState<string>('pathology');
  const [uploadDate, setUploadDate] = React.useState<string>(new Date().toISOString().slice(0, 10));
  const [uploadFile, setUploadFile] = React.useState<File | null>(null);

  React.useEffect(() => {
    if (reports.length > 0 && !reports.some((r) => r.report_id === selectedReportId)) {
      setSelectedReportId(reports[0].report_id);
    } else if (reports.length === 0) {
      setSelectedReportId(null);
      setDetail(null);
    }
  }, [reports, selectedReportId]);

  const loadDetail = React.useCallback(async (rid: number) => {
    try {
      const res = await api.getReportDetail(rid);
      setDetail(res);
      setStructuredJson(
        JSON.stringify(res.latest_extraction?.structured_data || {}, null, 2)
      );
    } catch (err: any) {
      setFeedback({ type: 'err', msg: err.message });
    }
  }, []);

  React.useEffect(() => {
    if (selectedReportId !== null) {
      loadDetail(selectedReportId);
    }
  }, [selectedReportId, loadDetail]);

  React.useEffect(() => {
    let objectUrl: string | null = null;
    let cancelled = false;
    setPreviewUrl(null);
    if (selectedReportId !== null) {
      api.getReportPreviewUrl(selectedReportId).then((url) => {
        if (cancelled) {
          URL.revokeObjectURL(url);
          return;
        }
        objectUrl = url;
        setPreviewUrl(url);
      }).catch((err: any) => {
        if (!cancelled) setFeedback({ type: 'err', msg: err.message });
      });
    }
    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [selectedReportId]);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadFile) return;
    setBusy('uploading');
    setFeedback(null);
    try {
      const created = await api.uploadReport(patientId, uploadType, uploadDate, uploadFile);
      setUploadFile(null);
      setFeedback({ type: 'ok', msg: `Uploaded ${created.file_name} for ${patientId}.` });
      await onRefresh();
      setSelectedReportId(created.report_id);
    } catch (err: any) {
      setFeedback({ type: 'err', msg: err.message });
    } finally {
      setBusy(null);
    }
  };

  const handleProcess = async () => {
    if (selectedReportId === null) return;
    setBusy('processing');
    setFeedback(null);
    try {
      const res = await api.processReport(selectedReportId);
      if (res.error && !res.extraction) {
        setFeedback({ type: 'err', msg: `Processing failed: ${res.error}` });
      } else if (res.error) {
        setFeedback({
          type: 'err',
          msg: `Partial status (${res.processing_status}): ${res.error}`,
        });
      } else {
        setFeedback({
          type: 'ok',
          msg: 'EasyOCR + BioBERT extraction completed. Review structured fields below and approve to update the Digital Twin.',
        });
      }
      await loadDetail(selectedReportId);
      await onRefresh();
    } catch (err: any) {
      setFeedback({ type: 'err', msg: err.message });
    } finally {
      setBusy(null);
    }
  };

  const handleApprove = async (approvalStatus: 'approved' | 'rejected') => {
    if (selectedReportId === null) return;
    setBusy('approving');
    setFeedback(null);
    try {
      const parsed = JSON.parse(structuredJson || '{}');
      await api.approveReport(selectedReportId, {
        structured_data: parsed,
        approval_status: approvalStatus,
        reviewed_by: reviewer || 'researcher',
        apply_to_digital_twin: approvalStatus === 'approved',
      });
      setFeedback({
        type: 'ok',
        msg:
          approvalStatus === 'approved'
            ? `Approved and updated ${patientId}'s Digital Twin.`
            : 'Extraction marked as rejected.',
      });
      await loadDetail(selectedReportId);
      await onRefresh();
    } catch (err: any) {
      setFeedback({ type: 'err', msg: err.message });
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-6">
      {/* Upload Form */}
      {isAdmin && <form
        onSubmit={handleUpload}
        className="bg-white border border-slate-200 rounded-xl p-4 flex flex-wrap items-end gap-4"
      >
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Report Category</label>
          <select
            value={uploadType}
            onChange={(e) => setUploadType(e.target.value)}
            className="text-sm border border-slate-300 rounded-lg px-3 py-2 bg-white"
          >
            <option value="biopsy">Biopsy Report</option>
            <option value="pathology">Pathology Report</option>
            <option value="blood">Blood / Lab Report</option>
            <option value="other">Other Medical Document</option>
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Report Date</label>
          <input
            type="date"
            value={uploadDate}
            onChange={(e) => setUploadDate(e.target.value)}
            className="text-sm border border-slate-300 rounded-lg px-3 py-2"
          />
        </div>
        <div className="flex-1 min-w-56">
          <label className="block text-xs font-medium text-slate-600 mb-1">
            Upload PDF or Image for {patientId}
          </label>
          <input
            type="file"
            accept=".pdf,.png,.jpg,.jpeg,.tif,.tiff"
            onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
            className="block w-full text-sm text-slate-600 file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:bg-slate-100 file:text-slate-700 hover:file:bg-slate-200"
          />
        </div>
        <button
          type="submit"
          disabled={!uploadFile || busy !== null}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-teal-600 text-white text-sm font-medium hover:bg-teal-700 disabled:opacity-50"
        >
          <FileUp className="w-4 h-4" />
          {busy === 'uploading' ? 'Uploading...' : 'Upload Report'}
        </button>
      </form>}

      {feedback && (
        <div
          className={`p-3 rounded-lg text-sm border ${
            feedback.type === 'ok'
              ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
              : 'bg-rose-50 border-rose-200 text-rose-800'
          }`}
        >
          {feedback.msg}
        </div>
      )}

      {/* Report List + Workspace */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left List */}
        <div className="lg:col-span-4 bg-white border border-slate-200 rounded-xl p-4 space-y-2">
          <h4 className="text-sm font-semibold text-slate-800 mb-2">
            Reports for {patientId} ({reports.length})
          </h4>
          {reports.length === 0 ? (
            <p className="text-sm text-slate-500">No reports linked to this patient yet.</p>
          ) : (
            reports.map((rep) => (
              <button
                key={rep.report_id}
                type="button"
                onClick={() => setSelectedReportId(rep.report_id)}
                className={`w-full text-left p-3 rounded-lg border transition-colors ${
                  selectedReportId === rep.report_id
                    ? 'border-teal-500 bg-teal-50/50'
                    : 'border-slate-200 hover:bg-slate-50'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    {rep.report_type}
                  </span>
                  <StatusBadge status={rep.processing_status} />
                </div>
                <div className="text-sm font-medium text-slate-900 truncate mt-1">
                  {rep.file_name}
                </div>
                <div className="text-xs text-slate-500 mt-0.5">
                  Date: {rep.report_date || 'N/A'} · Origin: {rep.source_origin}
                </div>
              </button>
            ))
          )}
        </div>

        {/* Right Detail: PDF Preview + EasyOCR + BioBERT + Approval */}
        <div className="lg:col-span-8 space-y-4">
          {detail ? (
            <>
              <div className="bg-white border border-slate-200 rounded-xl p-4 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="text-sm font-semibold text-slate-900">
                    {detail.report.file_name}
                  </div>
                  <div className="text-xs text-slate-500">
                    Document ID: {detail.report.document_id || 'N/A'} · Status:{' '}
                    {detail.report.processing_status}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <a
                    href={previewUrl || undefined}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <Eye className="w-3.5 h-3.5" />
                    Open Original
                  </a>
                  {isAdmin && <button
                    type="button"
                    onClick={handleProcess}
                    disabled={busy !== null}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-medium hover:bg-indigo-700 disabled:opacity-50"
                  >
                    {busy === 'processing' ? (
                      <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <Play className="w-3.5 h-3.5" />
                    )}
                    {busy === 'processing' ? 'Running EasyOCR + BioBERT...' : 'Run EasyOCR + BioBERT'}
                  </button>}
                </div>
              </div>

              {/* PDF / Image Preview */}
              <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
                <div className="px-4 py-2 bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600">
                  Original Document Preview
                </div>
                <iframe
                  title={`Preview ${detail.report.file_name}`}
                  src={previewUrl || undefined}
                  className="w-full h-80 bg-slate-100"
                />
              </div>

              {/* OCR + BioBERT Extraction & Approval */}
              {detail.latest_extraction ? (
                <div className="bg-white border border-slate-200 rounded-xl p-4 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h4 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                      <Sparkles className="w-4 h-4 text-indigo-600" />
                      EasyOCR + BioBERT Extraction Review
                    </h4>
                    <div className="flex items-center gap-2">
                      <StatusBadge
                        status={detail.latest_extraction.approval_status}
                        label={`Approval: ${detail.latest_extraction.approval_status}`}
                      />
                      <StatusBadge
                        status={
                          detail.latest_extraction.model_status?.biobert_loaded
                            ? 'available'
                            : 'unavailable'
                        }
                        label={
                          detail.latest_extraction.model_status?.biobert_loaded
                            ? 'BioBERT Active'
                            : 'BioBERT Unavailable'
                        }
                      />
                    </div>
                  </div>

                  {detail.latest_extraction.model_status?.biobert_error && (
                    <div className="p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900">
                      <strong>BioBERT Status:</strong>{' '}
                      {detail.latest_extraction.model_status.biobert_error}
                    </div>
                  )}

                  {/* Entities */}
                  <div>
                    <div className="text-xs font-semibold text-slate-600 mb-1.5">
                      Identified Clinical Entities
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {detail.latest_extraction.biobert_entities.map((ent, idx) => (
                        <span
                          key={idx}
                          className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-slate-100 text-xs text-slate-800 border border-slate-200"
                        >
                          <span className="font-semibold text-indigo-700">{ent.label}:</span>
                          <span>{ent.text}</span>
                        </span>
                      ))}
                    </div>
                  </div>

                  {/* Extracted Raw OCR Text */}
                  <div>
                    <div className="text-xs font-semibold text-slate-600 mb-1">
                      EasyOCR Extracted Text (Confidence:{' '}
                      {detail.latest_extraction.model_status?.ocr_confidence ?? 'N/A'})
                    </div>
                    <pre className="p-3 bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-700 whitespace-pre-wrap max-h-48 overflow-y-auto">
                      {detail.latest_extraction.extracted_text}
                    </pre>
                  </div>

                  {/* Editable Structured Data & Human Approval */}
                  <div>
                    <div className="text-xs font-semibold text-slate-600 mb-1">
                      Structured Clinical JSON (Review & Edit Before Approving)
                    </div>
                    {isAdmin ? <textarea
                      value={structuredJson}
                      onChange={(e) => setStructuredJson(e.target.value)}
                      rows={8}
                      className="w-full font-mono text-xs p-3 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-teal-500"
                    /> : <pre className="w-full font-mono text-xs p-3 border border-slate-200 bg-slate-50 rounded-lg whitespace-pre-wrap">{structuredJson}</pre>}
                  </div>

                  {isAdmin && <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-100">
                    <div className="flex items-center gap-2">
                      <label className="text-xs text-slate-600">Reviewer:</label>
                      <input
                        type="text"
                        value={reviewer}
                        onChange={(e) => setReviewer(e.target.value)}
                        className="text-xs border border-slate-300 rounded-md px-2.5 py-1.5"
                      />
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => handleApprove('rejected')}
                        disabled={busy !== null}
                        className="px-3 py-1.5 rounded-lg border border-rose-300 text-rose-700 text-xs font-medium hover:bg-rose-50"
                      >
                        Reject Extraction
                      </button>
                      <button
                        type="button"
                        onClick={() => handleApprove('approved')}
                        disabled={busy !== null}
                        className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-medium hover:bg-emerald-700"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        Approve & Update Digital Twin
                      </button>
                    </div>
                  </div>}
                </div>
              ) : (
                <div className="bg-slate-50 border border-dashed border-slate-300 rounded-xl p-6 text-center text-sm text-slate-600">
                  Click <strong>Run EasyOCR + BioBERT</strong> above to extract text and clinical entities for human review.
                </div>
              )}
            </>
          ) : (
            <div className="bg-white border border-slate-200 rounded-xl p-8 text-center text-sm text-slate-500">
              Select a report to preview the original PDF and inspect OCR/BioBERT results.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
