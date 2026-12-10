![SAAI — تعلم الذكاء الاصطناعي بالتطبيق](https://i.imgur.com/YHRhgqv.png)

[English](README.md) | **العربية**

<!-- source-commit: 7897694 -->

<div dir="rtl">

# الخادم: مرجع لتنفيذك

**السابق:** [البيانات](../data/README.ar.md) · **نظرة عامة:** [الدليل الرئيسي](../README.ar.md) · **التالي:** [الواجهة الأمامية](../frontend/README.ar.md)

هذه الصفحة هي مرجع الخادم (backend): هيكل ملفاته، وإعداداته، وصيغة API، والتاريخ. لمعرفة ترتيب البناء، راجع [الدليل](../GUIDE.ar.md).

## هيكل الملفات

```text
backend/
  app/
    main.py, routes.py, schemas.py, infrastructure/   supplied: HTTP wiring, API format, errors, tracing
    clock.py                  supplied: the fixed date
    models.py                 supplied: the record types the blocks pass to each other
    data/extraction.py        you: one announcement -> facts
    data/grouping.py          you: announcements -> opportunities
    data/prepare.py           you: raw file -> your store (python -m app.data.prepare)
    repository.py             you: load the store, answer lookups
    rules/availability.py     the worked example, finished
    rules/constraints.py      you: does it fit the request and the profile?
    understanding/request_reading.py   you: the model reads the Arabic request
    search/retrieval.py       you: rank by topic
    llm/client.py             you: call the model safely
    tools.py                  you: the actions code or an agent may take
    validation.py             you: reject what the data does not support
    workflow.py               you: the design layer
    agents/                   you: optional, any number of files
  checks/                     supplied: one check file per block, and a clock check
  evals/                      supplied: run_eval.py, dev_cases.jsonl (24 cases), graders.py (two graders)
  DESIGN.md                   you: one page on your design
  requirements.txt            runtime libraries; the Dockerfile installs this file
  requirements-dev.txt        adds pytest and the tracing SDK that the checks and the eval use
  requirements-observability.txt   Phoenix, for Day 4
```

تبدأ كل دالة تكتبها بمواصفة في docstring وسطر `raise NotImplementedError`. يحوّل الخادم ذلك إلى رد «غير متاحة بعد» بدل أن ينهار.

## شغّل الخادم

استخدم Python 3.11 أو أحدث، من `fursah-starter/backend/`:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cp .env.example .env
python -m uvicorn app.main:app --reload --port 8000
```

على Windows، استخدم `py -3.12 -m venv .venv` و`.venv\Scripts\Activate.ps1` و`Copy-Item .env.example .env`. انسخ القالب فقط إذا لم يكن `.env` موجودًا. افتح وثائق API على <http://localhost:8000/docs>.

## ما يحدث قبل أن تنفّذ أي شيء

| نقطة النهاية (endpoint) | حالة المشروع الأولي |
|---|---|
| `GET /health` | 200: العملية تعمل. |
| `GET /ready` | 503: التخزين والتطبيق لديك غير جاهزين بعد. |
| `POST /api/v1/discover` مع طلب صالح | 503 مع `FURSAH_NOT_IMPLEMENTED`. |
| `GET /api/v1/opportunities/{id}` | 503 مع `FURSAH_NOT_IMPLEMENTED`. |
| طلب اكتشاف غير صالح | 422 مع `FURSAH_REQUEST_VALIDATION_ERROR`. |

هذه الأخطاء مقصودة إلى أن تكتب الوحدات. لا تملأ نقطة نهاية غير مكتملة بتوصية ناجحة مزيفة.

## الإعدادات

يقرأ الخادم الملف `backend/.env`، أو البيئة. انسخ `.env.example` إلى `.env`. لا تودِع `.env` في git أبدًا.

| الإعداد | الافتراضي | وظيفته |
|---|---|---|
| `OPENROUTER_API_KEY` | فارغ | مفتاحك الذي تلقيته من المعسكر. للخادم فقط: لا يوضع أبدًا في الواجهة الأمامية ولا في سجلات المصادر ولا في السجلات (logs). |
| `FURSAH_MODEL` | فارغ | معرّف نموذج OpenRouter الذي تستدعيه شيفرتك (`settings.model`). |
| `FURSAH_MODEL_TIMEOUT_SECONDS` | `20` | عدد الثواني المسموح لانتظار استدعاء واحد للنموذج. |
| `FURSAH_WORKFLOW_TIMEOUT_SECONDS` | `90` | عدد الثواني المسموح بها لبحث واحد كامل. |
| `FURSAH_DATA_DIR` | `data` | مجلد البيانات، نسبةً إلى `fursah-starter/`. |
| `FURSAH_ALLOWED_ORIGINS` | الواجهة الأمامية المحلية | عناوين المتصفح (origins) المسموح لها باستدعاء API، مفصولة بفواصل. على Render، اضبطه على عنوان واجهتك الأمامية. |
| `FURSAH_TRACE_JSONL_PATH` | فارغ | اكتب سجل خطوات الخادم أيضًا في هذا الملف. |
| `FURSAH_PHOENIX_ENABLED` | `false` | اليوم 4: أرسل الآثار (traces) إلى Phoenix. |
| `FURSAH_PHOENIX_INSTRUMENT` | `none` | اليوم 4: أي مكتبة تُجهَّز للتتبّع: `auto` أو `langchain` أو `pydantic_ai` أو `openai` أو `none`. |
| `FURSAH_PHOENIX_ENDPOINT` | `http://localhost:6006/v1/traces` | اليوم 4: العنوان الذي يستقبل Phoenix عليه الآثار. |

أعد تشغيل الخادم بعد تغيير أي إعداد.

## التاريخ ثابت

«اليوم» هو **18 أكتوبر 2026، الساعة 12:00 بتوقيت الرياض**. يُضبط في `app/clock.py` باسم `CLASSROOM_NOW`، وهو ليس إعدادًا. يمرّره الخادم إلى شيفرتك في كل طلب باسم `deps.now`، وحالات التقييم مصنَّفة بالنسبة إلى هذه اللحظة.

لا تقرأ ساعة الحاسوب أبدًا (`datetime.now` أو `date.today` أو `time.time`). يفشل `checks/test_clock.py` إذا فعل أي ملف من ملفاتك ذلك. استخدم `deps.now` نفسه في كل فحص داخل الطلب الواحد.

بحسب سياسة الصف، يُعدّ الموعد النهائي الذي له تاريخ فقط منقضيًا ابتداءً من اليوم التقويمي التالي بتوقيت الرياض. أما الموعد النهائي الذي له وقت فينقضي عند تلك اللحظة. تبقى الطوابع الزمنية في مجموعة البيانات كما هي.

## الجاهزية

يعيد `GET /ready` الرمز 200 فقط عندما تعيد كلتا الدالتين التاليتين `True`:
- الدالة `OpportunityRepository.is_ready()`: تحميل مخزنك ينجح؛
- الدالة `application_is_ready(deps)` في `workflow.py`: يستطيع تصميمك الإجابة.

وإلا أعاد 503 مع `checks` الفاشلة. لا تعِد `True` دائمًا بلا شرط. اجعل الاستدعاءين سريعين وخاليين من استدعاءات النموذج.

## صيغة API

يعرّف `app/schemas.py` نماذج الطلب والاستجابة التي تستخدمها الواجهة الأمامية. اقرأه إلى جانب `frontend/src/types.ts`. اترك الملفين دون تغيير.

**طلب الاكتشاف:** `POST /api/v1/discover`

```json
{"request_id":"example-1","query":"أبحث عن ورشة","profile":{"interests":[],"skills":null},"constraints":{}}
```

**معلومات ناقصة (HTTP 200):**

```json
{"request_id":"example-1","status":"needs_info","message":"هل لديك معرفة Python المطلوبة في الإعلان؟","recommendations":[],"missing_fields":["profile.skills"]}
```

**نتيجة (HTTP 200).** المحتوى للتوضيح فقط. أرسل كل حقل من نوع قائمة، حتى لو كان فارغًا (`"caveats":[]`): ترفض الواجهة الأمامية أي رد يُسقط أحدها.

```json
{"request_id":"example-1","status":"ok","message":"مثال لتنسيق الاستجابة فقط","recommendations":[{"opportunity_id":"EXAMPLE","title":"عنوان توضيحي","eligibility_status":"uncertain","reason":"نص توضيحي وليس قرار أهلية","caveats":[],"source_ids":["EXAMPLE-SOURCE"]}],"missing_fields":[]}
```

**لا توجد مطابقة (HTTP 200):**

```json
{"request_id":"example-1","status":"no_match","message":"لم نجد فرصة تدعم الأدلة مطابقتها لطلبك","recommendations":[],"missing_fields":[]}
```

تُستخدم `needs_info` عندما تنقص حقيقة يمكن أن تحسمها إجابة من المستخدم، أو عندما يتعارض نص البحث مع استمارة البحث. وهي ليست بديلًا عن فشل النموذج اللغوي، وليست لكل حقيقة مجهولة في إعلان.

**طلب التفاصيل:** `GET /api/v1/opportunities/EXAMPLE`، بلا جسم.

```json
{"opportunity_id":"EXAMPLE","title":"عنوان توضيحي","source_ids":["EXAMPLE-SOURCE"],"topics":[],"required_skills":null,"eligibility_requirements":{"mandatory":null,"preferred":null},"data_warnings":[]}
```

**الأخطاء.** للبحث الفاشل الحالة `status: "error"` والحقل `error_code`. وتستخدم الأخطاء الأخرى الصيغة العامة:

```json
{"request_id":"example-1","error_code":"FURSAH_NOT_IMPLEMENTED","message":"This service is not available yet. Please try again later.","details":[]}
```

يعيد المسار غير الموجود 404 مع `FURSAH_ROUTE_NOT_FOUND`، وتعيد الطريقة الخاطئة 405 مع `FURSAH_METHOD_NOT_ALLOWED`.

الرسائل في الردود مكتوبة للمستخدمين. أما سبب كل `error_code` وحلّه للمطوّر ففي [جدول الأخطاء في الدليل](../GUIDE.ar.md#رموز-الأخطاء). ارفع الأخطاء المحددة الأنواع (typed errors) من `app/infrastructure/errors.py` وسيبني الخادم الرد.

## معاني مهمة في العقد

- المهارات `null` تعني لم تُجَب؛ و`[]` تعني بوضوح لا شيء. لا تطلب حقولًا من الملف الشخصي لا تجمعها استمارة البحث.
- الأهلية ليست حالة التسجيل. الشروط الإلزامية والمفضّلة قوائم يجوز أن تكون `null`، وتضم عبارات يدعمها مصدر.
- المدة عدد صحيح موجب من الأيام، أو `null`. الجلسات ووقت اليوم حقائق منفصلة.
- طريقة المشاركة والحضور الفعلي حقيقتان منفصلتان. الحقائق المتعارضة تنتج عدم يقين.
- يحدّد الحقل `evidence_version`، اختياريًا، حقائق المصدر التي تقف خلف توصية أو رد تفاصيل. غيّره عندما تتغير الأدلة. تحتفظ الواجهة الأمامية بتأكيد أهلية سابق فقط عندما تتطابق معرّفات المصادر، ونسخة غير فارغة، والحقائق المعروضة جميعها.
- تحمل كل توصية وكل رد تفاصيل `source_ids`.

راجع [قيم عرض حالة التسجيل](../frontend/README.ar.md#قيم-عرض-حالة-التسجيل) عندما تربط حالاتك الداخلية. تاريخ فتح التسجيل الذي مضى وحده لا يثبت أن التسجيل مفتوح الآن.

## تحقّق من المعنى لا من البنية فقط

لا يثبت JSON الصالح أن النموذج فهم الطلب. إذا طلب المستخدم جدة وأسقطها النموذج، فقد يكون الرد سليم الصياغة وخاطئًا. تحقّق من القيود الصريحة قبل الترتيب، وأعِد `interpreted_filters` مقروءة، وراعِ النفي والبدائل.

تحقّق من أن كل معرّف مختار ينتمي إلى الفرص المرشّحة، وأن أدلته تنتمي إلى السجل نفسه، وأن النص المقتبس يطابق مصدره. بعد أي فشل، يجوز لك إعادة المحاولة ضمن حد ثابت. بعد ذلك ارفع خطأً مصنّفًا. لا تقبل إجابة غير مدعومة لمجرد تجنب خطأ.

قِس زمن الاسترجاع وزمن النموذج كلًا على حدة. قيّد كل إعادة محاولة، وقيّد البحث كله.

## استكشاف الأخطاء وإصلاحها

راجع [القسم 8 من الدليل](../GUIDE.ar.md#8-استكشاف-الأخطاء-وإصلاحها).

**التالي: [اربط الواجهة الأمامية](../frontend/README.ar.md).**

</div>
