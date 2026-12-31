import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Search, Eye } from 'lucide-react';
import { apiFetch } from '../../api/client';
import { Loan } from '../../types';
import { formatDate, formatINR } from '../../utils/format';
import { useToast } from '../../context/ToastContext';
import { Button, Card, EmptyState, LoadingSpinner, PageHeader, Select, StatusBadge } from '../../components/ui';

export const LoansPage: React.FC = () => {
  const { showToast } = useToast();
  const [loans, setLoans] = useState<Loan[]>([]);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (search.trim()) params.set('search', search.trim());
      if (statusFilter) params.set('status', statusFilter);
      const data = await apiFetch<Loan[]>(`/loans?${params.toString()}`);
      setLoans(data);
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [statusFilter]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Loans"
        subtitle="All independent 0%-interest loan accounts across customers."
      />

      <Card className="p-4">
        <div className="flex flex-col sm:flex-row gap-3 mb-4">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-2.5" />
            <input
              type="text"
              placeholder="Search by loan ref, customer name, or mobile..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && load()}
              className="w-full pl-10 pr-4 py-2 text-sm rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
            />
          </div>
          <div className="w-44">
            <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">All Statuses</option>
              <option value="active">Active</option>
              <option value="overdue">Overdue</option>
              <option value="completed">Completed</option>
              <option value="closed">Closed</option>
              <option value="cancelled">Cancelled</option>
            </Select>
          </div>
          <Button variant="outline" onClick={load}>Filter</Button>
        </div>

        {loading ? (
          <LoadingSpinner />
        ) : loans.length === 0 ? (
          <EmptyState title="No loans found" description="Try adjusting your search or filter criteria." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="text-left py-3 px-2">Loan Ref</th>
                  <th className="text-left py-3 px-2">Customer</th>
                  <th className="text-left py-3 px-2">Start</th>
                  <th className="text-left py-3 px-2">Terms</th>
                  <th className="text-right py-3 px-2">Principal</th>
                  <th className="text-right py-3 px-2">Paid</th>
                  <th className="text-right py-3 px-2">Fine Out</th>
                  <th className="text-right py-3 px-2">Total Out</th>
                  <th className="text-center py-3 px-2">Status</th>
                  <th className="text-right py-3 px-2">View</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {loans.map((l) => (
                  <tr key={l.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="py-3 px-2 font-mono text-xs font-semibold">
                      <Link to={`/admin/loans/${l.id}`} className="text-brand-600 hover:underline">
                        {l.loan_reference}
                      </Link>
                      {l.purpose && (
                        <p className="font-sans text-[11px] font-medium text-slate-500 mt-0.5">{l.purpose}</p>
                      )}
                    </td>
                    <td className="py-3 px-2">
                      <Link to={`/admin/customers/${l.customer_id}`} className="font-medium hover:text-brand-600">
                        {l.customer_name}
                      </Link>
                      <p className="text-xs text-slate-500">{l.customer_mobile}</p>
                    </td>
                    <td className="py-3 px-2 text-xs">{formatDate(l.start_date)}</td>
                    <td className="py-3 px-2 text-xs capitalize">
                      {l.duration_count} {l.frequency} • 0%
                    </td>
                    <td className="py-3 px-2 text-right tabular-nums">{formatINR(l.original_amount)}</td>
                    <td className="py-3 px-2 text-right tabular-nums text-emerald-600">{formatINR(l.total_principal_paid)}</td>
                    <td className="py-3 px-2 text-right tabular-nums text-amber-600">{formatINR(l.fine_outstanding)}</td>
                    <td className="py-3 px-2 text-right tabular-nums font-semibold text-rose-600 dark:text-rose-400">
                      {formatINR(l.total_outstanding)}
                    </td>
                    <td className="py-3 px-2 text-center"><StatusBadge status={l.status} /></td>
                    <td className="py-3 px-2 text-right">
                      <Link to={`/admin/loans/${l.id}`}>
                        <Button size="sm" variant="ghost"><Eye className="w-4 h-4" /></Button>
                      </Link>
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
