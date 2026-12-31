import React, { useEffect, useState } from 'react';
import { Download } from 'lucide-react';
import { apiFetch, downloadFile } from '../../api/client';
import { Customer } from '../../types';
import { useToast } from '../../context/ToastContext';
import { Button, Card, EmptyState, Input, LoadingSpinner, PageHeader, Select } from '../../components/ui';

const REPORT_TYPES = [
  { value: 'daily_collection', label: 'Daily Collection Report' },
  { value: 'weekly_collection', label: 'Weekly Collection Report' },
  { value: 'monthly_collection', label: 'Monthly Collection Report' },
  { value: 'customer_loans', label: 'Customer-wise Loan Report' },
  { value: 'customer_payments', label: 'Customer-wise Payment Report' },
  { value: 'overdue_installments', label: 'Overdue Installment Report' },
  { value: 'fine_collection', label: 'Fine Collection Report' },
  { value: 'outstanding_balance', label: 'Outstanding Balance Report' },
  { value: 'completed_loans', label: 'Completed Loan Report' },
];

export const ReportsPage: React.FC = () => {
  const { showToast } = useToast();
  const [reportType, setReportType] = useState('customer_loans');
  const [customerId, setCustomerId] = useState('');
  const [fromDate, setFromDate] = useState('');
  const [toDate, setToDate] = useState('');
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [report, setReport] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  const buildQs = (extra = '') => {
    const p = new URLSearchParams();
    if (customerId) p.set('customer_id', customerId);
    if (fromDate) p.set('from_date', fromDate);
    if (toDate) p.set('to_date', toDate);
    if (extra) p.set('export', extra);
    const s = p.toString();
    return s ? `?${s}` : '';
  };

  const runReport = async () => {
    setLoading(true);
    try {
      const data = await apiFetch(`/reports/${reportType}${buildQs()}`);
      setReport(data);
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    apiFetch<Customer[]>('/customers').then(setCustomers).catch(() => {});
  }, []);

  useEffect(() => {
    runReport();
  }, [reportType]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Reports & Exports"
        subtitle="Filter financial reports by date range and customer, and export to CSV or PDF."
        actions={
          <>
            <Button variant="outline" onClick={() => downloadFile(`/reports/${reportType}${buildQs('csv')}`, `${reportType}.csv`)}>
              <Download className="w-4 h-4" /> Export CSV
            </Button>
            <Button onClick={() => downloadFile(`/reports/${reportType}${buildQs('pdf')}`, `${reportType}.pdf`)}>
              <Download className="w-4 h-4" /> Export PDF
            </Button>
          </>
        }
      />

      <Card className="p-5">
        <div className="grid grid-cols-1 md:grid-cols-5 gap-3 items-end mb-5">
          <Select label="Report Type" value={reportType} onChange={(e) => setReportType(e.target.value)} className="md:col-span-2">
            {REPORT_TYPES.map((r) => (
              <option key={r.value} value={r.value}>{r.label}</option>
            ))}
          </Select>
          <Select label="Customer" value={customerId} onChange={(e) => setCustomerId(e.target.value)}>
            <option value="">All Customers</option>
            {customers.map((c) => (
              <option key={c.id} value={c.id}>{c.full_name}</option>
            ))}
          </Select>
          <Input label="From Date" type="date" value={fromDate} onChange={(e) => setFromDate(e.target.value)} />
          <div className="flex gap-2 items-end">
            <div className="flex-1">
              <Input label="To Date" type="date" value={toDate} onChange={(e) => setToDate(e.target.value)} />
            </div>
            <Button variant="outline" onClick={runReport}>Run</Button>
          </div>
        </div>

        {loading ? (
          <LoadingSpinner />
        ) : !report || report.rows.length === 0 ? (
          <EmptyState title="No matching records for this report." />
        ) : (
          <div className="space-y-3">
            <div className="flex flex-wrap gap-3 text-xs text-slate-600 dark:text-slate-300">
              {Object.entries(report.meta || {}).map(([k, v]) => (
                <span key={k} className="px-3 py-1 rounded-full bg-slate-100 dark:bg-slate-800 font-medium">
                  {k.replace(/_/g, ' ')}: <strong>{String(v)}</strong>
                </span>
              ))}
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                  <tr>
                    {report.headers.map((h: string) => (
                      <th key={h} className="text-left py-2.5 px-2 whitespace-nowrap">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                  {report.rows.map((row: string[], rIdx: number) => (
                    <tr key={rIdx} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                      {row.map((cell, cIdx) => (
                        <td key={cIdx} className="py-2 px-2 text-xs whitespace-nowrap tabular-nums">{cell}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </Card>
    </div>
  );
};
