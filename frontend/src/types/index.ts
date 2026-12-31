export interface UserSummary {
  id: number;
  username: string;
  email: string | null;
  full_name: string;
  role: 'admin' | 'customer';
  is_active: boolean;
  must_change_password: boolean;
  customer_id: number | null;
  last_login_at: string | null;
}

export interface Customer {
  id: number;
  customer_code: string;
  user_id: number;
  username: string;
  full_name: string;
  mobile_number: string;
  email: string | null;
  address: string | null;
  default_fine_override: string | null;
  notes: string | null;
  is_active: boolean;
  created_at: string;
  active_loans_count: number;
  total_loan_amount: string;
  total_principal_paid: string;
  principal_outstanding: string;
  fine_outstanding: string;
  total_outstanding: string;
  overdue_installments_count: number;
}

export interface Loan {
  id: number;
  loan_reference: string;
  customer_id: number;
  customer_name: string;
  customer_code: string;
  customer_mobile: string;
  original_amount: string;
  interest_rate: string;
  frequency: 'monthly' | 'weekly';
  duration_count: number;
  installment_amount: string;
  start_date: string;
  first_emi_date: string;
  recurring_day: number;
  fixed_fine_amount: string;
  status: 'active' | 'completed' | 'overdue' | 'closed' | 'cancelled';
  purpose?: string | null;
  notes: string | null;
  total_principal_paid: string;
  principal_outstanding: string;
  total_fines_charged: string;
  total_fines_paid: string;
  total_fines_waived: string;
  fine_outstanding: string;
  total_outstanding: string;
  total_collected: string;
  overdue_installments_count: number;
  missed_installments_total: string;
  next_due_date: string | null;
  next_due_amount: string | null;
  created_at: string;
}

export interface Installment {
  id: number;
  loan_id: number;
  loan_reference?: string | null;
  customer_id?: number | null;
  customer_name?: string | null;
  schedule_version: number;
  is_original_schedule: boolean;
  is_current_schedule: boolean;
  installment_number: number;
  due_date: string;
  scheduled_amount: string;
  principal_paid: string;
  remaining_amount: string;
  fine_amount: string;
  fine_paid: string;
  fine_waived: string;
  fine_outstanding: string;
  fine_status: string | null;
  fine_id: number | null;
  status: 'upcoming' | 'pending' | 'partially_paid' | 'paid' | 'overdue' | 'missed';
  paid_date: string | null;
  notes: string | null;
}

export interface FineHistoryItem {
  id: number;
  fine_id: number;
  action: string;
  previous_amount: string | null;
  new_amount: string;
  reason: string;
  actor_username: string | null;
  created_at: string;
}

export interface Fine {
  id: number;
  loan_id: number;
  loan_reference: string;
  customer_id: number;
  customer_name: string;
  installment_id: number;
  installment_number: number;
  installment_due_date: string;
  fine_amount: string;
  paid_amount: string;
  waived_amount: string;
  outstanding_amount: string;
  status: 'unpaid' | 'partially_paid' | 'paid' | 'waived';
  applied_reason: string;
  applied_at: string;
  history: FineHistoryItem[];
}

export interface PaymentAllocation {
  allocation_type: 'principal' | 'fine';
  installment_id: number | null;
  installment_number: number | null;
  fine_id: number | null;
  amount: string;
}

export interface Payment {
  id: number;
  receipt_number: string;
  customer_id: number;
  customer_name: string;
  loan_id: number;
  loan_reference: string;
  entry_type: 'payment' | 'reversal' | 'adjustment';
  reversed_transaction_id: number | null;
  is_reversed: boolean;
  payment_date: string;
  amount: string;
  principal_allocated: string;
  fine_allocated: string;
  excess_amount: string;
  payment_method: 'cash' | 'upi' | 'bank_transfer' | 'other';
  transaction_reference: string | null;
  notes: string | null;
  recorded_by_username: string | null;
  created_at: string;
  allocations: PaymentAllocation[];
}

export interface StatementRecord {
  id: number;
  statement_reference: string;
  customer_id: number;
  customer_name: string;
  customer_mobile: string;
  loan_id: number;
  loan_reference: string;
  file_name: string;
  status: 'generated' | 'shared_manual' | 'sent_api' | 'delivery_confirmed' | 'delivery_failed';
  whatsapp_channel: string | null;
  whatsapp_message_id: string | null;
  shared_at: string | null;
  delivery_confirmed_at: string | null;
  share_notes: string | null;
  generated_at: string;
  whatsapp_url: string | null;
}

export interface AuditLog {
  id: number;
  actor_id: number | null;
  actor_username: string;
  actor_role: string;
  action: string;
  entity_type: string;
  entity_id: string | null;
  description: string;
  old_values: Record<string, unknown> | null;
  new_values: Record<string, unknown> | null;
  ip_address: string | null;
  created_at: string;
}

export interface AppSettings {
  default_fixed_fine: string;
  currency_code: string;
  currency_symbol: string;
  app_name: string;
  whatsapp_cloud_configured: boolean;
}
