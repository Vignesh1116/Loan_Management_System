import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, AlertTriangle, FileText, CreditCard, Download, MessageCircle } from 'lucide-react';
import { apiFetch, downloadFile } from '../../api/client';
import { Installment, Loan, StatementRecord } from '../../types';
import { formatDate, formatINR } from '../../utils/format';
import { useToast } from '../../context/ToastContext';
import {
  Button,
  Card,
  Input,
  LoadingSpinner,
  Modal,
  PageHeader,
  StatCard,
  StatusBadge,
} from '../../components/ui';

export const LoanDetailPage: React.FC = () => {
  const { id } = useParams();
  const { showToast } = useToast();
  const [loan, setLoan] = useState<Loan | null>(null);
  const [schedule, setSchedule] = useState<Installment[]>([]);
  const [loading, setLoading] = useState(true);
  const [fineTarget, setFineTarget] = useState<Installment | null>(null);
  const [fineReason, setFineReason] = useState('Missed installment');
  const [fineAmount, setFineAmount] = useState('');
  const [busy, setBusy] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const [l, s] = await Promise.all([
        apiFetch<Loan>(`/loans/${id}`),
        apiFetch<Installment[]>(`/loans/${id}/schedule`),
      ]);
      setLoan(l);
      setSchedule(s);
      setFineAmount(l.fixed_fine_amount);
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [id]);

  const markMissed = async (inst: Installment) => {
    try {
      await apiFetch(`/loans/installments/${inst.id}/mark-missed`, { method: 'POST' });
      showToast(`Installment #${inst.installment_number} marked as missed (carried forward).`, 'success');
      load();
    } catch (err: any) {
      showToast(err.message, 'error');
    }
  };

  const applyFine = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!fineTarget) return;
    setBusy(true);
    try {
      await apiFetch('/fines/apply', {
        method: 'POST',
        body: JSON.stringify({
          installment_id: fineTarget.id,
          fine_amount: fineAmount,
          reason: fineReason,
        }),
      });
      showToast('Fixed fine applied once.', 'success');
      setFineTarget(null);
      load();
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  const generateAndDownload = async () => {
    if (!loan) return;
    try {
      const stm = await apiFetch<StatementRecord>('/statements/generate', {
        method: 'POST',
        body: JSON.stringify({ customer_id: loan.customer_id, loan_id: loan.id }),
      });
      await downloadFile(`/statements/${stm.id}/download`, stm.file_name);
      showToast(`Statement ${stm.statement_reference} downloaded.`, 'success');
    } catch (err: any) {
      showToast(err.message, 'error');
    }
  };

  const generateAndShare = async () => {
    if (!loan) return;
    try {
      const stm = await apiFetch<StatementRecord>('/statements/generate', {
        method: 'POST',
        body: JSON.stringify({ customer_id: loan.customer_id, loan_id: loan.id }),
      });
      const shared = await apiFetch<StatementRecord>(`/statements/${stm.id}/share-whatsapp`, {
        method: 'POST',
        body: JSON.stringify({ channel: 'auto' }),
      });
      if (shared.whatsapp_url) {
        window.open(shared.whatsapp_url, '_blank', 'noopener');
      }
      showToast('WhatsApp share prepared. Attach the PDF if using manual sharing.', 'info');
    } catch (err: any) {
      showToast(err.message, 'error');
    }
  };

  if (loading) return <LoadingSpinner />;
  if (!loan) return null;

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Loan ${loan.loan_reference}`}
        subtitle={`${loan.customer_name}${loan.purpose ? ` • ${loan.purpose}` : ''} • ${loan.duration_count} ${loan.frequency} EMIs • Interest: 0.00%`}
        actions={
          <>
            <Link to="/admin/loans">
              <Button variant="outline"><ArrowLeft className="w-4 h-4" /> Back</Button>
            </Link>
            <Button variant="outline" onClick={generateAndDownload}>
              <Download className="w-4 h-4" /> PDF Statement
            </Button>
            <Button variant="outline" onClick={generateAndShare}>
              <MessageCircle className="w-4 h-4 text-emerald-600" /> WhatsApp
            </Button>
            <Link to={`/admin/payments/record?customer_id=${loan.customer_id}&loan_id=${loan.id}`}>
              <Button><CreditCard className="w-4 h-4" /> Record Payment</Button>
            </Link>
          </>
        }
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard title="Original Principal" value={formatINR(loan.original_amount)} subtitle={`EMI: ${formatINR(loan.installment_amount)}`} icon={<FileText className="w-5 h-5" />} tone="brand" />
        <StatCard title="Principal Paid" value={formatINR(loan.total_principal_paid)} subtitle={`Remaining: ${formatINR(loan.principal_outstanding)}`} icon={<CreditCard className="w-5 h-5" />} tone="success" />
        <StatCard title="Fine Outstanding" value={formatINR(loan.fine_outstanding)} subtitle={`Charged: ${formatINR(loan.total_fines_charged)} | Waived: ${formatINR(loan.total_fines_waived)}`} icon={<AlertTriangle className="w-5 h-5" />} tone="warning" />
        <StatCard title="Total Outstanding" value={formatINR(loan.total_outstanding)} subtitle={`Overdue EMIs: ${loan.overdue_installments_count}`} icon={<AlertTriangle className="w-5 h-5" />} tone="danger" />
      </div>

      <Card className="p-5">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-base font-semibold">Installment Schedule</h2>
            <p className="text-xs text-slate-500">
              Missed EMIs are never deleted or auto-marked paid. Unpaid amounts carry forward separately.
            </p>
          </div>
          <StatusBadge status={loan.status} />
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="text-center py-2.5 px-2">#</th>
                <th className="text-left py-2.5 px-2">Due Date</th>
                <th className="text-right py-2.5 px-2">Scheduled</th>
                <th className="text-right py-2.5 px-2">Paid</th>
                <th className="text-right py-2.5 px-2">Remaining</th>
                <th className="text-right py-2.5 px-2">Fine</th>
                <th className="text-center py-2.5 px-2">Status</th>
                <th className="text-left py-2.5 px-2">Paid Date</th>
                <th className="text-right py-2.5 px-2">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
              {schedule.map((inst) => (
                <tr key={inst.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                  <td className="py-2.5 px-2 text-center font-semibold">{inst.installment_number}</td>
                  <td className="py-2.5 px-2 text-xs">{formatDate(inst.due_date)}</td>
                  <td className="py-2.5 px-2 text-right tabular-nums">{formatINR(inst.scheduled_amount)}</td>
                  <td className="py-2.5 px-2 text-right tabular-nums text-emerald-600">{formatINR(inst.principal_paid)}</td>
                  <td className="py-2.5 px-2 text-right tabular-nums font-medium">{formatINR(inst.remaining_amount)}</td>
                  <td className="py-2.5 px-2 text-right tabular-nums text-amber-600">
                    {Number(inst.fine_amount) > 0 ? formatINR(inst.fine_amount) : '—'}
                  </td>
                  <td className="py-2.5 px-2 text-center"><StatusBadge status={inst.status} /></td>
                  <td className="py-2.5 px-2 text-xs">{formatDate(inst.paid_date)}</td>
                  <td className="py-2.5 px-2 text-right space-x-1 whitespace-nowrap">
                    {inst.status !== 'paid' && inst.status !== 'missed' && (
                      <Button size="sm" variant="outline" onClick={() => markMissed(inst)}>
                        Mark Missed
                      </Button>
                    )}
                    {inst.status !== 'paid' && !inst.fine_id && (
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => {
                          setFineTarget(inst);
                          setFineAmount(loan.fixed_fine_amount);
                          setFineReason(`Missed installment #${inst.installment_number}`);
                        }}
                      >
                        Apply Fine
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Modal open={!!fineTarget} onClose={() => setFineTarget(null)} title={`Apply Fixed Fine — EMI #${fineTarget?.installment_number}`}>
        <form onSubmit={applyFine} className="space-y-4">
          <p className="text-xs text-slate-500">
            Fixed fines are charged only once per missed installment and tracked separately from principal.
          </p>
          <Input label="Fine Amount (₹)" type="number" step="0.01" min="0.01" value={fineAmount} onChange={(e) => setFineAmount(e.target.value)} required />
          <Input label="Reason" value={fineReason} onChange={(e) => setFineReason(e.target.value)} required />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setFineTarget(null)}>Cancel</Button>
            <Button type="submit" loading={busy}>Apply Fixed Fine</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
