import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { UserPlus, Search, Eye, Power, Trash2 } from 'lucide-react';
import { apiFetch } from '../../api/client';
import { Customer } from '../../types';
import { formatINR } from '../../utils/format';
import { useToast } from '../../context/ToastContext';
import { Button, Card, EmptyState, LoadingSpinner, Modal, PageHeader, StatusBadge } from '../../components/ui';

export const CustomersPage: React.FC = () => {
  const { showToast } = useToast();
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [deleteTarget, setDeleteTarget] = useState<Customer | null>(null);
  const [deleting, setDeleting] = useState(false);

  const load = async (q = search) => {
    setLoading(true);
    try {
      const qs = q.trim() ? `?search=${encodeURIComponent(q.trim())}` : '';
      const data = await apiFetch<Customer[]>(`/customers${qs}`);
      setCustomers(data);
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load('');
  }, []);

  const toggleActive = async (c: Customer) => {
    try {
      await apiFetch(`/customers/${c.id}`, {
        method: 'PUT',
        body: JSON.stringify({ is_active: !c.is_active }),
      });
      showToast(`Customer ${!c.is_active ? 'activated' : 'deactivated'}.`, 'success');
      load();
    } catch (err: any) {
      showToast(err.message, 'error');
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      const hasBalance = Number(deleteTarget.total_outstanding) > 0 || deleteTarget.active_loans_count > 0;
      await apiFetch(`/customers/${deleteTarget.id}${hasBalance ? '?force=true' : ''}`, { method: 'DELETE' });
      showToast(`Customer '${deleteTarget.full_name}' removed successfully.`, 'success');
      setDeleteTarget(null);
      load();
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Customers"
        subtitle="Manage individual borrower accounts, loans, and credentials."
        actions={
          <Link to="/admin/customers/new">
            <Button>
              <UserPlus className="w-4 h-4" />
              Add Customer
            </Button>
          </Link>
        }
      />

      <Card className="p-4">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            load(search);
          }}
          className="flex flex-col sm:flex-row gap-3 mb-4"
        >
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-2.5" />
            <input
              type="text"
              placeholder="Search by customer name, mobile number, or code..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full pl-10 pr-4 py-2 text-sm rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 focus:outline-none focus:ring-2 focus:ring-brand-500/30"
            />
          </div>
          <Button type="submit" variant="outline">
            Search
          </Button>
        </form>

        {loading ? (
          <LoadingSpinner />
        ) : customers.length === 0 ? (
          <EmptyState
            title="No customers found"
            description="Add your first customer to create their isolated portal login and zero-interest loan."
            action={
              <Link to="/admin/customers/new">
                <Button>
                  <UserPlus className="w-4 h-4" />
                  Add Customer
                </Button>
              </Link>
            }
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="text-left py-3 px-2">Customer</th>
                  <th className="text-left py-3 px-2">Mobile</th>
                  <th className="text-left py-3 px-2">Login</th>
                  <th className="text-right py-3 px-2">Total Loan</th>
                  <th className="text-right py-3 px-2">Paid</th>
                  <th className="text-right py-3 px-2">Outstanding</th>
                  <th className="text-center py-3 px-2">Overdue</th>
                  <th className="text-center py-3 px-2">Status</th>
                  <th className="text-right py-3 px-2">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {customers.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="py-3 px-2">
                      <Link to={`/admin/customers/${c.id}`} className="font-semibold text-slate-900 dark:text-white hover:text-brand-600">
                        {c.full_name}
                      </Link>
                      <p className="text-xs text-slate-500 font-mono">{c.customer_code}</p>
                    </td>
                    <td className="py-3 px-2 text-xs">{c.mobile_number}</td>
                    <td className="py-3 px-2 text-xs font-mono text-slate-500">@{c.username}</td>
                    <td className="py-3 px-2 text-right tabular-nums">{formatINR(c.total_loan_amount)}</td>
                    <td className="py-3 px-2 text-right tabular-nums text-emerald-600 dark:text-emerald-400">
                      {formatINR(c.total_principal_paid)}
                    </td>
                    <td className="py-3 px-2 text-right tabular-nums font-semibold text-rose-600 dark:text-rose-400">
                      {formatINR(c.total_outstanding)}
                    </td>
                    <td className="py-3 px-2 text-center">
                      {c.overdue_installments_count > 0 ? (
                        <StatusBadge status={`${c.overdue_installments_count} overdue`} />
                      ) : (
                        <span className="text-xs text-slate-400">—</span>
                      )}
                    </td>
                    <td className="py-3 px-2 text-center">
                      <StatusBadge status={c.is_active ? 'active' : 'cancelled'} />
                    </td>
                    <td className="py-3 px-2 text-right">
                      <div className="inline-flex items-center gap-1">
                        <Link to={`/admin/customers/${c.id}`}>
                          <Button size="sm" variant="ghost" title="View details">
                            <Eye className="w-4 h-4" />
                          </Button>
                        </Link>
                        <Button
                          size="sm"
                          variant="ghost"
                          title={c.is_active ? 'Deactivate account' : 'Activate account'}
                          onClick={() => toggleActive(c)}
                        >
                          <Power className={`w-4 h-4 ${c.is_active ? 'text-amber-500' : 'text-emerald-500'}`} />
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          title="Remove customer"
                          onClick={() => setDeleteTarget(c)}
                        >
                          <Trash2 className="w-4 h-4 text-rose-500" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal
        open={!!deleteTarget}
        onClose={() => setDeleteTarget(null)}
        title="Remove Customer"
      >
        <div className="space-y-4">
          {deleteTarget && (Number(deleteTarget.total_outstanding) > 0 || deleteTarget.active_loans_count > 0) ? (
            <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-xs text-rose-800 dark:text-rose-200">
              <strong>Warning:</strong> This customer still has an active loan with an outstanding balance of{' '}
              <strong>{formatINR(deleteTarget.total_outstanding)}</strong>. Removing them will permanently delete their
              loans, schedules, payments, and statements.
            </div>
          ) : (
            <p className="text-sm text-slate-600 dark:text-slate-300">
              All loans for this customer are settled (Outstanding: <strong>₹0.00</strong>).
            </p>
          )}
          <p className="text-sm text-slate-700 dark:text-slate-200">
            Are you sure you want to permanently remove <strong>{deleteTarget?.full_name}</strong> ({deleteTarget?.customer_code})?
            A summary record will be kept in Audit Logs.
          </p>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setDeleteTarget(null)}>Cancel</Button>
            <Button variant="danger" loading={deleting} onClick={confirmDelete}>
              Remove Customer
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
};
