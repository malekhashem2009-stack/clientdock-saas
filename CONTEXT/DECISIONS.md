# سجل القرارات التقنية (DECISIONS)
- **2026-12-25:** اختيار Flask + SQLite + Vanilla JS/CSS لعدم الحاجة لعمليات بناء ثقيلة على Termux aarch64، وضمان عمل المنتج 100% محلياً وسحابياً دون مفاتيح API خارجية مدفوعة.
- **2026-12-25:** دمج ميزة Client Portal + Contract Scope Guard في منتج واحد لرفع القيمة المدركة وتبرير سعر اشتراك B2B ($29–$79/mo).
- **2026-12-25:** تعذّر الوصول إلى `pypi.org` محلياً أثناء محاولة تثبيت `gunicorn`؛ تم الإبقاء على `gunicorn` داخل `requirements.txt` للنشر السحابي (Render) والاعتماد محلياً على `Flask` و`sqlite3` المدمجين لضمان التطوير والاختبار بدون انقطاع.
- **2026-12-25:** تعطّل أداة `node` محلياً في Termux بسبب نقص `libicui18n.so.79` لا يؤثر على تشغيل أو نشر ClientDock (تطبيق Python/Flask بالكامل)؛ تم اعتماد اختبارات Python الشاملة للتحقق من القوالب والأصول.
- **2026-12-25:** تحويل `get_connection` في `src/database.py` إلى `@contextmanager` مع `commit/rollback/close` لإغلاق اتصالات SQLite تلقائياً وإزالة كافة تحذيرات `ResourceWarning` في Python 3.14.
- **2026-12-25:** اعتماد `~~~` لبلوكات الكود داخل ملفات Markdown المولّدة عبر heredoc لتجنب تداخلها مع مستخرج بلوكات Bash في الجسر التلقائي.
- **2026-12-25:** ضبط Gunicorn على `--workers 1 --threads 4 --preload` وتفعيل SQLite `WAL` و`busy_timeout=5000` لمنع أقفال قاعدة البيانات وتقليل استهلاك الذاكرة على خطة Render المجانية.
- **2026-12-25:** إنشاء المستودع كـ Private (`malekhashem2009-stack/clientdock-saas`) لحماية كود المنتج وحزمة التسويق التجارية مع دعم كامل للنشر عبر Render Blueprint.
- **2026-12-25:** اعتماد `psycopg[binary]>=3.2.0` في `requirements.txt` (مع دعم احتياطي لـ `psycopg2`) وضبط `prepare_threshold=None` و`sslmode=require` لضمان التوافق التام مع Supabase Transaction Pooler (منفذ 6543) وSession Pooler وRender Postgres دون التأثير على SQLite المحلي.
