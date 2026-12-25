import re
from typing import Dict, List


SAMPLE_CONTRACTS = {
    "risky_ar": {
        "title": "عقد عربي مليء بالثغرات (مثال للاختبار)",
        "text": (
            "اتفاقية تصميم وبرمجة موقع إلكتروني كامل للعميل مع عمل تجريبي مجاني أولاً. "
            "يلتزم المنفذ بإجراء تعديلات غير محدودة حتى الرضا التام للعميل، وتنفيذ أي مهام إضافية حسب الحاجة دون تكلفة إضافية. "
            "يتم الدفع بالكامل بعد التسليم النهائي بـ 60 يوماً، وتنتقل الملكية الفكرية والكود المصدري فور بدء العمل."
        ),
    },
    "risky_en": {
        "title": "Risky Freelance Contract (English Sample)",
        "text": (
            "Contractor will build the full web platform and perform additional tasks as needed until client is 100% satisfied "
            "with unlimited revisions. Payment is Net 60 upon final completion only. "
            "All intellectual property and source code transfer immediately upon creation. Client may cancel at any time without penalty."
        ),
    },
    "safe_bilingual": {
        "title": "عقد محمي ومتوازن (مثال مرجعي)",
        "text": (
            "نطاق العمل: تصميم وتطوير 5 صفحات محددة وموثقة في جدول المراحل خلال 21 يوماً من استلام المواد. "
            "شروط الدفع: دفعة مقدمة 50% قبل البدء و50% عند التسليم خلال 7 أيام، مع إيقاف العمل في حال تأخر السداد أكثر من 7 أيام. "
            "التعديلات: يشمل العرض جولتي تعديل فقط لكل مرحلة وأي تعديل إضافي يُسعّر بسعر الساعة. "
            "الملكية الفكرية: تنتقل الملكية الفكرية والكود المصدري للعميل فقط بعد السداد الكامل لجميع المستحقات. "
            "في حال إلغاء المشروع يتم احتساب رسوم إلغاء تغطي كافة المراحل المنجزة بنسبة لا تقل عن 25% من المتبقي."
        ),
    },
}


def detect_language(text: str) -> str:
    arabic_chars = len(re.findall(r"[\u0600-\u06FF]", text))
    latin_chars = len(re.findall(r"[A-Za-z]", text))
    return "ar" if arabic_chars >= latin_chars else "en"


def _has_any(text: str, patterns: List[str]) -> bool:
    return any(re.search(pat, text, flags=re.IGNORECASE) for pat in patterns)


def analyze_contract(raw_text: str) -> Dict:
    text = (raw_text or "").strip()
    if not text:
        raise ValueError("يرجى إدخال نص العقد أو عرض السعر للتحليل.")

    lang = detect_language(text)
    words = re.findall(r"\S+", text)
    word_count = len(words)

    flags: List[Dict] = []
    protections: List[str] = []
    score = 100

    # 1) Unlimited or Unbounded Revisions
    unlimited_rev_pats = [
        r"unlimited\s+revisions?",
        r"as\s+many\s+revisions?",
        r"until\s+(?:the\s+)?client\s+is\s+(?:100%\s+)?satisfied",
        r"تعديلات\s*(?:غير\s*محدود|مفتوح|لانهائ)",
        r"حتى\s*(?:الرضا|يرضى)\s*(?:التام|الكامل)?",
        r"تعديل\s*بلا\s*حد",
    ]
    bounded_rev_pats = [
        r"\b(?:1|2|3|one|two|three)\s+(?:rounds?\s+of\s+)?revisions?\b",
        r"revision\s+limit",
        r"(?:جول(?:ة|تين|ات)|مرتين|ثلاث\s*مرات|\d+)\s*(?:من\s*)?(?:ال)?تعديل",
        r"تعديل(?:ات)?\s*محدد",
        r"حد\s*أقصى\s*للتعديل",
    ]
    if _has_any(text, unlimited_rev_pats):
        score -= 22
        flags.append({
            "id": "unlimited_revisions",
            "severity": "critical",
            "penalty": 22,
            "title": "بند التعديلات غير المحدودة (Scope Creep Trap)",
            "explanation": "التعهد بتعديلات مفتوحة أو «حتى الرضا التام» يسمح بتمديد المشروع لأشهر دون أجر إضافي.",
            "suggested_clause": (
                "يشمل المشروع جولتي تعديل (2 Revision Rounds) لكل مرحلة ضمن النطاق المتفق عليه؛ "
                "وتُسعّر أي تعديلات إضافية أو تغييرات خارج النطاق بشكل مستقل بموافقة خطية مسبقة."
                if lang == "ar"
                else "This agreement includes up to two (2) revision rounds per milestone within the agreed scope. "
                "Additional revisions or out-of-scope changes will be billed separately upon written approval."
            ),
        })
    elif not _has_any(text, bounded_rev_pats):
        score -= 10
        flags.append({
            "id": "missing_revision_cap",
            "severity": "medium",
            "penalty": 10,
            "title": "غياب سقف واضح لعدد جولات التعديل",
            "explanation": "النص لا يحدد عدد جولات التعديل المشمولة في السعر، ما يفتح باباً للخلاف لاحقاً.",
            "suggested_clause": (
                "يتضمن السعر جولتي تعديل مجانيتين كحد أقصى لكل تسليم، وأي جولات إضافية تُحسب كعمل إضافي."
                if lang == "ar"
                else "Up to two (2) rounds of revisions are included per deliverable; extra rounds are billed at the standard hourly rate."
            ),
        })
    else:
        protections.append("تحديد سقف واضح لعدد جولات التعديل المشمولة.")

    # 2) No Upfront Deposit / Pay Only Upon Final Completion
    pay_at_end_pats = [
        r"payment\s+(?:is\s+)?(?:only\s+)?(?:upon|after)\s+(?:final\s+)?completion",
        r"paid\s+in\s+full\s+(?:only\s+)?after\s+delivery",
        r"الدفع\s*(?:بالكامل|كامل[اً]?)\s*(?:فقط\s*)?بعد\s*التسليم",
        r"لا\s*يوجد\s*(?:عربون|دفعة\s*مقدمة)",
    ]
    deposit_pats = [
        r"(?:30|40|50)%\s*(?:upfront|deposit|retainer)",
        r"upfront\s+(?:deposit|payment)",
        r"دفعة\s*مقدمة",
        r"عربون",
        r"قبل\s*(?:البدء|بدء\s*العمل)",
    ]
    if _has_any(text, pay_at_end_pats):
        score -= 20
        flags.append({
            "id": "no_deposit",
            "severity": "critical",
            "penalty": 20,
            "title": "الدفع بالكامل بعد التسليم بدون دفعة مقدمة",
            "explanation": "تحمّل كامل تكلفة ووقت التنفيذ قبل تحصيل أي دفعة يعرّضك لمخاطر عالية في حال اختفاء العميل أو مماطلته.",
            "suggested_clause": (
                "يبدأ التنفيذ فور استلام دفعة مقدمة غير مستردة بنسبة 50% من إجمالي قيمة المشروع، وتُستحق الدفعة المتبقية (50%) قبل تسليم الملفات النهائية."
                if lang == "ar"
                else "Work commences upon receipt of a non-refundable 50% upfront deposit. The remaining 50% balance is due prior to final file handoff."
            ),
        })
    elif not _has_any(text, deposit_pats):
        score -= 12
        flags.append({
            "id": "missing_deposit_clause",
            "severity": "high",
            "penalty": 12,
            "title": "عدم النص على دفعة مقدمة قبل بدء العمل",
            "explanation": "لم يذكر النص نسبة الدفعة المقدمة أو شروط بدء التنفيذ المالي.",
            "suggested_clause": (
                "يلتزم العميل بسداد دفعة مقدمة بنسبة 50% لتأكيد حجز الجدول الزمني وبدء العمل."
                if lang == "ar"
                else "Client agrees to pay a 50% upfront deposit to reserve the schedule and initiate project work."
            ),
        })
    else:
        protections.append("وجود دفعة مقدمة / عربون قبل بدء التنفيذ.")

    # 3) Intellectual Property Transfer Before Full Payment
    early_ip_pats = [
        r"(?:ip|intellectual\s+property|source\s+code|rights).{0,50}(?:immediately|upon\s+creation|from\s+day\s+one)",
        r"(?:تنتقل|نقل)\s*(?:الملكية\s*الفكرية|الكود\s*المصدري|الحقوق).{0,40}(?:فور\s*بدء|مباشرة|قبل\s*الدفع)",
    ]
    safe_ip_pats = [
        r"(?:ip|intellectual\s+property|ownership|source\s+code).{0,60}(?:upon\s+full\s+payment|after\s+full\s+payment|paid\s+in\s+full)",
        r"(?:الملكية\s*الفكرية|الكود\s*المصدري|الحقوق).{0,50}(?:بعد\s*السداد\s*الكامل|بعد\s*دفع\s*كامل|عند\s*السداد\s*النهائي)",
    ]
    if _has_any(text, early_ip_pats):
        score -= 18
        flags.append({
            "id": "early_ip_transfer",
            "severity": "critical",
            "penalty": 18,
            "title": "نقل الملكية الفكرية والكود قبل السداد الكامل",
            "explanation": "تنازلك عن الحقوق فور الإنشاء يجردك من أهم وسيلة قانونية لضمان تحصيل مستحقاتك.",
            "suggested_clause": (
                "تبقى كافة حقوق الملكية الفكرية والملفات المصدرية مملوكة للجهة المنفّذة، ولا تنتقل للعميل إلا بعد السداد الكامل لجميع الفواتير المستحقة."
                if lang == "ar"
                else "All intellectual property and source files remain the property of the Provider until 100% of invoiced fees are paid in full."
            ),
        })
    elif not _has_any(text, safe_ip_pats):
        score -= 8
        flags.append({
            "id": "missing_ip_protection",
            "severity": "medium",
            "penalty": 8,
            "title": "غياب شرط ربط نقل الملكية الفكرية بالسداد الكامل",
            "explanation": "ينبغي النص صراحةً على أن الملكية الفكرية لا تنتقل إلا بعد استيفاء كامل قيمة العقد.",
            "suggested_clause": (
                "تنتقل حقوق الاستخدام والملكية الفكرية للمخرجات النهائية إلى العميل حصراً بعد إتمام السداد الكامل."
                if lang == "ar"
                else "Ownership and usage rights to final deliverables transfer exclusively upon receipt of full payment."
            ),
        })
    else:
        protections.append("ربط انتقال الملكية الفكرية بالسداد الكامل للمستحقات.")

    # 4) Late Payment Terms (Net 45/60/90) or Missing Late Fee
    long_net_pats = [
        r"\bnet\s*(?:45|60|90|120)\b",
        r"(?:45|60|90)\s*(?:days?|يوما?ً?)\s*(?:after|بعد)",
        r"بعد\s*(?:التسليم\s*(?:النهائي\s*)?)?بـ?\s*(?:45|60|90)",
    ]
    late_protection_pats = [
        r"late\s+fee",
        r"pause\s+work",
        r"within\s+(?:7|14|15)\s+days",
        r"غرامة\s*تأخير",
        r"إيقاف\s*العمل",
        r"خلال\s*(?:3|5|7|14)\s*أيام",
    ]
    if _has_any(text, long_net_pats):
        score -= 14
        flags.append({
            "id": "late_payment_terms",
            "severity": "high",
            "penalty": 14,
            "title": "فترة سداد طويلة جداً (Net 45/60/90)",
            "explanation": "الانتظار 45 إلى 90 يوماً لتحصيل الفاتورة يخنق التدفق النقدي للوكالات والفريلانسرز.",
            "suggested_clause": (
                "تُستحق الفواتير خلال 7 أيام عمل من تاريخ الإصدار، ويحق للجهة المنفّذة إيقاف العمل مؤقتاً عند تجاوز التأخير 7 أيام مع رسوم تأخير 1.5% شهرياً."
                if lang == "ar"
                else "Invoices are due within 7 business days (Net 7). Work may be paused on accounts overdue by more than 7 days, subject to a 1.5% monthly late fee."
            ),
        })
    elif not _has_any(text, late_protection_pats):
        score -= 6
        flags.append({
            "id": "missing_late_payment_guard",
            "severity": "low",
            "penalty": 6,
            "title": "غياب بند حماية عند تأخر سداد الفواتير",
            "explanation": "وجود مهلة سداد واضحة (Net 7) وحق إيقاف العمل يمنع تراكم المستحقات المعلقة.",
            "suggested_clause": (
                "تُستحق كل دفعة خلال 7 أيام من إصدار الفاتورة، ويُعلّق التنفيذ تلقائياً عند تأخر السداد."
                if lang == "ar"
                else "All invoices are payable within 7 days; work automatically pauses if any invoice remains overdue."
            ),
        })
    else:
        protections.append("تحديد مهلة سداد قصيرة أو آلية إيقاف عمل عند التأخر.")

    # 5) Cancellation Without Kill Fee
    free_cancel_pats = [
        r"cancel\s+at\s+any\s+time\s+without\s+(?:penalty|fee|notice)",
        r"terminate\s+without\s+compensation",
        r"إلغاء\s*(?:في\s*أي\s*وقت|العقد)\s*(?:دون|بدون)\s*(?:تعويض|غرامة|رسوم)",
    ]
    kill_fee_pats = [
        r"kill\s+fee",
        r"cancellation\s+fee",
        r"non-refundable",
        r"رسوم\s*إلغاء",
        r"تعويض\s*(?:عن\s*)?(?:المراحل\s*)?المنجز",
        r"غير\s*مسترد",
    ]
    if _has_any(text, free_cancel_pats):
        score -= 15
        flags.append({
            "id": "unprotected_cancellation",
            "severity": "high",
            "penalty": 15,
            "title": "حق الإلغاء الفوري دون تعويض أو رسوم إلغاء",
            "explanation": "السماح بالإلغاء في أي وقت دون مقابل يعني ضياع الوقت المحجوز والعمل المنجز بلا تعويض.",
            "suggested_clause": (
                "في حال رغبة العميل بإنهاء المشروع قبل اكتماله، يُستحق كامل أجر المراحل المنجزة إضافةً إلى رسوم إلغاء (Kill Fee) بنسبة 25% من قيمة المتبقي."
                if lang == "ar"
                else "If the Client cancels prior to completion, all completed work is payable in full plus a 25% kill fee on the remaining balance."
            ),
        })
    elif not _has_any(text, kill_fee_pats):
        score -= 8
        flags.append({
            "id": "no_kill_fee",
            "severity": "medium",
            "penalty": 8,
            "title": "غياب بند رسوم الإلغاء (Kill Fee)",
            "explanation": "لا يوجد بند ينظم التعويض المالي في حال توقف العميل عن المشروع في منتصف الطريق.",
            "suggested_clause": (
                "في حال الإلغاء المبكر، يلتزم العميل بسداد قيمة العمل المنجز حتى تاريخ الإشعار مع احتفاظ المنفّذ بالدفعة المقدمة."
                if lang == "ar"
                else "In the event of early cancellation, the upfront deposit is non-refundable and all work completed to date will be invoiced."
            ),
        })
    else:
        protections.append("وجود حماية مالية عند الإلغاء المبكر (Kill Fee / دفعة غير مستردة).")

    # 6) Vague / Open-Ended Scope
    vague_scope_pats = [
        r"additional\s+tasks\s+as\s+(?:needed|requested)",
        r"other\s+duties\s+as\s+assigned",
        r"\betc\.?\b",
        r"أي\s*مهام\s*إضافية",
        r"حسب\s*الحاجة\s*(?:دون|بدون)\s*تكلفة",
        r"وغيرها\s*من\s*المهام",
    ]
    if _has_any(text, vague_scope_pats) or word_count < 25:
        penalty = 14 if _has_any(text, vague_scope_pats) else 8
        score -= penalty
        flags.append({
            "id": "vague_scope",
            "severity": "high" if penalty >= 14 else "medium",
            "penalty": penalty,
            "title": "نطاق عمل فضفاض أو غير محدد المخرجات",
            "explanation": "عبارات مثل «أي مهام إضافية حسب الحاجة» أو قِصر التوصيف تفتح الباب لتمدد العمل خارج التسعيرة.",
            "suggested_clause": (
                "يقتصر العمل حصراً على المخرجات المرقّمة في جدول المراحل المرفق؛ وأي طلب خارج هذا الجدول يُعامل كطلب تغيير (Change Order) بتسعيرة وموعد منفصلين."
                if lang == "ar"
                else "Deliverables are strictly limited to the itemized milestones listed in this proposal. Any additional requests require a separate written Change Order."
            ),
        })
    else:
        protections.append("خلو النص من عبارات النطاق المفتوح الفضفاضة.")

    # 7) Missing Timeline / Client Feedback Window
    timeline_pats = [
        r"\b\d+\s*(?:days?|weeks?|months?)\b",
        r"timeline|deadline|milestone|schedule",
        r"خلال\s*\d+\s*(?:يوم|يوماً|أيام|أسبوع|أسابيع|شهر)",
        r"جدول\s*(?:زمني|المراحل)",
        r"موعد\s*التسليم",
    ]
    if not _has_any(text, timeline_pats):
        score -= 8
        flags.append({
            "id": "missing_timeline",
            "severity": "medium",
            "penalty": 8,
            "title": "غياب الجدول الزمني ومهلة ردود العميل",
            "explanation": "عدم ربط التسليم بجدول زمني وبسرعة رد العميل قد يجعلك مسؤولاً عن تأخيرات سببها العميل نفسه.",
            "suggested_clause": (
                "يُحدَّد الجدول الزمني بناءً على استلام المواد وملاحظات العميل خلال 48 ساعة لكل مرحلة، وأي تأخير من طرف العميل يُرحِّل موعد التسليم النهائي تلقائياً."
                if lang == "ar"
                else "Project timelines depend on Client feedback and assets being provided within 48 hours per stage; client delays shift the final delivery date accordingly."
            ),
        })
    else:
        protections.append("تضمين إطار زمني أو جدول مراحل واضح.")

    # 8) Unpaid Spec Work / Contingent Payment
    spec_pats = [
        r"free\s+(?:sample|test|trial\s+work|spec\s+work)",
        r"pay\s+(?:only\s+)?if\s+(?:satisfied|it\s+sells|profitable)",
        r"commission\s+only",
        r"عمل\s*تجريبي\s*مجاني",
        r"عينة\s*مجانية",
        r"الدفع\s*(?:فقط\s*)?إذا\s*(?:نجح|حقق\s*مبيعات|أعجبنا)",
    ]
    if _has_any(text, spec_pats):
        score -= 16
        flags.append({
            "id": "unpaid_spec_work",
            "severity": "critical",
            "penalty": 16,
            "title": "اشتراط عمل تجريبي مجاني أو دفع مشروط بالنتائج",
            "explanation": "العمل التجريبي غير المدفوع أو ربط الأجر بنتائج سوقية خارج سيطرتك ينقل كامل المخاطرة التجارية إليك.",
            "suggested_clause": (
                "يمكن تنفيذ مرحلة تجريبية مصغّرة مدفوعة (Paid Discovery Sprint) بسعر رمزي يُخصم من قيمة المشروع الكامل عند التعميد."
                if lang == "ar"
                else "In lieu of unpaid spec work, both parties agree to a small Paid Discovery Sprint whose fee will be credited toward the full project upon approval."
            ),
        })

    score = max(0, min(100, score))
    if score >= 80:
        risk_level = "low"
        risk_label = "آمن نسبياً — جاهز للتوقيع"
    elif score >= 50:
        risk_level = "medium"
        risk_label = "مخاطرة متوسطة — يُنصح بإضافة بنود الحماية"
    else:
        risk_level = "high"
        risk_label = "مخاطرة عالية — لا توقّع قبل التعديل"

    addendum_header = (
        "ملحق حماية نطاق العمل والدفعات (مُقترح إضافته للعقد):"
        if lang == "ar"
        else "Recommended Scope & Payment Protection Addendum:"
    )
    if flags:
        addendum_lines = [addendum_header] + [
            f"{idx}. {f['suggested_clause']}" for idx, f in enumerate(flags, start=1)
        ]
        ready_addendum = "\n".join(addendum_lines)
    else:
        ready_addendum = (
            "العقد يغطي بنود الحماية الأساسية بشكل ممتاز ولا توجد ثغرات حرجة ظاهرة."
            if lang == "ar"
            else "This contract covers core freelancer/agency protections with no critical red flags detected."
        )

    return {
        "safety_score": score,
        "risk_level": risk_level,
        "risk_label": risk_label,
        "language": lang,
        "word_count": word_count,
        "flags_count": len(flags),
        "flags": flags,
        "protections_found": protections,
        "ready_addendum": ready_addendum,
    }


if __name__ == "__main__":
    for key, sample in SAMPLE_CONTRACTS.items():
        res = analyze_contract(sample["text"])
        print(f"[{key}] score={res['safety_score']} risk={res['risk_level']} flags={res['flags_count']} lang={res['language']}")
