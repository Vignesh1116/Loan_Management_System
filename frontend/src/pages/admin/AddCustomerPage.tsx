import React, { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { ArrowLeft, Info } from 'lucide-react';
import { apiFetch } from '../../api/client';
import { useToast } from '../../context/ToastContext';
import { todayISO } from '../../utils/format';
import { Button, Card, Input, PageHeader, Select, Textarea } from '../../components/ui';

export const AddCustomerPage: React.FC = () => {
  const navigate = useNavigate();
  const { showToast } = useToast();
  const [loading, setLoading] = useState(false);
  const [createInitialLoan, setCreateInitialLoan] = useState(true);

  const [form, setForm] = useState({
    full_name: '',
    mobile_number: '',
    email: '',
    address: '',
    username: '',
    password: '',
    notes: '',
    loan_amount: '10000',
    loan_start_date: todayISO(),
    payment_frequency: 'monthly',
    installment_amount: '',
    loan_duration: '10',
    first_emi_date: todayISO(),
    recurring_day: String(new Date().getDate()),
    fixed_fine_amount: '100',
    loan_purpose: '',
  });

  const set = (k: string, v: string) => setForm((prev) => ({ ...prev, [k]: v }));

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const payload: any = {
        full_name: form.full_name,
        mobile_number: form.mobile_number,
        email: form.email || null,
        address: form.address || null,
        username: form.username,
        password: form.password,
        notes: form.notes || null,
      };
      if (createInitialLoan) {
        payload.loan_amount = form.loan_amount;
        payload.loan_start_date = form.loan_start_date;
        payload.payment_frequency = form.payment_frequency;
        payload.loan_duration = Number(form.loan_duration);
        payload.first_emi_date = form.first_emi_date;
        payload.recurring_day = Number(form.recurring_day) || 1;
        payload.fixed_fine_amount = form.fixed_fine_amount || '0';
        if (form.loan_purpose.trim()) {
          payload.loan_purpose = form.loan_purpose.trim();
        }
        if (form.installment_amount.trim()) {
          payload.installment_amount = form.installment_amount;
        }
      }
      const created = await apiFetch('/customers', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      showToast(`Customer '${created.full_name}' created successfully!`, 'success');
      navigate(`/admin/customers/${created.id}`);
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  const estimatedEmi =
    form.loan_amount && form.loan_duration && Number(form.loan_duration) > 0
      ? (Number(form.loan_amount) / Number(form.loan_duration)).toFixed(2)
      : '0.00';

  return (
    <div className="space-y-6 max-w-4xl">
      <PageHeader
        title="Add New Customer"
        subtitle="Creates an isolated customer login account and optionally an initial 0%-interest loan."
        actions={
          <Link to="/admin/customers">
            <Button variant="outline">
              <ArrowLeft className="w-4 h-4" />
              Back to Customers
            </Button>
          </Link>
        }
      />

      <form onSubmit={handleSubmit} className="space-y-6">
        <Card className="p-6 space-y-4">
          <h2 className="text-base font-semibold text-slate-900 dark:text-white border-b border-slate-100 dark:border-slate-800 pb-3">
            Customer Profile & Portal Credentials
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Input label="Full Name" value={form.full_name} onChange={(e) => set('full_name', e.target.value)} required />
            <Input label="Mobile Number" value={form.mobile_number} onChange={(e) => set('mobile_number', e.target.value)} required />
            <Input label="Email (optional)" type="email" value={form.email} onChange={(e) => set('email', e.target.value)} />
            <Input label="Address (optional)" value={form.address} onChange={(e) => set('address', e.target.value)} />
            <Input label="Customer Login Username" value={form.username} onChange={(e) => set('username', e.target.value)} required hint="Lowercase, unique login ID." />
            <Input label="Secure Password" type="password" value={form.password} onChange={(e) => set('password', e.target.value)} required minLength={8} hint="Minimum 8 characters." />
          </div>
          <Textarea label="Notes (optional)" value={form.notes} onChange={(e) => set('notes', e.target.value)} />
        </Card>

        <Card className="p-6 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3">
            <div>
              <h2 className="text-base font-semibold text-slate-900 dark:text-white">
                Initial Loan Configuration (0% Interest)
              </h2>
              <p className="text-xs text-slate-500">Interest rate is locked to 0.00%. Final installment absorbs rounding.</p>
            </div>
            <label className="inline-flex items-center gap-2 text-sm font-medium cursor-pointer">
              <input
                type="checkbox"
                checked={createInitialLoan}
                onChange={(e) => setCreateInitialLoan(e.target.checked)}
                className="rounded border-slate-300 text-brand-600 focus:ring-brand-500"
              />
              Create Initial Loan
            </label>
          </div>

          {createInitialLoan && (
            <>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="md:col-span-3">
                  <Input
                    label="Loan Purpose / Category (optional)"
                    list="loan-purpose-options"
                    placeholder="e.g. Mobile Due, Personal, Bike Due, Medical..."
                    value={form.loan_purpose}
                    onChange={(e) => set('loan_purpose', e.target.value)}
                    hint="Select a suggestion or type any custom reason."
                  />
                  <datalist id="loan-purpose-options">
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
                <Input
                  label="Loan Amount (₹)"
                  type="number"
                  step="0.01"
                  min="1"
                  value={form.loan_amount}
                  onChange={(e) => set('loan_amount', e.target.value)}
                  required
                />
                <Input
                  label="Loan Start Date"
                  type="date"
                  value={form.loan_start_date}
                  onChange={(e) => set('loan_start_date', e.target.value)}
                  required
                />
                <Select
                  label="Payment Frequency"
                  value={form.payment_frequency}
                  onChange={(e) => set('payment_frequency', e.target.value)}
                >
                  <option value="monthly">Monthly</option>
                  <option value="weekly">Weekly</option>
                </Select>
                <Input
                  label={form.payment_frequency === 'weekly' ? 'Duration (Weeks)' : 'Duration (Months)'}
                  type="number"
                  min="1"
                  max="520"
                  value={form.loan_duration}
                  onChange={(e) => set('loan_duration', e.target.value)}
                  required
                />
                <Input
                  label="Installment Amount (optional)"
                  type="number"
                  step="0.01"
                  min="1"
                  placeholder={`Auto: ₹${estimatedEmi}`}
                  value={form.installment_amount}
                  onChange={(e) => set('installment_amount', e.target.value)}
                />
                <Input
                  label="Fixed Fine Amount (₹)"
                  type="number"
                  step="0.01"
                  min="0"
                  value={form.fixed_fine_amount}
                  onChange={(e) => set('fixed_fine_amount', e.target.value)}
                  hint="Applied once per missed EMI."
                />
                <Input
                  label="First EMI Due Date"
                  type="date"
                  value={form.first_emi_date}
                  onChange={(e) => set('first_emi_date', e.target.value)}
                  required
                />
                <Input
                  label={form.payment_frequency === 'weekly' ? 'Recurring Weekday (1=Mon..7=Sun)' : 'Recurring Day of Month (1-31)'}
                  type="number"
                  min="1"
                  max={form.payment_frequency === 'weekly' ? 7 : 31}
                  value={form.recurring_day}
                  onChange={(e) => set('recurring_day', e.target.value)}
                  required
                />
              </div>

              <div className="p-3.5 rounded-xl bg-brand-50 dark:bg-brand-950/40 border border-brand-200 dark:border-brand-900 flex items-center gap-2.5 text-xs text-brand-900 dark:text-brand-200">
                <Info className="w-4 h-4 shrink-0" />
                <span>
                  Estimated installment: <strong>₹{form.installment_amount || estimatedEmi}</strong> ×{' '}
                  <strong>{form.loan_duration}</strong> {form.payment_frequency} ={' '}
                  <strong>₹{Number(form.loan_amount || 0).toLocaleString('en-IN')}</strong> total principal with{' '}
                  <strong>₹0.00 interest</strong>.
                </span>
              </div>
            </>
          )}
        </Card>

        <div className="flex justify-end gap-3">
          <Link to="/admin/customers">
            <Button type="button" variant="outline">
              Cancel
            </Button>
          </Link>
          <Button type="submit" loading={loading} size="lg">
            Create Customer Account
          </Button>
        </div>
      </form>
    </div>
  );
};
