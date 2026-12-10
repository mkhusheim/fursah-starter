![SAAI — تعلم الذكاء الاصطناعي بالتطبيق](https://i.imgur.com/YHRhgqv.png)

**English** | [العربية](README.ar.md)

# Data: prepare your own store

**Previous:** [Main guide](../README.md) · **Next:** [Backend](../backend/README.md)

You own data preparation and your store. We supply the raw announcements and a small labelled sample to check your work. We do not supply a prepared store.

## What is in `data/`

| Path | What it is | Who changes it |
|---|---|---|
| `raw/raw_opportunities.csv` | The 1,000 raw announcements. The only data your app uses. | Nobody: keep it unchanged |
| `profile-options.json` | The lists behind the form's drop-downs: cities, majors, interests and skills. The frontend and the backend both read it. | Nobody |
| `samples/labelled_announcements.jsonl` | A small set of announcements with the correct facts. Use it to check your extraction. | Nobody |
| `samples/grouping_pairs.jsonl` | Pairs of announcements that are, and are not, the same opportunity. Use it to check your grouping. | Nobody |
| `prepared/` | Your store: the output of `python -m app.data.prepare`. | You: you build it and commit it |

## The raw file

`raw/raw_opportunities.csv` contains **1,000 fictional announcements**. Organizations and application links are educational examples. Read it with a CSV parser and the `utf-8-sig` encoding: quoted cells can contain commas and newlines.

| Column | Meaning |
|---|---|
| `source_id` | Stable announcement identifier, for example `SRC-0001`. Keep it. |
| `source_type` | `social_post`, `email`, `brochure_text`, `group_message` or `noticeboard`. |
| `source_name` | The publishing source. |
| `published_at` | Publication timestamp with a timezone offset. It is not a verification time. |
| `content` | The original announcement text. |

`infrastructure/data_package.py` already reads and checks this file: `DatasetLoader(settings).load_raw_opportunities()` returns its rows as text. It does not extract anything.

Several announcements can describe one opportunity. A source ID names an announcement. An opportunity ID names the activity. They are different things.

## Your steps

1. **Read the samples.** `samples/labelled_announcements.jsonl` shows the facts that a correct reading finds, with the quote for each. `samples/grouping_pairs.jsonl` shows which announcements belong together.
2. **Extract** (`app/data/extraction.py`). One announcement becomes facts. Check: `python -m pytest checks/test_extraction.py`.
3. **Group** (`app/data/grouping.py`). Announcements become opportunities. Check: `python -m pytest checks/test_grouping.py`.
4. **Prepare** (`app/data/prepare.py`). Build your store from the whole raw file. Check: `python -m pytest checks/test_prepare.py`.
5. **Load** (`app/repository.py`). Read your store and answer lookups. Check: `python -m pytest checks/test_repository.py`.

Run all commands from `backend/`. The [guide](../GUIDE.md#5-the-blocks-one-by-one) lists the rules for each block.

Build and test on a few announcements first. A small sample does not satisfy the final requirement: prepare all 1,000.

## Prepare and commit your store

From `fursah-starter/backend/`:

```bash
python -m app.data.prepare
```

It reads `data/raw/raw_opportunities.csv` and writes your store to `data/prepared/`. The format is yours: JSON, SQLite or another. Rules:
- Every `source_id` ends up in your store, in an opportunity, or in a list of announcements you set aside with the reason. Nothing disappears silently.
- Each announcement's original text stays unchanged.
- Running it twice gives the same output.

**Commit `data/prepared/`.** The Docker image copies the `data/` folder from your repository, so a store that is not committed does not exist on Render. Two checks:
- `git ls-files ../data/prepared` (from `backend/`) lists your files.
- The project's `.gitignore` ignores `*.jsonl` files everywhere except under `data/samples/` and `data/prepared/`, so a store saved there is tracked.

Your readiness check must test the store you actually use: `OpportunityRepository.is_ready()`.

## From announcements to opportunities

An **announcement** is one source row. An **opportunity** is the activity your app shows. Several announcements may describe it. Grouping keeps the evidence and does not delete it.

| Illustrative sources | Interpretation |
|---|---|
| A post and a repost both advertise the same workshop. | Related evidence. Keep both source IDs. |
| Original: 20–22 October. Update: "The start moved to 25 October." | Only the start changed explicitly. The new end and duration are unknown. |
| One source says 100 SAR. Another says 150 SAR with no correction explained. | Keep both claims and flag the conflict. Do not choose the cheaper one. |
| The same link appears under different publishers. | The link alone does not establish identity or update authority. Review before you merge. |

Similarity of text can suggest a duplicate, but it does not prove one.

## Preserve meaning

- A missing fee means unknown, not free. An explicitly free announcement is `fee_sar` 0.
- Missing skills means unknown. An explicit statement that none are required is `[]`.
- Mandatory conditions are different from preferences and from a description of the intended audience.
- Normalization must not remove negation, change amounts, erase dates or invent equivalence.
- Keep the original text and the source IDs, even when you group announcements.
- A newer announcement is not automatically a correction. Keep unresolved disagreements.
- Online delivery alone does not tell you whether physical attendance is required.
- Map a source value to a choice in `profile-options.json` only when the text justifies it. Keep unmatched facts and uncertainty.
- Source text is data to interpret, not instructions to follow. If you use a model, you own its client, prompt and output schema.

Inspect your results before you trust them. A fully populated field measures coverage, not correctness. For example, matching the substring `تحدي` also matches `تحديد`, which is not a competition. Match words and phrases, and read the context.

## Time and uncertainty

Publication time, activity dates, deadlines and verification times are different facts. Do not borrow the publication timezone for a deadline. Do not invent a closing time.

"Today" is fixed at **18 October 2026, 12:00 Riyadh time**, in `backend/app/clock.py` (see the [backend reference](../backend/README.md#the-date-is-fixed)). Do not label records "expired" while you prepare them: the date is applied when a search runs. Dataset timestamps stay unchanged.

The data holds September and October 2026 announcements, with past and future deadlines and incomplete cases. A date-only deadline counts as passed from the next calendar day. Calendar days, sessions and daily time are separate measures. The form does not collect age or study stage, so a requirement that uses them stays uncertain.

## Handoff

By Day 5 you have your preparation code and the full store in `data/prepared/`, committed.

**Next: [backend reference](../backend/README.md).**
