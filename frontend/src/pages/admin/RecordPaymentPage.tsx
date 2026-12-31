import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Info } from 'lucide-react';
import { apiFetch } from '../../api/client';
import { Customer, Loan } from '../../types';
import { formatINR, todayISO } from '../../utils/format';
import { useToast } from '../../context/ToastContext';
import { Button, Card, Input, PageHeader, Select, Textarea } from '../../components/ui';

export const RecordPaymentPage: React.FC = () => {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { showToast } = useToast();

  const [customers, setCustomers] = useState<Customer[]>([]);
  const [loans, setLoans] = useState<Loan[]>([]);
  const [customerId, setCustomerId] = useState(params.get('customer_id') || '');
  const [loanId, setLoanId] = useState(params.get('loan_id') || '');
  const [paymentDate, setPaymentDate] = useState(todayISO());
  const [amount, setAmount] = useState('');
  const [method, setMethod] = useState('upi');
  const [reference, setReference] = useState('');
  const [notes, setNotes] = useState('');
  const [confirmExcess, setConfirmExcess] = useState(false);
  const [preview, setPreview] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    apiFetch<Customer[]>('/customers').then(setCustomers).catch(() => {});
  }, []);

  useEffect(() => {
    if (!customerId) {
      setLoans([]);
      return;
    }
    apiFetch<Loan[]>(`/loans?customer_id=${customerId}`).then((list) => {
      setLoans(list.filter((l) => l.status !== 'cancelled'));
      if (!list.find((l) => String(l.id) === loanId) && list.length > 0) {
        setLoanId(String(list[0].id));
      }
    });
  }, [customerId]);

  const handlePreview = async () => {
    if (!loanId || !amount || Number(amount) <= 0) return;
    try {
      const data = await apiFetch(`/payments/preview?loan_id=${loanId}&amount=${amount}`);
      setPreview(data);
    } catch (err: any) {
      showToast(err.message, 'error');
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const idempotencyKey = `pay-${loanId}-${paymentDate}-${amount}-${Date.now()}`;
      const txn = await apiFetch('/payments', {
        method: 'POST',
        body: JSON.stringify({
          customer_id: Number(customerId),
          loan_id: Number(loanId),
          payment_date: paymentDate,
          amount,
          payment_method: method,
          transaction_reference: reference || null,
          notes: notes || null,
          confirm_excess: confirmExcess,
          idempotency_key: idempotencyKey,
        }),
      });
      showToast(`Payment recorded! Receipt: ${txn.receipt_number}`, 'success');
      navigate('/admin/payments');
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <PageHeader
        title="Record Payment"
        subtitle="FIFO allocation: oldest unpaid installment principal first, then outstanding fixed fines."
      />

      <Card className="p-6">
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Select label="Customer" value={customerId} onChange={(e) => setCustomerId(e.target.value)} required>
              <option value="">Select customer...</option>
              {customers.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.full_name} ({c.mobile_number})
                </option>
              ))}
            </Select>
            <Select label="Loan Account" value={loanId} onChange={(e) => setLoanId(e.target.value)} required>
              <option value="">Select loan...</option>
              {loans.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.loan_reference} — Out: {formatINR(l.total_outstanding)}
                </option>
              ))}
            </Select>
            <Input label="Payment Date" type="date" value={paymentDate} onChange={(e) => setPaymentDate(e.target.value)} required />
            <Input label="Amount Received (₹)" type="number" step="0.01" min="0.01" value={amount} onChange={(e) => setAmount(e.target.value)} required />
            <Select label="Payment Method" value={method} onChange={(e) => setMethod(e.target.value)}>
              <option value="upi">UPI</option>
              <option value="cash">Cash</option>
              <option value="bank_transfer">Bank Transfer</option>
              <option value="other">Other</option>
            </Select>
            <Input label="Transaction Reference" placeholder="UTR / UPI Ref / Receipt #" value={reference} onChange={(e) => setReference(e.target.value)} />
          </div>

          <Textarea label="Notes (optional)" value={notes} onChange={(e) => setNotes(e.target.value)} />

          <div className="flex items-center justify-between gap-4 pt-2">
            <Button type="button" variant="outline" onClick={handlePreview}>
              Preview FIFO Allocation
            </Button>
            <label className="inline-flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
              <input
                type="checkbox"
                checked={confirmExcess}
                onChange={(e) => setConfirmExcess(e.target.checked)}
                className="rounded border-slate-300 text-brand-600"
              />
              Confirm advance/excess payment if applicable
            </label>
          </div>

          {preview && (
            <div className="p-4 rounded-xl bg-brand-50 dark:bg-brand-950/40 border border-brand-200 dark:border-brand-900 space-y-2 text-xs">
              <div className="flex items-center gap-2 font-semibold text-brand-900 dark:text-brand-200">
                <Info className="w-4 h-4" />
                Allocation Preview ({formatINR(preview.amount)})
              </div>
              <p className="text-slate-700 dark:text-slate-300">
                Principal: <strong>{formatINR(preview.principal_allocated)}</strong> | Fines:{' '}
                <strong>{formatINR(preview.fine_allocated)}</strong> | Excess:{' '}
                <strong>{formatINR(preview.excess_amount)}</strong>
              </p>
              <ul className="space-y-1 pt-1">
                {preview.allocations.map((a: any, idx: number) => (
                  <li key={idx} className="text-slate-600 dark:text-slate-300">
                    • {a.allocation_type === 'principal' ? `EMI #${a.installment_number} (${a.due_date})` : 'Fixed Fine'} →{' '}
                    <strong>{formatINR(a.amount)}</strong>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="flex justify-end gap-3 pt-2">
            <Button type="submit" loading={loading} size="lg">
              Record Payment
            </Button>
          </div>
        </form>
      </Card>
    </div>
  );
};
