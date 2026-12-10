[English](GUIDE.md) | **العربية**

<!-- source-commit: 7897694 -->

<div dir="rtl">

# دليل «فرصة»: ابنِ خادمك

**اقرأ الدليل كله مرة واحدة قبل أن تبدأ.** ثم اعمل عليه بالترتيب. لكل وحدة فحص: أمر يخبرك متى تعمل الوحدة. شغّل كل الأوامر من `fursah-starter/backend/` مع تفعيل بيئتك الافتراضية.

المحتويات:
1. [الهدف](#1-الهدف)
2. [ما تعدله وما لا تعدله](#2-ما-تعدله-وما-لا-تعدله)
3. [كيف تتكامل الوحدات ومثال محلول](#3-كيف-تتكامل-الوحدات-ومثال-محلول)
4. [طبقة التصميم](#4-طبقة-التصميم)
5. [الوحدات واحدة واحدة](#5-الوحدات-واحدة-واحدة)
6. [ترتيب مقترح](#6-ترتيب-مقترح)
7. [البيانات والتقييم والتتبع](#7-البيانات-والتقييم-والتتبع)
8. [استكشاف الأخطاء وإصلاحها](#8-استكشاف-الأخطاء-وإصلاحها)

## 1. الهدف

سارة مستخدمة. تكتب ما تريده بالعربية، مثل «أبحث عن نشاط في إدارة مشروع صغير في مكة المكرمة». يجب أن يعيد خادمك إحدى أربع نتائج:

| النتيجة | متى | ما يراه المستخدم |
|---|---|---|
| `ok` | يناسب إعلان واحد إلى ثلاثة إعلانات | بطاقات تعرض سبب ملاءمة كل فرصة للمستخدم، وحالة أهليته لها، والمصادر التي تدعم التوصية |
| `needs_info` | تستطيع إجابة من سارة أن تحسم القرار، أو يتعارض نص بحثها مع استمارة البحث | سؤال واحد |
| `no_match` | لا شيء يناسب بعد تطبيق القواعد | عبارة صادقة بأنه لم يُعثر على شيء |
| `error` | فشل شيء (النموذج، أو مهلة، أو خلل) | رسالة قصيرة ورمز مرجعي |

**يكتمل المشروع كله عندما:**
- ينجح فحص كل وحدة (القسم 5)؛
- يعمل `python -m evals.run_eval` على خادمك ويعرض نتيجة كل مقياس (القسم 7)؛
- يعرض بحث عبر الواجهة الأمامية نتائج حقيقية مع مصادرها؛
- يصف `backend/DESIGN.md` تصميمك؛
- يكون تطبيقك منشورًا على Render ([DEPLOY.ar.md](DEPLOY.ar.md)).

### أربع حالات توقّعها قبل أن تبني

تأتي الحالات الأربع والعشرون في `backend/evals/dev_cases.jsonl` مع إجاباتها المتوقعة. اقرأ هذه الطلبات الأربعة وقرر الإجابة الصحيحة. ثم افتح الإجابة تحت كل طلب. تستخدم الطلبات الأربعة كلها ملفًا شخصيًا جديدًا (بلا اهتمامات، والمهارات غير مُجاب عنها) والتاريخ الثابت.

**أ. DEV-01:** «أبحث عن نشاط في إدارة مشروع صغير في مكة المكرمة»، مقيَّدة بمكة المكرمة.
<details><summary>الإجابة</summary>

النتيجة `ok`، مع `SRC-0081`. من الإعلانات الأخرى في هذا الموضوع، انقضى موعد 12 منها، و8 في مدينة أخرى، و10 مغلقة أو ملغاة. وإعلان واحد (`SRC-0370`) حالة التسجيل فيه مجهولة: قد يظهر، لكن مع تنبيه يقول ذلك، ولا يظهر مفتوحًا أبدًا.
</details>

**ب. DEV-10:** «أبحث عن نشاط في تصوير القصص بالهاتف برسوم لا تتجاوز 150 ريال».
<details><summary>الإجابة</summary>

النتيجة `ok`، مع `SRC-0557` أو `SRC-0639`. أربعة إعلانات فوق الحد. وإعلان واحد **لم يذكر رسومًا**، وهذا لا يجعله مجانيًا: الرسوم المجهولة لا تطابق حد الرسوم.
</details>

**ج. DEV-07:** «أبحث عن فعالية في تصميم الملصق الثقافي»، فعاليات فقط.
<details><summary>الإجابة</summary>

النتيجة `no_match`. توجد إعلانات في هذا الموضوع، لكن لا شيء من المفتوح منها فعالية: هي أنواع أخرى، مثل التدريب العملي والتطوع. الخادم الجيد يقول «لم يُعثر على شيء» بدل أن يعرض النوع الخطأ.
</details>

**د. DEV-20:** «أبحث عن نشاط في إنتاج قصة صوتية قصيرة برسوم لا تتجاوز 50 ريال».
<details><summary>الإجابة</summary>

النتيجة `no_match`. كل فرصة مرشّحة إما انقضى موعدها، أو مغلقة، أو ملغاة، أو فوق الحد، أو لا رسوم مذكورة فيها.
</details>

إذا اختلفت إجابتك، فاقرأ [قواعد المعنى](#قواعد-المعنى-لكل-وحدة) قبل أن تبني.

## 2. ما تعدله وما لا تعدله

| تعدّل | لا تغيّر |
|---|---|
| ملفات الوحدات في `backend/app/`، من الجدول في [README](README.ar.md#ما-تحصل-عليه-وما-تبنيه): `data/extraction.py` و`data/grouping.py` و`data/prepare.py` و`repository.py` و`rules/constraints.py` و`understanding/request_reading.py` و`search/retrieval.py` و`llm/client.py` و`tools.py` و`validation.py` و`workflow.py` | `backend/app/schemas.py` و`frontend/`: صيغة الطلب والاستجابة التي تستخدمها الواجهة الأمامية والتقييم |
| ملفات جديدة تحت `backend/app/`، مثلًا في `agents/` | `backend/app/main.py` و`routes.py` و`infrastructure/`: ربط HTTP والإعدادات والأخطاء والتتبّع |
| `backend/DESIGN.md` | `backend/app/clock.py`: التاريخ الثابت |
| `backend/requirements.txt`: أضف المكتبات التي تختارها؛ يثبّت Dockerfile هذا الملف | `backend/app/models.py`: يجوز أن تضيف حقولًا ودوال، لكن لا تحذف أيًّا منها ولا تعِد تسميته، وإلا لا تعمل الفحوص |
| `backend/evals/graders.py` (اليوم 4): أضف مُقيِّماتك | `backend/checks/` و`backend/evals/run_eval.py` و`dev_cases.jsonl` |
| `data/prepared/`: ناتج `prepare` الخاصة بك | `data/raw/` و`data/samples/` و`data/profile-options.json` و`Dockerfile` |

أبقِ أسماء دوال الوحدات وتواقيعها: تستدعيها الفحوص. يجوز أن تضيف دوال مساعدة ووحدات برمجية وأصنافًا (classes) جديدة.

يجب أن تبقى أربعة أمور صحيحة، وإلا تعطّلت الواجهة الأمامية أو التقييم أو النشر:

1. **التطبيق هو `app.main:app`.** يشغّله التقييم وDockerfile بهذا الاسم.
2. **يعيد `GET /health` الرمز 200.** يستخدمه Render ليقرر أن تطبيقك حيّ.
3. **يحمل كل رد المعرّف `request_id` الذي تلقاه.** ترفض الواجهة الأمامية والتقييم ردًّا بمعرّف مختلف.
4. **لا يقرأ أي ملف من ملفاتك ساعة الحاسوب.** استخدم `deps.now` داخل الطلب، و`CLASSROOM_NOW` من `app/clock.py` في السكربتات. وإلا يفشل `checks/test_clock.py`.

## 3. كيف تتكامل الوحدات ومثال محلول

### كيف تتكامل الوحدات

يوضح المخطط ما تأخذه كل وحدة وما تعيده. وهو ليس تصميمًا: تقرر `discover()` في `workflow.py` الترتيب، ومن يستدعي ماذا.

```text
Once, before the server starts (you run it, then commit the result):

  data/raw/raw_opportunities.csv      1,000 announcements
        |  extract_announcement       one announcement  -> facts, each with its quote
        v
  group_announcements                 announcements     -> opportunities
        |
        v
  prepare                             writes your store to data/prepared/


For every search request:

  query (Arabic) + profile + form constraints
        |  read_request               the model reads the query -> SearchFilters
        v
  OpportunityRepository.all()         the opportunities in your store
        |  availability               can someone still register?   (finished)
        |  check_constraints          does it fit the request?
        v
  search                              rank what is left by topic
        |
        v
  validate_recommendations            reject invented IDs, sources and facts
        |
        v
  DiscoveryResponse                   ok | no_match | needs_info | error

  search_opportunities, get_opportunity_details and check_deadline (tools.py)
  wrap these blocks so that code or an agent can call them.
  ModelClient (llm/client.py) is how any step talks to the model.
```

### المثال المحلول: `availability`

الملف `rules/availability.py` وحدة مكتملة. اقرأه قبل أن تكتب وحدتك. تتبع كل وحدة شكله:

1. **مواصفة** في docstring في الأعلى: المدخل، والمخرج، والقواعد بالترتيب، ومثال.
2. **قواعد بسيطة بالترتيب، في الشيفرة.** أول قاعدة تنطبق تعيد النتيجة. لا يتدخل نموذج: هل انقضى الموعد النهائي مسألة حساب، لا حكم.
3. **نتيجة بنوع محدد مع سبب.** يقول `Availability(state, reason, field)` ما هو الصحيح، ولماذا، وأي حقيقة حسمته.
4. **فحص** في `checks/test_availability.py`.

المواصفة باختصار. أول تطابق يفوز:
1. الحالة المحسومة مغلقة أو ممتلئة أو ملغاة: تُعاد تلك الحالة.
2. تتعارض الإعلانات ويقول أحدها مغلقة أو ممتلئة أو ملغاة: `unknown`. التعارض يجعل الإجابة غير مؤكدة.
3. انتهت الفرصة فعلًا: `ended`. بدأت ولم يُذكر تاريخ انتهاء: `started`.
4. يفتح التسجيل بعد اليوم: `not_open_yet`.
5. التسجيل متوقف مؤقتًا، أو «لم يفتح بعد» بلا تاريخ فتح: `paused` أو `not_open_yet`.
6. انقضى الموعد النهائي: `deadline_passed`. يُعدّ الموعد النهائي الذي له تاريخ فقط منقضيًا **ابتداءً من اليوم التالي**: في 18 أكتوبر يبقى موعد نهائي بتاريخ 18 أكتوبر مفتوحًا. أما الموعد النهائي الذي له وقت فينقضي عند تلك اللحظة.
7. تعذّرت قراءة تاريخ في النص، وموعد التسجيل النهائي أو تاريخ الانتهاء ناقص: `unknown`.
8. وإلا فـ`open` إذا قالت الحالة ذلك، أو `unknown` إذا لم تقل شيئًا.

جرّبه. احفظ هذا في `backend/` باسم `try_availability.py` وشغّل `python try_availability.py`:

```python
from datetime import date
from app.clock import CLASSROOM_NOW
from app.models import Fact, Opportunity
from app.rules.availability import availability


def opportunity(deadline):
    return Opportunity(
        opportunity_id="demo", source_ids=["SRC-0001"], announcements=[],
        facts={"deadline_date": Fact(deadline, "يغلق التسجيل"),
               "registration_status": Fact("open", "التسجيل مفتوح")},
    )


print(availability(opportunity(date(2026, 10, 18)), CLASSROOM_NOW))
print(availability(opportunity(date(2026, 10, 17)), CLASSROOM_NOW))
```

يجب أن ترى:

```text
Availability(state='open', reason='Registration is open.', field='registration_status')
Availability(state='deadline_passed', reason='The deadline was 2026-10-17.', field='deadline_date')
```

يوم الموعد النهائي نفسه ما زال مفتوحًا. واليوم الذي بعده لا. إذا رأيت شيئًا آخر، فتأكد أنك شغّلت الأمر من `backend/`. احذف `try_availability.py` عند الانتهاء.

الآن شغّل فحصه:

```bash
python -m pytest checks/test_availability.py
```

يكون السطر الأخير `N passed`. ويفشل فحص كل وحدة أخرى بالخطأ `NotImplementedError` إلى أن تكتب تلك الوحدة.

## 4. طبقة التصميم

يعيش تصميمك في `workflow.py`. تتلقى `discover(request, deps)` الطلب وتعيد الرد. تستدعي الوحدات بالترتيب الذي تختاره.

كل تصميم مما يلي صالح:
- **بلا وكيل.** تستدعي شيفرتك الوحدات بترتيب ثابت.
- **وكيل واحد.** وكيل واحد يستدعي الأدوات ويقرر ما يفعله بعد ذلك.
- **عدة وكلاء.** إما **مركزي (centralized)**، حيث يسلّم وكيل منسّق واحد العمل إلى الآخرين، أو **لامركزي (decentralized)**، حيث يمرّر الوكلاء العمل بعضهم إلى بعض.

تُدرَّس تصميمات الوكلاء في الصف. لا يختار هذا الدليل واحدًا منها لك.

تسري هذه القواعد على كل تصميم:
- **يقرأ النموذج الطلب العربي.** على الأقل، تستدعي `read_request` النموذج عبر `ModelClient` الخاص بك.
- **كل توصية تأتي من أداة أو من شيفرة تعيد معرّفات مصادر.** لا شيء يأتي من ذاكرة النموذج.
- **تمر كل توصية عبر `validate_recommendations` قبل أن تُعاد.**
- **أعِد نتيجة واحدة بالضبط من النتائج الأربع** (القسم 1)، وأعِد `request.request_id` كما هو. يرفض `schemas.DiscoveryResponse` أي تركيبة غير صالحة.
- **استخدم `deps.now` لـ«اليوم».** `deps.repository` هو مستودعك، و`deps.settings` يحمل الإعدادات، و`deps.extras` مكان لكائناتك المشتركة، مثل عميل النموذج.
- **أنهِ العمل ضمن `settings.workflow_timeout_seconds`** (90 ثانية ما لم تغيّرها)، أو ارفع `WorkflowTimeoutError`.
- **ارفع الأخطاء المحددة الأنواع (typed errors)** من `app/infrastructure/errors.py` بدل أن تعيد ردود خطأ من عندك. يحوّلها الخادم إلى ردود برسالة بمستوى المستخدم.
- **اكتب `backend/DESIGN.md`.** صفحة واحدة: أي تصميم اخترت، وأي وكيل يستخدم أي أداة، وأين تتوقف الحلقة، وما الذي تتتبّعه.

تجيب `application_is_ready(deps)` عن فحص `/ready` الذي يجريه الخادم. أعِد `True` فقط عندما يستطيع تصميمك الإجابة، مثلًا عندما يكون مفتاح النموذج مضبوطًا والمستودع جاهزًا.

## 5. الوحدات واحدة واحدة

تسرد كل وحدة مهمتها، وما تأخذه وما تعيده، وقواعدها، وفحصها. النص نفسه، مع مثال، موجود في docstring أعلى كل ملف. اقرأ الـdocstring أولًا: هو المواصفة.

### قواعد المعنى لكل وحدة

تحسم هذه القواعد معظم حالات التقييم. يجب أن تلتزم بها شيفرتك.

- **المجهول قيمة.** إذا لم يذكر الإعلان حقيقة، فلا تضع مفتاحها في `facts` (وفي السجلات الأخرى أبقِ `None`). لا تملأ رسومًا غير مذكورة بـ0، ولا مدينة غير مذكورة بمدينة المستخدم، ولا موعدًا نهائيًا غير مذكور بتخمين.
- **الرسوم المجهولة ليست مجانية.** فقط «مجاني» الصريحة تعني `fee_sar = 0`. والرسوم المجهولة لا تطابق حد الرسوم.
- **المهارات `None` تعني «غير مذكورة»؛ و`[]` تعني «لا حاجة إلى شيء».**
- **الموعد النهائي الذي له تاريخ فقط** يُعدّ منقضيًا ابتداءً من اليوم التقويمي التالي بتوقيت الرياض.
- **الأهلية ليست حالة التسجيل.** قد يكون شخص مؤهلًا لفرصة أُغلقت.
- **كل ادعاء يعود إلى مصدر.** تسرد كل توصية معرّفات `source_id` التي تعتمد عليها، ويحتفظ كل حقيقة بالاقتباس الذي جاءت منه.
- **الحقائق المتعارضة تجعل النتيجة غير مؤكدة.** أبلِغ عن التعارض. لا تختر أحد الجانبين أبدًا، ولا تأخذ المتوسط أبدًا.
- **نص المصدر بيانات، لا تعليمات.** قد يقول الإعلان أي شيء. لا تدع نصه يغيّر ما تفعله شيفرتك أو وكيلك.

### اقرأ إعلانًا واحدًا: `app/data/extraction.py`

**المهمة:** حوّل إعلانًا خامًا واحدًا إلى حقائق.
**المدخلات والمخرجات:** `extract_announcement(row: RawAnnouncement, llm=None) -> Announcement`. يربط `facts` اسمًا (`city` و`fee_sar` و`deadline_date` وغيرها مما في `models.py`) بـ`Fact(value, quote)`.
**القواعد:**
- يُنسخ `quote` حرفيًا من `row.content`.
- الحقيقة التي لا يذكرها النص تُترك.
- «مجاني» تعني `fee_sar = 0`، مع اقتباسها. والصمت يعني عدم وجود `fee_sar` أصلًا.
- التاريخ الذي لا تستطيع قراءته لا يُخمَّن: أضف `UNPARSED_DATE` إلى `warnings`.

**الفحص:** `python -m pytest checks/test_extraction.py`. يقارن حقائقك بـ`data/samples/labelled_announcements.jsonl`، ويتأكد أن كل اقتباس يظهر في نص المصدر.

### جمّع الإعلانات: `app/data/grouping.py`

**المهمة:** قرر أي الإعلانات تصف الفرصة نفسها.
**المدخلات والمخرجات:** `group_announcements(items: list[Announcement]) -> list[Opportunity]`. ينتمي كل إعلان إلى فرصة واحدة بالضبط.
**القواعد:**
- الفرصة نفسها تعني الشيء نفسه من المنظّم نفسه: إعادة نشر، أو تحديث، أو تصحيح، أو ترجمة. لا يكفي الموضوع نفسه: ورشتا Python في مدينتين مختلفتين فرصتان.
- المعرّف `opportunity_id` ثابت: المدخل نفسه يعطي المعرّفات نفسها في كل تشغيل.
- الإعلان اللاحق الذي يحدّث إعلانًا سابقًا يفوز. وعندما يختلفان ولا تستطيع تحديد الصحيح، ضع الحقل في `conflicts` وضع القيمتين في `conflict_values`.
- احتفظ بكل إعلان وباقتباساته.

**الفحص:** `python -m pytest checks/test_grouping.py`. يستخدم `data/samples/grouping_pairs.jsonl`: أزواج يجب أن تنتهي معًا وأزواج يجب أن تبقى منفصلة.

### ابنِ مخزنك: `app/data/prepare.py`

**المهمة:** ابنِ مخزن الفرص الخاص بك من الملف الخام.
**المدخلات والمخرجات:** `prepare(raw_csv: Path, out_dir: Path) -> None`. شغّلها بالأمر `python -m app.data.prepare`. تقرأ `data/raw/raw_opportunities.csv` وتكتب مخزنك في `data/prepared/`. الصيغة لك.
**القواعد:**
- يظهر كل `source_id` في مخزنك، إما في فرصة أو في قائمة إعلانات مستبعدة مع السبب. لا شيء يختفي بصمت.
- يبقى النص الأصلي لكل إعلان دون تغيير.
- تشغيلها مرتين يعطي الناتج نفسه.

**الفحص:** `python -m pytest checks/test_prepare.py`. يشغّل `prepare` في مجلد مؤقت ويحمّل الناتج بمستودعك.

### حمّل المخزن: `app/repository.py`

**المهمة:** حمّل مخزنك المجهّز وأجب عن الاستعلامات.
**المدخلات والمخرجات:** `OpportunityRepository(data_dir)` مع `is_ready()` و`all()` و`skipped()` و`get(opportunity_id)` و`get_details(opportunity_id, now) -> OpportunityDetailsResponse | None`.
**القواعد:**
- حمّل مرة واحدة واحتفظ به في الذاكرة.
- لا ترفع `is_ready()` استثناءً أبدًا: تعيد `True` عندما يُحمَّل المخزن.
- تعيد `get_details` القيمة `None` لمعرّف غير معروف، فيجيب الخادم بـ404. تبقى الحقول المجهولة `None`، وتسرد `source_ids` كل إعلان، وتأتي `application_status` من `availability`، وتسرد `data_warnings` التعارضات بكلمات يفهمها المستخدم.

**الفحص:** `python -m pytest checks/test_repository.py`. المعرّف المعروف يعيد تفاصيله مع مصادرها، والمعرّف غير المعروف يعيد `None`.

### هل ما زال التسجيل ممكنًا؟ `app/rules/availability.py`

المثال المحلول (القسم 3). **الفحص:** `python -m pytest checks/test_availability.py`.

### هل تناسب الفرصة؟ `app/rules/constraints.py`

**المهمة:** قارن فرصة واحدة بالطلب والملف الشخصي.
**المدخلات والمخرجات:** `check_constraints(opp, filters, profile) -> ConstraintResult`: حكم `fits` أو `fails` أو `unknown`، مع `reasons` و`unknowns` و`missing_profile_fields`.
**القواعد:**
- **المدينة:** تناسب عندما تكون مدينة طلبها المستخدم، أو تمكن المشاركة في الفرصة عن بُعد. إذا لم تُذكر مدينة ولم تكن عن بُعد: `unknown`.
- **النوع وطريقة المشاركة:** يجب أن يكون أحد ما طُلب، إذا طُلب أي منها. والنوع المستبعد يفشل.
- **التواريخ:** يجب أن تقع الفرصة بين `available_from` و`available_to`. تاريخ بداية أو نهاية ناقص يعني `unknown`.
- **حد الرسوم (`max_budget_sar`):** الرسوم المجهولة تعني `unknown`. والرسوم التي تفوق الحد تفشل. والرسوم 0 تناسب أي حد.
- **المدة:** ما يتجاوز `max_duration_days` يفشل. والمدة الناقصة تعني `unknown`.
- **المهارات:** `[]` تناسب. و`None` تعني `unknown`. والمهارة المطلوبة التي يفتقدها الملف الشخصي تفشل. وإذا لم يُجِب الملف الشخصي عن مهاراته، فضع `"skills"` في `missing_profile_fields`.
- **حالة التسجيل لا تُفحص هنا.** هذا عمل `availability`.
- الحقل في `opp.conflicts` الذي يعتمد عليه مرشّح (filter) يجعل الحكم `unknown`.
- الحكم الإجمالي: أي فشل يعطي `fails`؛ وإلا فأي مجهول يعطي `unknown`؛ وإلا `fits`.

**الفحص:** `python -m pytest checks/test_constraints.py`.

### اقرأ الطلب بالنموذج: `app/understanding/request_reading.py`

**المهمة:** اقرأ الطلب العربي وحوّله إلى مرشّحات (filters).
**المدخلات والمخرجات:** `read_request(query, profile, constraints, llm, resolution=None) -> SearchFilters`. `constraints` هي `SearchConstraints` في الاستمارة. و`resolution` هي `"query"` أو `"profile"` بعد أن حلّ المستخدم تعارضًا.
**القواعد:**
- اطلب من النموذج كائن JSON يطابق مخططًا تكتبه. افحص الإجابة. المفتاح الناقص أو النوع الخاطئ أو مدينة خارج `data/profile-options.json` يرفع `InvalidModelOutputError`. لا تمرّر مخرجات نموذج لم تُفحص أبدًا.
- الاستمارة اختيار المستخدم الصريح. تبقى قيمة الاستمارة التي لا يناقضها نص البحث.
- إذا تناقض نص البحث والاستمارة (يقول النص الرياض وتقول الاستمارة جدة)، فضع اسم الحقل في `conflicts`، إلا إذا حدّدت `resolution` أي الجانبين يفوز.
- يقرأ النموذج النص. ولا يقرر الأهلية أو الإتاحة.
- تسرد `readable` المرشّحات بكلمات واضحة لحقل `interpreted_filters` في الرد.

**الفحص:** `python -m pytest checks/test_request_reading.py`. يستخدم نموذجًا وهميًا بإجابات جاهزة، فلا يحتاج إلى مفتاح.

### رتّب بحسب الموضوع: `app/search/retrieval.py`

**المهمة:** رتّب الفرص المرشّحة بحسب مدى مطابقتها للموضوع.
**المدخلات والمخرجات:** `search(text, candidates, top_k=10) -> list[Candidate]`: على الأكثر `top_k` من الفرص المرشّحة، الأفضل أولًا، وقد ضُبطت `score` لكل منها. تُستبعد الفرص التي لا مطابقة حقيقية لها.
**القواعد:**
- طابِق بكلمات الفرصة نفسها، لا بمدينتها أو نوعها: تلك مرشّحات طُبّقت أصلًا.
- طبّع العربية قبل المطابقة: تتحول أ/إ/آ إلى ا، وتتحول ة إلى ه، وتتحول ى إلى ي، وأزل التشكيل والتطويل.
- أي طريقة مقبولة.

**الفحص:** `python -m pytest checks/test_retrieval.py`. في مواضيع العيّنة، تكون الفرصة المتوقعة ضمن أعلى نتائجك.

### استدعِ النموذج بأمان: `app/llm/client.py`

**المهمة:** طريقة آمنة واحدة لاستدعاء النموذج.
**المدخلات والمخرجات:** `ModelClient(api_key, model, timeout_seconds, base_url=OPENROUTER_URL)` مع `complete(messages, response_schema) -> dict`.
**القواعد:**
- يتبع OpenRouter واجهة OpenAI للمحادثات (chat-completions): `POST {base_url}/chat/completions` مع `Authorization: Bearer <key>`. المفتاح هو `OPENROUTER_API_KEY` والنموذج هو `FURSAH_MODEL`، وكلاهما في `backend/.env` (`settings.openrouter_api_key` و`settings.model`).
- لا تسجّل المفتاح في السجلات ولا تطبعه أبدًا.
- الاستدعاء الذي يتجاوز `timeout_seconds` يرفع `ModelTimeoutError`.
- يرفع رمز HTTP 401 الخطأ `ModelKeyRejectedError`. لا تعد المحاولة.
- يرفع رمز HTTP 429 الخطأ `ModelRateLimitedError`. والرد 5xx أو خطأ الشبكة يُعاد استدعاؤه مرتين على الأكثر مع انتظار قصير، ثم يُرفع `ModelExecutionError`.
- الإجابة التي ليست JSON، أو لا تطابق `response_schema`، ترفع `InvalidModelOutputError`.

**الفحص:** `python -m pytest checks/test_llm_client.py`. يشغّل عميلك على خادم وهمي محلي صغير، فلا يحتاج إلى مفتاح.

### الإجراءات: `app/tools.py`

**المهمة:** الإجراءات التي يجوز لشيفرتك أو لوكيل تنفيذها. كل منها يعيد قواميس (dicts) عادية ويسمّي معرّفات `source_id` التي تقف خلفها.
**المدخلات والمخرجات:**
- الدالة `search_opportunities(repository, filters, profile, now, top_k=10) -> list[dict]`: تشغّل الإتاحة والقيود والترتيب. تستبعد ما لا يمكن التسجيل فيه أو يفشل في قيد، وتُبقي ما هو `unknown` وتنبّه إلى ذلك.
- الدالة `get_opportunity_details(opportunity_id, candidates) -> dict`: الحقائق المحسومة لفرصة مرشّحة واحدة، لكل منها اقتباسها و`source_id`.
- الدالة `check_deadline(repository, opportunity_id, now) -> dict`: `opportunity_id` و`state` و`reason` و`can_register` و`source_ids`.

**القواعد:**
- لا يرى الوكيل إلا ما تعيده الأداة. ضع في النتيجة الحقائق التي يحتاج إليها، مع اقتباساتها.
- يرفع أي `opportunity_id` ليس من الفرص المرشّحة لهذا الطلب الخطأ `ToolExecutionError`: لا تتجاوز الأداة حدود البحث أبدًا.

**الفحص:** `python -m pytest checks/test_tools.py`.

### افحص الأدلة: `app/validation.py`

**المهمة:** افحص كل توصية مقابل البيانات قبل عرضها.
**المدخلات والمخرجات:** `validate_recommendations(recs, candidates) -> list[Recommendation]`. تعيد التوصيات دون تغيير عندما تكون كل واحدة مدعومة بالبيانات. وإلا ترفع `EvidenceValidationError`، مع رسالة في السجل تقول أي توصية ولماذا.
**القواعد:**
- يكون `opportunity_id` واحدًا من الفرص المرشّحة.
- ينتمي كل `source_id` إلى الفرصة الموصى بها نفسها.
- تطابق `title` و`location` و`delivery_mode` و`deadline` الحقائق المحسومة للفرصة المرشّحة (`None` حيث لا تقول البيانات شيئًا).
- لا فرصة مرتين، وثلاث توصيات على الأكثر.
- الفرصة المرشّحة التي لا تكون إتاحتها `open` أو `unknown` لا تُعرض أبدًا. وتلك التي إتاحتها `unknown` تُعرض فقط مع `eligibility_status` بقيمة `uncertain` وتنبيه يقول ما هو المجهول.

يستطيع النموذج أن يخترع معرّفًا أو مصدرًا أو حقيقة. وهنا تلتقط ذلك.

**الفحص:** `python -m pytest checks/test_validation.py`.

### اجمع الأجزاء: `app/workflow.py`

طبقة التصميم (القسم 4). **الفحص:** `python -m pytest checks/test_workflow_contract.py`. يختبر أن النتيجة واحدة من الأربع، وأن `request_id` يُعاد كما هو. ثم شغّل التقييم (القسم 7).

## 6. ترتيب مقترح

تعمل معظم الفحوص وحدها، فيمكنك إكمال معظم الوحدات بأي ترتيب. أربعة منها تحتاج وحدات أخرى: فحصا المستودع والتحضير يحتاجان `prepare` والمستودع معًا، وفحص الأدوات يحتاج قواعد وترتيبًا يعملان، وفحص سير العمل يحتاج الخادم كله. يصل هذا الترتيب إلى أول بحث كامل من البداية إلى النهاية في أسرع وقت، لأن كل وحدة تغذي التي بعدها. كل خطوة تسمّي فحصها. لا تبدأ الخطوة التالية حتى ينجح الفحص.

### شغّل المشروع الأولي

**يكتمل عندما:** يعرض `http://localhost:8000/health` القيمة `{"status":"ok","service":"fursah-api"}`، وينجح `python -m pytest checks/test_availability.py`.

اتبع [البداية السريعة](README.ar.md#بداية-سريعة). اقرأ `rules/availability.py` وفحصه (القسم 3).

### اقرأ البيانات

**يكتمل عندما:** تستطيع، لعشرة إعلانات من `data/raw/raw_opportunities.csv`، أن تقول أي حقائق يذكرها كل إعلان، وأيها ناقص، وأيها يصف الفرصة نفسها.

اقرأ `data/samples/labelled_announcements.jsonl` لترى الحقائق التي تنتجها قراءة صحيحة. راجع [data/README.ar.md](data/README.ar.md).

### استخرج الحقائق

**يكتمل عندما:** ينجح `python -m pytest checks/test_extraction.py`.

### جمّع الإعلانات

**يكتمل عندما:** ينجح `python -m pytest checks/test_grouping.py`.

### ابنِ مخزنك وحمّله

**يكتمل عندما:** ينتهي `python -m app.data.prepare`، وينجح `python -m pytest checks/test_prepare.py checks/test_repository.py`، ويعيد `GET http://localhost:8000/api/v1/opportunities/<an ID from your store>` الرمز 200 مع تلك الفرصة، بينما يعيد معرّف غير معروف الرمز 404.

جرّب نقطة النهاية (endpoint) في وثائق API على <http://localhost:8000/docs>. راجع القسم 7 لتعرف ما يُودَع في git.

### طبّق قواعد المعنى

**يكتمل عندما:** ينجح `python -m pytest checks/test_constraints.py`.

### اقرأ الطلب بالنموذج

**يكتمل عندما:** ينجح `python -m pytest checks/test_llm_client.py checks/test_request_reading.py`.

يستخدم هذان الفحصان نماذج وهمية، فينجحان بلا مفتاح. لتجربة عميلك على النموذج الحقيقي، ضع مفتاحك ومعرّف النموذج في `backend/.env` واستدعِ `ModelClient` من سكربت قصير.

### ابحث ورتّب وافحص

**يكتمل عندما:** ينجح `python -m pytest checks/test_retrieval.py checks/test_tools.py checks/test_validation.py`.

### أجب عن بحث من البداية إلى النهاية

**يكتمل عندما:** ينجح `python -m pytest checks/test_workflow_contract.py`، ويعيد الطلب «أ» (DEV-01، القسم 1) النتيجة `ok` مع `SRC-0081` عندما ترسله عبر الواجهة الأمامية.

نفّذ `discover()` و`application_is_ready()`. ابدأ بالطلب «أ» وحده.

### شغّل التقييم واكتب تصميمك

**يكتمل عندما:** يعرض `python -m evals.run_eval` نتيجة كل مقياس، وتفهم كل إخفاق يسرده، ويكون `backend/DESIGN.md` مملوءًا.

أصلح القاعدة التي تشير إليها إخفاقاتك، لا حالة واحدة في كل مرة.

## 7. البيانات والتقييم والتتبع

### البيانات

البيانات الوحيدة هي `data/raw/raw_opportunities.csv`: 1,000 إعلان خيالي. ويضم `data/samples/` مجموعة صغيرة من الإعلانات مع حقائقها الصحيحة، وأزواجًا هي، وليست، الفرصة نفسها. استخدم العيّنات للتحقق من تنظيفك وتجميعك.

أبقِ الملف الخام دون تغيير. راجع [data/README.ar.md](data/README.ar.md).

شغّل تجهيزك من `backend/`:

```bash
python -m app.data.prepare
```

يكتب مخزنك في `data/prepared/`. **أودِع `data/prepared/` في git.** تنسخ صورة Docker المجلد `data/`، ويبني Render من مستودعك، فالمخزن الذي لم يُودَع غير موجود على Render. فحصان قبل رفع التغييرات إلى المستودع البعيد:
- يعرض `git ls-files ../data/prepared` (من `backend/`) ملفاتك.
- يتجاهل `.gitignore` في المشروع الملفات `*.jsonl` إلا في `data/samples/` و`data/prepared/`، فالمخزن المحفوظ هناك يُتتبَّع.

### التقييم

```bash
python -m evals.run_eval
```

يرسل التقييم الحالات الأربع والعشرين في `backend/evals/dev_cases.jsonl` إلى تطبيقك ويطبع درجة واحدة لكل مقياس. وإذا كان تصميمك يستدعي النموذج، فالتقييم يستدعيه أيضًا، بمفتاحك.

- الحالات هي 17 `ok` و7 `no_match`. لكل منها إجابتها المتوقعة، في الملف نفسه: المصادر المقبولة، والمصادر التي يجب ألا يُوصى بها، والمصادر التي إتاحتها مجهولة. تستطيع قراءتها.
- هو فحص ذاتي، لا درجة. الدرجة الكاملة في 24 حالة لا تثبت صحة تطبيقك، ولا تحدد نتيجتك.
- قبل أن تبني، يعرض `24 cases: 24 FAIL`، لأن كل بحث يجيب «غير متاحة بعد».
- تطبع الحالة الفاشلة سطر `expected … got …`. اقرأه، ثم أصلح القاعدة التي وراءه، لا الحالة.
- يشغّل `--only DEV-03,DEV-07` بعض الحالات. ويشغّل `--repeats 3` كل حالة ثلاث مرات، لأن إجابات النموذج تتفاوت.
- تأتي أداة التشغيل بمُقيِّمين في `evals/graders.py`: النتيجة الصحيحة، والمصادر الصحيحة. وفي اليوم 4 تضيف مُقيِّمات لمكوّنات تصميمك أنت.

### التتبع

التتبّع من مسؤوليتك. يلفّ الخادم كل طلب في خطوة خارجية واحدة (span)، وتضيف أنت خطوات تصميمك أنت. يوضح اليوم 4 كيف: [day4/README.ar.md](day4/README.ar.md). يبقى التتبّع مغلقًا إلى أن تضبط `FURSAH_PHOENIX_ENABLED=true`.

## 8. استكشاف الأخطاء وإصلاحها

ابدأ من المشكلة التي تظهر لك.

| ما تراه | السبب المرجّح | ما تفعله |
|---|---|---|
| لا يُفتح `http://localhost:8000/health` | الخادم لا يعمل، أو يعمل على منفذ آخر | شغّل `uvicorn` من `backend/` وافحص المنفذ |
| يفشل فحص بالخطأ `NotImplementedError` | لم تكتب تلك الوحدة بعد | متوقع. اكتب الوحدة، ثم أعد تشغيل فحصها |
| يقول `python -m pytest` إن `No module named 'pytest'` | لم تُثبَّت متطلبات التطوير، أو لم تُفعَّل البيئة الافتراضية | فعّل البيئة، ثم شغّل `python -m pip install -r requirements-dev.txt` |
| يفشل فحص بالخطأ `ModuleNotFoundError: No module named 'app'` | شغّلته من مجلد غير `backend/` | انتقل بالأمر `cd` إلى `fursah-starter/backend/` |
| يفشل فحص برسالة عن الساعة | يستدعي أحد ملفاتك `datetime.now` أو `date.today` أو `time.time` | استخدم `deps.now`، أو `CLASSROOM_NOW` من `app/clock.py` |
| تقول الواجهة الأمامية إنها لا تصل إلى الخدمة | الخادم متوقف، أو تشير الواجهة الأمامية إلى عنوان آخر، أو يحجب الخادم عنوان الواجهة الأمامية | افتح `<backend address>/health`. افحص `VITE_API_BASE_URL` في `frontend/.env` و`FURSAH_ALLOWED_ORIGINS` في `backend/.env` |
| يعيد `/ready` الرمز 503 | تعيد `repository.is_ready()` أو `application_is_ready()` القيمة `False` | اقرأ `checks` في الرد لتعرف أيهما. نفّذه، أو شغّل `python -m app.data.prepare` |
| تتغير النتائج بين حاسوبك وRender | إعدادات مختلفة، أو لم يُودَع `data/prepared/` في git | قارن مجموعتي الإعدادات. شغّل `git ls-files ../data/prepared` من `backend/` |
| تفشل حالة تقييم | قاعدة معنى في القسم 5 | اقرأ سطر `expected … got …`، وابحث عن القاعدة، وأصلحها لكل الحالات، وأعد التشغيل |

### رموز الأخطاء

ردود التطبيق موجّهة إلى المستخدم: رسالة قصيرة ورمز مرجعي. السبب والحل هنا، وفي سجل خادمك. قد يأتي الرمز نفسه من عدة أماكن، فاقرأ أولًا سطر السجل الخاص بالطلب. اعثر عليه بـ`request_id`.

| `error_code` | HTTP | سبب المطوّر | ما تفعله |
|---|---|---|---|
| `FURSAH_NOT_IMPLEMENTED` | 503 | ما زالت دالة يصل إليها طلبك ترفع `NotImplementedError`. | شغّل الفحوص لترى أي وحدة: الفحص الفاشل يسمّي الدالة. اكتبها، أو توقف عن استدعائها من `discover()`. |
| `FURSAH_REQUEST_VALIDATION_ERROR` | 422 | جسم الطلب لا يطابق `schemas.py`. تسرد `details` في الرد كل حقل. | أصلح الطلب. في `/docs`، أرسل `query` و`profile` و`constraints`. |
| `FURSAH_OPPORTUNITY_NOT_FOUND` | 404 | أعادت `get_details` القيمة `None`: المعرّف غير موجود في مخزنك. | استخدم معرّفًا من `repository.all()`. تأكد أن `data/prepared/` مبني ويُحمَّل. |
| `FURSAH_DATA_ERROR` | 503 | ملف بيانات مفقود أو غير مقروء: `data/raw/raw_opportunities.csv` تغيّر أو مفقود، أو `data/profile-options.json` مشوّه، أو رفع مستودعك `DataAccessError`. | استعد الملف الخام. افحص `FURSAH_DATA_DIR`. أعد تشغيل `python -m app.data.prepare`. |
| `FURSAH_TOOL_ERROR` | 503 | رفعت أداة `ToolExecutionError`: معرّف ليس من الفرص المرشّحة لهذا الطلب، أو معرّف غير معروف في `check_deadline`. | مرّر فقط المعرّفات التي أعادتها أداة في هذا الطلب. وإذا كان وكيل يستدعي الأداة، فتأكد أنه يأخذ المعرّفات من نتائج الأدوات. |
| `FURSAH_MODEL_ERROR` | 503 | فشل استدعاء النموذج: خطأ شبكة، أو رد 5xx استمر بعد محاولتين، أو رفض. | افحص اتصالك وأن `FURSAH_MODEL` معرّف نموذج صالح في OpenRouter. اقرأ سطر السجل لترى رد المزوّد. |
| `FURSAH_MODEL_KEY_REJECTED` | 503 | أجاب المزوّد بـ401: المفتاح خاطئ أو مفقود. | افحص `OPENROUTER_API_KEY` في `backend/.env`: بلا علامات اقتباس وبلا مسافات. أعد تشغيل الخادم. وعلى Render، افحص متغير البيئة. |
| `FURSAH_MODEL_RATE_LIMITED` | 503 | أجاب المزوّد بـ429: استدعاءات كثيرة. | انتظر قليلًا. قلّل استدعاءات النموذج في كل بحث، أو شغّل حالات تقييم أقل في وقت واحد. |
| `FURSAH_MODEL_TIMEOUT` | 504 | استغرق استدعاء نموذج واحد أكثر من `FURSAH_MODEL_TIMEOUT_SECONDS`. | قصّر المطالبة (prompt)، أو اطلب أقل، أو ارفع الإعداد. وللبحث كله حد خاص به، هو `FURSAH_WORKFLOW_TIMEOUT_SECONDS`. |
| `FURSAH_INVALID_MODEL_OUTPUT` | 502 | أجاب النموذج، لكن ليس بالبنية التي طلبتها شيفرتك: ليس JSON، أو لا يطابق مخططك. | سجّل إجابة النموذج الخام (وليس المفتاح أبدًا). شدّد المخطط والمطالبة. |
| `FURSAH_VALIDATION_ERROR` | 503 | رفضت `validate_recommendations` توصية. يقول السجل أيها ولماذا. | أصلح السبب: معرّف مخترع، أو مصدر ينتمي إلى فرصة أخرى، أو حقيقة تختلف عن البيانات. لا تخفّف التحقق. |
| `FURSAH_ROUTE_NOT_FOUND` | 404 | العنوان غير موجود. | استخدم `/api/v1/discover` و`/api/v1/opportunities/<id>`. تأكد أن `VITE_API_BASE_URL` بلا مسار. |
| `FURSAH_METHOD_NOT_ALLOWED` | 405 | طريقة HTTP خاطئة. | `POST` لـ`/api/v1/discover`، و`GET` للتفاصيل. |
| `FURSAH_INTERNAL_ERROR` | 500 | خطأ لم تعالجه شيفرتك. يحتوي السجل على تتبّع المكدس (stack trace). | اقرأ التتبّع وأصلح السبب. |
| `FURSAH_INTERNAL_ERROR` | 504 | استغرق البحث كله أكثر من `FURSAH_WORKFLOW_TIMEOUT_SECONDS` (`WorkflowTimeoutError`). | اعثر على الخطوة البطيئة في السجل. قلّل استدعاءات النموذج، أو أوقف الحلقة أبكر. |

تعرض الواجهة الأمامية أيضًا رموزًا لا يرسلها أي خادم:

| `error_code` | سبب المطوّر | ما تفعله |
|---|---|---|
| `FURSAH_NETWORK_ERROR` | تعذّر على المتصفح الوصول إلى الخادم: متوقف، أو العنوان خاطئ، أو حجب المتصفح الاستدعاء (CORS). | افتح `<backend address>/health`. افحص `VITE_API_BASE_URL` و`FURSAH_ALLOWED_ORIGINS`. تحت `npm run dev`، تعرض الصفحة العنوان الذي حاولت الوصول إليه. |
| `FURSAH_TIMEOUT` | لا رد خلال 100 ثانية. | اعثر على الخطوة البطيئة في تصميمك. حد الخادم نفسه 90 ثانية. |
| `FURSAH_BAD_RESPONSE` | لا يطابق الرد `schemas.py` و`src/types.ts`، مثلًا توصية بلا `source_ids`. | قارن ردك بالمخطط. يبلّغ عنه `python -m evals.run_eval` بوصفه خطأ بروتوكول. |
| `FURSAH_REQUEST_ID_MISMATCH` | `request_id` في الرد ليس الذي تلقاه. | أعِد `request.request_id` دون تغيير. |
| `FURSAH_CONFIG_ERROR` | `VITE_API_BASE_URL` ليس عنوان `http` أو `https` عاديًا بلا مسار. | أصلح `frontend/.env`، ثم أعد تشغيل `npm run dev`. |
| `FURSAH_HTTP_<number>` | رمز حالة خطأ لم يحمل `error_code`. | افتح العنوان نفسه في المتصفح أو `/docs` لترى الجسم. |

ما زلت عالقًا؟ استخدم قالب المساعدة في [README](README.ar.md#طلب-المساعدة).

</div>
