# CHANGES

Each bug is fixed in its own commit (see `git log`). The first commit is the original code. All tests pass (`pytest`: 43 passed). I did **not** change any existing test; I only **added** tests (`test_render.py`, `test_api.py`, `test_migration.py`, and new cases at the end of `test_utils.py` and `test_db.py`).

## Part 2: Bugs

### Reported by users

| # | Symptom | Where | Root cause | Fix |
|---|---|---|---|---|
| 1 | Server does not start | `app/services.py`, import | Imported `docx_tpl`; the installed package is `docxtpl`, so importing failed with `ModuleNotFoundError`. | Corrected the import. |
| 2 | Total too small | `app/utils.py` `calculate_total` | Off-by-one: `range(len(items) - 1)` never added the last item. | Iterate over all items directly. |
| 3 | `2500.50` shown as `2,500` | `app/utils.py` `format_amount` | `int(amount)` truncated the decimals. | Format with `,.2f` on a 2-decimal `Decimal`. |
| 4 | Wrong date | `app/utils.py` `format_date` | `strftime("%d/%M/%Y")`: `%M` is **minutes**, so the month was always `00`. | Use `%m` (month). |
| 5 | No address → crash | `app/services.py` `build_context` | `address` is optional (`None`), but the code called `None.strip()` → HTTP 500. | `(data.get("address") or "").strip()`. |
| 6 | Name and file path mixed up | `app/db.py` `save_document` | INSERT columns were `(applicant_name, file_path, …)` but values were passed as `(file_path, applicant_name, …)`. | Pass values in column order. |
| 7 | Bangla-name document overwrites another | `app/utils.py` `safe_filename` | Only `[A-Za-z0-9]` was kept, so every Bangla name became `.docx`. Two English applicants with the same name also collided. | Fall back to `applicant` and add a random `uuid` suffix so every file name is unique. The ASCII filter is kept because it also blocks `/`, `\` and `..`. |
| 8 | Amount column empty | `templates/application_template.docx` | Template used `{{ item.amount_dispaly }}` (typo). Jinja renders undefined variables as empty instead of failing. | Fixed the spelling in the template. Added `test_render.py`, which renders a real document and checks the cells. |

### Found by reading the code (not reported)

| # | Problem | Where | Root cause | Fix |
|---|---|---|---|---|
| 9 | **One applicant's data appeared on another's document** (privacy) | `app/services.py` `build_context` | Mutable default argument `context={}` is created once and shared by every request. `remarks` was only set when present, so old remarks stayed. | New dict on every call, and `remarks` is always set. |
| 10 | Float errors in money (`0.30000000000000004` is in the production DB) | `app/utils.py` `calculate_total` | Summing binary floats. | Sum `Decimal(str(amount))` values, convert to float once at the end. |
| 11 | **SQL injection** in `/documents?name=` | `app/db.py` `search_documents` | SQL built with an f-string. `x' OR '1'='1` returned every record; `O'Brien` crashed with HTTP 500. | Bound parameter (`LIKE ?`) and escaped `%` / `_`. Added tests. |
| 12 | `&` and `<` disappeared from documents | `app/services.py` `render_document` | `render()` without autoescape inserted raw text into Word XML: `"A & B <Ltd>"` became `"A  B"`. | `render(context, autoescape=True)`. Added test. |
| 13 | DB connections leaked on errors | `app/db.py` | `close()` was only reached on success. | `contextlib.closing(...)` (in the migration commit). |
| 14 | Importing the app touched the real DB | `app/main.py` | `init_db()` ran at module level. | Moved into the FastAPI `lifespan` start-up hook (migration commit). |

## Part 3: Extensions (all five done)

1. **Validation:** in `app/models.py` with Pydantic. Invalid requests return HTTP 422 with a clear message:
   - `items` must not be empty
   - every amount must be > 0 (and finite)
   - `application_date` must be exactly `YYYY-MM-DD` (regex, because `strptime` alone accepts `2026-2-3`), a real date (`2026-02-30` is rejected), and not in the future
   - name and description must not be blank

   `sample_data/request_invalid.json` returns 422 with "not a real calendar date" and "greater than 0".
2. **Reference number:** optional field. The template has a new paragraph under the applicant name inside `{%p if reference_number %} … {%p endif %}`. `{%p %}` removes the whole paragraph, so without a reference there is no empty line and no "None".
3. **Currency:** optional, default `BDT`, must be 3 letters (otherwise 422). The template shows `{{ currency }}` before every amount and the total (`USD 15.75`). `amount_display` / `total_display` intentionally stay plain numbers, because the existing tests and existing API clients expect `"4,300.50"`. The `/generate` response only gained a new `currency` field, so nothing breaks.
4. **Migration and monthly report:**
   - New columns `application_date` and `currency`. On start-up, `init_db()` checks `PRAGMA table_info` and only **adds** missing columns (`ALTER TABLE … ADD COLUMN`). It back-fills old rows with `substr(created_at, 1, 10)` and `'BDT'`.
   - It runs in **one transaction** (rolled back on error), is safe to run repeatedly, and never deletes data. A test runs it twice on the legacy DB and checks every original value is unchanged.
   - `GET /reports/monthly?year=2026` returns all 12 months with `month`, `document_count`, `total_amount`. Grouping and summing are done **in SQL**: a recursive CTE builds months 1–12 and is LEFT JOINed to a `GROUP BY`.
   - I also added `totals_by_currency`. After the currency feature, December's `total_amount` (3240.75) adds 3200 BDT and 40.75 USD together, which is meaningless. I kept `total_amount` because the task asks for it.
5. **Download:** `GET /documents/{id}/download` returns the `.docx`, or 404 if the id or file does not exist. The resolved path must be **inside the output folder**, so a bad `file_path` in the DB can never expose other files on the server.

## Data quality in `legacy_documents.db` (found, not repaired)

1. **All 6 rows have `applicant_name` and `file_path` swapped.** They were written by bug 6, so `/documents` and search show wrong data for all historic records. The fix would be a one-time script: back up the DB, then in one transaction swap the two columns only where `applicant_name LIKE 'output/%.docx'`.
2. **Row 4 (Bangla name) points to `output/.docx`.** Because of bug 7 that file was overwritten, so the original document is lost.
3. **Row 5 has `total_amount = 0.30000000000000004`** (bug 10). A 0.30 BDT total is also implausible and should be checked against the source data.

## Not done / next steps

- Bonus: PDF output, AI summary and the data repair script. I prioritised correct, tested core work.
- Make file and DB writes atomic.
- The "not in the future" check uses the server's local date; I would pin `Asia/Dhaka`.
- Add authentication to `/documents` and download (personal data).

## Reproduce the submitted outputs

    cp sample_data/legacy_documents.db documents.db
    uvicorn app.main:app
    POST /generate with sample_data/request_new_fields.json
    GET  /reports/monthly?year=2026

The outputs are in `submission/`.
