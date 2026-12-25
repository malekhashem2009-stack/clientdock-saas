import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "clientdock.db"


def get_db_path(db_path=None):
    if db_path:
        return Path(db_path)
    env_path = os.environ.get("CLIENTDOCK_DB_PATH")
    if env_path:
        return Path(env_path)
    return DEFAULT_DB_PATH


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


@contextmanager
def get_connection(db_path=None):
    path = get_db_path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path=None):
    with get_connection(db_path) as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                portal_token TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                client_name TEXT NOT NULL,
                client_email TEXT NOT NULL,
                agency_name TEXT NOT NULL DEFAULT 'ClientDock Studio',
                currency TEXT NOT NULL DEFAULT 'USD',
                deposit_percent INTEGER NOT NULL DEFAULT 50,
                revision_limit INTEGER NOT NULL DEFAULT 2,
                status TEXT NOT NULL DEFAULT 'pending_approval',
                summary TEXT NOT NULL DEFAULT '',
                deliverables_note TEXT NOT NULL DEFAULT '',
                signed_by TEXT,
                signed_at TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS milestones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                amount REAL NOT NULL DEFAULT 0,
                due_date TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending',
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                agency_size TEXT NOT NULL DEFAULT 'solo',
                plan_interest TEXT NOT NULL DEFAULT 'starter',
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS scope_scans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sample_preview TEXT NOT NULL,
                safety_score INTEGER NOT NULL,
                risk_level TEXT NOT NULL,
                flags_count INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER,
                action TEXT NOT NULL,
                actor TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            );
            """
        )


def seed_demo_data(db_path=None):
    try:
        return _seed_demo_data_inner(db_path)
    except sqlite3.IntegrityError:
        return False


def _seed_demo_data_inner(db_path=None):
    with get_connection(db_path) as conn:
        count = conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
        if count > 0:
            return False

        now = utc_now()

        # Demo Project 1: Pending Approval (English B2B SaaS Redesign)
        cur = conn.execute(
            """
            INSERT INTO projects (
                portal_token, title, client_name, client_email, agency_name,
                currency, deposit_percent, revision_limit, status, summary,
                deliverables_note, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "demo-nova-saas",
                "SaaS Conversion Redesign & Onboarding Flow",
                "NovaMetrics Inc.",
                "ops@novametrics.io",
                "ClientDock Studio",
                "USD",
                50,
                2,
                "pending_approval",
                "Complete landing page overhaul, interactive pricing calculator, and 3-step onboarding UI designed to boost trial-to-paid conversions.",
                "Figma design system, responsive HTML/CSS handoff, and 14-day post-launch QA support. Maximum 2 revision rounds included per milestone.",
                now,
            ),
        )
        p1_id = cur.lastrowid
        conn.executemany(
            """
            INSERT INTO milestones (project_id, title, description, amount, due_date, status)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (p1_id, "Discovery & Conversion Audit", "UX teardown, funnel map, and wireframe architecture.", 1200.0, "2027-01-05", "completed"),
                (p1_id, "High-Fidelity UI & Design System", "Desktop + mobile responsive layouts and component kit.", 2400.0, "2027-01-14", "in_progress"),
                (p1_id, "Frontend Handoff & QA Launch", "Production-ready templates, speed optimization, and launch check.", 1400.0, "2027-01-22", "pending"),
            ],
        )
        conn.execute(
            "INSERT INTO audit_logs (project_id, action, actor, created_at) VALUES (?, ?, ?, ?)",
            (p1_id, "تم إنشاء البوابة وإرسال العرض للعميل", "ClientDock Studio", now),
        )

        # Demo Project 2: Approved & Signed (Arabic E-commerce Automation)
        cur2 = conn.execute(
            """
            INSERT INTO projects (
                portal_token, title, client_name, client_email, agency_name,
                currency, deposit_percent, revision_limit, status, summary,
                deliverables_note, signed_by, signed_at, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "demo-almanar-store",
                "بناء متجر إلكتروني وأتمتة الطلبات",
                "شركة المنار للتجارة الرقمية",
                "ceo@almanar-digital.com",
                "ClientDock Studio",
                "USD",
                50,
                2,
                "approved",
                "تطوير متجر سريع متوافق مع الجوال مع ربط إشعارات الطلبات الفورية ولوحة متابعة المخزون والفواتير.",
                "تسليم الكود المصدري بالكامل بعد سداد الدفعة النهائية مع جولتي تعديل مجانيتين وتدريب مصور للفريق.",
                "كريم المنصور — المدير التنفيذي",
                now,
                now,
            ),
        )
        p2_id = cur2.lastrowid
        conn.executemany(
            """
            INSERT INTO milestones (project_id, title, description, amount, due_date, status)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (p2_id, "تصميم الواجهات وتجربة المستخدم", "صفحة رئيسية، صفحة منتج، وسلة شراء سريعة.", 900.0, "2027-01-03", "completed"),
                (p2_id, "البرمجة وربط إشعارات تيليغرام والفواتير", "تجهيز لوحة الإدارة وقاعدة البيانات والأتمتة.", 1600.0, "2027-01-12", "completed"),
                (p2_id, "الاختبار النهائي والإطلاق السحابي", "ضبط النطاق، شهادة SSL، وتسليم دليل التشغيل.", 700.0, "2027-01-18", "in_progress"),
            ],
        )
        conn.execute(
            "INSERT INTO audit_logs (project_id, action, actor, created_at) VALUES (?, ?, ?, ?)",
            (p2_id, "تم اعتماد العرض وتوقيعه إلكترونياً", "كريم المنصور — المدير التنفيذي", now),
        )

        # Demo Lead
        conn.execute(
            """
            INSERT INTO leads (name, email, agency_size, plan_interest, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            ("سارة العلي", "sara@pixelcraft.agency", "2-5", "agency", "مهتمة بتجربة بوابات العملاء لفريق التصميم.", now),
        )
        return True


def _hydrate_project(conn, row):
    if not row:
        return None
    project = dict(row)
    milestones = [
        dict(m)
        for m in conn.execute(
            "SELECT * FROM milestones WHERE project_id = ? ORDER BY id ASC",
            (project["id"],),
        ).fetchall()
    ]
    logs = [
        dict(l)
        for l in conn.execute(
            "SELECT * FROM audit_logs WHERE project_id = ? ORDER BY id DESC",
            (project["id"],),
        ).fetchall()
    ]
    total_amount = round(sum(float(m["amount"]) for m in milestones), 2)
    deposit_amount = round(total_amount * (int(project["deposit_percent"]) / 100.0), 2)
    completed_count = sum(1 for m in milestones if m["status"] == "completed")
    progress_percent = int(round((completed_count / len(milestones)) * 100)) if milestones else 0

    project["milestones"] = milestones
    project["audit_logs"] = logs
    project["total_amount"] = total_amount
    project["deposit_amount"] = deposit_amount
    project["progress_percent"] = progress_percent
    return project


def list_projects(db_path=None):
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM projects ORDER BY id DESC").fetchall()
        return [_hydrate_project(conn, r) for r in rows]


def get_project_by_id(project_id, db_path=None):
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        return _hydrate_project(conn, row)


def get_project_by_token(portal_token, db_path=None):
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM projects WHERE portal_token = ?", (portal_token,)).fetchone()
        return _hydrate_project(conn, row)


def create_project(data, db_path=None):
    token = data.get("portal_token") or f"cd-{secrets.token_hex(4)}"
    now = utc_now()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO projects (
                portal_token, title, client_name, client_email, agency_name,
                currency, deposit_percent, revision_limit, status, summary,
                deliverables_note, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending_approval', ?, ?, ?)
            """,
            (
                token,
                data["title"].strip(),
                data["client_name"].strip(),
                data["client_email"].strip(),
                data.get("agency_name", "ClientDock Studio").strip() or "ClientDock Studio",
                data.get("currency", "USD").strip() or "USD",
                int(data.get("deposit_percent", 50)),
                int(data.get("revision_limit", 2)),
                data.get("summary", "").strip(),
                data.get("deliverables_note", "").strip(),
                now,
            ),
        )
        project_id = cur.lastrowid

        for m in data.get("milestones", []):
            title = str(m.get("title", "")).strip()
            if not title:
                continue
            conn.execute(
                """
                INSERT INTO milestones (project_id, title, description, amount, due_date, status)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    project_id,
                    title,
                    str(m.get("description", "")).strip(),
                    float(m.get("amount", 0) or 0),
                    str(m.get("due_date", "")).strip(),
                    str(m.get("status", "pending")).strip() or "pending",
                ),
            )

        conn.execute(
            "INSERT INTO audit_logs (project_id, action, actor, created_at) VALUES (?, ?, ?, ?)",
            (project_id, "إنشاء بوابة مشروع جديدة", data.get("agency_name", "ClientDock Studio"), now),
        )
        return _hydrate_project(
            conn, conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        )


def add_milestone(project_id, title, description="", amount=0.0, due_date="", db_path=None):
    now = utc_now()
    with get_connection(db_path) as conn:
        proj = conn.execute("SELECT id FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not proj:
            return None
        conn.execute(
            """
            INSERT INTO milestones (project_id, title, description, amount, due_date, status)
            VALUES (?, ?, ?, ?, ?, 'pending')
            """,
            (project_id, title.strip(), description.strip(), float(amount or 0), due_date.strip()),
        )
        conn.execute(
            "INSERT INTO audit_logs (project_id, action, actor, created_at) VALUES (?, ?, ?, ?)",
            (project_id, f"إضافة مرحلة جديدة: {title.strip()}", "Agency", now),
        )
        return _hydrate_project(
            conn, conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        )


def update_milestone_status(milestone_id, new_status, db_path=None):
    allowed = {"pending", "in_progress", "completed"}
    if new_status not in allowed:
        raise ValueError("Invalid milestone status")
    now = utc_now()
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM milestones WHERE id = ?", (milestone_id,)).fetchone()
        if not row:
            return None
        conn.execute("UPDATE milestones SET status = ? WHERE id = ?", (new_status, milestone_id))
        conn.execute(
            "INSERT INTO audit_logs (project_id, action, actor, created_at) VALUES (?, ?, ?, ?)",
            (row["project_id"], f"تحديث حالة المرحلة ({row['title']}) إلى {new_status}", "Agency", now),
        )
        return _hydrate_project(
            conn, conn.execute("SELECT * FROM projects WHERE id = ?", (row["project_id"],)).fetchone()
        )


def sign_project(portal_token, signer_name, db_path=None):
    signer_name = signer_name.strip()
    if not signer_name:
        raise ValueError("Signer name is required")
    now = utc_now()
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM projects WHERE portal_token = ?", (portal_token,)).fetchone()
        if not row:
            return None
        conn.execute(
            """
            UPDATE projects
            SET status = 'approved', signed_by = ?, signed_at = ?
            WHERE portal_token = ?
            """,
            (signer_name, now, portal_token),
        )
        conn.execute(
            "INSERT INTO audit_logs (project_id, action, actor, created_at) VALUES (?, ?, ?, ?)",
            (row["id"], "اعتماد العرض والتوقيع الإلكتروني من العميل", signer_name, now),
        )
        return _hydrate_project(
            conn, conn.execute("SELECT * FROM projects WHERE portal_token = ?", (portal_token,)).fetchone()
        )


def add_lead(name, email, agency_size="solo", plan_interest="starter", notes="", db_path=None):
    now = utc_now()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO leads (name, email, agency_size, plan_interest, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (name.strip(), email.strip(), agency_size.strip(), plan_interest.strip(), notes.strip(), now),
        )
        return dict(conn.execute("SELECT * FROM leads WHERE id = ?", (cur.lastrowid,)).fetchone())


def list_leads(db_path=None):
    with get_connection(db_path) as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM leads ORDER BY id DESC").fetchall()]


def save_scope_scan(sample_preview, safety_score, risk_level, flags_count, db_path=None):
    now = utc_now()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO scope_scans (sample_preview, safety_score, risk_level, flags_count, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (sample_preview[:140], int(safety_score), risk_level, int(flags_count), now),
        )


def get_dashboard_stats(db_path=None):
    projects = list_projects(db_path)
    total_pipeline = round(sum(p["total_amount"] for p in projects), 2)
    approved_value = round(sum(p["total_amount"] for p in projects if p["status"] == "approved"), 2)
    with get_connection(db_path) as conn:
        leads_count = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
        scans_count = conn.execute("SELECT COUNT(*) FROM scope_scans").fetchone()[0]
    return {
        "total_projects": len(projects),
        "approved_projects": sum(1 for p in projects if p["status"] == "approved"),
        "pending_projects": sum(1 for p in projects if p["status"] != "approved"),
        "total_pipeline": total_pipeline,
        "approved_value": approved_value,
        "leads_count": leads_count,
        "scans_count": scans_count,
    }


if __name__ == "__main__":
    init_db()
    seeded = seed_demo_data()
    stats = get_dashboard_stats()
    print(f"DB initialized (seeded={seeded}) -> Stats: {stats}")
