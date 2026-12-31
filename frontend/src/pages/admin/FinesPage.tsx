import React, { useEffect, useState } from 'react';
import { History, CheckCircle2, Edit3 } from 'lucide-react';
import { apiFetch } from '../../api/client';
import { Fine } from '../../types';
import { formatDate, formatDateTime, formatINR } from '../../utils/format';
import { useToast } from '../../context/ToastContext';
import { Button, Card, EmptyState, Input, LoadingSpinner, Modal, PageHeader, StatusBadge } from '../../components/ui';

export const FinesPage: React.FC = () => {
  const { showToast } = useToast();
  const [fines, setFines] = useState<Fine[]>([]);
  const [loading, setLoading] = useState(true);
  const [waiveTarget, setWaiveTarget] = useState<Fine | null>(null);
  const [modifyTarget, setModifyTarget] = useState<Fine | null>(null);
  const [historyTarget, setHistoryTarget] = useState<Fine | null>(null);
  const [amount, setAmount] = useState('');
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const data = await apiFetch<Fine[]>('/fines');
      setFines(data);
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleWaive = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!waiveTarget) return;
    setBusy(true);
    try {
      await apiFetch(`/fines/${waiveTarget.id}/waive`, {
        method: 'POST',
        body: JSON.stringify({ waive_amount: amount || null, reason }),
      });
      showToast('Fine waived with audit history.', 'success');
      setWaiveTarget(null);
      setReason('');
      load();
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleModify = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!modifyTarget) return;
    setBusy(true);
    try {
      await apiFetch(`/fines/${modifyTarget.id}`, {
        method: 'PUT',
        body: JSON.stringify({ new_amount: amount, reason }),
      });
      showToast('Fine amount updated.', 'success');
      setModifyTarget(null);
      setReason('');
      load();
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Fixed Fine Management"
        subtitle="Fines are charged once per missed installment, tracked separately from principal, and never compound daily."
      />

      <Card className="p-4">
        {loading ? (
          <LoadingSpinner />
        ) : fines.length === 0 ? (
          <EmptyState title="No fines recorded" description="Apply fixed fines from any loan's EMI schedule when an installment is missed." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="text-left py-2.5 px-2">Customer</th>
                  <th className="text-left py-2.5 px-2">Loan / EMI</th>
                  <th className="text-left py-2.5 px-2">Due Date</th>
                  <th className="text-right py-2.5 px-2">Fine</th>
                  <th className="text-right py-2.5 px-2">Paid</th>
                  <th className="text-right py-2.5 px-2">Waived</th>
                  <th className="text-right py-2.5 px-2">Outstanding</th>
                  <th className="text-center py-2.5 px-2">Status</th>
                  <th className="text-right py-2.5 px-2">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {fines.map((f) => (
                  <tr key={f.id}>
                    <td className="py-2.5 px-2 font-medium">{f.customer_name}</td>
                    <td className="py-2.5 px-2 text-xs font-mono">
                      {f.loan_reference} #{f.installment_number}
                    </td>
                    <td className="py-2.5 px-2 text-xs">{formatDate(f.installment_due_date)}</td>
                    <td className="py-2.5 px-2 text-right tabular-nums">{formatINR(f.fine_amount)}</td>
                    <td className="py-2.5 px-2 text-right tabular-nums text-emerald-600">{formatINR(f.paid_amount)}</td>
                    <td className="py-2.5 px-2 text-right tabular-nums text-purple-600">{formatINR(f.waived_amount)}</td>
                    <td className="py-2.5 px-2 text-right tabular-nums font-semibold text-rose-600">{formatINR(f.outstanding_amount)}</td>
                    <td className="py-2.5 px-2 text-center"><StatusBadge status={f.status} /></td>
                    <td className="py-2.5 px-2 text-right space-x-1 whitespace-nowrap">
                      <Button size="sm" variant="ghost" onClick={() => setHistoryTarget(f)} title="History">
                        <History className="w-3.5 h-3.5" />
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => {
                          setModifyTarget(f);
                          setAmount(f.fine_amount);
                          setReason('');
                        }}
                        title="Modify"
                      >
                        <Edit3 className="w-3.5 h-3.5" />
                      </Button>
                      {Number(f.outstanding_amount) > 0 && (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => {
                            setWaiveTarget(f);
                            setAmount(f.outstanding_amount);
                            setReason('');
                          }}
                        >
                          <CheckCircle2 className="w-3.5 h-3.5" /> Waive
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

      <Modal open={!!waiveTarget} onClose={() => setWaiveTarget(null)} title="Waive Fine">
        <form onSubmit={handleWaive} className="space-y-4">
          <Input label="Waive Amount (₹)" type="number" step="0.01" min="0.01" max={waiveTarget?.outstanding_amount} value={amount} onChange={(e) => setAmount(e.target.value)} required />
          <Input label="Mandatory Waiver Reason" value={reason} onChange={(e) => setReason(e.target.value)} required minLength={3} />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setWaiveTarget(null)}>Cancel</Button>
            <Button type="submit" loading={busy}>Confirm Waiver</Button>
          </div>
        </form>
      </Modal>

      <Modal open={!!modifyTarget} onClose={() => setModifyTarget(null)} title="Modify Fixed Fine Amount">
        <form onSubmit={handleModify} className="space-y-4">
          <Input label="New Fine Amount (₹)" type="number" step="0.01" min="0" value={amount} onChange={(e) => setAmount(e.target.value)} required />
          <Input label="Mandatory Reason" value={reason} onChange={(e) => setReason(e.target.value)} required minLength={3} />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setModifyTarget(null)}>Cancel</Button>
            <Button type="submit" loading={busy}>Update Fine</Button>
          </div>
        </form>
      </Modal>

      <Modal open={!!historyTarget} onClose={() => setHistoryTarget(null)} title="Fine Audit History">
        <div className="space-y-3">
          {historyTarget?.history.map((h) => (
            <div key={h.id} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 text-xs">
              <div className="flex justify-between font-semibold">
                <span className="uppercase">{h.action}</span>
                <span className="text-slate-500">{formatDateTime(h.created_at)}</span>
              </div>
              <p className="mt-1">
                {formatINR(h.previous_amount || '0')} → <strong>{formatINR(h.new_amount)}</strong> by @{h.actor_username || 'system'}
              </p>
              <p className="text-slate-500 mt-0.5">Reason: {h.reason}</p>
            </div>
          ))}
        </div>
      </Modal>
    </div>
  );
};
