import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { RotateCcw, Plus } from 'lucide-react';
import { apiFetch } from '../../api/client';
import { Payment } from '../../types';
import { formatDate, formatINR } from '../../utils/format';
import { useToast } from '../../context/ToastContext';
import { Button, Card, Input, LoadingSpinner, Modal, PageHeader, StatusBadge } from '../../components/ui';

export const PaymentsPage: React.FC = () => {
  const { showToast } = useToast();
  const [payments, setPayments] = useState<Payment[]>([]);
  const [loading, setLoading] = useState(true);
  const [reverseTarget, setReverseTarget] = useState<Payment | null>(null);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const data = await apiFetch<Payment[]>('/payments');
      setPayments(data);
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleReverse = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reverseTarget) return;
    setBusy(true);
    try {
      await apiFetch(`/payments/${reverseTarget.id}/reverse`, {
        method: 'POST',
        body: JSON.stringify({ reason }),
      });
      showToast('Reversal counter-entry created. Original transaction preserved.', 'success');
      setReverseTarget(null);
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
        title="Transaction Ledger"
        subtitle="Immutable payment history. Corrections create reversal counter-entries."
        actions={
          <Link to="/admin/payments/record">
            <Button><Plus className="w-4 h-4" /> Record Payment</Button>
          </Link>
        }
      />

      <Card className="p-4">
        {loading ? (
          <LoadingSpinner />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="text-left py-2.5 px-2">Receipt</th>
                  <th className="text-left py-2.5 px-2">Customer</th>
                  <th className="text-left py-2.5 px-2">Loan</th>
                  <th className="text-left py-2.5 px-2">Date</th>
                  <th className="text-left py-2.5 px-2">Method</th>
                  <th className="text-center py-2.5 px-2">Type</th>
                  <th className="text-right py-2.5 px-2">Principal</th>
                  <th className="text-right py-2.5 px-2">Fine</th>
                  <th className="text-right py-2.5 px-2">Amount</th>
                  <th className="text-right py-2.5 px-2">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {payments.map((p) => (
                  <tr key={p.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="py-2.5 px-2 font-mono text-xs">{p.receipt_number}</td>
                    <td className="py-2.5 px-2 font-medium">{p.customer_name}</td>
                    <td className="py-2.5 px-2 font-mono text-xs text-slate-500">{p.loan_reference}</td>
                    <td className="py-2.5 px-2 text-xs">{formatDate(p.payment_date)}</td>
                    <td className="py-2.5 px-2 text-xs uppercase">{p.payment_method.replace('_', ' ')}</td>
                    <td className="py-2.5 px-2 text-center"><StatusBadge status={p.entry_type} /></td>
                    <td className="py-2.5 px-2 text-right tabular-nums">{formatINR(p.principal_allocated)}</td>
                    <td className="py-2.5 px-2 text-right tabular-nums">{formatINR(p.fine_allocated)}</td>
                    <td className={`py-2.5 px-2 text-right tabular-nums font-semibold ${Number(p.amount) < 0 ? 'text-rose-600' : ''}`}>
                      {formatINR(p.amount)}
                    </td>
                    <td className="py-2.5 px-2 text-right">
                      {p.entry_type === 'payment' && !p.is_reversed ? (
                        <Button size="sm" variant="ghost" onClick={() => setReverseTarget(p)} title="Reverse transaction">
                          <RotateCcw className="w-3.5 h-3.5 text-rose-500" />
                        </Button>
                      ) : p.is_reversed ? (
                        <span className="text-[11px] text-slate-400">Reversed</span>
                      ) : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal open={!!reverseTarget} onClose={() => setReverseTarget(null)} title={`Reverse Payment ${reverseTarget?.receipt_number}`}>
        <form onSubmit={handleReverse} className="space-y-4">
          <p className="text-xs text-slate-500">
            This will NOT delete the original record. Instead, a negative reversal counter-entry of{' '}
            <strong>{formatINR(reverseTarget?.amount)}</strong> will be added to the immutable ledger.
          </p>
          <Input label="Mandatory Reversal Reason" value={reason} onChange={(e) => setReason(e.target.value)} required minLength={3} />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setReverseTarget(null)}>Cancel</Button>
            <Button type="submit" variant="danger" loading={busy}>Create Reversal Entry</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
