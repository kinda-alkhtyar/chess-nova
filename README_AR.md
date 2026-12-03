# Chess Nova — المرحلة الثالثة (v0.3.0)

اسم المشروع الرسمي Chess Nova و[المواصفات](promt.txt) مرجعه الإلزامي. بقيت وظائف المرحلتين الأولى والثانية، وأضيف اللعب ضد الحاسوب والتحليل التعليمي.

## التشغيل

استخدم Python 3.12 أو 3.13، ثم setup.bat وrun.bat، وافتح http://127.0.0.1:5000/play/computer. أو نفّذ:

    python -m venv .venv
    .venv/Scripts/python -m pip install -r requirements-dev.txt
    Copy-Item .env.example .env
    .venv/Scripts/python -m flask --app run:app db upgrade
    .venv/Scripts/python run.py

يعمل محرك Nova التعليمي دون Stockfish أو إنترنت. يمكنك اختيار خمسة مستويات، واللعب بالأبيض أو الأسود أو لون عشوائي، وطلب تلميح، والتراجع، وإعادة المباراة، واستكمال مباراة محفوظة في جلسة المتصفح. بعد انتهاء المباراة يظهر تحليل للحركات مع تصنيف تقريبي للأخطاء، والحركة المقترحة، ومنحنى التقييم. تعمل المهام في الخلفية مع حدود للوقت والعُقد والتحقق من نسخة المباراة لمنع تطبيق نتيجة قديمة.

Stockfish اختياري وغير مضمّن. ثبّت النسخة الرسمية بصورة مستقلة واضبط STOCKFISH_PATH على مسار ملف التنفيذ أو أضفه إلى PATH. جُرّبت نسخة Stockfish 19 الرسمية محلياً؛ حُفظت فقط في ملفات فحص مستبعدة من Git.

اللعب المحلي في /play/local يحتفظ بقواعد Phase 02 والمؤقت وPGN/FEN والثيمات الأربعة. تعتمد مباريات الزائر على جلسة المتصفح؛ حذف الكوكي يمنع استعادتها من الواجهة. لم تبدأ الحسابات أو الأونلاين أو Phase 04.

## التحقق

    .venv/Scripts/python -m pytest -q
    .venv/Scripts/python -m pip check
    .venv/Scripts/python -m flask --app run:app db check
    .venv/Scripts/python scripts/chess_browser_check.py
    .venv/Scripts/python scripts/ai_browser_check.py

راجع [شرح البنية](docs/PHASE03_AI_AR.md) و[حالة المشروع](PROJECT_STATUS.md) و[التراخيص](THIRD_PARTY_LICENSES.md). لا تُرفع ملفات البيئة الفعلية وقواعد البيانات والبيئة الافتراضية واللقطات.
