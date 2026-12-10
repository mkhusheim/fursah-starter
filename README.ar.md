![SAAI — تعلم الذكاء الاصطناعي بالتطبيق](https://i.imgur.com/YHRhgqv.png)

[English](README.md) | **العربية**

<!-- source-commit: 7897694 -->

<div dir="rtl">

# فرصة (FURSAH)

تبحث «فرصة» عن الفرص التي تناسب الشخص: دورات وورش عمل وتدريب عملي وتطوع وفعاليات. يصف المستخدم ما يريده بالعربية، فيعرض التطبيق حتى ثلاثة إعلانات مطابقة، ويشرح لماذا يناسبه كل إعلان، ويربط كل ادعاء بمصدره.

أنت تبني الخادم (backend) الذي يقوم بذلك. نقدّم لك البيانات، وواجهة أمامية (frontend) جاهزة، والربط بينهما، وفحصًا لكل وحدة بناء (block). في اليوم الخامس تنشر تطبيقك على Render.

**اقرأ هذه الصفحة كاملة قبل أن تبدأ.** ثم اتبع [الدليل](GUIDE.ar.md).

## التاريخ ثابت

«اليوم» في هذا المشروع هو **18 أكتوبر 2026، الساعة 12:00 بتوقيت الرياض**. يُضبط في `backend/app/clock.py`، وهو ليس إعدادًا.

- يُحكم على كل موعد نهائي وتاريخ بداية وقاعدة تسجيل بالنسبة إلى هذا التاريخ.
- يمرّر الخادم هذا التاريخ إلى شيفرتك مع كل طلب باسم `deps.now`.
- لا تقرأ ساعة الحاسوب أبدًا (`datetime.now` أو `date.today` أو `time.time`). يفشل `checks/test_clock.py` إذا فعل أي ملف من ملفاتك ذلك.

## الجدول

| اليوم | ما تفعله |
|---|---|
| اليوم 2 | تستلم المشروع الأولي (starter). اقرأ هذه الصفحة والدليل. |
| اليوم 3 | افحص المشروع الأولي، وأكمل جزءًا واحدًا، وشغّله من البداية إلى النهاية. |
| اليوم 4 | قيّم خادمك: [day4/README.ar.md](day4/README.ar.md). |
| اليوم 5 | انشره على Render: [DEPLOY.ar.md](DEPLOY.ar.md). |

## ما تحصل عليه وما تبنيه

**نقدّم (لا تغيّره):**

| ما نقدّمه | أين |
|---|---|
| الإعلانات الخام، وعددها 1,000 | `data/raw/raw_opportunities.csv` |
| الواجهة الأمامية | `frontend/` |
| صيغة الطلب والاستجابة | `backend/app/schemas.py`, `frontend/src/types.ts` |
| ربط HTTP: الأخطاء ومعرّفات الطلبات وCORS و`/health` و`/ready` | `backend/app/main.py`, `routes.py`, `infrastructure/` |
| التاريخ الثابت وأنواع السجلات المشتركة | `backend/app/clock.py`, `models.py` |
| وحدة بناء واحدة مكتملة، وهي المثال المحلول | `backend/app/rules/availability.py` |
| فحص واحد لكل وحدة | `backend/checks/` |
| التقييم (eval): 24 حالة مع إجاباتها المتوقعة | `backend/evals/` |
| ملف Dockerfile | `Dockerfile` |

**تبني أنت.** كل وحدة بناء هي ملف واحد في أعلاه مواصفة مكتوبة، ولكل وحدة فحص. شغّل كل الأوامر من المجلد `backend/`.

| الوحدة | الملف | الدالة | الفحص |
|---|---|---|---|
| قراءة إعلان واحد واستخراج الحقائق منه | `app/data/extraction.py` | `extract_announcement` | `python -m pytest checks/test_extraction.py` |
| تجميع الإعلانات في فرص | `app/data/grouping.py` | `group_announcements` | `python -m pytest checks/test_grouping.py` |
| بناء مخزنك من الملف الخام | `app/data/prepare.py` | `prepare` | `python -m pytest checks/test_prepare.py` |
| تحميل المخزن والإجابة عن الاستعلامات | `app/repository.py` | `OpportunityRepository` | `python -m pytest checks/test_repository.py` |
| هل ما زال التسجيل ممكنًا؟ **المثال المحلول، مكتمل** | `app/rules/availability.py` | `availability` | `python -m pytest checks/test_availability.py` |
| هل تناسب الفرصة الطلب والملف الشخصي؟ | `app/rules/constraints.py` | `check_constraints` | `python -m pytest checks/test_constraints.py` |
| قراءة الطلب العربي بالنموذج | `app/understanding/request_reading.py` | `read_request` | `python -m pytest checks/test_request_reading.py` |
| الترتيب بحسب الموضوع | `app/search/retrieval.py` | `search` | `python -m pytest checks/test_retrieval.py` |
| استدعاء النموذج بأمان | `app/llm/client.py` | `ModelClient.complete` | `python -m pytest checks/test_llm_client.py` |
| الإجراءات التي يجوز للشيفرة أو للوكيل تنفيذها | `app/tools.py` | `search_opportunities`, `get_opportunity_details`, `check_deadline` | `python -m pytest checks/test_tools.py` |
| رفض كل ما لا تدعمه البيانات | `app/validation.py` | `validate_recommendations` | `python -m pytest checks/test_validation.py` |
| طبقة التصميم: اجمع الأجزاء معًا | `app/workflow.py` | `discover`, `application_is_ready` | `python -m pytest checks/test_workflow_contract.py`، ثم `python -m evals.run_eval` |
| صفحة واحدة عن تصميمك | `backend/DESIGN.md` | | |

إلى أن تكتب وحدة، ترفع دالتها الخطأ `NotImplementedError`. يحوّل الخادم ذلك إلى رد «غير متاحة بعد»، فلا ينهار أبدًا.

طبقة التصميم حرة. أنت تقرر ترتيب الوحدات، وتقرر هل تستخدم بلا وكيل أم وكيلًا واحدًا أم عدة وكلاء. راجع [القسم 4 من الدليل](GUIDE.ar.md#4-طبقة-التصميم).

القائمة الكاملة بالملفات التي تعدّلها وتلك التي لا تلمسها في [القسم 2 من الدليل](GUIDE.ar.md#2-ما-تعدله-وما-لا-تعدله).

## بداية سريعة

تحتاج إلى Python 3.11 أو أحدث، وNode.js 20 أو أحدث. وتحتاج إلى مفتاح OpenRouter الذي تلقيته من المعسكر، ومعرّف النموذج الذي أُعطيته.

**الطرفية 1، الخادم.** شغّل الأوامر من `fursah-starter/backend/`:

| macOS / Linux | Windows (PowerShell) |
|---|---|
| `python3 -m venv .venv` | `py -3.12 -m venv .venv` |
| `source .venv/bin/activate` | `.venv\Scripts\Activate.ps1` |
| `python -m pip install -r requirements-dev.txt` | `python -m pip install -r requirements-dev.txt` |
| `cp .env.example .env` | `Copy-Item .env.example .env` |

افتح `backend/.env`. ضع المفتاح بعد `OPENROUTER_API_KEY=` ومعرّف النموذج بعد `FURSAH_MODEL=`. لا تودِع هذا الملف في git أبدًا، ولا تضع المفتاح في الواجهة الأمامية أبدًا.

ثم شغّل الخادم:

```bash
python -m uvicorn app.main:app --reload --port 8000
```

يجب أن ترى `Uvicorn running on http://127.0.0.1:8000`.

**الطرفية 2، الواجهة الأمامية.** شغّل الأوامر من `fursah-starter/frontend/`:

| macOS / Linux | Windows (PowerShell) |
|---|---|
| `npm ci` | `npm ci` |
| `cp .env.example .env` | `Copy-Item .env.example .env` |
| `npm run dev` | `npm run dev` |

يجب أن ترى `Local: http://127.0.0.1:5173/`.

## تحقّق من أن كل شيء يعمل

1. افتح <http://localhost:8000/health>. يجب أن ترى:
   ```json
   {"status":"ok","service":"fursah-api"}
   ```
2. في طرفية ثالثة، داخل `fursah-starter/backend/` مع تفعيل البيئة الافتراضية، شغّل فحص الوحدة المكتملة:
   ```bash
   python -m pytest checks/test_availability.py
   ```
   ينجح هذا الفحص فور التثبيت. يكون السطر الأخير `N passed`. إذا لم ينجح، فاقرأ أول رسالة فشل، وراجع [استكشاف الأخطاء في الدليل](GUIDE.ar.md#8-استكشاف-الأخطاء-وإصلاحها).
3. افتح <http://127.0.0.1:5173>، وانقر على أول طلب مثال تحت مربع البحث، ثم اضغط **اكتشف الفرص**. ترى رسالة بالعربية تقول إن الخدمة غير متاحة بعد، مع المرجع `FURSAH_NOT_IMPLEMENTED`. هذا متوقع: تنفيذ البحث مهمتك.

## إلى أين تذهب بعد ذلك

| متى | اقرأ |
|---|---|
| أثناء البناء | [GUIDE.ar.md](GUIDE.ar.md): كيف تتكامل الوحدات، ومثال محلول، وترتيب مقترح، واستكشاف الأخطاء |
| عند تجهيز البيانات | [data/README.ar.md](data/README.ar.md) |
| صيغة API والإعدادات ورموز الأخطاء | [backend/README.ar.md](backend/README.ar.md), [frontend/README.ar.md](frontend/README.ar.md) |
| اليوم 4: قيّمه | [day4/README.ar.md](day4/README.ar.md) |
| اليوم 5: انشره | [DEPLOY.ar.md](DEPLOY.ar.md) |

## طلب المساعدة

اسأل في قناة الصف. انسخ هذا القالب واملأه:

```text
What I ran:        <the exact command or the request I sent>
What I expected:   <the output the guide shows>
What I got:        <the output or error, copied, not retyped>
Request ID:        <the request_id from the response, if there is one>
```

أغلب الأسئلة مجاب عنها في [استكشاف الأخطاء](GUIDE.ar.md#8-استكشاف-الأخطاء-وإصلاحها).

</div>
