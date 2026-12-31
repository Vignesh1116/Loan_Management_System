import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../api/client';
import { AppSettings } from '../../types';
import { useToast } from '../../context/ToastContext';
import { Button, Card, Input, LoadingSpinner, PageHeader } from '../../components/ui';

export const SettingsPage: React.FC = () => {
  const { showToast } = useToast();
  const [settings, setSettings] = useState<AppSettings | null>(null);
  const [defaultFine, setDefaultFine] = useState('100.00');
  const [saving, setSaving] = useState(false);

  const [currPassword, setCurrPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [pwSaving, setPwSaving] = useState(false);

  useEffect(() => {
    apiFetch<AppSettings>('/settings').then((s) => {
      setSettings(s);
      setDefaultFine(s.default_fixed_fine);
    });
  }, []);

  const saveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await apiFetch<AppSettings>('/settings', {
        method: 'PUT',
        body: JSON.stringify({ default_fixed_fine: defaultFine }),
      });
      setSettings(updated);
      showToast('Default fixed fine updated.', 'success');
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setSaving(false);
    }
  };

  const changePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setPwSaving(true);
    try {
      await apiFetch('/auth/change-password', {
        method: 'POST',
        body: JSON.stringify({ current_password: currPassword, new_password: newPassword }),
      });
      showToast('Password updated successfully.', 'success');
      setCurrPassword('');
      setNewPassword('');
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setPwSaving(false);
    }
  };

  if (!settings) return <LoadingSpinner />;

  return (
    <div className="space-y-6 max-w-2xl">
      <PageHeader title="System Settings" subtitle="Configure default fixed fine policy, integrations, and security." />

      <Card className="p-6">
        <h2 className="text-base font-semibold mb-4">Financial Rules</h2>
        <form onSubmit={saveSettings} className="space-y-4">
          <Input
            label="Default Fixed Fine Amount (₹)"
            type="number"
            step="0.01"
            min="0"
            value={defaultFine}
            onChange={(e) => setDefaultFine(e.target.value)}
            hint="Applied as the default for new loans (can be overridden per customer/loan). Interest rate is permanently locked to 0.00%."
          />
          <div className="text-xs text-slate-600 dark:text-slate-400 space-y-1 p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800/50">
            <p><strong>Application Name:</strong> {settings.app_name}</p>
            <p><strong>Currency:</strong> {settings.currency_code} ({settings.currency_symbol})</p>
            <p>
              <strong>WhatsApp Cloud API:</strong>{' '}
              {settings.whatsapp_cloud_configured
                ? 'Configured (Automatic Cloud API active)'
                : 'Not configured (Manual PDF download + wa.me share workflow active)'}
            </p>
          </div>
          <Button type="submit" loading={saving}>Save Settings</Button>
        </form>
      </Card>

      <Card className="p-6">
        <h2 className="text-base font-semibold mb-4">Change Administrator Password</h2>
        <form onSubmit={changePassword} className="space-y-4">
          <Input label="Current Password" type="password" value={currPassword} onChange={(e) => setCurrPassword(e.target.value)} required />
          <Input label="New Password" type="password" minLength={8} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} required />
          <Button type="submit" variant="outline" loading={pwSaving}>Update Password</Button>
        </form>
      </Card>
    </div>
  );
};
