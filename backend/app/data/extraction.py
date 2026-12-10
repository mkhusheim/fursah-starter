"""Block: read one raw announcement into facts.

Spec
----
extract_announcement(row, llm=None) -> Announcement

Input:  one RawAnnouncement (a row of data/raw/raw_opportunities.csv).
        `llm` is optional: pass a ModelClient if you want the model to help.
Output: an Announcement whose `facts` hold every fact the text states, each as
        Fact(value, quote). The keys and value types are listed in models.py
        (Announcement). Dates are `date`; a deadline with a time of day is an
        aware `datetime` in Riyadh time (deadline_instant).

Rules:
- `quote` is copied exactly from `row.content`, so it can be found in it.
- Unknown stays unknown: if the text does not state a fact, leave the key out.
  A fee that is not stated is not 0; a missing city is not the user's city.
- "Free" / «مجاني» is fee_sar = 0 with a quote; silence is no fee_sar at all.
- required_skills: [] only when the text says no skills are needed; leave the
  key out when it says nothing.
- If the text mentions a date you cannot read, add UNPARSED_DATE (models.py)
  to `warnings` instead of guessing.
- `published_at` is parsed from row.published_at (ISO 8601).

Example:
  content «ورشة بايثون حضورية في جدة، التسجيل مجاني ويغلق 20 أكتوبر 2026»
  -> facts: opportunity_type=workshop, city=جدة, delivery_mode=in_person,
            fee_sar=0, deadline_date=2026-10-20, each with its quote.

Check: checks/test_extraction.py compares your facts with
data/samples/labelled_announcements.jsonl.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone

from ..models import UNPARSED_DATE, Announcement, Fact, RawAnnouncement

RIYADH = timezone(timedelta(hours=3))

MONTHS = {
    "يناير": 1, "فبراير": 2, "مارس": 3, "أبريل": 4, "ابريل": 4, "إبريل": 4, "مايو": 5, "يونيو": 6,
    "يوليو": 7, "أغسطس": 8, "اغسطس": 8, "سبتمبر": 9, "أكتوبر": 10, "اكتوبر": 10, "نوفمبر": 11, "ديسمبر": 12,
}
# One date, "18 أكتوبر 2026". Group 1 = day, 2 = month name, 3 = year.
DATE = r"(\d{1,2})\s+(" + "|".join(MONTHS) + r")\s+(\d{4})"
# Any date-like text, used only to notice dates we failed to read.
ANY_DATE = re.compile(r"\d{1,2}\s+(?:" + "|".join(MONTHS) + r")\s+\d{4}")
TIME = r"(?:\s+الساعة\s+(\d{1,2}):(\d{2})(?:\s+بتوقيت الرياض)?)?"

# Labels that introduce a date. Anchoring on the label (not on the date alone) is what keeps
# the old dates in "تحديث ... تغيّر الموعد من X إلى Y" from being read as facts.
DATE_LABELS = {
    "start_date": r"يبدأ البرنامج يوم\s+",
    "end_date": r"ينتهي يوم\s+",
    "registration_opens_date": r"(?:يفتح|يُعاد فتح التسجيل)\s+يوم\s+",
}

# Spoken city names that are not the full name in profile-options.json.
CITY_ALIASES = {"مكة": "مكة المكرمة"}
CITIES = [
    "الرياض", "جدة", "مكة المكرمة", "المدينة المنورة", "الدمام", "الخبر", "الظهران", "الأحساء", "القطيف",
    "الجبيل", "الطائف", "تبوك", "بريدة", "عنيزة", "حائل", "أبها", "خميس مشيط", "جازان", "نجران", "الباحة",
    "سكاكا", "عرعر", "ينبع", "حفر الباطن", "الخرج", "مكة",
]
CITY = "(" + "|".join(sorted(CITIES, key=len, reverse=True)) + ")"

# First match wins, so the more specific type comes first.
TYPES = [
    ("volunteering", r"تطوع"),
    ("internship", r"تدريب\s+(?:ميداني|عملي|مهني)"),
    ("competition", r"منافسة|مسابقة|تحدي تنافسي"),
    ("workshop", r"ورشة|جلسة تدريبية"),
    ("event", r"فعالية|أمسية|لقاء مفتوح"),
    ("course", r"دورة|برنامج تعليمي"),
]

# Checked in this order; the first that matches decides.
STATUSES = [
    ("cancelled", r"إلغاء|[أا]ُ?لغ(?:ي|و)"),
    ("full", r"اكتمال المقاعد"),
    ("closed", r"مغلق|[أا]ُغلق|انتهى استقبال"),
    ("not_open_yet", r"لم يبدأ التسجيل بعد"),
    ("paused", r"(?:توقف|أُوقف|أوقف|تعليق|مؤقتاً)"),
    ("open", r"مفتوح|تُستقبل الطلبات الآن"),
]


def _fact(value, quote: str) -> Fact:
    return Fact(value, quote.strip())


def _sentence(text: str, start: int, end: int) -> str:
    """The sentence (between . newline or ؛) that contains text[start:end]."""
    left = max(text.rfind(c, 0, start) for c in ".\n؛") + 1
    cuts = [i for i in (text.find(c, end) for c in ".\n؛") if i != -1]
    right = min(cuts) if cuts else len(text)
    return text[left:right].strip()


def _read_date(match: re.Match, offset: int = 1) -> date | None:
    day, month, year = match.group(offset), match.group(offset + 1), match.group(offset + 2)
    try:
        return date(int(year), MONTHS[month], int(day))
    except ValueError:  # e.g. 31 فبراير: a date that does not exist
        return None


def extract_announcement(row: RawAnnouncement, llm=None) -> Announcement:
    text = row.content
    facts: dict[str, Fact] = {}
    warnings: list[str] = []
    unread = 0  # dates found in a labelled spot that we could not read

    def search(pattern: str):
        return re.search(pattern, text)

    # --- dates (each anchored on its label) ---
    for key, label in DATE_LABELS.items():
        m = search(label + DATE)
        if not m:
            continue
        day = _read_date(m, m.lastindex - 2)
        if day is None:
            unread += 1
        else:
            facts[key] = _fact(day, m.group(0))

    m = search(r"نشاط ليوم واحد بتاريخ\s+" + DATE)  # a one-day activity starts and ends the same day
    if m:
        day = _read_date(m)
        if day is None:
            unread += 1
        else:
            facts["start_date"] = facts["end_date"] = _fact(day, m.group(0))

    # duration_days is derived from the two stated dates (inclusive: 31 Dec to 14 Jan = 15 days).
    # Its quote is the text from the start phrase to the end phrase, which is a real slice of the post.
    start, end = facts.get("start_date"), facts.get("end_date")
    if start and end and end.value >= start.value:
        first, last = text.find(start.quote), text.find(end.quote)
        if start.quote == end.quote:  # a one-day activity
            span = start.quote
        elif 0 <= first < last:
            span = text[first:last + len(end.quote)]
        else:
            span = None
        if span:
            facts["duration_days"] = _fact((end.value - start.value).days + 1, span)

    m = search(r"آخر يوم للتقديم\s+" + DATE + TIME)
    if m:
        day = _read_date(m)
        if day is None:
            unread += 1
        else:
            date_part = re.match(r"آخر يوم للتقديم\s+" + DATE, m.group(0)).group(0)  # the quote without the time
            facts["deadline_date"] = _fact(day, date_part)
            if m.group(4):
                instant = datetime(day.year, day.month, day.day, int(m.group(4)), int(m.group(5)), tzinfo=RIYADH)
                facts["deadline_instant"] = _fact(instant, m.group(0))

    # An update post may give the new deadline only in its first sentence:
    # "مُدد آخر يوم للتقديم من 12 أكتوبر 2026 إلى 16 أكتوبر 2026". The second date is the new deadline.
    # (A deadline stated in the body wins; the old date in this sentence is never read as a fact.)
    if "deadline_date" not in facts and (m := search(r"آخر يوم للتقديم\s+من\s+" + DATE + r"\s+إلى\s+" + DATE)):
        day = _read_date(m, 4)
        if day is None:
            unread += 1
        else:
            facts["deadline_date"] = _fact(day, m.group(0))

    # --- fee: only an explicit amount or an explicit "free"; silence means unknown ---
    m = search(r"رسوم المشاركة\s+(\d+(?:[.,]\d+)?)\s+ريال")
    if m:
        amount = float(m.group(1).replace(",", "."))
        facts["fee_sar"] = _fact(int(amount) if amount.is_integer() else amount, m.group(0))
    elif (m := search(r"(?<!لم تُحدد )المشاركة مجانية|التسجيل مجاني")):
        facts["fee_sar"] = _fact(0, m.group(0))

    # --- delivery mode, city, attendance ---
    if (m := search(r"البداية حضورية في\s+" + CITY + r"[^.\n؛]*?جلسة متابعة عن بعد")):
        mode, city_quote = "hybrid", _sentence(text, m.start(), m.end())
        facts["physical_attendance_required"] = _fact(True, city_quote)
        # "يتطلب إكمال البرنامج حضور اللقاء الأول في الموقع": finishing needs the first meeting on site,
        # so taking part entirely remotely is not allowed.
        if (r := search(r"يتطلب إكمال البرنامج حضور اللقاء الأول في الموقع")):
            facts["remote_participation_allowed"] = _fact(False, r.group(0))
    elif (m := search(r"عن بعد بالكامل")):
        mode, city_quote = "online", _sentence(text, m.start(), m.end())
        facts["remote_participation_allowed"] = _fact(True, city_quote)
    elif (m := search(r"(?:الحضور في|العمل حضوري داخل مقر\s+[^.\n؛]*?\s+في)\s+" + CITY)):
        mode, city_quote = "in_person", _sentence(text, m.start(), m.end())
        facts["physical_attendance_required"] = _fact(True, city_quote)
    else:
        mode = None
    if mode:
        facts["delivery_mode"] = _fact(mode, city_quote)
        if mode != "online":
            city = CITY_ALIASES.get(m.group(m.lastindex), m.group(m.lastindex))
            facts["city"] = _fact(city, city_quote)

    # --- opportunity type ---
    for kind, pattern in TYPES:
        if (m := search(pattern)):
            facts["opportunity_type"] = _fact(kind, m.group(0))
            break

    # --- registration status ---
    for status, pattern in STATUSES:
        for m in re.finditer(pattern, text):
            sentence = _sentence(text, m.start(), m.end())
            # "تقرر العدول عن الإلغاء": the cancellation was withdrawn. The word is there, the meaning is the opposite.
            if status == "cancelled" and re.search(r"العدول عن الإلغاء|عدول عن الإلغاء", sentence):
                continue
            facts["registration_status"] = _fact(status, sentence)
            break
        if "registration_status" in facts:
            break

    # --- organizer and title ---
    # The sender's name always appears in the text, and it is the organizer.
    organizer = row.source_name.strip()
    if organizer and organizer in text:
        facts["organizer"] = _fact(organizer, organizer)
    # The title is the «quoted» phrase that is not the organizer ("برنامج «المنظم» لهذا الموسم «العنوان»").
    for m in re.finditer(r"«([^»]+)»", text):
        if m.group(1).strip() != organizer:
            facts["title"] = _fact(m.group(1), m.group(1))
            break

    # --- skills and requirements ---
    skills = [(m.group(1).strip(), _sentence(text, m.start(), m.end()))
              for m in re.finditer(r"معرفة\s+(.+?)\s+مطلوبة", text)]
    if skills:
        facts["required_skills"] = _fact([name for name, _ in skills], skills[0][1])  # a skill "nice to have" is not here
    mandatory = [_sentence(text, m.start(), m.end()) for m in re.finditer(r"يشترط[^.\n؛]*", text)]
    if mandatory:
        facts["mandatory_requirements"] = _fact(mandatory, mandatory[0])
    preferred = [_sentence(text, m.start(), m.end()) for m in re.finditer(r"ميزة إضافية وليست شرطاً", text)]
    if preferred:
        facts["preferred_requirements"] = _fact(preferred, preferred[0])

    # --- link ---
    if (m := search(r"https?://[^\s)\]»]+")):
        facts["application_url"] = _fact(m.group(0).rstrip(".,؛،"), m.group(0).rstrip(".,؛،"))

    # --- a date we saw under a label but could not read is flagged, never guessed ---
    if unread:
        warnings.append(UNPARSED_DATE)

    return Announcement(
        source_id=row.source_id,
        published_at=datetime.fromisoformat(row.published_at),
        content=text,
        facts=facts,
        warnings=warnings,
    )
