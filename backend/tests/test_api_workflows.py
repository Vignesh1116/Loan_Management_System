from datetime import date, timedelta
from tests.conftest import login_headers


def test_full_admin_workflow_with_fine_waiver_and_audit(client):
    admin_headers = login_headers(client, "admin", "Admin@Test123!")

    # 1. Create customer with initial 0%-interest loan
    first_due = (date.today() - timedelta(days=40)).isoformat()
    start_date = (date.today() - timedelta(days=70)).isoformat()
    resp = client.post(
        "/api/customers",
        headers=admin_headers,
        json={
            "full_name": "Rohan Kulkarni",
            "mobile_number": "9876500001",
            "email": "rohan@example.com",
            "username": "rohan",
            "password": "Customer@123!",
            "loan_amount": "10000.00",
            "loan_start_date": start_date,
            "payment_frequency": "monthly",
            "loan_duration": 10,
            "first_emi_date": first_due,
            "recurring_day": 5,
            "fixed_fine_amount": "100.00",
        },
    )
    assert resp.status_code == 201, resp.text
    customer = resp.json()
    assert customer["total_loan_amount"] == "10000.00"
    assert customer["overdue_installments_count"] >= 1

    # 2. Fetch loan & schedule
    loans_resp = client.get(f"/api/loans?customer_id={customer['id']}", headers=admin_headers)
    assert loans_resp.status_code == 200
    loan = loans_resp.json()[0]
    assert loan["interest_rate"] == "0.00"

    sched = client.get(f"/api/loans/{loan['id']}/schedule", headers=admin_headers).json()
    assert len(sched) == 10
    overdue_inst = sched[0]
    assert overdue_inst["status"] in ("overdue", "missed")

    # 3. Apply fixed fine once
    fine_resp = client.post(
        "/api/fines/apply",
        headers=admin_headers,
        json={"installment_id": overdue_inst["id"], "reason": "Missed EMI #1"},
    )
    assert fine_resp.status_code == 201
    fine = fine_resp.json()
    assert fine["fine_amount"] == "100.00"

    # 4. Duplicate fine MUST be blocked
    dup_resp = client.post(
        "/api/fines/apply",
        headers=admin_headers,
        json={"installment_id": overdue_inst["id"], "reason": "Attempt duplicate"},
    )
    assert dup_resp.status_code == 409

    # 5. Waive ₹50 of fine with mandatory reason
    waive_resp = client.post(
        f"/api/fines/{fine['id']}/waive",
        headers=admin_headers,
        json={"waive_amount": "50.00", "reason": "Goodwill partial waiver"},
    )
    assert waive_resp.status_code == 200
    assert waive_resp.json()["waived_amount"] == "50.00"
    assert waive_resp.json()["outstanding_amount"] == "50.00"

    # 6. Record payment
    pay_resp = client.post(
        "/api/payments",
        headers=admin_headers,
        json={
            "customer_id": customer["id"],
            "loan_id": loan["id"],
            "payment_date": date.today().isoformat(),
            "amount": "1500.00",
            "payment_method": "upi",
            "transaction_reference": "UPI-TEST-123",
            "idempotency_key": "api-pay-key-1",
        },
    )
    assert pay_resp.status_code == 201, pay_resp.text
    txn = pay_resp.json()
    assert txn["principal_allocated"] == "1500.00"
    assert txn["fine_allocated"] == "0.00"

    # 7. Audit logs contain actions
    audits = client.get("/api/audit-logs", headers=admin_headers).json()
    actions = {a["action"] for a in audits}
    assert {"create_customer", "create_loan", "apply_fine", "waive_fine", "record_payment"}.issubset(actions)


def test_zero_interest_enforced_on_api(client):
    admin_headers = login_headers(client, "admin", "Admin@Test123!")
    c_resp = client.post(
        "/api/customers",
        headers=admin_headers,
        json={
            "full_name": "Zero Interest User",
            "mobile_number": "9876500099",
            "username": "zerouser",
            "password": "Customer@123!",
        },
    )
    cid = c_resp.json()["id"]
    bad_loan = client.post(
        "/api/loans",
        headers=admin_headers,
        json={
            "customer_id": cid,
            "original_amount": "5000.00",
            "frequency": "monthly",
            "duration_count": 5,
            "start_date": date.today().isoformat(),
            "first_emi_date": date.today().isoformat(),
            "recurring_day": 1,
            "interest_rate": "5.00",
        },
    )
    assert bad_loan.status_code == 422
