import React, { useEffect, useState } from 'react';
import { ShieldCheck } from 'lucide-react';
import { apiFetch } from '../../api/client';
import { AuditLog } from '../../types';
import { formatDateTime } from '../../utils/format';
import { Card, LoadingSpinner, PageHeader, Select } from '../../components/ui';

export const AuditLogsPage: React.FC = () => {
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [entityFilter, setEntityFilter] = useState('');
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const qs = entityFilter ? `?entity_type=${entityFilter}` : '';
      const data = await apiFetch<AuditLog[]>(`/audit-logs${qs}`);
      setLogs(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [entityFilter]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Audit Logs"
        subtitle="Immutable record of all administrative and financial actions."
        actions={
          <div className="w-48">
            <Select value={entityFilter} onChange={(e) => setEntityFilter(e.target.value)}>
              <option value="">All Entities</option>
              <option value="customer">Customer</option>
              <option value="loan">Loan</option>
              <option value="installment">Installment</option>
              <option value="payment">Payment</option>
              <option value="fine">Fine</option>
              <option value="statement">Statement</option>
              <option value="user">User Auth</option>
              <option value="settings">Settings</option>
            </Select>
          </div>
        }
      />

      <Card className="p-4">
        {loading ? (
          <LoadingSpinner />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="text-left py-2.5 px-2">Timestamp</th>
                  <th className="text-left py-2.5 px-2">Actor</th>
                  <th className="text-left py-2.5 px-2">Action</th>
                  <th className="text-left py-2.5 px-2">Entity</th>
                  <th className="text-left py-2.5 px-2">Description</th>
                  <th className="text-left py-2.5 px-2">IP</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {logs.map((l) => (
                  <tr key={l.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="py-2.5 px-2 text-xs whitespace-nowrap">{formatDateTime(l.created_at)}</td>
                    <td className="py-2.5 px-2 text-xs font-mono">@{l.actor_username}</td>
                    <td className="py-2.5 px-2">
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-slate-100 dark:bg-slate-800 text-xs font-medium">
                        <ShieldCheck className="w-3 h-3 text-brand-600" />
                        {l.action}
                      </span>
                    </td>
                    <td className="py-2.5 px-2 text-xs uppercase text-slate-500">{l.entity_type}</td>
                    <td className="py-2.5 px-2 text-xs max-w-md">{l.description}</td>
                    <td className="py-2.5 px-2 text-xs text-slate-400 font-mono">{l.ip_address || '—'}</td>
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
