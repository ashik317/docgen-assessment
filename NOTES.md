# NOTES: how a `/generate` request flows (Part 1)

This describes the code as I received it, before any fixes.

1. **`app/main.py` → `generate()`**: FastAPI parses the JSON body into `ApplicationRequest` (`app/models.py`). The model only checked types, so empty `items`, negative amounts and impossible dates such as `2026-02-30` were accepted.
2. `request.model_dump()` turns the model into a plain dict, which goes to **`services.build_context(data)`**.
3. `build_context` copies and cleans fields into a `context` dict for the template. It formats the date (`utils.format_date`) and each amount (`utils.format_amount`), and computes the total (`utils.calculate_total`) and the item count.
4. **`services.render_document(context)`** loads `templates/application_template.docx` with `docxtpl` (Jinja2 tags inside Word XML), renders the context and saves the file as `output/<safe_filename(name)>.docx`.
5. Back in `generate()`, **`db.save_document(...)`** inserts a row (name, path, total, `created_at`) into SQLite `documents.db`. The response returns the id, path and formatted total.
6. `db.init_db()` ran **at import time** of `main.py` and created the table if it was missing.

## Risks I saw in the design

- **Shared state between requests:** `build_context(data, context={})` uses a mutable default argument, so one applicant's data (e.g. remarks) can leak into the next applicant's document. This is a privacy problem.
- **SQL built with f-strings** in `search_documents`: SQL injection through `/documents?name=`.
- **File names derived only from the name:** collisions overwrite other people's documents (every Bangla name maps to `output/.docx`).
- **No input validation:** garbage in, official-looking document out.
- **User text inserted into Word XML unescaped:** `&` and `<` silently drop content or corrupt the file.
- **Money stored and summed as binary `float`** (0.1 + 0.2 = 0.30000000000000004).
- **File and DB writes are not atomic:** if the DB insert fails after the file is written, an orphan file remains.
- **Jinja ignores undefined template variables silently**, so a template typo (`amount_dispaly`) gives an empty cell instead of an error.
- **No authentication** on `/documents`, which lists every applicant's personal data.