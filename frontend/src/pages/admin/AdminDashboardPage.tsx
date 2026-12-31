import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Users,
  Wallet,
  TrendingUp,
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  IndianRupee,
  ArrowUpRight,
  UserPlus,
  CreditCard,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  PieChart,
  Pie,
  Cell,
  Legend,
} from 'recharts';
import { apiFetch } from '../../api/client';
import { formatDate, formatINR } from '../../utils/format';
import { Button, Card, LoadingSpinner, PageHeader, StatCard, StatusBadge } from '../../components/ui';

const PIE_COLORS = ['#10b981', '#0ea5a4', '#f59e0b', '#6366f1', '#f43f5e', '#64748b'];

export const AdminDashboardPage: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch('/dashboard/admin')
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingSpinner label="Loading financial overview..." />;
  if (!data) return null;

  const { kpis, charts, overdue_list, upcoming_list, recent_transactions } = data;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Financial Overview"
        subtitle="Real-time summary of zero-interest loans, collections, overdue EMIs, and fixed fines."
        actions={
          <>
            <Link to="/admin/customers/new">
              <Button variant="outline">
                <UserPlus className="w-4 h-4" />
                Add Customer
              </Button>
            </Link>
            <Link to="/admin/payments/record">
              <Button>
                <CreditCard className="w-4 h-4" />
                Record Payment
              </Button>
            </Link>
          </>
        }
      />

      {/* Primary KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <StatCard
          title="Total Customers"
          value={kpis.total_customers}
          subtitle={`${kpis.completed_loans} completed loan(s)`}
          icon={<Users className="w-5 h-5" />}
          tone="brand"
        />
        <StatCard
          title="Loans Distributed"
          value={formatINR(kpis.total_loans_distributed)}
          subtitle="0.00% interest principal"
          icon={<Wallet className="w-5 h-5" />}
          tone="default"
        />
        <StatCard
          title="Principal Collected"
          value={formatINR(kpis.total_principal_collected)}
          subtitle={`Fines collected: ${formatINR(kpis.total_fines_collected)}`}
          icon={<TrendingUp className="w-5 h-5" />}
          tone="success"
        />
        <StatCard
          title="Total Outstanding"
          value={formatINR(kpis.total_outstanding)}
          subtitle={`Principal: ${formatINR(kpis.total_principal_outstanding)}`}
          icon={<IndianRupee className="w-5 h-5" />}
          tone="warning"
        />
      </div>

      {/* Secondary KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <StatCard
          title="Today's Collections"
          value={formatINR(kpis.todays_collections)}
          icon={<IndianRupee className="w-5 h-5" />}
          tone="success"
        />
        <StatCard
          title="This Month's Collections"
          value={formatINR(kpis.this_month_collections)}
          icon={<CalendarClock className="w-5 h-5" />}
          tone="brand"
        />
        <StatCard
          title="Overdue Installments"
          value={kpis.overdue_installments}
          subtitle={`Outstanding fines: ${formatINR(kpis.total_fines_outstanding)}`}
          icon={<AlertTriangle className="w-5 h-5" />}
          tone="danger"
        />
        <StatCard
          title="Upcoming EMIs (14d)"
          value={kpis.upcoming_emis}
          subtitle={`Completed loans: ${kpis.completed_loans}`}
          icon={<CheckCircle2 className="w-5 h-5" />}
          tone="default"
        />
      </div>

      {/* Charts Row 1 */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <Card className="p-5 xl:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-base font-semibold text-slate-900 dark:text-white">Monthly Collections</h2>
              <p className="text-xs text-slate-500">Principal vs fixed fines (last 6 months)</p>
            </div>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.monthly_collections}>
                <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" opacity={0.2} />
                <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip formatter={(val: any) => formatINR(val)} />
                <Legend />
                <Bar dataKey="principal" name="Principal" fill="#0ea5a4" radius={[6, 6, 0, 0]} />
                <Bar dataKey="fines" name="Fines" fill="#f59e0b" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5">
          <h2 className="text-base font-semibold text-slate-900 dark:text-white">EMI Payment Status</h2>
          <p className="text-xs text-slate-500 mb-4">Distribution across all current installments</p>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={charts.payment_status}
                  dataKey="value"
                  nameKey="name"
                  innerRadius={55}
                  outerRadius={88}
                  paddingAngle={3}
                >
                  {charts.payment_status.map((_: any, idx: number) => (
                    <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Charts Row 2 */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <Card className="p-5">
          <h2 className="text-base font-semibold text-slate-900 dark:text-white">Outstanding Balance by Customer</h2>
          <p className="text-xs text-slate-500 mb-4">Collected vs remaining principal</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.outstanding_balance} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" opacity={0.2} />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="name" width={105} tick={{ fontSize: 11 }} />
                <Tooltip formatter={(val: any) => formatINR(val)} />
                <Legend />
                <Bar dataKey="collected" name="Collected" fill="#10b981" radius={[0, 4, 4, 0]} />
                <Bar dataKey="outstanding" name="Outstanding" fill="#f43f5e" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h2 className="text-base font-semibold text-slate-900 dark:text-white">Customer-wise Collection Report</h2>
              <p className="text-xs text-slate-500">Top active accounts</p>
            </div>
            <Link to="/admin/reports" className="text-xs font-semibold text-brand-600 hover:underline flex items-center gap-1">
              Full Reports <ArrowUpRight className="w-3.5 h-3.5" />
            </Link>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="text-left py-2">Customer</th>
                  <th className="text-right py-2">Loan</th>
                  <th className="text-right py-2">Collected</th>
                  <th className="text-right py-2">Outstanding</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {charts.customer_collection_report.map((c: any) => (
                  <tr key={c.customer_id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="py-2.5 font-medium">
                      <Link to={`/admin/customers/${c.customer_id}`} className="hover:text-brand-600">
                        {c.customer_name}
                      </Link>
                    </td>
                    <td className="py-2.5 text-right tabular-nums">{formatINR(c.total_loan)}</td>
                    <td className="py-2.5 text-right tabular-nums text-emerald-600 dark:text-emerald-400">
                      {formatINR(c.collected)}
                    </td>
                    <td className="py-2.5 text-right tabular-nums text-rose-600 dark:text-rose-400">
                      {formatINR(c.outstanding)}
                    </td>
                  </tr>
                ))}
                {charts.customer_collection_report.length === 0 && (
                  <tr>
                    <td colSpan={4} className="py-6 text-center text-xs text-slate-500">
                      No loan accounts yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>
      </div>

      {/* Overdue & Upcoming Lists */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <Card className="p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-base font-semibold text-slate-900 dark:text-white flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-rose-500" />
              Overdue / Missed Installments
            </h2>
            <Link to="/admin/schedule" className="text-xs font-semibold text-brand-600 hover:underline">
              View All
            </Link>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="text-left py-2">Customer</th>
                  <th className="text-left py-2">EMI</th>
                  <th className="text-left py-2">Due Date</th>
                  <th className="text-right py-2">Due Amt</th>
                  <th className="text-center py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {overdue_list.map((i: any) => (
                  <tr key={i.installment_id}>
                    <td className="py-2.5 font-medium">{i.customer_name}</td>
                    <td className="py-2.5 text-xs text-slate-500">
                      <Link to={`/admin/loans/${i.loan_id}`} className="hover:text-brand-600">
                        {i.loan_reference} #{i.installment_number}
                      </Link>
                    </td>
                    <td className="py-2.5 text-xs">{formatDate(i.due_date)}</td>
                    <td className="py-2.5 text-right tabular-nums font-medium text-rose-600 dark:text-rose-400">
                      {formatINR(i.remaining_amount)}
                    </td>
                    <td className="py-2.5 text-center">
                      <StatusBadge status={i.status} />
                    </td>
                  </tr>
                ))}
                {overdue_list.length === 0 && (
                  <tr>
                    <td colSpan={5} className="py-6 text-center text-xs text-slate-500">
                      No overdue installments right now.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-base font-semibold text-slate-900 dark:text-white flex items-center gap-2">
              <CalendarClock className="w-4 h-4 text-brand-500" />
              Upcoming EMIs (Next 14 Days)
            </h2>
            <Link to="/admin/schedule" className="text-xs font-semibold text-brand-600 hover:underline">
              Schedule
            </Link>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="text-left py-2">Customer</th>
                  <th className="text-left py-2">EMI</th>
                  <th className="text-left py-2">Due Date</th>
                  <th className="text-right py-2">Amount</th>
                  <th className="text-center py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {upcoming_list.map((i: any) => (
                  <tr key={i.installment_id}>
                    <td className="py-2.5 font-medium">{i.customer_name}</td>
                    <td className="py-2.5 text-xs text-slate-500">
                      <Link to={`/admin/loans/${i.loan_id}`} className="hover:text-brand-600">
                        {i.loan_reference} #{i.installment_number}
                      </Link>
                    </td>
                    <td className="py-2.5 text-xs">{formatDate(i.due_date)}</td>
                    <td className="py-2.5 text-right tabular-nums font-medium">{formatINR(i.remaining_amount)}</td>
                    <td className="py-2.5 text-center">
                      <StatusBadge status={i.status} />
                    </td>
                  </tr>
                ))}
                {upcoming_list.length === 0 && (
                  <tr>
                    <td colSpan={5} className="py-6 text-center text-xs text-slate-500">
                      No upcoming installments in the next 14 days.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>
      </div>

      {/* Recent Transactions Table */}
      <Card className="p-5">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-base font-semibold text-slate-900 dark:text-white">Recent Transactions</h2>
          <Link to="/admin/payments" className="text-xs font-semibold text-brand-600 hover:underline">
            View Ledger
          </Link>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="text-left py-2.5">Receipt</th>
                <th className="text-left py-2.5">Customer</th>
                <th className="text-left py-2.5">Loan Ref</th>
                <th className="text-left py-2.5">Date</th>
                <th className="text-left py-2.5">Method</th>
                <th className="text-center py-2.5">Type</th>
                <th className="text-right py-2.5">Principal</th>
                <th className="text-right py-2.5">Fine</th>
                <th className="text-right py-2.5">Total</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
              {recent_transactions.map((t: any) => (
                <tr key={t.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                  <td className="py-2.5 font-mono text-xs">{t.receipt_number}</td>
                  <td className="py-2.5 font-medium">{t.customer_name}</td>
                  <td className="py-2.5 text-xs text-slate-500">{t.loan_reference}</td>
                  <td className="py-2.5 text-xs">{formatDate(t.payment_date)}</td>
                  <td className="py-2.5 text-xs uppercase">{t.payment_method.replace('_', ' ')}</td>
                  <td className="py-2.5 text-center">
                    <StatusBadge status={t.entry_type} />
                  </td>
                  <td className="py-2.5 text-right tabular-nums">{formatINR(t.principal_allocated)}</td>
                  <td className="py-2.5 text-right tabular-nums">{formatINR(t.fine_allocated)}</td>
                  <td className="py-2.5 text-right tabular-nums font-semibold">{formatINR(t.amount)}</td>
                </tr>
              ))}
              {recent_transactions.length === 0 && (
                <tr>
                  <td colSpan={9} className="py-8 text-center text-xs text-slate-500">
                    No transactions recorded yet.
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
