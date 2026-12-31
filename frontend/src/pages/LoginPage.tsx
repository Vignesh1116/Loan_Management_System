import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Landmark, ShieldCheck, Lock, User as UserIcon, Moon, Sun } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { useToast } from '../context/ToastContext';
import { Button, Input } from '../components/ui';

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const user = await login(username.trim(), password);
      showToast(`Signed in to Loan Management System`, 'success');
      navigate(user.role === 'admin' ? '/admin' : '/portal', { replace: true });
    } catch (err: any) {
      setError(err.message || 'Invalid credentials. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-2 bg-slate-50 dark:bg-slate-950">
      {/* Left Brand Panel */}
      <div className="hidden lg:flex flex-col justify-between p-12 bg-gradient-to-br from-navy-950 via-navy-900 to-brand-950 text-white relative overflow-hidden">
        <div className="flex items-center gap-3 z-10">
          <div className="w-11 h-11 rounded-2xl bg-brand-500/20 border border-brand-400/30 flex items-center justify-center text-brand-300">
            <Landmark className="w-6 h-6" />
          </div>
          <div>
            <p className="text-lg font-bold tracking-tight">Loan Management System</p>
            <p className="text-xs text-brand-300">Zero-Interest Lending & EMI Platform</p>
          </div>
        </div>

        <div className="space-y-6 max-w-md z-10">
          <h1 className="text-4xl font-bold leading-tight tracking-tight">
            Transparent 0%-interest loan tracking, built for accuracy.
          </h1>
          <p className="text-sm text-slate-300 leading-relaxed">
            Manage weekly and monthly installment schedules, missed EMI carry-forwards, fixed fines,
            immutable payment ledgers, individual PDF statements, and secure customer portals.
          </p>
          <div className="grid grid-cols-2 gap-3 pt-2">
            {[
              ['0.00%', 'Strict Interest Rate'],
              ['FIFO', 'Payment Allocation'],
              ['Exact', 'Decimal Ledger Math'],
              ['Isolated', 'Customer Accounts'],
            ].map(([k, v]) => (
              <div key={k} className="p-3.5 rounded-xl bg-white/5 border border-white/10">
                <p className="text-lg font-bold text-brand-300">{k}</p>
                <p className="text-xs text-slate-300">{v}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="flex items-center gap-2 text-xs text-slate-400 z-10">
          <ShieldCheck className="w-4 h-4 text-brand-400" />
          <span>Protected by JWT Authentication, Role-Based Access & Full Audit Logging</span>
        </div>
      </div>

      {/* Right Sign In Form */}
      <div className="flex flex-col justify-center items-center p-6 sm:p-12 relative">
        <button
          onClick={toggleTheme}
          className="absolute top-6 right-6 p-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-200"
          title="Toggle theme"
        >
          {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
        </button>

        <div className="w-full max-w-md space-y-6">
          <div className="lg:hidden flex items-center gap-3 justify-center mb-4">
            <div className="w-10 h-10 rounded-xl bg-brand-600 text-white flex items-center justify-center">
              <Landmark className="w-5 h-5" />
            </div>
            <div>
              <p className="text-base font-bold text-slate-900 dark:text-white">Loan Management System</p>
              <p className="text-xs text-slate-500">0% Interest EMI Portal</p>
            </div>
          </div>

          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-xl p-8">
            <div className="mb-6">
              <h2 className="text-2xl font-bold text-slate-900 dark:text-white">Sign in</h2>
              <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
                Enter your administrator or customer credentials.
              </p>
            </div>

            {error && (
              <div className="mb-4 p-3 rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-xs font-medium text-rose-700 dark:text-rose-300">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="relative">
                <Input
                  label="Username"
                  placeholder="Enter your username"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  autoComplete="username"
                  required
                />
                <UserIcon className="w-4 h-4 text-slate-400 absolute right-3.5 top-8 pointer-events-none" />
              </div>

              <div className="relative">
                <Input
                  label="Password"
                  type="password"
                  placeholder="Enter your password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoComplete="current-password"
                  required
                />
                <Lock className="w-4 h-4 text-slate-400 absolute right-3.5 top-8 pointer-events-none" />
              </div>

              <Button type="submit" loading={loading} size="lg" className="w-full mt-2">
                Sign In to Portal
              </Button>
            </form>
          </div>

          <p className="text-center text-xs text-slate-500 dark:text-slate-400">
            Loan Management System • Confidential Financial Portal
          </p>
        </div>
      </div>
    </div>
  );
};
