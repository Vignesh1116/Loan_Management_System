import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ThemeProvider } from './context/ThemeContext';
import { ToastProvider } from './context/ToastContext';
import { AppLayout } from './components/layout/AppLayout';
import { ProtectedRoute } from './components/layout/ProtectedRoute';
import { LoginPage } from './pages/LoginPage';
import { AdminDashboardPage } from './pages/admin/AdminDashboardPage';
import { CustomersPage } from './pages/admin/CustomersPage';
import { AddCustomerPage } from './pages/admin/AddCustomerPage';
import { CustomerDetailPage } from './pages/admin/CustomerDetailPage';
import { LoansPage } from './pages/admin/LoansPage';
import { LoanDetailPage } from './pages/admin/LoanDetailPage';
import { EmiSchedulePage } from './pages/admin/EmiSchedulePage';
import { RecordPaymentPage } from './pages/admin/RecordPaymentPage';
import { PaymentsPage } from './pages/admin/PaymentsPage';
import { FinesPage } from './pages/admin/FinesPage';
import { StatementsPage } from './pages/admin/StatementsPage';
import { ReportsPage } from './pages/admin/ReportsPage';
import { AuditLogsPage } from './pages/admin/AuditLogsPage';
import { SettingsPage } from './pages/admin/SettingsPage';
import { CustomerDashboardPage } from './pages/customer/CustomerDashboardPage';
import {
  CustomerLoansPage,
  CustomerPaymentsPage,
  CustomerSchedulePage,
  CustomerStatementsPage,
} from './pages/customer/CustomerPortalPages';

const RootRedirect: React.FC = () => {
  const { user, loading } = useAuth();
  if (loading) return null;
  if (!user) return <Navigate to="/login" replace />;
  return <Navigate to={user.role === 'admin' ? '/admin' : '/portal'} replace />;
};

export const App: React.FC = () => {
  return (
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/" element={<RootRedirect />} />
              <Route path="/login" element={<LoginPage />} />

              {/* Admin Console */}
              <Route
                path="/admin"
                element={
                  <ProtectedRoute allowedRole="admin">
                    <AppLayout />
                  </ProtectedRoute>
                }
              >
                <Route index element={<AdminDashboardPage />} />
                <Route path="customers" element={<CustomersPage />} />
                <Route path="customers/new" element={<AddCustomerPage />} />
                <Route path="customers/:id" element={<CustomerDetailPage />} />
                <Route path="loans" element={<LoansPage />} />
                <Route path="loans/:id" element={<LoanDetailPage />} />
                <Route path="schedule" element={<EmiSchedulePage />} />
                <Route path="payments/record" element={<RecordPaymentPage />} />
                <Route path="payments" element={<PaymentsPage />} />
                <Route path="fines" element={<FinesPage />} />
                <Route path="statements" element={<StatementsPage />} />
                <Route path="reports" element={<ReportsPage />} />
                <Route path="audit-logs" element={<AuditLogsPage />} />
                <Route path="settings" element={<SettingsPage />} />
              </Route>

              {/* Customer Portal */}
              <Route
                path="/portal"
                element={
                  <ProtectedRoute allowedRole="customer">
                    <AppLayout />
                  </ProtectedRoute>
                }
              >
                <Route index element={<CustomerDashboardPage />} />
                <Route path="loans" element={<CustomerLoansPage />} />
                <Route path="schedule" element={<CustomerSchedulePage />} />
                <Route path="payments" element={<CustomerPaymentsPage />} />
                <Route path="statements" element={<CustomerStatementsPage />} />
              </Route>

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </BrowserRouter>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
};

export default App;
