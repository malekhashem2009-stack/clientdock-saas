import os
import re
import sys
from pathlib import Path
from flask import Flask, abort, jsonify, render_template, request

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import database as db
from scope_guard import SAMPLE_CONTRACTS, analyze_contract

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def create_app(db_path=None, seed_demo=True):
    app = Flask(
        __name__,
        template_folder=str(SRC_DIR / "templates"),
        static_folder=str(SRC_DIR / "static"),
    )
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "clientdock-dev-secret-key")
    app.config["DB_PATH"] = db_path
    app.config["JSON_AS_ASCII"] = False

    db.init_db(db_path)
    if seed_demo:
        db.seed_demo_data(db_path)

    def current_db():
        return app.config.get("DB_PATH")

    def payment_links():
        return {
            "starter": os.environ.get("STRIPE_PAYMENT_LINK_STARTER", "#waitlist"),
            "agency": os.environ.get("STRIPE_PAYMENT_LINK_AGENCY", "#waitlist"),
        }

    # -------------------- Web Pages --------------------

    @app.get("/")
    def landing_page():
        stats = db.get_dashboard_stats(current_db())
        projects = db.list_projects(current_db())
        demo_token = projects[0]["portal_token"] if projects else "demo-nova-saas"
        return render_template(
            "landing.html",
            stats=stats,
            payment_links=payment_links(),
            demo_token=demo_token,
            agency_name=os.environ.get("AGENCY_NAME", "ClientDock Studio"),
        )

    @app.get("/dashboard")
    def dashboard_page():
        projects = db.list_projects(current_db())
        leads = db.list_leads(current_db())
        stats = db.get_dashboard_stats(current_db())
        return render_template(
            "dashboard.html",
            projects=projects,
            leads=leads,
            stats=stats,
            agency_name=os.environ.get("AGENCY_NAME", "ClientDock Studio"),
        )

    @app.get("/portal/<token>")
    def portal_page(token):
        project = db.get_project_by_token(token, current_db())
        if not project:
            abort(404)
        return render_template("portal.html", project=project)

    @app.get("/guard")
    def guard_page():
        stats = db.get_dashboard_stats(current_db())
        return render_template(
            "guard.html",
            samples=SAMPLE_CONTRACTS,
            stats=stats,
        )

    # -------------------- REST API --------------------

    @app.get("/api/health")
    def api_health():
        return jsonify({
            "status": "ok",
            "service": "ClientDock",
            "database": db.get_db_info(current_db()),
            "stats": db.get_dashboard_stats(current_db()),
        })

    @app.get("/api/projects")
    def api_list_projects():
        return jsonify({
            "projects": db.list_projects(current_db()),
            "stats": db.get_dashboard_stats(current_db()),
        })

    @app.post("/api/projects")
    def api_create_project():
        payload = request.get_json(silent=True) or {}
        title = str(payload.get("title", "")).strip()
        client_name = str(payload.get("client_name", "")).strip()
        client_email = str(payload.get("client_email", "")).strip()

        if not title or not client_name or not client_email:
            return jsonify({"error": "حقول اسم المشروع واسم العميل وبريده الإلكتروني مطلوبة."}), 400
        if not EMAIL_RE.match(client_email):
            return jsonify({"error": "صيغة البريد الإلكتروني للعميل غير صحيحة."}), 400

        try:
            deposit_percent = max(0, min(100, int(payload.get("deposit_percent", 50))))
            revision_limit = max(0, min(20, int(payload.get("revision_limit", 2))))
        except (TypeError, ValueError):
            return jsonify({"error": "نسبة الدفعة المقدمة أو عدد التعديلات يجب أن يكون رقماً صحيحاً."}), 400

        milestones = payload.get("milestones", [])
        if not isinstance(milestones, list):
            return jsonify({"error": "المراحل يجب أن تكون قائمة صالحة."}), 400

        project = db.create_project(
            {
                "title": title,
                "client_name": client_name,
                "client_email": client_email,
                "agency_name": payload.get("agency_name") or os.environ.get("AGENCY_NAME", "ClientDock Studio"),
                "currency": payload.get("currency", "USD"),
                "deposit_percent": deposit_percent,
                "revision_limit": revision_limit,
                "summary": payload.get("summary", ""),
                "deliverables_note": payload.get("deliverables_note", ""),
                "milestones": milestones,
            },
            db_path=current_db(),
        )
        return jsonify({"project": project, "portal_url": f"/portal/{project['portal_token']}"}), 201

    @app.get("/api/projects/<int:project_id>")
    def api_get_project(project_id):
        project = db.get_project_by_id(project_id, current_db())
        if not project:
            return jsonify({"error": "المشروع غير موجود."}), 404
        return jsonify({"project": project})

    @app.post("/api/projects/<int:project_id>/milestones")
    def api_add_milestone(project_id):
        payload = request.get_json(silent=True) or {}
        title = str(payload.get("title", "")).strip()
        if not title:
            return jsonify({"error": "عنوان المرحلة مطلوب."}), 400
        try:
            amount = float(payload.get("amount", 0) or 0)
            if amount < 0:
                raise ValueError()
        except (TypeError, ValueError):
            return jsonify({"error": "مبلغ المرحلة يجب أن يكون رقماً موجباً."}), 400

        project = db.add_milestone(
            project_id=project_id,
            title=title,
            description=str(payload.get("description", "")),
            amount=amount,
            due_date=str(payload.get("due_date", "")),
            db_path=current_db(),
        )
        if not project:
            return jsonify({"error": "المشروع غير موجود."}), 404
        return jsonify({"project": project}), 201

    @app.patch("/api/milestones/<int:milestone_id>")
    def api_update_milestone(milestone_id):
        payload = request.get_json(silent=True) or {}
        new_status = str(payload.get("status", "")).strip()
        try:
            project = db.update_milestone_status(milestone_id, new_status, db_path=current_db())
        except ValueError:
            return jsonify({"error": "حالة المرحلة غير صالحة (pending, in_progress, completed)."}), 400
        if not project:
            return jsonify({"error": "المرحلة غير موجودة."}), 404
        return jsonify({"project": project})

    @app.get("/api/portal/<token>")
    def api_get_portal(token):
        project = db.get_project_by_token(token, current_db())
        if not project:
            return jsonify({"error": "رابط البوابة غير موجود."}), 404
        return jsonify({"project": project})

    @app.post("/api/portal/<token>/sign")
    def api_sign_portal(token):
        payload = request.get_json(silent=True) or {}
        signer_name = str(payload.get("signer_name", "")).strip()
        if len(signer_name) < 2:
            return jsonify({"error": "يرجى كتابة الاسم الكامل لاعتماد التوقيع الإلكتروني."}), 400
        project = db.sign_project(token, signer_name, db_path=current_db())
        if not project:
            return jsonify({"error": "رابط البوابة غير موجود."}), 404
        return jsonify({"project": project, "message": "تم اعتماد العرض وتوثيق التوقيع الإلكتروني بنجاح."})

    @app.get("/api/scope-guard/samples")
    def api_scope_samples():
        return jsonify({"samples": SAMPLE_CONTRACTS})

    @app.post("/api/scope-guard/analyze")
    def api_scope_analyze():
        payload = request.get_json(silent=True) or {}
        text = str(payload.get("text", "")).strip()
        if len(text) < 15:
            return jsonify({"error": "يرجى إدخال نص أطول قليلاً (15 حرفاً على الأقل) للحصول على تحليل دقيق."}), 400
        result = analyze_contract(text)
        db.save_scope_scan(
            sample_preview=text,
            safety_score=result["safety_score"],
            risk_level=result["risk_level"],
            flags_count=result["flags_count"],
            db_path=current_db(),
        )
        return jsonify(result)

    @app.get("/api/leads")
    def api_list_leads():
        return jsonify({"leads": db.list_leads(current_db())})

    @app.post("/api/leads")
    def api_create_lead():
        payload = request.get_json(silent=True) or {}
        name = str(payload.get("name", "")).strip()
        email = str(payload.get("email", "")).strip()
        if not name or not email:
            return jsonify({"error": "الاسم والبريد الإلكتروني مطلوبان للتسجيل."}), 400
        if not EMAIL_RE.match(email):
            return jsonify({"error": "يرجى إدخال بريد إلكتروني صحيح."}), 400
        lead = db.add_lead(
            name=name,
            email=email,
            agency_size=str(payload.get("agency_size", "solo")),
            plan_interest=str(payload.get("plan_interest", "starter")),
            notes=str(payload.get("notes", "")),
            db_path=current_db(),
        )
        return jsonify({"lead": lead, "message": "تم تسجيل طلبك بنجاح! سنرسل لك تفاصيل الوصول المبكر."}), 201

    @app.errorhandler(404)
    def handle_404(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "المسار المطلوب غير موجود."}), 404
        return (
            "<html dir='rtl'><body style='font-family:sans-serif;background:#0b1120;color:#e2e8f0;display:grid;place-items:center;height:100vh;margin:0'>"
            "<div style='text-align:center'><h1>404 — البوابة غير موجودة</h1>"
            "<p>تحقق من الرابط أو عد إلى الصفحة الرئيسية.</p>"
            "<a href='/' style='color:#38bdf8'>العودة إلى ClientDock</a></div></body></html>",
            404,
        )

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5050))
    app.run(host="0.0.0.0", port=port, debug=os.environ.get("APP_ENV") == "development")
