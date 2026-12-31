import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Plus, FileText, Download, MessageCircle, Edit2, Trash2 } from 'lucide-react';
import { apiFetch, downloadFile } from '../../api/client';
import { Customer, Loan, StatementRecord } from '../../types';
import { formatDate, formatINR, todayISO } from '../../utils/format';
import { useToast } from '../../context/ToastContext';
import {
  Button,
  Card,
  Input,
  LoadingSpinner,
  Modal,
  PageHeader,
  Select,
  StatCard,
  StatusBadge,
  Textarea,
} from '../../components/ui';

export const CustomerDetailPage: React.FC = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const { showToast } = useToast();
  const [customer, setCustomer] = useState<Customer | null>(null);
  const [loans, setLoans] = useState<Loan[]>([]);
  const [statements, setStatements] = useState<StatementRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [showNewLoan, setShowNewLoan] = useState(false);
  const [showEdit, setShowEdit] = useState(false);
  const [showDelete, setShowDelete] = useState(false);
  const [saving, setSaving] = useState(false);

  const [loanForm, setLoanForm] = useState({
    original_amount: '10000',
    frequency: 'monthly',
    duration_count: '10',
    installment_amount: '',
    start_date: todayISO(),
    first_emi_date: todayISO(),
    recurring_day: String(new Date().getDate()),
    fixed_fine_amount: '100',
    purpose: '',
    notes: '',
  });

  const [editForm, setEditForm] = useState({
    full_name: '',
    mobile_number: '',
    email: '',
    address: '',
    default_fine_override: '',
    notes: '',
    reset_password: '',
  });

  const loadAll = async () => {
    setLoading(true);
    try {
      const [c, l, s] = await Promise.all([
        apiFetch<Customer>(`/customers/${id}`),
        apiFetch<Loan[]>(`/loans?customer_id=${id}`),
        apiFetch<StatementRecord[]>(`/statements?customer_id=${id}`),
      ]);
      setCustomer(c);
      setLoans(l);
      setStatements(s);
      setEditForm({
        full_name: c.full_name,
        mobile_number: c.mobile_number,
        email: c.email || '',
        address: c.address || '',
        default_fine_override: c.default_fine_override || '',
        notes: c.notes || '',
        reset_password: '',
      });
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, [id]);

  const handleCreateLoan = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await apiFetch('/loans', {
        method: 'POST',
        body: JSON.stringify({
          customer_id: Number(id),
          original_amount: loanForm.original_amount,
          frequency: loanForm.frequency,
          duration_count: Number(loanForm.duration_count),
          installment_amount: loanForm.installment_amount.trim() || null,
          start_date: loanForm.start_date,
          first_emi_date: loanForm.first_emi_date,
          recurring_day: Number(loanForm.recurring_day),
          fixed_fine_amount: loanForm.fixed_fine_amount,
          purpose: loanForm.purpose.trim() || null,
          notes: loanForm.notes || null,
        }),
      });
      showToast('New 0%-interest loan created!', 'success');
      setShowNewLoan(false);
      loadAll();
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleEditCustomer = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload: any = {
        full_name: editForm.full_name,
        mobile_number: editForm.mobile_number,
        email: editForm.email,
        address: editForm.address,
        notes: editForm.notes,
      };
      if (editForm.default_fine_override.trim()) payload.default_fine_override = editForm.default_fine_override;
      if (editForm.reset_password.trim()) payload.reset_password = editForm.reset_password;
      await apiFetch(`/customers/${id}`, { method: 'PUT', body: JSON.stringify(payload) });
      showToast('Customer updated.', 'success');
      setShowEdit(false);
      loadAll();
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleGenerateStatement = async (loanId: number) => {
    try {
      const stm = await apiFetch<StatementRecord>('/statements/generate', {
        method: 'POST',
        body: JSON.stringify({ customer_id: Number(id), loan_id: loanId }),
      });
      showToast(`Statement ${stm.statement_reference} generated.`, 'success');
      loadAll();
    } catch (err: any) {
      showToast(err.message, 'error');
    }
  };

  const handleShareWhatsApp = async (stm: StatementRecord) => {
    try {
      const updated = await apiFetch<StatementRecord>(`/statements/${stm.id}/share-whatsapp`, {
        method: 'POST',
        body: JSON.stringify({ channel: 'auto' }),
      });
      if (updated.whatsapp_channel === 'manual_wa_me' && updated.whatsapp_url) {
        window.open(updated.whatsapp_url, '_blank', 'noopener');
        showToast('Opened WhatsApp share link. Attach the downloaded PDF manually.', 'info');
      } else {
        showToast('Dispatched via WhatsApp Cloud API.', 'success');
      }
      loadAll();
    } catch (err: any) {
      showToast(err.message, 'error');
    }
  };

  const handleDeleteCustomer = async () => {
    if (!customer) return;
    setSaving(true);
    try {
      const hasBalance = Number(customer.total_outstanding) > 0 || customer.active_loans_count > 0;
      await apiFetch(`/customers/${customer.id}${hasBalance ? '?force=true' : ''}`, { method: 'DELETE' });
      showToast(`Customer '${customer.full_name}' removed.`, 'success');
      navigate('/admin/customers');
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <LoadingSpinner />;
  if (!customer) return null;

  return (
    <div className="space-y-6">
      <PageHeader
        title={customer.full_name}
        subtitle={`${customer.customer_code} • Mobile: ${customer.mobile_number} • Login: @${customer.username}`}
        actions={
          <>
            <Link to="/admin/customers">
              <Button variant="outline">
                <ArrowLeft className="w-4 h-4" /> Back
              </Button>
            </Link>
            <Button variant="outline" onClick={() => setShowEdit(true)}>
              <Edit2 className="w-4 h-4" /> Edit Customer
            </Button>
            <Button variant="danger" onClick={() => setShowDelete(true)}>
              <Trash2 className="w-4 h-4" /> Remove
            </Button>
            <Button onClick={() => setShowNewLoan(true)}>
              <Plus className="w-4 h-4" /> Add Loan
            </Button>
          </>
        }
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard title="Total Loan Amount" value={formatINR(customer.total_loan_amount)} icon={<Plus className="w-5 h-5" />} tone="brand" />
        <StatCard title="Principal Paid" value={formatINR(customer.total_principal_paid)} icon={<FileText className="w-5 h-5" />} tone="success" />
        <StatCard title="Outstanding Fines" value={formatINR(customer.fine_outstanding)} icon={<FileText className="w-5 h-5" />} tone="warning" />
        <StatCard title="Total Outstanding" value={formatINR(customer.total_outstanding)} icon={<FileText className="w-5 h-5" />} tone="danger" />
      </div>

      <Card className="p-5">
        <h2 className="text-base font-semibold mb-3">Loan Accounts</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="text-left py-2.5">Loan Ref</th>
                <th className="text-left py-2.5">Frequency</th>
                <th className="text-right py-2.5">Principal</th>
                <th className="text-right py-2.5">Paid</th>
                <th className="text-right py-2.5">Fine Out</th>
                <th className="text-right py-2.5">Total Out</th>
                <th className="text-center py-2.5">Status</th>
                <th className="text-right py-2.5">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
              {loans.map((l) => (
                <tr key={l.id}>
                  <td className="py-3 font-mono text-xs font-semibold">
                    <Link to={`/admin/loans/${l.id}`} className="text-brand-600 hover:underline">
                      {l.loan_reference}
                    </Link>
                    {l.purpose && (
                      <p className="font-sans text-[11px] font-medium text-slate-500 mt-0.5">{l.purpose}</p>
                    )}
                  </td>
                  <td className="py-3 text-xs capitalize">
                    {l.duration_count} {l.frequency}
                  </td>
                  <td className="py-3 text-right tabular-nums">{formatINR(l.original_amount)}</td>
                  <td className="py-3 text-right tabular-nums text-emerald-600">{formatINR(l.total_principal_paid)}</td>
                  <td className="py-3 text-right tabular-nums text-amber-600">{formatINR(l.fine_outstanding)}</td>
                  <td className="py-3 text-right tabular-nums font-semibold">{formatINR(l.total_outstanding)}</td>
                  <td className="py-3 text-center">
                    <StatusBadge status={l.status} />
                  </td>
                  <td className="py-3 text-right space-x-1">
                    <Link to={`/admin/loans/${l.id}`}>
                      <Button size="sm" variant="outline">View</Button>
                    </Link>
                    <Button size="sm" variant="secondary" onClick={() => handleGenerateStatement(l.id)}>
                      <FileText className="w-3.5 h-3.5" /> Statement
                    </Button>
                  </td>
                </tr>
              ))}
              {loans.length === 0 && (
                <tr>
                  <td colSpan={8} className="py-8 text-center text-xs text-slate-500">
                    No loans yet for this customer.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>

      <Card className="p-5">
        <h2 className="text-base font-semibold mb-3">Generated Statements</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="text-left py-2">Reference</th>
                <th className="text-left py-2">Loan</th>
                <th className="text-left py-2">Generated</th>
                <th className="text-center py-2">Status</th>
                <th className="text-right py-2">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
              {statements.map((s) => (
                <tr key={s.id}>
                  <td className="py-2.5 font-mono text-xs">{s.statement_reference}</td>
                  <td className="py-2.5 text-xs">{s.loan_reference}</td>
                  <td className="py-2.5 text-xs">{formatDate(s.generated_at)}</td>
                  <td className="py-2.5 text-center"><StatusBadge status={s.status} /></td>
                  <td className="py-2.5 text-right space-x-1">
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => downloadFile(`/statements/${s.id}/download`, s.file_name)}
                    >
                      <Download className="w-3.5 h-3.5" /> PDF
                    </Button>
                    <Button size="sm" variant="secondary" onClick={() => handleShareWhatsApp(s)}>
                      <MessageCircle className="w-3.5 h-3.5 text-emerald-600" /> WhatsApp
                    </Button>
                  </td>
                </tr>
              ))}
              {statements.length === 0 && (
                <tr>
                  <td colSpan={5} className="py-6 text-center text-xs text-slate-500">
                    No statements generated yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>

      {/* New Loan Modal */}
      <Modal open={showNewLoan} onClose={() => setShowNewLoan(false)} title="Create Additional Loan (0% Interest)" size="lg">
        <form onSubmit={handleCreateLoan} className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="md:col-span-2">
              <Input
                label="Loan Purpose / Category (optional)"
                list="loan-purpose-options-detail"
                placeholder="e.g. Mobile Due, Personal, Bike Due..."
                value={loanForm.purpose}
                onChange={(e) => setLoanForm({ ...loanForm, purpose: e.target.value })}
              />
              <datalist id="loan-purpose-options-detail">
                <option value="Mobile Due" />
                <option value="Personal" />
                <option value="Bike / Vehicle Due" />
                <option value="Home Appliance" />
                <option value="Medical" />
                <option value="Education" />
                <option value="Business" />
                <option value="Gold / Jewel" />
              </datalist>
            </div>
            <Input label="Loan Amount (₹)" type="number" step="0.01" value={loanForm.original_amount} onChange={(e) => setLoanForm({ ...loanForm, original_amount: e.target.value })} required />
            <Select label="Frequency" value={loanForm.frequency} onChange={(e) => setLoanForm({ ...loanForm, frequency: e.target.value })}>
              <option value="monthly">Monthly</option>
              <option value="weekly">Weekly</option>
            </Select>
            <Input label="Duration (Installments)" type="number" min="1" value={loanForm.duration_count} onChange={(e) => setLoanForm({ ...loanForm, duration_count: e.target.value })} required />
            <Input label="Custom Installment (optional)" type="number" step="0.01" value={loanForm.installment_amount} onChange={(e) => setLoanForm({ ...loanForm, installment_amount: e.target.value })} />
            <Input label="Start Date" type="date" value={loanForm.start_date} onChange={(e) => setLoanForm({ ...loanForm, start_date: e.target.value })} required />
            <Input label="First EMI Date" type="date" value={loanForm.first_emi_date} onChange={(e) => setLoanForm({ ...loanForm, first_emi_date: e.target.value })} required />
            <Input label="Recurring Day" type="number" min="1" max={loanForm.frequency === 'weekly' ? 7 : 31} value={loanForm.recurring_day} onChange={(e) => setLoanForm({ ...loanForm, recurring_day: e.target.value })} required />
            <Input label="Fixed Fine (₹)" type="number" step="0.01" min="0" value={loanForm.fixed_fine_amount} onChange={(e) => setLoanForm({ ...loanForm, fixed_fine_amount: e.target.value })} />
          </div>
          <Textarea label="Notes" value={loanForm.notes} onChange={(e) => setLoanForm({ ...loanForm, notes: e.target.value })} />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setShowNewLoan(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>Create Loan</Button>
          </div>
        </form>
      </Modal>

      {/* Edit Customer Modal */}
      <Modal open={showEdit} onClose={() => setShowEdit(false)} title="Edit Customer Details" size="lg">
        <form onSubmit={handleEditCustomer} className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Input label="Full Name" value={editForm.full_name} onChange={(e) => setEditForm({ ...editForm, full_name: e.target.value })} required />
            <Input label="Mobile Number" value={editForm.mobile_number} onChange={(e) => setEditForm({ ...editForm, mobile_number: e.target.value })} required />
            <Input label="Email" type="email" value={editForm.email} onChange={(e) => setEditForm({ ...editForm, email: e.target.value })} />
            <Input label="Fine Override (₹)" type="number" step="0.01" value={editForm.default_fine_override} onChange={(e) => setEditForm({ ...editForm, default_fine_override: e.target.value })} />
            <Input label="Address" value={editForm.address} onChange={(e) => setEditForm({ ...editForm, address: e.target.value })} />
            <Input label="Reset Password (optional)" type="password" placeholder="Leave blank to keep unchanged" value={editForm.reset_password} onChange={(e) => setEditForm({ ...editForm, reset_password: e.target.value })} />
          </div>
          <Textarea label="Notes" value={editForm.notes} onChange={(e) => setEditForm({ ...editForm, notes: e.target.value })} />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setShowEdit(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>Save Changes</Button>
          </div>
        </form>
      </Modal>

      {/* Remove Customer Modal */}
      <Modal open={showDelete} onClose={() => setShowDelete(false)} title="Remove Customer">
        <div className="space-y-4">
          {Number(customer.total_outstanding) > 0 || customer.active_loans_count > 0 ? (
            <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-xs text-rose-800 dark:text-rose-200">
              <strong>Warning:</strong> This customer still has an active balance of{' '}
              <strong>{formatINR(customer.total_outstanding)}</strong>. Removing them will permanently delete their loans,
              schedules, payments, and statements.
            </div>
          ) : (
            <p className="text-sm text-slate-600 dark:text-slate-300">
              All loans for this customer are settled (Outstanding: <strong>₹0.00</strong>).
            </p>
          )}
          <p className="text-sm text-slate-700 dark:text-slate-200">
            Confirm removing <strong>{customer.full_name}</strong>? A summary entry will remain in Audit Logs.
          </p>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setShowDelete(false)}>Cancel</Button>
            <Button variant="danger" loading={saving} onClick={handleDeleteCustomer}>
              Remove Customer
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
};
