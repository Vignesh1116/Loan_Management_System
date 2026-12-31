from datetime import date
from tests.conftest import login_headers


def test_pdf_statement_whatsapp_and_reports(client):
    admin_headers = login_headers(client, "admin", "Admin@Test123!")

    resp = client.post(
        "/api/customers",
        headers=admin_headers,
        json={
            "full_name": "Meera Iyer",
            "mobile_number": "9876543211",
            "username": "meera",
            "password": "Customer@123!",
            "loan_amount": "8000.00",
            "loan_start_date": date.today().isoformat(),
            "payment_frequency": "weekly",
            "loan_duration": 8,
            "first_emi_date": date.today().isoformat(),
            "recurring_day": 1,
            "fixed_fine_amount": "75.00",
        },
    )
    cust = resp.json()
    loan = client.get(f"/api/loans?customer_id={cust['id']}", headers=admin_headers).json()[0]

    # Generate PDF statement
    stm_resp = client.post(
        "/api/statements/generate",
        headers=admin_headers,
        json={"customer_id": cust["id"], "loan_id": loan["id"]},
    )
    assert stm_resp.status_code == 201
    stm = stm_resp.json()
    assert stm["statement_reference"].startswith("STM-")
    assert stm["status"] == "generated"
    assert "https://wa.me/919876543211" in stm["whatsapp_url"]

    # Download PDF bytes and confirm PDF signature
    pdf_resp = client.get(f"/api/statements/{stm['id']}/download", headers=admin_headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF")

    # Manual WhatsApp share marks honest 'shared_manual' status (not delivery confirmed!)
    share_resp = client.post(
        f"/api/statements/{stm['id']}/share-whatsapp",
        headers=admin_headers,
        json={"channel": "manual_wa_me"},
    )
    assert share_resp.status_code == 200
    assert share_resp.json()["status"] == "shared_manual"
    assert share_resp.json()["delivery_confirmed_at"] is None

    # Confirm delivery explicitly
    conf_resp = client.patch(
        f"/api/statements/{stm['id']}/delivery-status",
        headers=admin_headers,
        json={"status": "delivery_confirmed", "notes": "Customer acknowledged on WhatsApp"},
    )
    assert conf_resp.status_code == 200
    assert conf_resp.json()["status"] == "delivery_confirmed"
    assert conf_resp.json()["delivery_confirmed_at"] is not None

    # Reports JSON, CSV, and PDF exports
    r_json = client.get("/api/reports/customer_loans", headers=admin_headers)
    assert r_json.status_code == 200
    assert len(r_json.json()["rows"]) == 1

    r_csv = client.get("/api/reports/customer_loans?export=csv", headers=admin_headers)
    assert r_csv.status_code == 200
    assert "text/csv" in r_csv.headers["content-type"]

    r_pdf = client.get("/api/reports/outstanding_balance?export=pdf", headers=admin_headers)
    assert r_pdf.status_code == 200
    assert r_pdf.content.startswith(b"%PDF")
