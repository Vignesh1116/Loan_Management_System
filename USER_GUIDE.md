# Loan Management System — Complete User Guide

This guide explains how to access, install, and use the **Loan Management System** for both **Administrators** and **Customers**.

---

## 1. Live Application Links

- **Web & Mobile App**: https://transactionstatement.netlify.app
- **Backend API**: https://loan-management-system-vcqr.onrender.com
- **API Documentation (Swagger)**: https://loan-management-system-vcqr.onrender.com/docs

> **Note**: The app runs on a free cloud tier. If it has not been used for ~15 minutes, the first request may take **30–40 seconds** to wake up. Subsequent actions are fast.

---

## 2. Installing as a Mobile App (PWA)

The application works on Android, iPhone, tablets, and desktops—and can be installed directly from your browser without a Play Store download.

### Android (Google Chrome)
1. Open **https://transactionstatement.netlify.app** in Chrome.
2. Tap the **⋮ (three dots)** menu in the top-right corner.
3. Tap **Install app** (or **Add to Home screen**).
4. The **LMS** icon will appear on your home screen.

### iPhone / iPad (Safari)
1. Open **https://transactionstatement.netlify.app** in Safari.
2. Tap the **Share** icon at the bottom.
3. Tap **Add to Home Screen**.

---

## 3. Admin Console Guide

### 3.1 Sign In & Change Password
1. Open the app and sign in with your administrator credentials (`admin` + your configured password).
2. To change your password anytime:
   - Go to **Settings → Change Administrator Password**.
   - Enter your **Current Password** and **New Password** (minimum 8 characters).
   - Click **Update Password**. Changes take effect immediately.

### 3.2 Add a New Customer & Loan (0% Interest)
1. Open **Customers → Add Customer**.
2. Fill in the customer's details:
   - **Full Name**, **Mobile Number**, **Email** (optional), **Address** (optional).
   - **Customer Login Username & Password** — share these securely with the customer so they can log in to their own portal.
3. Keep **Create Initial Loan (0% Interest)** checked to create their loan at the same time:
   - **Loan Purpose / Category**: Select a suggestion (*Mobile Due*, *Personal*, *Bike / Vehicle Due*, *Home Appliance*, *Medical*, *Education*, *Business*, *Gold / Jewel*) or type any custom label.
   - **Loan Amount (₹)**: Principal amount (strictly **0.00% interest**).
   - **Payment Frequency**: **Monthly** or **Weekly**.
   - **Duration**: Total number of installments.
   - **Installment Amount** (optional): Leave blank to auto-calculate; the final installment adjusts automatically for rounding differences.
   - **First EMI Due Date & Recurring Day**.
   - **Fixed Fine Amount (₹)**: Charged at most once per missed installment.
4. Click **Create Customer Account**. The full EMI schedule is generated automatically.

### 3.3 Record a Payment (FIFO Allocation)
1. Go to **Record Payment** (or open a loan and click **Record Payment**).
2. Select the **Customer** and **Loan Account**.
3. Enter the **Payment Date**, **Amount Received**, **Payment Method** (`UPI`, `Cash`, `Bank Transfer`, `Other`), and **Transaction Reference**.
4. Click **Preview FIFO Allocation** to verify how the amount is applied:
   - **Step 1**: Allocated to the **oldest unpaid installment principal** first.
   - **Step 2**: Remaining amount allocated to **outstanding fixed fines**.
5. Click **Record Payment**. A unique receipt number (`RCP-...`) is generated and saved immediately.

> **Corrections / Reversals**: Transactions are immutable and cannot be deleted. To correct a mistake, go to **Transactions**, click the **Reverse** button on the entry, and provide a mandatory reason. A negative reversal counter-entry (`REV-...`) is recorded and balances are restored automatically.

### 3.4 Missed EMIs, Carry-Forward & Fixed Fines
- **Missed / Overdue EMIs** are never deleted or auto-marked paid. Unpaid dues carry forward into the outstanding balance while continuing the original schedule.
- Example: A **₹10,000** loan (10 monthly EMIs of **₹1,000**):
  - January: ₹1,000 **Paid**
  - February: ₹1,000 **Missed** + ₹100 fixed fine
  - March: ₹1,000 **Pending**
  - Total due through March = **₹2,100** (₹1,000 Feb + ₹1,000 Mar + ₹100 fine).
- To mark an EMI missed or apply a fine:
  1. Open **Loans → [Select Loan]**.
  2. Click **Mark Missed** or **Apply Fine** on the unpaid installment.
  3. **Duplicate fines are blocked** — at most one fixed fine per missed installment, and fines never compound daily.
- To modify or waive a fine:
  1. Open **Fine Management**.
  2. Click **Modify** or **Waive**, enter the amount and a **mandatory reason**. Full fine history is preserved.

### 3.5 Generate, Preview & Share PDF Transaction Statements
1. Go to **PDF Statements**.
2. Select the **Customer** and **Loan Account**.
3. Click **Generate PDF Statement**.
4. An **in-app PDF Preview** opens automatically showing a clean **TRANSACTION STATEMENT** with:
   - **`STATUS: FULLY PAID`** green banner when the balance is `Rs. 0.00`.
   - **`PAYMENT OVERDUE`** red banner with overdue count, fine outstanding, and total due when payments are missed.
   - Loan purpose, complete installment schedule, fixed fines, and payment history.
5. After reviewing the PDF:
   - Click **Download PDF** to save it locally.
   - Click **Confirm & Send on WhatsApp** to open WhatsApp with the customer's registered mobile number and a pre-filled message.
   - *(In manual WhatsApp mode, attach the downloaded PDF in WhatsApp before sending. Mark **delivery confirmed** using the check icon only after sending.)*

### 3.6 Remove a Customer
1. Go to **Customers** (or open the customer's detail page).
2. Click the **Remove (Trash)** icon.
3. Confirm in the dialog:
   - If all loans are settled (`₹0.00` outstanding), the customer is removed cleanly.
   - If a loan still has a balance, a red warning displays before allowing permanent deletion.
4. A summary record (`delete_customer`) is always saved in **Audit Logs** before deletion.

### 3.7 Reports, Exports & Audit Logs
- **Reports & Exports**: View 9 report types (Daily/Weekly/Monthly Collections, Customer-wise Loans/Payments, Overdue Installments, Fine Collection, Outstanding Balance, Completed Loans). Filter by date range or customer, and export as **CSV** or **PDF**.
- **Audit Logs**: Read-only history of every important administrative action (customer creation/deletion, loans, payments, reversals, fine charges/waivers, statements).

### 3.8 Light & Dark Theme
- The app defaults to **Light Mode**.
- Click the **Dark Mode / Light Mode** button in the top-right header anytime to switch themes.

---

## 4. Customer Portal Guide

1. Share these with each customer:
   - **App Link**: https://transactionstatement.netlify.app
   - Their unique **Username** and **Password** (created in **Add Customer**).
2. When a customer logs in, they see **only their own account**:
   - **Overview**: Original loan amount, total paid, outstanding fines, total outstanding, next due date, and missed EMIs.
   - **My Loans**: Active and completed 0%-interest loans with purpose badge.
   - **EMI Schedule**: Due dates, paid amounts, remaining dues, fines, and status badges.
   - **Payment History**: Complete ledger of recorded payments.
   - **My Statements**: Generate and download personal **Transaction Statement** PDFs anytime.
3. **Strict Data Isolation**: Customers cannot view any other customer's records, edit loans, apply/waive fines, record payments, or access admin pages.

---

## 5. Frequently Asked Questions

**Q: When I update a payment or fine as Admin, does the customer see it immediately?**  
Yes. Both portals share the live PostgreSQL database on Supabase—refreshing the customer portal immediately displays updated balances and statements.

**Q: Does this work on every mobile phone and network?**  
Yes. It works on Android, iPhone, Wi-Fi, 4G, and 5G from anywhere.

**Q: How do future app updates roll out?**  
Updates pushed to GitHub (`main`) automatically redeploy to Netlify and Render without affecting saved database records.

**Q: What if the app is slow on the first open?**  
Render's free tier sleeps after ~15 minutes of inactivity. Wait 30–40 seconds on the first load; subsequent requests respond quickly.
