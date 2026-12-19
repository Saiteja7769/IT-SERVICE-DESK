"""End-to-end API and SLA tests for the IT Service Desk & Incident Analytics System."""
import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient


class TestServiceDeskAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp_dir = tempfile.TemporaryDirectory()
        os.environ["ITSM_DB_PATH"] = str(Path(cls.tmp_dir.name) / "test_itsm.db")
        from app.main import app
        from app.database import init_db

        init_db(seed=True)
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp_dir.cleanup()

    def test_health_and_frontend(self) -> None:
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "healthy")

        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertIn("IT Service Desk", home.text)

    def test_seeded_incidents_and_filters(self) -> None:
        res = self.client.get("/api/incidents")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertGreaterEqual(data["count"], 30)

        p1 = self.client.get("/api/incidents", params={"priority": "P1 - Critical"})
        self.assertEqual(p1.status_code, 200)
        for item in p1.json()["incidents"]:
            self.assertEqual(item["priority"], "P1 - Critical")

    def test_create_update_comment_lifecycle(self) -> None:
        create_res = self.client.post(
            "/api/incidents",
            json={
                "title": "Test SSO login redirect loop",
                "description": "Users redirected back to Okta login screen repeatedly.",
                "category": "Access & IAM",
                "priority": "P2 - High",
                "impact": "Department",
                "department": "Finance",
                "reporter_name": "Kiran Rao",
                "reporter_email": "kiran.rao@enterprise.com",
            },
        )
        self.assertEqual(create_res.status_code, 201)
        created = create_res.json()
        inc_id = created["id"]
        self.assertTrue(created["ticket_number"].startswith("INC-2026-"))
        self.assertEqual(created["status"], "Open")

        comment_res = self.client.post(
            f"/api/incidents/{inc_id}/comments",
            json={
                "author": "Neha Kapoor",
                "role": "IT Support",
                "body": "Inspecting SAML assertion clock skew.",
            },
        )
        self.assertEqual(comment_res.status_code, 201)

        patch_res = self.client.patch(
            f"/api/incidents/{inc_id}",
            json={
                "status": "Resolved",
                "assigned_to": "Neha Kapoor",
                "root_cause": "Clock skew on IDP node",
                "resolution_notes": "Synced NTP and cleared SAML cache.",
                "updated_by": "Neha Kapoor",
            },
        )
        self.assertEqual(patch_res.status_code, 200)
        updated = patch_res.json()
        self.assertEqual(updated["status"], "Resolved")
        self.assertIsNotNone(updated["resolved_at"])

        detail_res = self.client.get(f"/api/incidents/{inc_id}")
        self.assertEqual(detail_res.status_code, 200)
        detail = detail_res.json()
        self.assertEqual(len(detail["comments"]), 1)
        self.assertGreaterEqual(len(detail["audit_log"]), 3)

    def test_analytics_and_csv_export(self) -> None:
        summary = self.client.get("/api/analytics/summary")
        self.assertEqual(summary.status_code, 200)
        s_data = summary.json()
        self.assertIn("sla_compliance_pct", s_data)
        self.assertIn("mttr_hours", s_data)
        self.assertTrue(len(s_data["sla_by_priority"]) >= 4)

        trends = self.client.get("/api/analytics/trends?days=30")
        self.assertEqual(trends.status_code, 200)
        self.assertTrue(len(trends.json()["trends"]) > 0)

        csv_res = self.client.get("/api/analytics/export/csv")
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn("text/csv", csv_res.headers["content-type"])
        self.assertIn("ticket_number,title,category", csv_res.text)


if __name__ == "__main__":
    unittest.main()
