# ClientDock — دليل النشر السحابي وتفعيل الدفع في 10 دقائق

عندما تصحو صباحاً، اتبع هذه الخطوات الأربع فقط ليصبح التطبيق منشوراً على الإنترنت وجاهزاً لاستقبال المدفوعات فوراً:

## الخطوة 1: التشغيل المحلي السريع للمعاينة (دقيقة واحدة)
افتح Termux ونفّذ:
~~~bash
cd ~/Desktop/work/CLIENTS/ClientDock
PORT=5050 python3 src/app.py
~~~
افتح المتصفح على `http://127.0.0.1:5050` لمعاينة صفحة الهبوط، لوحة التحكم `/dashboard`، فاحص العقود `/guard`، والبوابة الحية `/portal/demo-nova-saas`.

## الخطوة 2: الرفع إلى GitHub والنشر المجاني على Render (4 دقائق)
1. أنشئ مستودعاً جديداً على GitHub (مثال: `clientdock-saas`).
2. من داخل مجلد المشروع نفّذ:
~~~bash
git remote add origin https://github.com/YOUR_USERNAME/clientdock-saas.git
git push -u origin main
~~~
3. ادخل إلى [render.com](https://render.com) ← اضغط **New +** ← اختر **Blueprint** ← اربط المستودع.
4. سيقرأ Render ملف `render.yaml` تلقائياً ويبني التطبيق ويشغّله عبر `gunicorn` مع شهادة HTTPS مجانية ورابط عام.

> **ملاحظة مهمة لقاعدة البيانات في الإنتاج:** على خطة Render المجانية، القرص مؤقت عند إعادة التشغيل. فور وصول أول مشتركين مدفوعين، أضف **Render Persistent Disk** (مسار `/var/data`) واضبط متغير البيئة `CLIENTDOCK_DB_PATH=/var/data/clientdock.db` أو اربط قاعدة بيانات Postgres/Supabase لحفظ البيانات بشكل دائم 100%.

## الخطوة 3: تفعيل روابط الدفع (3 دقائق)
يدعم التطبيق روابط دفع مباشرة عبر متغيرات البيئة (بدون تعديل حرف واحد في الكود):
1. أنشئ رابطي دفع (Starter $29/mo و Agency $79/mo) عبر أحد المزوّدين:
   - **عالمياً:** LemonSqueezy أو Paddle أو Gumroad أو Stripe Payment Links.
   - **للعملاء في المنطقة العربية:** يمكنك ترك الزر موجّهاً إلى `#waitlist` وتأكيد الدفع عبر USDT / تحويل بنكي / شام كاش يدوياً لأول 20 عميلاً (Founders Deal $149).
2. في إعدادات Render ← **Environment Variables** ضع الروابط في:
   - `STRIPE_PAYMENT_LINK_STARTER`
   - `STRIPE_PAYMENT_LINK_AGENCY`
   - `AGENCY_NAME` (اسم وكالتك أو علامتك التجارية)

## الخطوة 4: إطلاق الحملة الأولى (دقيقتان)
افتح `deliverables/02_Marketing_Copy_and_Scripts.md`، استبدل `[YOUR_URL]` برابط Render الخاص بك، وابدأ بنشر أداة فحص العقود المجانية `/guard` على X وLinkedIn وReddit، ثم راسل أول 10 وكالات رقمية باستخدام القوالب الجاهزة.
