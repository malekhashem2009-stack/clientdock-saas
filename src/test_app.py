import sys
import tempfile
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from app import create_app
from scope_guard import SAMPLE_CONTRACTS


class ClientDockIntegrationTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "test_clientdock.db"
        self.app = create_app(db_path=self.db_path, seed_demo=True)
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self):
        self._tmp.cleanup()

    def test_health_and_demo_seed(self):
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["stats"]["total_projects"], 2)
        self.assertEqual(data["stats"]["approved_projects"], 1)
        self.assertEqual(data["stats"]["total_pipeline"], 8200.0)

    def test_all_web_pages_and_static_assets(self):
        for route in ["/", "/dashboard", "/guard", "/portal/demo-nova-saas", "/portal/demo-almanar-store"]:
            res = self.client.get(route)
            self.assertEqual(res.status_code, 200, f"Route failed: {route}")
            self.assertIn("ClientDock", res.get_data(as_text=True))

        for asset in ["/static/css/style.css", "/static/js/app.js"]:
            with self.client.get(asset) as res:
                self.assertEqual(res.status_code, 200, f"Asset failed: {asset}")
                self.assertGreater(len(res.data), 2000)

        res_404 = self.client.get("/portal/does-not-exist-xyz")
        self.assertEqual(res_404.status_code, 404)

        res_api_404 = self.client.get("/api/portal/does-not-exist-xyz")
        self.assertEqual(res_api_404.status_code, 404)

    def test_project_milestone_and_signature_lifecycle(self):
        # Validation failure checks
        bad_res = self.client.post("/api/projects", json={"title": "Only Title"})
        self.assertEqual(bad_res.status_code, 400)

        bad_email = self.client.post("/api/projects", json={
            "title": "Test",
            "client_name": "Acme",
            "client_email": "not-an-email",
        })
        self.assertEqual(bad_email.status_code, 400)

        # Create valid project
        create_res = self.client.post("/api/projects", json={
            "title": "B2B SaaS Launch Funnel",
            "client_name": "Vertex Cloud",
            "client_email": "founders@vertexcloud.io",
            "deposit_percent": 40,
            "revision_limit": 2,
            "summary": "Landing page + onboarding + analytics setup.",
            "deliverables_note": "IP transfers only upon 100% payment.",
            "milestones": [
                {"title": "Wireframes & Copy", "amount": 1000, "due_date": "2027-01-10"},
                {"title": "Development & QA", "amount": 1500, "due_date": "2027-01-20"},
            ],
        })
        self.assertEqual(create_res.status_code, 201)
        payload = create_res.get_json()
        project = payload["project"]
        pid = project["id"]
        token = project["portal_token"]
        self.assertEqual(project["total_amount"], 2500.0)
        self.assertEqual(project["deposit_amount"], 1000.0)
        self.assertEqual(project["progress_percent"], 0)

        # Add third milestone
        ms_res = self.client.post(f"/api/projects/{pid}/milestones", json={
            "title": "Launch Support",
            "amount": 500,
            "due_date": "2027-01-28",
        })
        self.assertEqual(ms_res.status_code, 201)
        updated = ms_res.get_json()["project"]
        self.assertEqual(updated["total_amount"], 3000.0)
        self.assertEqual(len(updated["milestones"]), 3)

        # Update first milestone to completed
        m1_id = updated["milestones"][0]["id"]
        patch_res = self.client.patch(f"/api/milestones/{m1_id}", json={"status": "completed"})
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(patch_res.get_json()["project"]["progress_percent"], 33)

        # Invalid milestone status
        bad_patch = self.client.patch(f"/api/milestones/{m1_id}", json={"status": "invalid_state"})
        self.assertEqual(bad_patch.status_code, 400)

        # Sign portal electronically
        bad_sign = self.client.post(f"/api/portal/{token}/sign", json={"signer_name": "A"})
        self.assertEqual(bad_sign.status_code, 400)

        sign_res = self.client.post(f"/api/portal/{token}/sign", json={"signer_name": "Omar Haddad - CEO"})
        self.assertEqual(sign_res.status_code, 200)
        signed = sign_res.get_json()["project"]
        self.assertEqual(signed["status"], "approved")
        self.assertEqual(signed["signed_by"], "Omar Haddad - CEO")
        self.assertTrue(signed["signed_at"])
        self.assertGreaterEqual(len(signed["audit_logs"]), 4)

        # Portal HTML reflects signed state
        portal_html = self.client.get(f"/portal/{token}").get_data(as_text=True)
        self.assertIn("Omar Haddad - CEO", portal_html)
        self.assertIn("شهادة اعتماد وتوقيع إلكتروني", portal_html)

    def test_scope_guard_endpoints(self):
        samples_res = self.client.get("/api/scope-guard/samples")
        self.assertEqual(samples_res.status_code, 200)
        self.assertIn("risky_ar", samples_res.get_json()["samples"])

        too_short = self.client.post("/api/scope-guard/analyze", json={"text": "عقد قصير"})
        self.assertEqual(too_short.status_code, 400)

        ar_res = self.client.post("/api/scope-guard/analyze", json={"text": SAMPLE_CONTRACTS["risky_ar"]["text"]})
        self.assertEqual(ar_res.status_code, 200)
        ar_data = ar_res.get_json()
        self.assertEqual(ar_data["risk_level"], "high")
        self.assertEqual(ar_data["language"], "ar")
        self.assertGreaterEqual(ar_data["flags_count"], 6)

        en_res = self.client.post("/api/scope-guard/analyze", json={"text": SAMPLE_CONTRACTS["risky_en"]["text"]})
        self.assertEqual(en_res.status_code, 200)
        self.assertEqual(en_res.get_json()["risk_level"], "high")
        self.assertEqual(en_res.get_json()["language"], "en")

        safe_res = self.client.post("/api/scope-guard/analyze", json={"text": SAMPLE_CONTRACTS["safe_bilingual"]["text"]})
        self.assertEqual(safe_res.status_code, 200)
        self.assertEqual(safe_res.get_json()["risk_level"], "low")

        # Verify scans_count incremented to 3
        health = self.client.get("/api/health").get_json()
        self.assertEqual(health["stats"]["scans_count"], 3)

    def test_leads_capture_and_validation(self):
        bad = self.client.post("/api/leads", json={"name": "Ali", "email": "bad"})
        self.assertEqual(bad.status_code, 400)

        ok = self.client.post("/api/leads", json={
            "name": "ليلى حسن",
            "email": "layla@brandforge.co",
            "agency_size": "6-15",
            "plan_interest": "founders_lifetime",
            "notes": "نحتاج بوابات لـ 10 عملاء شهرياً",
        })
        self.assertEqual(ok.status_code, 201)

        list_res = self.client.get("/api/leads")
        self.assertEqual(list_res.status_code, 200)
        leads = list_res.get_json()["leads"]
        self.assertEqual(len(leads), 2)
        self.assertEqual(leads[0]["email"], "layla@brandforge.co")


if __name__ == "__main__":
    unittest.main(verbosity=2)
