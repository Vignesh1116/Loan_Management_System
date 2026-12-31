import React, { useEffect, useState } from 'react';
import { apiFetch, downloadFile } from '../../api/client';
import { Installment, Loan, Payment, StatementRecord } from '../../types';
import { formatDate, formatDateTime, formatINR } from '../../utils/format';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { Download, FileText } from 'lucide-react';
import { Button, Card, EmptyState, LoadingSpinner, PageHeader, StatusBadge } from '../../components/ui';

export const CustomerLoansPage: React.FC = () => {
  const [loans, setLoans] = useState<Loan[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch<Loan[]>('/loans').then(setLoans).finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <PageHeader title="My Loans" subtitle="View your active and completed 0%-interest loan accounts." />
      {loading ? (
        <LoadingSpinner />
      ) : loans.length === 0 ? (
        <Card className="p-6"><EmptyState title="No loans found" /></Card>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {loans.map((l) => (
            <Card key={l.id} className="p-5 space-y-4">
              <div className="flex items-start justify-between">
                <div>
                  <p className="font-mono text-sm font-bold text-slate-900 dark:text-white">{l.loan_reference}</p>
                  {l.purpose && (
                    <span className="inline-flex items-center px-2 py-0.5 mt-1 rounded-full text-[11px] font-semibold bg-brand-50 text-brand-700 dark:bg-brand-900/30 dark:text-brand-300">
                      {l.purpose}
                    </span>
                  )}
                  <p className="text-xs text-slate-500 capitalize mt-0.5">
                    {l.duration_count} {l.frequency} installments • 0.00% interest
                  </p>
                </div>
                <StatusBadge status={l.status} />
              </div>
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/50">
                  <p className="text-slate-500">Original Amount</p>
                  <p className="text-base font-bold mt-0.5">{formatINR(l.original_amount)}</p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/50">
                  <p className="text-slate-500">Principal Paid</p>
                  <p className="text-base font-bold text-emerald-600 mt-0.5">{formatINR(l.total_principal_paid)}</p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/50">
                  <p className="text-slate-500">Outstanding Fines</p>
                  <p className="text-base font-bold text-amber-600 mt-0.5">{formatINR(l.fine_outstanding)}</p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/50">
                  <p className="text-slate-500">Total Outstanding</p>
                  <p className="text-base font-bold text-rose-600 mt-0.5">{formatINR(l.total_outstanding)}</p>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};

export const CustomerSchedulePage: React.FC = () => {
  const [loans, setLoans] = useState<Loan[]>([]);
  const [selectedLoan, setSelectedLoan] = useState<number | null>(null);
  const [schedule, setSchedule] = useState<Installment[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch<Loan[]>('/loans')
      .then((list) => {
        setLoans(list);
        if (list[0]) setSelectedLoan(list[0].id);
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!selectedLoan) return;
    apiFetch<Installment[]>(`/loans/${selectedLoan}/schedule`).then(setSchedule);
  }, [selectedLoan]);

  return (
    <div className="space-y-6">
      <PageHeader title="My EMI Schedule" subtitle="Track due dates, payments, and any overdue installments." />
      {loading ? (
        <LoadingSpinner />
      ) : (
        <Card className="p-5 space-y-4">
          {loans.length > 1 && (
            <div className="flex flex-wrap gap-2">
              {loans.map((l) => (
                <Button
                  key={l.id}
                  size="sm"
                  variant={selectedLoan === l.id ? 'primary' : 'outline'}
                  onClick={() => setSelectedLoan(l.id)}
                >
                  {l.loan_reference}
                </Button>
              ))}
            </div>
          )}
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="text-center py-2.5">#</th>
                  <th className="text-left py-2.5">Due Date</th>
                  <th className="text-right py-2.5">Scheduled</th>
                  <th className="text-right py-2.5">Paid</th>
                  <th className="text-right py-2.5">Remaining</th>
                  <th className="text-right py-2.5">Fine</th>
                  <th className="text-center py-2.5">Status</th>
                  <th className="text-left py-2.5">Payment Date</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {schedule.map((i) => (
                  <tr key={i.id}>
                    <td className="py-2.5 text-center font-semibold">{i.installment_number}</td>
                    <td className="py-2.5 text-xs">{formatDate(i.due_date)}</td>
                    <td className="py-2.5 text-right tabular-nums">{formatINR(i.scheduled_amount)}</td>
                    <td className="py-2.5 text-right tabular-nums text-emerald-600">{formatINR(i.principal_paid)}</td>
                    <td className="py-2.5 text-right tabular-nums font-medium">{formatINR(i.remaining_amount)}</td>
                    <td className="py-2.5 text-right tabular-nums text-amber-600">
                      {Number(i.fine_amount) > 0 ? formatINR(i.fine_amount) : '—'}
                    </td>
                    <td className="py-2.5 text-center"><StatusBadge status={i.status} /></td>
                    <td className="py-2.5 text-xs">{formatDate(i.paid_date)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
};

export const CustomerPaymentsPage: React.FC = () => {
  const [payments, setPayments] = useState<Payment[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch<Payment[]>('/payments').then(setPayments).finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <PageHeader title="Payment History" subtitle="Complete record of all your recorded payments." />
      <Card className="p-4">
        {loading ? (
          <LoadingSpinner />
        ) : payments.length === 0 ? (
          <EmptyState title="No payments recorded yet" />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="text-left py-2.5">Receipt</th>
                  <th className="text-left py-2.5">Loan</th>
                  <th className="text-left py-2.5">Date</th>
                  <th className="text-left py-2.5">Method</th>
                  <th className="text-center py-2.5">Type</th>
                  <th className="text-right py-2.5">Principal</th>
                  <th className="text-right py-2.5">Fine</th>
                  <th className="text-right py-2.5">Total</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {payments.map((p) => (
                  <tr key={p.id}>
                    <td className="py-2.5 font-mono text-xs">{p.receipt_number}</td>
                    <td className="py-2.5 font-mono text-xs">{p.loan_reference}</td>
                    <td className="py-2.5 text-xs">{formatDate(p.payment_date)}</td>
                    <td className="py-2.5 text-xs uppercase">{p.payment_method.replace('_', ' ')}</td>
                    <td className="py-2.5 text-center"><StatusBadge status={p.entry_type} /></td>
                    <td className="py-2.5 text-right tabular-nums">{formatINR(p.principal_allocated)}</td>
                    <td className="py-2.5 text-right tabular-nums">{formatINR(p.fine_allocated)}</td>
                    <td className="py-2.5 text-right tabular-nums font-semibold">{formatINR(p.amount)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
};

export const CustomerStatementsPage: React.FC = () => {
  const { user } = useAuth();
  const { showToast } = useToast();
  const [loans, setLoans] = useState<Loan[]>([]);
  const [statements, setStatements] = useState<StatementRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const [l, s] = await Promise.all([
        apiFetch<Loan[]>('/loans'),
        apiFetch<StatementRecord[]>('/statements'),
      ]);
      setLoans(l);
      setStatements(s);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const generateOwn = async (loanId: number) => {
    if (!user?.customer_id) return;
    setGenerating(true);
    try {
      const stm = await apiFetch<StatementRecord>('/statements/generate', {
        method: 'POST',
        body: JSON.stringify({ customer_id: user.customer_id, loan_id: loanId }),
      });
      await downloadFile(`/statements/${stm.id}/download`, stm.file_name);
      showToast('Your PDF statement has been generated and downloaded.', 'success');
      load();
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="My PDF Statements" subtitle="Download your personal, confidential loan statements." />

      <Card className="p-5">
        <h2 className="text-sm font-semibold mb-3">Generate Fresh Statement</h2>
        <div className="flex flex-wrap gap-2">
          {loans.map((l) => (
            <Button key={l.id} onClick={() => generateOwn(l.id)} loading={generating} variant="outline">
              <FileText className="w-4 h-4" /> Download {l.loan_reference}
            </Button>
          ))}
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
                  <th className="text-left py-2.5">Reference</th>
                  <th className="text-left py-2.5">Loan</th>
                  <th className="text-left py-2.5">Generated</th>
                  <th className="text-right py-2.5">Download</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {statements.map((s) => (
                  <tr key={s.id}>
                    <td className="py-2.5 font-mono text-xs">{s.statement_reference}</td>
                    <td className="py-2.5 font-mono text-xs">{s.loan_reference}</td>
                    <td className="py-2.5 text-xs">{formatDateTime(s.generated_at)}</td>
                    <td className="py-2.5 text-right">
                      <Button size="sm" variant="outline" onClick={() => downloadFile(`/statements/${s.id}/download`, s.file_name)}>
                        <Download className="w-3.5 h-3.5" /> PDF
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
};
