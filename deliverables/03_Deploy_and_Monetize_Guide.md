> **الحالة: منشور ويعمل حياً على Render!**
> **الرابط المباشر:** `https://clientdock-saas-383s.onrender.com`
> **معرّف الخدمة:** `srv-dcncnhvb9u1s73boubig`

# ClientDock — دليل النشر السحابي على Render وتفعيل الدفع

المستودع جاهز ومرفوع على GitHub: `https://github.com/malekhashem2009-stack/clientdock-saas`

## الخطوة 1: النشر الفوري على Render عبر Blueprint (دقيقتان)
1. افتح لوحة التحكم في [dashboard.render.com](https://dashboard.render.com).
2. اضغط **New +** ← اختر **Blueprint**.
3. اختر مستودع `malekhashem2009-stack/clientdock-saas` (من فرع `main`).
4. سيقرأ Render ملف `render.yaml` تلقائياً ويبني الخدمة `clientdock-saas` عبر `gunicorn` مع فحص صحة تلقائي `/api/health` وشهادة HTTPS مجانية.
5. اضغط **Apply** وانتظر نحو دقيقتين حتى تصبح الحالة **Live**.

## الخطوة 2: التحقق بعد الإقلاع
افتح الرابط الذي يمنحه Render (مثل `https://clientdock-saas.onrender.com`) وتأكد من عمل:
- `/` (صفحة الهبوط وحاسبة ROI)
- `/api/health` (يرجع `"status": "ok"`)
- `/dashboard` (لوحة التحكم)
- `/guard` (فاحص العقود المجاني)
- `/portal/demo-nova-saas` (البوابة التجريبية)

> **ملاحظة حول حفظ البيانات في الإنتاج:** على خطة Render المجانية يعاد ضبط القرص عند إعادة التشغيل. فور استقبال أول عملاء فعليين، أضف **Persistent Disk** (مثلاً `/var/data`) واضبط متغير البيئة `CLIENTDOCK_DB_PATH=/var/data/clientdock.db` لحفظ قاعدة بيانات SQLite بشكل دائم.

## الخطوة 3: تخصيص الهوية وروابط الدفع (من Environment Variables في Render)
بدون أي تعديل على الكود، حدّث المتغيرات التالية داخل إعدادات الخدمة في Render:
- `AGENCY_NAME`: اسم وكالتك أو علامتك التجارية.
- `STRIPE_PAYMENT_LINK_STARTER`: رابط دفع خطة Starter ($29/mo) من LemonSqueezy / Gumroad / Paddle / Stripe.
- `STRIPE_PAYMENT_LINK_AGENCY`: رابط دفع خطة Agency ($79/mo).
- (أو اتركهما `#waitlist` لتحصيل Founders Deal $149 يدوياً عبر التحويل المباشر لأول العملاء).

## الخطوة 4: التشغيل المحلي عند الحاجة للتطوير
~~~bash
cd ~/Desktop/work/CLIENTS/ClientDock
PORT=5050 python3 src/app.py
~~~
