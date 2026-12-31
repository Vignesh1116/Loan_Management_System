import React from 'react';
import { Loader2, X } from 'lucide-react';
import { titleCase } from '../../utils/format';

export const Card: React.FC<{
  children: React.ReactNode;
  className?: string;
}> = ({ children, className = '' }) => (
  <div
    className={`bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 rounded-2xl shadow-sm ${className}`}
  >
    {children}
  </div>
);

export const Button: React.FC<
  React.ButtonHTMLAttributes<HTMLButtonElement> & {
    variant?: 'primary' | 'secondary' | 'danger' | 'ghost' | 'outline';
    size?: 'sm' | 'md' | 'lg';
    loading?: boolean;
  }
> = ({
  children,
  variant = 'primary',
  size = 'md',
  loading = false,
  disabled,
  className = '',
  ...props
}) => {
  const variants = {
    primary: 'bg-brand-600 hover:bg-brand-700 text-white shadow-sm',
    secondary: 'bg-slate-100 hover:bg-slate-200 text-slate-900 dark:bg-slate-800 dark:hover:bg-slate-700 dark:text-slate-100',
    danger: 'bg-rose-600 hover:bg-rose-700 text-white shadow-sm',
    ghost: 'hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300',
    outline: 'border border-slate-300 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-200',
  };
  const sizes = {
    sm: 'px-3 py-1.5 text-xs rounded-lg gap-1.5',
    md: 'px-4 py-2 text-sm rounded-xl gap-2',
    lg: 'px-5 py-2.5 text-sm rounded-xl gap-2',
  };
  return (
    <button
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed ${variants[variant]} ${sizes[size]} ${className}`}
      {...props}
    >
      {loading && <Loader2 className="w-4 h-4 animate-spin" />}
      {children}
    </button>
  );
};

export const Input: React.FC<
  React.InputHTMLAttributes<HTMLInputElement> & { label?: string; error?: string; hint?: string }
> = ({ label, error, hint, className = '', ...props }) => (
  <div className="space-y-1">
    {label && (
      <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-400">
        {label}
        {props.required && <span className="text-rose-500 ml-0.5">*</span>}
      </label>
    )}
    <input
      className={`w-full px-3.5 py-2 text-sm rounded-xl border bg-white dark:bg-slate-950 text-slate-900 dark:text-slate-100 border-slate-300 dark:border-slate-700 focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-500 transition ${
        error ? 'border-rose-500' : ''
      } ${className}`}
      {...props}
    />
    {hint && !error && <p className="text-xs text-slate-500 dark:text-slate-400">{hint}</p>}
    {error && <p className="text-xs text-rose-600 dark:text-rose-400">{error}</p>}
  </div>
);

export const Select: React.FC<
  React.SelectHTMLAttributes<HTMLSelectElement> & { label?: string; error?: string }
> = ({ label, error, children, className = '', ...props }) => (
  <div className="space-y-1">
    {label && (
      <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-400">
        {label}
        {props.required && <span className="text-rose-500 ml-0.5">*</span>}
      </label>
    )}
    <select
      className={`w-full px-3.5 py-2 text-sm rounded-xl border bg-white dark:bg-slate-950 text-slate-900 dark:text-slate-100 border-slate-300 dark:border-slate-700 focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-500 transition ${className}`}
      {...props}
    >
      {children}
    </select>
    {error && <p className="text-xs text-rose-600 dark:text-rose-400">{error}</p>}
  </div>
);

export const Textarea: React.FC<
  React.TextareaHTMLAttributes<HTMLTextAreaElement> & { label?: string }
> = ({ label, className = '', ...props }) => (
  <div className="space-y-1">
    {label && (
      <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-400">
        {label}
        {props.required && <span className="text-rose-500 ml-0.5">*</span>}
      </label>
    )}
    <textarea
      className={`w-full px-3.5 py-2 text-sm rounded-xl border bg-white dark:bg-slate-950 text-slate-900 dark:text-slate-100 border-slate-300 dark:border-slate-700 focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-500 transition ${className}`}
      rows={3}
      {...props}
    />
  </div>
);

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const s = (status || '').toLowerCase();
  const styles: Record<string, string> = {
    paid: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300',
    completed: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300',
    delivery_confirmed: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300',
    active: 'bg-sky-100 text-sky-800 dark:bg-sky-900/40 dark:text-sky-300',
    upcoming: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300',
    generated: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300',
    pending: 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300',
    partially_paid: 'bg-indigo-100 text-indigo-800 dark:bg-indigo-900/40 dark:text-indigo-300',
    shared_manual: 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300',
    sent_api: 'bg-sky-100 text-sky-800 dark:bg-sky-900/40 dark:text-sky-300',
    waived: 'bg-purple-100 text-purple-800 dark:bg-purple-900/40 dark:text-purple-300',
    overdue: 'bg-rose-100 text-rose-800 dark:bg-rose-900/40 dark:text-rose-300',
    missed: 'bg-rose-100 text-rose-800 dark:bg-rose-900/40 dark:text-rose-300',
    unpaid: 'bg-rose-100 text-rose-800 dark:bg-rose-900/40 dark:text-rose-300',
    delivery_failed: 'bg-rose-100 text-rose-800 dark:bg-rose-900/40 dark:text-rose-300',
    cancelled: 'bg-slate-200 text-slate-600 dark:bg-slate-800 dark:text-slate-400',
    closed: 'bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300',
    reversal: 'bg-rose-100 text-rose-800 dark:bg-rose-900/40 dark:text-rose-300',
    payment: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300',
  };
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold whitespace-nowrap ${
        styles[s] || 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
      }`}
    >
      {titleCase(status)}
    </span>
  );
};

export const StatCard: React.FC<{
  title: string;
  value: string | number;
  subtitle?: string;
  icon: React.ReactNode;
  tone?: 'default' | 'brand' | 'success' | 'warning' | 'danger';
}> = ({ title, value, subtitle, icon, tone = 'default' }) => {
  const iconBg = {
    default: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300',
    brand: 'bg-brand-50 text-brand-700 dark:bg-brand-900/30 dark:text-brand-300',
    success: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300',
    warning: 'bg-amber-50 text-amber-700 dark:bg-amber-900/30 dark:text-amber-300',
    danger: 'bg-rose-50 text-rose-700 dark:bg-rose-900/30 dark:text-rose-300',
  };
  return (
    <Card className="p-5 flex items-start justify-between gap-3">
      <div className="min-w-0">
        <p className="text-xs font-medium text-slate-500 dark:text-slate-400 uppercase tracking-wide">
          {title}
        </p>
        <p className="mt-1.5 text-2xl font-bold tracking-tight text-slate-900 dark:text-white tabular-nums truncate">
          {value}
        </p>
        {subtitle && (
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{subtitle}</p>
        )}
      </div>
      <div className={`p-2.5 rounded-xl shrink-0 ${iconBg[tone]}`}>{icon}</div>
    </Card>
  );
};

export const Modal: React.FC<{
  open: boolean;
  onClose: () => void;
  title: string;
  children: React.ReactNode;
  size?: 'md' | 'lg' | 'xl';
}> = ({ open, onClose, title, children, size = 'md' }) => {
  if (!open) return null;
  const maxW = { md: 'max-w-lg', lg: 'max-w-2xl', xl: 'max-w-4xl' }[size];
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
      <div
        className={`w-full ${maxW} bg-white dark:bg-slate-900 rounded-2xl shadow-2xl border border-slate-200 dark:border-slate-800 max-h-[90vh] flex flex-col`}
      >
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200 dark:border-slate-800">
          <h3 className="text-base font-semibold text-slate-900 dark:text-white">{title}</h3>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="p-6 overflow-y-auto">{children}</div>
      </div>
    </div>
  );
};

export const LoadingSpinner: React.FC<{ label?: string }> = ({ label = 'Loading...' }) => (
  <div className="flex flex-col items-center justify-center py-16 text-slate-500 dark:text-slate-400">
    <Loader2 className="w-7 h-7 animate-spin text-brand-600 mb-2" />
    <span className="text-sm">{label}</span>
  </div>
);

export const EmptyState: React.FC<{ title: string; description?: string; action?: React.ReactNode }> = ({
  title,
  description,
  action,
}) => (
  <div className="text-center py-12 px-4">
    <p className="text-sm font-semibold text-slate-800 dark:text-slate-200">{title}</p>
    {description && <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">{description}</p>}
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const PageHeader: React.FC<{
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}> = ({ title, subtitle, actions }) => (
  <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mb-6">
    <div>
      <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">{title}</h1>
      {subtitle && <p className="text-sm text-slate-500 dark:text-slate-400 mt-0.5">{subtitle}</p>}
    </div>
    {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
  </div>
);
