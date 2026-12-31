from datetime import date
from tests.conftest import login_headers


def _create_customer_with_loan(client, admin_headers, name: str, username: str, mobile: str):
    resp = client.post(
        "/api/customers",
        headers=admin_headers,
        json={
            "full_name": name,
            "mobile_number": mobile,
            "username": username,
            "password": "Customer@123!",
            "loan_amount": "10000.00",
            "loan_start_date": date.today().isoformat(),
            "payment_frequency": "monthly",
            "loan_duration": 10,
            "first_emi_date": date.today().isoformat(),
            "recurring_day": 5,
            "fixed_fine_amount": "100.00",
        },
    )
    assert resp.status_code == 201
    cust = resp.json()
    loan = client.get(f"/api/loans?customer_id={cust['id']}", headers=admin_headers).json()[0]
    return cust, loan


def test_strict_customer_data_isolation_and_rbac(client):
    admin_headers = login_headers(client, "admin", "Admin@Test123!")
    cust_a, loan_a = _create_customer_with_loan(client, admin_headers, "Customer Alpha", "alpha", "9000000001")
    cust_b, loan_b = _create_customer_with_loan(client, admin_headers, "Customer Beta", "beta", "9000000002")

    # Admin generates statement for Customer B
    stm_b = client.post(
        "/api/statements/generate",
        headers=admin_headers,
        json={"customer_id": cust_b["id"], "loan_id": loan_b["id"]},
    )
    assert stm_b.status_code == 201
    stm_b_id = stm_b.json()["id"]

    # Login as Customer A
    alpha_headers = login_headers(client, "alpha", "Customer@123!")

    # Customer A CAN access own loan and dashboard
    assert client.get("/api/dashboard/customer", headers=alpha_headers).status_code == 200
    assert client.get(f"/api/loans/{loan_a['id']}", headers=alpha_headers).status_code == 200
    assert len(client.get("/api/loans", headers=alpha_headers).json()) == 1

    # Customer A CANNOT access Customer B's loan, schedule, payments, or statement
    assert client.get(f"/api/loans/{loan_b['id']}", headers=alpha_headers).status_code == 403
    assert client.get(f"/api/loans?customer_id={cust_b['id']}", headers=alpha_headers).status_code == 403
    assert client.get(f"/api/loans/{loan_b['id']}/schedule", headers=alpha_headers).status_code == 403
    assert client.get(f"/api/payments?customer_id={cust_b['id']}", headers=alpha_headers).status_code == 403
    assert client.get(f"/api/statements/{stm_b_id}/download", headers=alpha_headers).status_code == 403
    assert client.post(
        "/api/statements/generate",
        headers=alpha_headers,
        json={"customer_id": cust_b["id"], "loan_id": loan_b["id"]},
    ).status_code == 403

    # Customer A CANNOT access admin-only routes
    assert client.get("/api/dashboard/admin", headers=alpha_headers).status_code == 403
    assert client.get("/api/customers", headers=alpha_headers).status_code == 403
    assert client.get("/api/audit-logs", headers=alpha_headers).status_code == 403
    assert client.get("/api/settings", headers=alpha_headers).status_code == 403
    assert client.get("/api/reports/daily_collection", headers=alpha_headers).status_code == 403
    assert client.post(
        "/api/payments",
        headers=alpha_headers,
        json={
            "customer_id": cust_a["id"],
            "loan_id": loan_a["id"],
            "payment_date": date.today().isoformat(),
            "amount": "1000.00",
            "payment_method": "cash",
        },
    ).status_code == 403
