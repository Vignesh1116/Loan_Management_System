import React, { useEffect, useState } from 'react';
import { Download, MessageCircle, FileText, CheckCircle2, Eye } from 'lucide-react';
import { apiFetch, downloadFile, fetchFileBlobUrl } from '../../api/client';
import { Customer, Loan, StatementRecord } from '../../types';
import { formatDateTime } from '../../utils/format';
import { useToast } from '../../context/ToastContext';
import { Button, Card, EmptyState, LoadingSpinner, Modal, PageHeader, Select, StatusBadge } from '../../components/ui';

export const StatementsPage: React.FC = () => {
  const { showToast } = useToast();
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [loans, setLoans] = useState<Loan[]>([]);
  const [statements, setStatements] = useState<StatementRecord[]>([]);
  const [customerId, setCustomerId] = useState('');
  const [loanId, setLoanId] = useState('');
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);

  const [previewStmt, setPreviewStmt] = useState<StatementRecord | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [sending, setSending] = useState(false);

  const loadStatements = async () => {
    setLoading(true);
    try {
      const data = await apiFetch<StatementRecord[]>('/statements');
      setStatements(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    apiFetch<Customer[]>('/customers').then(setCustomers).catch(() => {});
    loadStatements();
  }, []);

  useEffect(() => {
    if (!customerId) {
      setLoans([]);
      setLoanId('');
      return;
    }
    apiFetch<Loan[]>(`/loans?customer_id=${customerId}`).then((list) => {
      setLoans(list);
      setLoanId(list[0] ? String(list[0].id) : '');
    });
  }, [customerId]);

  const openPreview = async (stm: StatementRecord) => {
    try {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      const url = await fetchFileBlobUrl(`/statements/${stm.id}/download`);
      setPreviewStmt(stm);
      setPreviewUrl(url);
    } catch (err: any) {
      showToast(err.message, 'error');
    }
  };

  const closePreview = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPreviewUrl(null);
    setPreviewStmt(null);
  };

  const handleGenerate = async () => {
    if (!customerId || !loanId) return;
    setGenerating(true);
    try {
      const stm = await apiFetch<StatementRecord>('/statements/generate', {
        method: 'POST',
        body: JSON.stringify({ customer_id: Number(customerId), loan_id: Number(loanId) }),
      });
      showToast(`Statement ${stm.statement_reference} generated. Please review before sending.`, 'success');
      loadStatements();
      await openPreview(stm);
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setGenerating(false);
    }
  };

  const handleShare = async (stm: StatementRecord) => {
    setSending(true);
    try {
      const updated = await apiFetch<StatementRecord>(`/statements/${stm.id}/share-whatsapp`, {
        method: 'POST',
        body: JSON.stringify({ channel: 'auto' }),
      });
      if (updated.whatsapp_channel === 'manual_wa_me' && updated.whatsapp_url) {
        window.open(updated.whatsapp_url, '_blank', 'noopener');
        showToast('Opened WhatsApp link. Attach the downloaded PDF manually.', 'info');
      } else {
        showToast('Dispatched via WhatsApp Cloud API (awaiting delivery confirmation).', 'success');
      }
      loadStatements();
      if (previewStmt?.id === stm.id) setPreviewStmt(updated);
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setSending(false);
    }
  };

  const confirmDelivery = async (stm: StatementRecord) => {
    try {
      await apiFetch(`/statements/${stm.id}/delivery-status`, {
        method: 'PATCH',
        body: JSON.stringify({ status: 'delivery_confirmed', notes: 'Confirmed delivered' }),
      });
      showToast('Marked as delivery confirmed.', 'success');
      loadStatements();
    } catch (err: any) {
      showToast(err.message, 'error');
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="PDF Statements & WhatsApp Sharing"
        subtitle="Generate isolated customer loan statements with unique references and track honest delivery status."
      />

      <Card className="p-5">
        <h2 className="text-sm font-semibold mb-3">Generate Individual Statement</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 items-end">
          <Select label="Customer" value={customerId} onChange={(e) => setCustomerId(e.target.value)}>
            <option value="">Select customer...</option>
            {customers.map((c) => (
              <option key={c.id} value={c.id}>{c.full_name} ({c.mobile_number})</option>
            ))}
          </Select>
          <Select label="Loan Account" value={loanId} onChange={(e) => setLoanId(e.target.value)}>
            <option value="">Select loan...</option>
            {loans.map((l) => (
              <option key={l.id} value={l.id}>{l.loan_reference} — ₹{l.original_amount}</option>
            ))}
          </Select>
          <Button onClick={handleGenerate} loading={generating} disabled={!customerId || !loanId}>
            <FileText className="w-4 h-4" /> Generate PDF Statement
          </Button>
        </div>
      </Card>

      <Card className="p-4">
        {loading ? (
          <LoadingSpinner />
        ) : statements.length === 0 ? (
          <EmptyState title="No statements generated yet" />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="text-left py-2.5 px-2">Reference</th>
                  <th className="text-left py-2.5 px-2">Customer</th>
                  <th className="text-left py-2.5 px-2">Loan</th>
                  <th className="text-left py-2.5 px-2">Generated</th>
                  <th className="text-center py-2.5 px-2">Status</th>
                  <th className="text-right py-2.5 px-2">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {statements.map((s) => (
                  <tr key={s.id}>
                    <td className="py-2.5 px-2 font-mono text-xs">{s.statement_reference}</td>
                    <td className="py-2.5 px-2">
                      <p className="font-medium">{s.customer_name}</p>
                      <p className="text-xs text-slate-500">{s.customer_mobile}</p>
                    </td>
                    <td className="py-2.5 px-2 font-mono text-xs">{s.loan_reference}</td>
                    <td className="py-2.5 px-2 text-xs">{formatDateTime(s.generated_at)}</td>
                    <td className="py-2.5 px-2 text-center"><StatusBadge status={s.status} /></td>
                    <td className="py-2.5 px-2 text-right space-x-1 whitespace-nowrap">
                      <Button size="sm" variant="ghost" onClick={() => openPreview(s)} title="Preview PDF before sending">
                        <Eye className="w-3.5 h-3.5 text-brand-600" /> Preview
                      </Button>
                      <Button size="sm" variant="outline" onClick={() => downloadFile(`/statements/${s.id}/download`, s.file_name)}>
                        <Download className="w-3.5 h-3.5" /> PDF
                      </Button>
                      <Button size="sm" variant="secondary" onClick={() => openPreview(s)}>
                        <MessageCircle className="w-3.5 h-3.5 text-emerald-600" /> Review & Send
                      </Button>
                      {s.status !== 'delivery_confirmed' && s.status !== 'generated' && (
                        <Button size="sm" variant="ghost" onClick={() => confirmDelivery(s)} title="Mark delivery confirmed">
                          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal
        open={!!previewStmt}
        onClose={closePreview}
        title={`Preview Statement — ${previewStmt?.statement_reference || ''}`}
        size="xl"
      >
        {previewStmt && (
          <div className="space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 text-xs">
              <div>
                <p className="font-semibold text-slate-900 dark:text-white">
                  {previewStmt.customer_name} • {previewStmt.customer_mobile}
                </p>
                <p className="text-slate-500">
                  Loan: {previewStmt.loan_reference} | Ref: {previewStmt.statement_reference}
                </p>
              </div>
              <StatusBadge status={previewStmt.status} />
            </div>

            {previewUrl ? (
              <iframe
                src={previewUrl}
                title="PDF Statement Preview"
                className="w-full h-[60vh] rounded-xl border border-slate-200 dark:border-slate-700 bg-white"
              />
            ) : (
              <LoadingSpinner label="Loading PDF preview..." />
            )}

            <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-200 dark:border-slate-800">
              <p className="text-xs text-slate-500">
                Review the statement above before sending it to the customer&apos;s WhatsApp number.
              </p>
              <div className="flex flex-wrap gap-2">
                <Button variant="outline" onClick={closePreview}>
                  Close
                </Button>
                <Button
                  variant="secondary"
                  onClick={() => downloadFile(`/statements/${previewStmt.id}/download`, previewStmt.file_name)}
                >
                  <Download className="w-4 h-4" /> Download PDF
                </Button>
                <Button loading={sending} onClick={() => handleShare(previewStmt)}>
                  <MessageCircle className="w-4 h-4" /> Confirm & Send on WhatsApp
                </Button>
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
};
