import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Search } from 'lucide-react';
import { apiFetch } from '../../api/client';
import { Installment } from '../../types';
import { formatDate, formatINR } from '../../utils/format';
import { useToast } from '../../context/ToastContext';
import { Button, Card, EmptyState, LoadingSpinner, PageHeader, Select, StatusBadge } from '../../components/ui';

export const EmiSchedulePage: React.FC = () => {
  const { showToast } = useToast();
  const [items, setItems] = useState<Installment[]>([]);
  const [status, setStatus] = useState('');
  const [search, setSearch] = useState('');
  const [fromDate, setFromDate] = useState('');
  const [toDate, setToDate] = useState('');
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const p = new URLSearchParams();
      if (status) p.set('status', status);
      if (search.trim()) p.set('search', search.trim());
      if (fromDate) p.set('from_date', fromDate);
      if (toDate) p.set('to_date', toDate);
      const data = await apiFetch<Installment[]>(`/loans/schedule/all?${p.toString()}`);
      setItems(data);
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [status]);

  return (
    <div className="space-y-6">
      <PageHeader title="EMI Schedule" subtitle="Filter and track every installment across all loans." />
      <Card className="p-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 mb-4">
          <div className="relative lg:col-span-2">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-2.5" />
            <input
              type="text"
              placeholder="Search customer or loan ref..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full pl-10 pr-4 py-2 text-sm rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
            />
          </div>
          <Select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All Statuses</option>
            <option value="overdue">Overdue</option>
            <option value="missed">Missed</option>
            <option value="pending">Pending</option>
            <option value="partially_paid">Partially Paid</option>
            <option value="upcoming">Upcoming</option>
            <option value="paid">Paid</option>
          </Select>
          <input
            type="date"
            value={fromDate}
            onChange={(e) => setFromDate(e.target.value)}
            className="px-3 py-2 text-sm rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
          />
          <div className="flex gap-2">
            <input
              type="date"
              value={toDate}
              onChange={(e) => setToDate(e.target.value)}
              className="flex-1 min-w-0 px-3 py-2 text-sm rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
            />
            <Button variant="outline" onClick={load}>Go</Button>
          </div>
        </div>

        {loading ? (
          <LoadingSpinner />
        ) : items.length === 0 ? (
          <EmptyState title="No installments found" />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="text-left py-2.5 px-2">Customer</th>
                  <th className="text-left py-2.5 px-2">Loan</th>
                  <th className="text-center py-2.5 px-2">EMI #</th>
                  <th className="text-left py-2.5 px-2">Due Date</th>
                  <th className="text-right py-2.5 px-2">Scheduled</th>
                  <th className="text-right py-2.5 px-2">Paid</th>
                  <th className="text-right py-2.5 px-2">Remaining</th>
                  <th className="text-right py-2.5 px-2">Fine</th>
                  <th className="text-center py-2.5 px-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {items.map((i) => (
                  <tr key={i.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="py-2.5 px-2 font-medium">{i.customer_name}</td>
                    <td className="py-2.5 px-2 font-mono text-xs">
                      <Link to={`/admin/loans/${i.loan_id}`} className="text-brand-600 hover:underline">
                        {i.loan_reference}
                      </Link>
                    </td>
                    <td className="py-2.5 px-2 text-center font-semibold">{i.installment_number}</td>
                    <td className="py-2.5 px-2 text-xs">{formatDate(i.due_date)}</td>
                    <td className="py-2.5 px-2 text-right tabular-nums">{formatINR(i.scheduled_amount)}</td>
                    <td className="py-2.5 px-2 text-right tabular-nums text-emerald-600">{formatINR(i.principal_paid)}</td>
                    <td className="py-2.5 px-2 text-right tabular-nums font-medium">{formatINR(i.remaining_amount)}</td>
                    <td className="py-2.5 px-2 text-right tabular-nums text-amber-600">
                      {Number(i.fine_amount) > 0 ? formatINR(i.fine_amount) : '—'}
                    </td>
                    <td className="py-2.5 px-2 text-center"><StatusBadge status={i.status} /></td>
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
