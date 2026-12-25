import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import database as db
from app import create_app
from scope_guard import SAMPLE_CONTRACTS


class ClientDockIntegrationTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "test_clientdock.db"
        self.app = create_app(db_path=self.db_path, seed_demo=True, admin_password="")
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self):
        self._tmp.cleanup()

    def test_health_and_demo_seed(self):
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["database"]["engine"], "sqlite")
        self.assertEqual(data["database"]["provider"], "local_sqlite")
        self.assertFalse(data["database"]["persistent"])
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
        bad_res = self.client.post("/api/projects", json={"title": "Only Title"})
        self.assertEqual(bad_res.status_code, 400)

        bad_email = self.client.post("/api/projects", json={
            "title": "Test",
            "client_name": "Acme",
            "client_email": "not-an-email",
        })
        self.assertEqual(bad_email.status_code, 400)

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

        ms_res = self.client.post(f"/api/projects/{pid}/milestones", json={
            "title": "Launch Support",
            "amount": 500,
            "due_date": "2027-01-28",
        })
        self.assertEqual(ms_res.status_code, 201)
        updated = ms_res.get_json()["project"]
        self.assertEqual(updated["total_amount"], 3000.0)
        self.assertEqual(len(updated["milestones"]), 3)

        m1_id = updated["milestones"][0]["id"]
        patch_res = self.client.patch(f"/api/milestones/{m1_id}", json={"status": "completed"})
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(patch_res.get_json()["project"]["progress_percent"], 33)

        bad_patch = self.client.patch(f"/api/milestones/{m1_id}", json={"status": "invalid_state"})
        self.assertEqual(bad_patch.status_code, 400)

        bad_sign = self.client.post(f"/api/portal/{token}/sign", json={"signer_name": "A"})
        self.assertEqual(bad_sign.status_code, 400)

        sign_res = self.client.post(f"/api/portal/{token}/sign", json={"signer_name": "Omar Haddad - CEO"})
        self.assertEqual(sign_res.status_code, 200)
        signed = sign_res.get_json()["project"]
        self.assertEqual(signed["status"], "approved")
        self.assertEqual(signed["signed_by"], "Omar Haddad - CEO")
        self.assertTrue(signed["signed_at"])
        self.assertGreaterEqual(len(signed["audit_logs"]), 4)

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


class DualDatabaseLayerTest(unittest.TestCase):
    def test_postgres_url_normalization_and_detection(self):
        supa = "postgres://postgres.abc:secret@aws-0-eu-central-1.pooler.supabase.com:6543/postgres"
        norm = db.normalize_postgres_url(supa)
        self.assertTrue(norm.startswith("postgresql://"))
        self.assertIn("sslmode=require", norm)

        local_pg = "postgresql://user:pass@localhost:5432/clientdock"
        self.assertEqual(db.normalize_postgres_url(local_pg), local_pg)

        render_internal = "postgresql://user:pass@dpg-abc123-a/clientdock"
        self.assertEqual(db.normalize_postgres_url(render_internal), render_internal)

        with mock.patch.dict(os.environ, {"DATABASE_URL": supa}, clear=False):
            engine, target = db.resolve_database_target()
            self.assertEqual(engine, "postgresql")
            self.assertIn("sslmode=require", target)

            info = db.get_db_info()
            self.assertEqual(info, {"engine": "postgresql", "provider": "supabase", "persistent": True})

            # Explicit local path still isolates tests to SQLite even when DATABASE_URL is set
            eng_override, _ = db.resolve_database_target(Path("/tmp/override.db"))
            self.assertEqual(eng_override, "sqlite")

        generic_pg = "postgresql://user:pass@db.example.com:5432/app"
        with mock.patch.dict(os.environ, {"DATABASE_URL": generic_pg}, clear=False):
            info = db.get_db_info()
            self.assertEqual(info["provider"], "postgresql")
            self.assertTrue(info["persistent"])

    def test_sql_adaptation_and_schema_generation(self):
        q = "SELECT * FROM projects WHERE title LIKE '50%' AND id = ? AND status = ?"
        self.assertEqual(db.adapt_sql(q, "sqlite"), q)
        self.assertEqual(
            db.adapt_sql(q, "postgresql"),
            "SELECT * FROM projects WHERE title LIKE '50%%' AND id = %s AND status = %s",
        )

        pg_stmts = db._schema_statements("postgresql")
        self.assertEqual(len(pg_stmts), 5)
        self.assertTrue(all("SERIAL PRIMARY KEY" in s for s in pg_stmts))
        self.assertIn("DOUBLE PRECISION", pg_stmts[1])

        sqlite_stmts = db._schema_statements("sqlite")
        self.assertTrue(all("INTEGER PRIMARY KEY AUTOINCREMENT" in s for s in sqlite_stmts))

    def test_postgres_handle_returning_id_and_transaction_lifecycle(self):
        executed = []

        class FakeCursor:
            def __init__(self):
                self.closed = False

            def execute(self, sql, params=()):
                executed.append((sql, params))

            def fetchone(self):
                return {"id": 42}

            def close(self):
                self.closed = True

        class FakeConn:
            def __init__(self):
                self.committed = False
                self.rolled_back = False
                self.closed = False

            def cursor(self):
                return FakeCursor()

            def commit(self):
                self.committed = True

            def rollback(self):
                self.rolled_back = True

            def close(self):
                self.closed = True

        fake_conn = FakeConn()
        pg_url = "postgresql://u:p@aws-0-eu-central-1.pooler.supabase.com:6543/postgres"
        with mock.patch.object(db, "_connect_postgres", return_value=(fake_conn, "psycopg3")):
            with db.get_connection(pg_url) as handle:
                self.assertEqual(handle.engine, "postgresql")
                new_id = handle.insert_returning_id(
                    "INSERT INTO leads (name, email, created_at) VALUES (?, ?, ?)",
                    ("Test", "t@example.com", "2026-12-25"),
                )
                self.assertEqual(new_id, 42)

        self.assertTrue(fake_conn.committed)
        self.assertFalse(fake_conn.rolled_back)
        self.assertTrue(fake_conn.closed)
        self.assertIn("VALUES (%s, %s, %s) RETURNING id", executed[0][0])

        # Verify rollback on error
        fake_conn_err = FakeConn()
        with mock.patch.object(db, "_connect_postgres", return_value=(fake_conn_err, "psycopg3")):
            with self.assertRaises(RuntimeError):
                with db.get_connection(pg_url):
                    raise RuntimeError("boom")
        self.assertTrue(fake_conn_err.rolled_back)
        self.assertTrue(fake_conn_err.closed)




class AdminAuthGateTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "auth_test.db"
        self.app = create_app(db_path=self.db_path, seed_demo=True, admin_password="StrongAdminPass!2026")
        self.app.config["TESTING"] = True
        self.app.config["SESSION_COOKIE_SECURE"] = False
        self.client = self.app.test_client()

    def tearDown(self):
        self._tmp.cleanup()

    def test_admin_gate_blocks_private_and_allows_public(self):
        # Health indicates protection active
        h = self.client.get("/api/health").get_json()
        self.assertTrue(h["admin_protected"])

        # Private routes blocked before login
        r_dash = self.client.get("/dashboard")
        self.assertEqual(r_dash.status_code, 302)
        self.assertIn("/login", r_dash.headers["Location"])

        self.assertEqual(self.client.get("/api/projects").status_code, 401)
        self.assertEqual(self.client.get("/api/leads").status_code, 401)
        self.assertEqual(self.client.post("/api/projects", json={"title": "X"}).status_code, 401)

        # Public routes still open for visitors & clients
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/guard").status_code, 200)
        self.assertEqual(self.client.get("/portal/demo-nova-saas").status_code, 200)
        self.assertEqual(
            self.client.post("/api/leads", json={"name": "Public Lead", "email": "lead@example.com"}).status_code,
            201,
        )
        self.assertEqual(
            self.client.post("/api/portal/demo-nova-saas/sign", json={"signer_name": "Client Signer"}).status_code,
            200,
        )

        # Wrong password rejected
        bad_login = self.client.post("/login", data={"password": "wrong"})
        self.assertEqual(bad_login.status_code, 401)

        # Valid login unlocks dashboard & admin APIs
        ok_login = self.client.post("/login", data={"password": "StrongAdminPass!2026", "next": "/dashboard"})
        self.assertEqual(ok_login.status_code, 302)
        self.assertEqual(self.client.get("/dashboard").status_code, 200)
        self.assertEqual(self.client.get("/api/projects").status_code, 200)
        self.assertEqual(self.client.get("/api/leads").status_code, 200)

        # Logout locks again
        self.client.get("/logout")
        self.assertEqual(self.client.get("/dashboard").status_code, 302)
        self.assertEqual(self.client.get("/api/projects").status_code, 401)


if __name__ == "__main__":
    unittest.main(verbosity=2)
