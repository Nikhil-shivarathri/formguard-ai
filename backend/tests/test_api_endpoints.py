"""End-to-end REST API integration tests using FastAPI TestClient."""

from __future__ import annotations

from tests.fixtures_generator import make_pdf_bytes


def test_full_upload_analyze_fix_undo_and_pdf_report_flow(client):
    # 1. Health check
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    # 2. Upload scholarship form + transcript (with GPA mismatch + invalid email)
    form_pdf = make_pdf_bytes(
        [
            "SCHOLARSHIP APPLICATION FORM",
            "Applicant Name *: SHIVARATHRI NIKHIL",
            "Email Address *: nikhil@gmail",
            "Cumulative GPA *: 8.2",
        ]
    )
    tx_pdf = make_pdf_bytes(
        [
            "OFFICIAL ACADEMIC TRANSCRIPT",
            "Student Name: Shivarathri Nikhil",
            "Cumulative GPA: 8.4",
        ]
    )

    upload_resp = client.post(
        "/api/documents/upload",
        files=[
            ("files", ("Scholarship_Form.pdf", form_pdf, "application/pdf")),
            ("files", ("Transcript.pdf", tx_pdf, "application/pdf")),
        ],
    )
    assert upload_resp.status_code == 200
    uploaded = upload_resp.json()
    assert len(uploaded["documents"]) == 2
    doc_ids = [d["id"] for d in uploaded["documents"]]
    session_id = uploaded["session_id"]

    # 3. Start analysis (TestClient executes BackgroundTasks synchronously before returning)
    start_resp = client.post(
        "/api/analysis/start",
        headers={"X-Session-Id": session_id},
        json={
            "document_ids": doc_ids,
            "category": "Scholarship",
            "ai_consent_granted": False,
        },
    )
    assert start_resp.status_code == 200
    analysis_id = start_resp.json()["id"]

    # 4. Fetch completed analysis details & verify temp files cleaned up
    detail_resp = client.get(f"/api/analysis/{analysis_id}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["status"] == "completed"
    assert detail["error_count"] >= 1
    assert detail["warning_count"] >= 1
    assert all(d["temp_cleaned"] is True for d in detail["documents"])

    # 5. Fetch issues & apply accept-fix + undo
    issues_resp = client.get(f"/api/analysis/{analysis_id}/issues")
    assert issues_resp.status_code == 200
    issues = issues_resp.json()
    gpa_issue = next(i for i in issues if "GPA mismatch" in i["title"])
    initial_score = detail["readiness_score"]

    fix_resp = client.post(
        f"/api/issues/{gpa_issue['id']}/accept-fix",
        json={"confirmed": True},
    )
    assert fix_resp.status_code == 200
    assert fix_resp.json()["review_status"] == "accepted_fix"
    assert fix_resp.json()["resolved_value"] == "8.4"

    after_fix = client.get(f"/api/analysis/{analysis_id}").json()
    assert after_fix["readiness_score"] > initial_score

    undo_resp = client.post(f"/api/issues/{gpa_issue['id']}/undo")
    assert undo_resp.status_code == 200
    assert undo_resp.json()["review_status"] == "unresolved"

    # 6. Resolve & dismiss endpoints
    email_issue = next(i for i in issues if "Invalid email" in i["title"])
    resolve_resp = client.post(
        f"/api/issues/{email_issue['id']}/resolve",
        json={"corrected_value": "nikhil@gmail.com", "confirmed": True},
    )
    assert resolve_resp.status_code == 200
    assert resolve_resp.json()["review_status"] == "resolved"

    # 7. Checklist + PDF report download
    chk_resp = client.get(f"/api/analysis/{analysis_id}/checklist")
    assert chk_resp.status_code == 200
    assert len(chk_resp.json()) >= 4

    report_resp = client.get(f"/api/analysis/{analysis_id}/report")
    assert report_resp.status_code == 200
    assert report_resp.headers["content-type"] == "application/pdf"
    assert report_resp.content.startswith(b"%PDF")

    # 8. Reanalyze
    re_resp = client.post(f"/api/analysis/{analysis_id}/reanalyze", json={"ai_consent_granted": False})
    assert re_resp.status_code == 200
    assert client.get(f"/api/analysis/{analysis_id}").json()["status"] == "completed"


def test_demo_loader_endpoint_and_dashboard_metrics(client):
    demo_resp = client.post("/api/demo/load")
    assert demo_resp.status_code == 200
    demo = demo_resp.json()
    assert demo["is_demo"] is True
    assert demo["status"] == "completed"
    assert demo["error_count"] >= 1
    assert demo["warning_count"] >= 1

    metrics_resp = client.get("/api/analyses")
    assert metrics_resp.status_code == 200
    metrics = metrics_resp.json()
    assert metrics["total_documents_analysed"] >= 2
    assert len(metrics["recent_analyses"]) >= 1
