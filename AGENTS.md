# AGENTS.md — DrAutoApply

Behavioral guidelines and project-specific rules for working in the **DrAutoApply (AutoApply AI)** repository.

> **Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

---

## Part 1: Behavioral Guidelines

### 1. Think Before Coding

Don't assume. Don't hide confusion. Surface tradeoffs.

Before implementing:
* State your assumptions explicitly. If uncertain, ask.
* If multiple interpretations exist, present them — don't pick silently.
* If a simpler approach exists, say so. Push back when warranted.
* If something is unclear, stop. Name what's confusing. Ask.

### 2. Simplicity First

Minimum code that solves the problem. Nothing speculative.

* No features beyond what was asked.
* No abstractions for single-use code.
* No "flexibility" or "configurability" that wasn't requested.
* No error handling for impossible scenarios.
* If you write 200 lines and it could be 50, rewrite it.
* Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

### 3. Surgical Changes

Touch only what you must. Clean up only your own mess.

When editing existing code:
* Don't "improve" adjacent code, comments, or formatting.
* Don't refactor things that aren't broken.
* Match existing style, even if you'd do it differently.
* If you notice unrelated dead code, mention it — don't delete it.

When your changes create orphans:
* Remove imports/variables/functions that **your** changes made unused.
* Don't remove pre-existing dead code unless asked.

**The test:** Every changed line should trace directly to the user's request.

### 4. Goal-Driven Execution

Define success criteria. Loop until verified.

Transform tasks into verifiable goals:
* "Add validation" → "Write tests for invalid inputs, then make them pass"
* "Fix the bug" → "Write a test that reproduces it, then make it pass"
* "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

*These guidelines are working if: fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.*

---

## Part 2: DrAutoApply Project Rules

### Non-Negotiable Invariants
* **100% Local Privacy:** Never add external cloud LLM or third-party API calls. Local inference runs via `OLLAMA_URL` (`http://localhost:11434`) or `LLAMA_CPP_URL` (`http://localhost:8080`) in `backend/app/config.py` and `backend/app/services/llm_client.py`, with offline heuristic fallbacks.
* **Submission Safety:** Never weaken or bypass `HEADED_BROWSER`, `PAUSE_BEFORE_SUBMIT` (`backend/app/config.py`), or `should_pause_for_review` (`backend/app/services/playwright_engine.py`). Applications must pause for user confirmation before submission unless explicitly configured otherwise.
* **Sensitive Local State:** Never commit, hardcode, or expose credentials, `.browser_state/*.json` session files, `uploads/` user documents, or `jobs.db`.

### Architecture Map
* **Entrypoint:** `run.py` launches Uvicorn for `backend.app.main:app` on `http://127.0.0.1:8000`.
* **Backend (`backend/app/`):**
  * `main.py`: Initializes DB tables, runs `migrate.run_migrations()`, seeds default profile, mounts routers and static `frontend/`.
  * `models.py` & `schemas.py`: SQLAlchemy ORM models and Pydantic schemas.
  * `routes/`: FastAPI endpoints (`applications`, `documents`, `profile`, `automation`, `settings`, `credentials`, `crawler`, `analytics`, `tailoring`, `resume_tailor`, `ws`).
  * `services/`: Core logic (`crawler.py`, `matcher.py`, `playwright_engine.py`, `recovery_engine.py`, `agent_loop.py`, `llm_client.py`, `doc_parser.py`, `fit_scorer.py`, `job_analyzer.py`, `learning_engine.py`, `document_tailor.py`, `resume_tailor_agent.py`).
  * `services/portal_strategies/`: ATS-specific adapters subclassing `BasePortalStrategy` and registered in `get_strategy()` in `backend/app/services/portal_strategies/__init__.py`.
* **Frontend (`frontend/`):** Vanilla HTML/CSS/JS (`index.html`, `demo-form.html`, `css/styles.css`, `js/*.js`) served directly via FastAPI `StaticFiles`. There is **no** Node/npm build step.
* **Scratch Scripts (`scratch/`):** Keep one-off DOM/ATS probing scripts in `scratch/`, never inside `backend/`.

### Database & Migration Rule
* `Base.metadata.create_all(bind=engine)` creates missing tables but does **not** alter existing SQLite tables.
* Whenever adding columns or tables to `backend/app/models.py`, also add idempotent `ALTER TABLE` / `CREATE TABLE IF NOT EXISTS` entries to `migrate.py` (which runs automatically at startup) and keep `SCHEMA.sql` consistent.

### Commands (Windows / Local Venv)
* **Run server:** `venv\Scripts\python.exe run.py`
* **Run backend tests:** `venv\Scripts\pytest.exe backend/tests/test_backend.py`
* **Note on tests:** `backend/tests/test_backend.py` uses `TestClient(app)` against the configured database (`jobs.db` unless `DATABASE_URL` is overridden). Avoid destructive operations on user data, and verify created test records are cleaned up.
