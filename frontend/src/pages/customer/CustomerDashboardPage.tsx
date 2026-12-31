import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Wallet,
  TrendingUp,
  AlertTriangle,
  CalendarClock,
  IndianRupee,
  FileText,
} from 'lucide-react';
import { apiFetch } from '../../api/client';
import { formatDate, formatINR } from '../../utils/format';
import { Button, Card, LoadingSpinner, PageHeader, StatCard, StatusBadge } from '../../components/ui';

export const CustomerDashboardPage: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch('/dashboard/customer')
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingSpinner label="Loading your account..." />;
  if (!data || data.error) return null;

  const { customer, summary, missed_installments, recent_payments } = data;

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Welcome, ${customer.full_name}`}
        subtitle={`Account Code: ${customer.customer_code} • All loans carry 0.00% interest.`}
        actions={
          <Link to="/portal/statements">
            <Button>
              <FileText className="w-4 h-4" /> My Statements
            </Button>
          </Link>
        }
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <StatCard
          title="Original Loan Amount"
          value={formatINR(summary.original_loan_amount)}
          subtitle={`${summary.active_loans_count} active loan(s)`}
          icon={<Wallet className="w-5 h-5" />}
          tone="brand"
        />
        <StatCard
          title="Total Paid Amount"
          value={formatINR(summary.total_paid_amount)}
          icon={<TrendingUp className="w-5 h-5" />}
          tone="success"
        />
        <StatCard
          title="Outstanding Fines"
          value={formatINR(summary.outstanding_fines)}
          subtitle={`${summary.missed_installments_count} missed/overdue EMI(s)`}
          icon={<AlertTriangle className="w-5 h-5" />}
          tone="warning"
        />
        <StatCard
          title="Total Outstanding"
          value={formatINR(summary.total_outstanding_amount)}
          subtitle={`Principal: ${formatINR(summary.principal_outstanding)}`}
          icon={<IndianRupee className="w-5 h-5" />}
          tone="danger"
        />
      </div>

      {summary.next_due_date && (
        <Card className="p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-l-4 border-l-brand-500">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-xl bg-brand-50 text-brand-700 dark:bg-brand-900/30 dark:text-brand-300">
              <CalendarClock className="w-5 h-5" />
            </div>
            <div>
              <p className="text-xs font-semibold uppercase text-slate-500">Next Installment Due</p>
              <p className="text-base font-bold text-slate-900 dark:text-white">
                {formatDate(summary.next_due_date)} — {formatINR(summary.next_due_amount)}
              </p>
            </div>
          </div>
          <Link to="/portal/schedule">
            <Button variant="outline">View Full Schedule</Button>
          </Link>
        </Card>
      )}

      {missed_installments.length > 0 && (
        <Card className="p-5 border border-rose-200 dark:border-rose-900/60">
          <h2 className="text-base font-semibold text-rose-700 dark:text-rose-400 flex items-center gap-2 mb-3">
            <AlertTriangle className="w-4 h-4" /> Missed / Overdue Installments
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="text-left py-2">Loan</th>
                  <th className="text-center py-2">EMI #</th>
                  <th className="text-left py-2">Due Date</th>
                  <th className="text-right py-2">Remaining</th>
                  <th className="text-right py-2">Fine</th>
                  <th className="text-center py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {missed_installments.map((m: any, idx: number) => (
                  <tr key={idx}>
                    <td className="py-2.5 font-mono text-xs">{m.loan_reference}</td>
                    <td className="py-2.5 text-center font-semibold">{m.installment_number}</td>
                    <td className="py-2.5 text-xs">{formatDate(m.due_date)}</td>
                    <td className="py-2.5 text-right tabular-nums text-rose-600">{formatINR(m.remaining_amount)}</td>
                    <td className="py-2.5 text-right tabular-nums text-amber-600">{formatINR(m.fine_amount)}</td>
                    <td className="py-2.5 text-center"><StatusBadge status={m.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      <Card className="p-5">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-base font-semibold">Recent Payments</h2>
          <Link to="/portal/payments" className="text-xs font-semibold text-brand-600 hover:underline">
            View All
          </Link>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="text-left py-2">Receipt</th>
                <th className="text-left py-2">Loan</th>
                <th className="text-left py-2">Date</th>
                <th className="text-left py-2">Method</th>
                <th className="text-right py-2">Principal</th>
                <th className="text-right py-2">Fine</th>
                <th className="text-right py-2">Total</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
              {recent_payments.map((p: any, idx: number) => (
                <tr key={idx}>
                  <td className="py-2.5 font-mono text-xs">{p.receipt_number}</td>
                  <td className="py-2.5 font-mono text-xs">{p.loan_reference}</td>
                  <td className="py-2.5 text-xs">{formatDate(p.payment_date)}</td>
                  <td className="py-2.5 text-xs uppercase">{p.payment_method.replace('_', ' ')}</td>
                  <td className="py-2.5 text-right tabular-nums">{formatINR(p.principal_allocated)}</td>
                  <td className="py-2.5 text-right tabular-nums">{formatINR(p.fine_allocated)}</td>
                  <td className="py-2.5 text-right tabular-nums font-semibold">{formatINR(p.amount)}</td>
                </tr>
              ))}
              {recent_payments.length === 0 && (
                <tr>
                  <td colSpan={7} className="py-6 text-center text-xs text-slate-500">
                    No payments recorded yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
};
