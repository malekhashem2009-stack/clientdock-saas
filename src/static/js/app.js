(function () {
  "use strict";

  function showToast(message, isError = false) {
    let el = document.getElementById("cd-toast");
    if (!el) {
      el = document.createElement("div");
      el.id = "cd-toast";
      el.className = "toast";
      document.body.appendChild(el);
    }
    el.textContent = message;
    el.classList.toggle("error", isError);
    el.classList.add("show");
    clearTimeout(window.__cdToastTimer);
    window.__cdToastTimer = setTimeout(() => el.classList.remove("show"), 3400);
  }

  async function apiRequest(url, method = "GET", payload = null) {
    const opts = { method, headers: {} };
    if (payload !== null) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(payload);
    }
    const res = await fetch(url, opts);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.error || "حدث خطأ غير متوقع أثناء الاتصال بالخادم.");
    }
    return data;
  }

  async function copyText(text, successMsg = "تم النسخ إلى الحافظة") {
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
      } else {
        const ta = document.createElement("textarea");
        ta.value = text;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        document.body.removeChild(ta);
      }
      showToast(successMsg);
    } catch {
      showToast("تعذّر النسخ تلقائياً، انسخ النص يدوياً.", true);
    }
  }

  // 1) ROI Calculator (Landing Page)
  function initRoiCalculator() {
    const clientsEl = document.getElementById("roi-clients");
    const avgValEl = document.getElementById("roi-value");
    const hoursEl = document.getElementById("roi-hours");
    if (!clientsEl || !avgValEl || !hoursEl) return;

    function recalc() {
      const clients = Number(clientsEl.value);
      const avgValue = Number(avgValEl.value);
      const hoursSavedPerClient = Number(hoursEl.value);

      document.getElementById("roi-clients-val").textContent = `${clients} عملاء`;
      document.getElementById("roi-value-val").textContent = `$${avgValue.toLocaleString()}`;
      document.getElementById("roi-hours-val").textContent = `${hoursSavedPerClient} ساعات`;

      // Conservative 12% scope-creep leakage prevented + time saved valued at $45/hr
      const savedRevenue = Math.round(clients * avgValue * 0.12);
      const totalHours = clients * hoursSavedPerClient;
      const timeValue = totalHours * 45;
      const totalMonthlyGain = savedRevenue + timeValue;
      const roiMultiple = Math.max(1, Math.round(totalMonthlyGain / 29));

      document.getElementById("roi-total-gain").textContent = `$${totalMonthlyGain.toLocaleString()} / شهر`;
      document.getElementById("roi-hours-total").textContent = `${totalHours} ساعة إدارية موفّرة شهرياً`;
      document.getElementById("roi-leak-saved").textContent = `$${savedRevenue.toLocaleString()} محمية من تمدد النطاق`;
      document.getElementById("roi-multiple").textContent = `${roiMultiple}x عائد مقابل خطة Starter ($29)`;
    }

    [clientsEl, avgValEl, hoursEl].forEach((input) => input.addEventListener("input", recalc));
    recalc();
  }

  // 2) Waitlist / Lead Capture Form (Landing Page)
  function initLeadForm() {
    const form = document.getElementById("lead-form");
    if (!form) return;

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = form.querySelector('button[type="submit"]');
      const originalText = btn.textContent;
      btn.disabled = true;
      btn.textContent = "جاري التسجيل...";

      const payload = {
        name: form.querySelector('[name="name"]').value.trim(),
        email: form.querySelector('[name="email"]').value.trim(),
        agency_size: form.querySelector('[name="agency_size"]').value,
        plan_interest: form.querySelector('[name="plan_interest"]').value,
        notes: form.querySelector('[name="notes"]').value.trim(),
      };

      try {
        const res = await apiRequest("/api/leads", "POST", payload);
        showToast(res.message || "تم تسجيل طلبك بنجاح!");
        form.reset();
        const counter = document.getElementById("stat-leads-count");
        if (counter) counter.textContent = String(Number(counter.textContent || 0) + 1);
      } catch (err) {
        showToast(err.message, true);
      } finally {
        btn.disabled = false;
        btn.textContent = originalText;
      }
    });
  }

  // 3) Agency Dashboard Actions
  function initDashboard() {
    const projectForm = document.getElementById("create-project-form");
    const milestonesWrap = document.getElementById("milestones-builder");
    const addMsRowBtn = document.getElementById("add-milestone-row");

    if (addMsRowBtn && milestonesWrap) {
      addMsRowBtn.addEventListener("click", () => {
        const row = document.createElement("div");
        row.className = "grid-3 milestone-draft-row";
        row.style.marginBottom = "0.65rem";
        row.innerHTML = `
          <input class="input ms-title" placeholder="عنوان المرحلة" required />
          <input class="input ms-amount" type="number" min="0" step="50" placeholder="المبلغ (USD)" required />
          <input class="input ms-due" type="date" />
        `;
        milestonesWrap.appendChild(row);
      });
    }

    if (projectForm) {
      projectForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const btn = projectForm.querySelector('button[type="submit"]');
        btn.disabled = true;

        const rows = Array.from(document.querySelectorAll(".milestone-draft-row"));
        const milestones = rows
          .map((row) => ({
            title: row.querySelector(".ms-title").value.trim(),
            amount: Number(row.querySelector(".ms-amount").value || 0),
            due_date: row.querySelector(".ms-due").value || "",
            description: "",
          }))
          .filter((m) => m.title.length > 0);

        const payload = {
          title: projectForm.querySelector('[name="title"]').value.trim(),
          client_name: projectForm.querySelector('[name="client_name"]').value.trim(),
          client_email: projectForm.querySelector('[name="client_email"]').value.trim(),
          deposit_percent: Number(projectForm.querySelector('[name="deposit_percent"]').value || 50),
          revision_limit: Number(projectForm.querySelector('[name="revision_limit"]').value || 2),
          summary: projectForm.querySelector('[name="summary"]').value.trim(),
          deliverables_note: projectForm.querySelector('[name="deliverables_note"]').value.trim(),
          milestones,
        };

        try {
          await apiRequest("/api/projects", "POST", payload);
          showToast("تم إنشاء بوابة العميل بنجاح! جاري تحديث اللوحة...");
          setTimeout(() => window.location.reload(), 650);
        } catch (err) {
          showToast(err.message, true);
          btn.disabled = false;
        }
      });
    }

    document.querySelectorAll(".copy-portal-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const path = btn.getAttribute("data-portal-url");
        const fullUrl = `${window.location.origin}${path}`;
        copyText(fullUrl, "تم نسخ رابط بوابة العميل");
      });
    });

    document.querySelectorAll(".milestone-status-select").forEach((sel) => {
      sel.addEventListener("change", async () => {
        const mid = sel.getAttribute("data-milestone-id");
        try {
          await apiRequest(`/api/milestones/${mid}`, "PATCH", { status: sel.value });
          showToast("تم تحديث حالة المرحلة بنجاح");
          setTimeout(() => window.location.reload(), 450);
        } catch (err) {
          showToast(err.message, true);
        }
      });
    });

    document.querySelectorAll(".quick-milestone-form").forEach((form) => {
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const pid = form.getAttribute("data-project-id");
        const title = form.querySelector('[name="title"]').value.trim();
        const amount = Number(form.querySelector('[name="amount"]').value || 0);
        const due_date = form.querySelector('[name="due_date"]').value || "";
        try {
          await apiRequest(`/api/projects/${pid}/milestones`, "POST", { title, amount, due_date });
          showToast("تمت إضافة المرحلة بنجاح");
          setTimeout(() => window.location.reload(), 450);
        } catch (err) {
          showToast(err.message, true);
        }
      });
    });
  }

  // 4) Client Portal E-Signature
  function initPortal() {
    const signForm = document.getElementById("portal-sign-form");
    if (!signForm) return;
    signForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const token = signForm.getAttribute("data-portal-token");
      const signerName = signForm.querySelector('[name="signer_name"]').value.trim();
      const agreeBox = signForm.querySelector('[name="agree_terms"]');
      if (agreeBox && !agreeBox.checked) {
        showToast("يرجى تأكيد الموافقة على نطاق العمل وشروط الدفع أولاً.", true);
        return;
      }
      const btn = signForm.querySelector('button[type="submit"]');
      btn.disabled = true;
      try {
        const res = await apiRequest(`/api/portal/${token}/sign`, "POST", { signer_name: signerName });
        showToast(res.message || "تم التوقيع والاعتماد بنجاح!");
        setTimeout(() => window.location.reload(), 650);
      } catch (err) {
        showToast(err.message, true);
        btn.disabled = false;
      }
    });
  }

  // 5) Scope & Contract Guard Interactive Analyzer
  function initScopeGuard() {
    const form = document.getElementById("scope-guard-form");
    const textarea = document.getElementById("contract-text");
    const resultBox = document.getElementById("guard-results");
    if (!form || !textarea || !resultBox) return;

    document.querySelectorAll(".sample-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        textarea.value = btn.getAttribute("data-sample-text") || "";
        textarea.focus();
      });
    });

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = form.querySelector('button[type="submit"]');
      const oldText = btn.textContent;
      btn.disabled = true;
      btn.textContent = "جاري الفحص القانوني...";

      try {
        const res = await apiRequest("/api/scope-guard/analyze", "POST", { text: textarea.value });
        renderGuardResults(res, resultBox);
        showToast("اكتمل فحص العقد!");
      } catch (err) {
        showToast(err.message, true);
      } finally {
        btn.disabled = false;
        btn.textContent = oldText;
      }
    });
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&")
      .replace(/</g, "<")
      .replace(/>/g, ">")
      .replace(/"/g, """);
  }

  function renderGuardResults(res, container) {
    const color =
      res.risk_level === "low" ? "#22c55e" : res.risk_level === "medium" ? "#f59e0b" : "#ef4444";

    const flagsHtml = res.flags.length
      ? res.flags
          .map(
            (f) => `
        <div class="flag-item flag-${escapeHtml(f.severity)}">
          <div style="display:flex;justify-content:space-between;gap:0.5rem;flex-wrap:wrap;align-items:center">
            <strong>${escapeHtml(f.title)}</strong>
            <span class="badge ${f.severity === "critical" ? "badge-danger" : "badge-warning"}">خصم -${f.penalty} نقطة</span>
          </div>
          <p style="margin:0.45rem 0 0;color:var(--text-muted);font-size:0.92rem">${escapeHtml(f.explanation)}</p>
          <div class="clause-box">
            <strong>البند البديل المقترح:</strong><br/>
            ${escapeHtml(f.suggested_clause)}
          </div>
        </div>`
          )
          .join("")
      : `<div class="card" style="border-color:rgba(34,197,94,0.4)"><strong style="color:#86efac">ممتاز! لم يتم رصد ثغرات حرجة في النص المدخل.</strong></div>`;

    const protectionsHtml = res.protections_found.length
      ? `<ul class="feature-list">${res.protections_found.map((p) => `<li>${escapeHtml(p)}</li>`).join("")}</ul>`
      : `<p style="color:var(--text-muted);font-size:0.9rem">لم يتم رصد بنود حماية صريحة بعد.</p>`;

    container.style.display = "block";
    container.innerHTML = `
      <div class="card" style="margin-bottom:1.25rem">
        <div style="display:flex;gap:1.5rem;align-items:center;flex-wrap:wrap">
          <div class="score-circle" style="border-color:${color};color:${color}">${res.safety_score}/100</div>
          <div style="flex:1;min-width:240px">
            <span class="badge" style="border-color:${color};color:${color}">${escapeHtml(res.risk_label)}</span>
            <h3 style="margin:0.55rem 0 0.3rem">ملخص التقييم: ${res.flags_count} ثغرات مرصودة (${res.word_count} كلمة)</h3>
            <p style="margin:0;color:var(--text-muted);font-size:0.92rem">اللغة المكتشفة: ${res.language === "ar" ? "العربية" : "الإنجليزية"} — أضف الملحق المقترح أدناه قبل إرسال العقد أو التوقيع عليه.</p>
          </div>
        </div>
      </div>

      <div class="grid-2" style="align-items:start">
        <div>
          <h3 style="margin-top:0">الثغرات والمخاطر المرصودة</h3>
          ${flagsHtml}
        </div>
        <div>
          <div class="card" style="margin-bottom:1.2rem">
            <h3 style="margin-top:0">نقاط القوة الموجودة في العقد</h3>
            ${protectionsHtml}
          </div>
          <div class="card">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;margin-bottom:0.75rem">
              <h3 style="margin:0">ملحق الحماية الجاهز للنسخ</h3>
              <button type="button" class="btn btn-primary btn-sm" id="copy-addendum-btn">نسخ الملحق</button>
            </div>
            <pre id="addendum-output" style="white-space:pre-wrap;font-family:inherit;background:#070b14;padding:1rem;border-radius:10px;border:1px solid var(--border);margin:0;font-size:0.9rem;line-height:1.7">${escapeHtml(res.ready_addendum)}</pre>
          </div>
        </div>
      </div>
    `;

    const copyBtn = document.getElementById("copy-addendum-btn");
    if (copyBtn) {
      copyBtn.addEventListener("click", () => copyText(res.ready_addendum, "تم نسخ ملحق الحماية التعاقدي!"));
    }
    container.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initRoiCalculator();
    initLeadForm();
    initDashboard();
    initPortal();
    initScopeGuard();
  });

  window.ClientDock = { showToast, copyText };
})();
