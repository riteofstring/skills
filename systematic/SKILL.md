---
name: systematic
description: Create and run a resumable, step-by-step checklist driven by a Python script that launches a fresh subagent per item (Claude, Codex, Antigravity, or custom CLI) and refuses to advance until each item emits a verified completion payload. Use for large multi-item reviews, multi-page PDF proofreading, batch edits, or repeatable audits that need strict item-by-item tracking, resumability, or runner-executed verification.
---

# Systematic

A general-purpose, zero-dependency **Python 3.11+** runner (`scripts/check_runner.py` in this skill's folder, normally `~/.agents/skills/systematic/scripts/check_runner.py`) that executes any user-editable TOML or JSON checklist **one item at a time**, launching a **fresh subagent** (`claude`, `codex`, `agy`, `custom`) or direct `shell` check per item and refusing to advance past unresolved runner/schema errors until the item emits a schema-validated `done: true` completion payload. (If an item's optional `verify_cmd` fails, it is recorded as `FAIL`; enable `stop_on_fail = true` and `stop_on_blocked = true` for prerequisite-dependent workflows where failures or `NEEDS_USER` must halt subsequent steps.)

## When to use `systematic` vs. prompt directly

Each LLM item starts a fresh CLI process (~5–15s startup overhead per item plus TOML setup). Use this rule of thumb (a heuristic — item size and auditability needs matter more than raw count):

- **Prompt an agent directly when:**
  - The task is small and ad-hoc (**under ~8 short items or files**). On a 6-file (~40-line) benchmark, a single direct prompt found the same 4/4 defects in 14.6s vs. 61.8s for `systematic` (4.2× faster, zero TOML setup), though the direct prose summary miscounted the total.
  - The core work is **holistic cross-file reasoning** where one agent needs to hold all files in context at once.
- **Use `systematic` when:**
  - You want **proven structural benefits**: resumability (`--resume`), per-item audit logs, exact status counts, deterministic exit codes (`0`/`1`/`2`/`3`), runner-executed `verify_cmd` / `runner = "shell"` gates, or a repeatable checklist checked into git.
  - The task is **large (~8+ items or long multi-page PDFs)** where fresh per-item context is expected to reduce skimming (note: recall gains on long documents are expected from context isolation, not yet proven by the 6-file benchmark).
  - For large cross-file audits, put authoritative rules/source-of-truth paths in top-level `context` and add a closing `[[post_items]]` synthesis check.

## Why a script instead of one long prompt

Python owns the outer loop instead of trusting one long context window:

1. Expands `[[items]]`, then `[[generators]]` (`pdf_pages`, `glob`, `lines`), then `[[post_items]]` up front against one consistent working directory.
2. Launches a fresh CLI subagent (`claude`, `codex`, `agy`, or a `custom` command) with only the shared `context` (if any) and the current item's instructions and target.
3. Validates that the subagent exited cleanly and returned a valid JSON payload with `done: true`, matching `item_id`, `status`, non-empty `summary`, and non-empty `evidence`.
4. If `verify_cmd` is configured on an item and the subagent reports `PASS` or `FIXED`, runs `verify_cmd` directly in Python and flips non-zero exits into `FAIL`.
5. Halts immediately on unresolved runner/schema errors (unless `--continue-on-error` is passed), atomically saves `state.json`, and updates `report.md` (with an **Actionable Findings** roll-up sorted by severity) after every item.

## What the script guarantees — and what it does not

- **Guarantees:** No item is silently skipped; every item runs in a fresh process; unresolved runner/schema errors halt the run by default; every completed item has a schema-validated status, summary, and agent-reported evidence; any `verify_cmd` is actually executed by the runner; runs are PID-locked, resumable without overwriting prior state, and leave full per-item logs.
- **Does not guarantee:** That the subagent's unverified judgment or reported evidence is factually infallible (non-empty strings are checked for structure, not truth), or that per-item isolation automatically improves recall on small tasks. For high-stakes checks, choose a strong model, add `verify_cmd` where possible, write concrete `evidence_required` prompts, and review `Actionable Findings` in `report.md`.
- **Not exactly-once in `edit` mode (clean git tree recommended):** Retrying an edit item after a timeout or malformed completion payload can re-run a mutation that already happened, and a `FAIL` from `verify_cmd` leaves the edited file on disk. Start `edit`-mode runs from a clean git working tree or checkpoint commit (so failed edits can be reverted cleanly via `git checkout -- <target>`), write idempotent edit prompts, and note that `edit`-mode items default to `retries = 0` unless explicitly overridden.

## Quick start

Requires **Python 3.11+** (`tomllib` is in the standard library; no `pip install` needed).

```bash
RUNNER=~/.agents/skills/systematic/scripts/check_runner.py

# 1. Verify installed subagent CLIs (add --smoke to run a live 1-item check)
python3 "$RUNNER" doctor
python3 "$RUNNER" doctor --smoke --runner claude

# 2. Scaffold an editable TOML checklist from examples/ (basic | audit | pdf | edit)
python3 "$RUNNER" init ./my-checks.toml --template basic

# 3. Preview every expanded item (items -> generators -> post_items)
python3 "$RUNNER" list ./my-checks.toml

# 4. Dry-run without creating files or launching subagents
python3 "$RUNNER" run ./my-checks.toml --dry-run

# 5. Run step-by-step (uses [defaults].runner unless overridden)
python3 "$RUNNER" run ./my-checks.toml --runner claude --model claude-sonnet-5-5

# 6. Resume an interrupted run (default run folder: ./.systematic-runs/<slug>-<ts>-<id>)
python3 "$RUNNER" run ./my-checks.toml --resume ./.systematic-runs/<run-id>
python3 "$RUNNER" run ./my-checks.toml --resume ./.systematic-runs/<run-id> --rerun-failed
```

### Common flags for `run`

- `--runner claude|codex|agy|shell|custom`, `--model MODEL`, `--effort LEVEL`, `--mode read-only|edit` (note: `--runner` never overrides explicit per-item `runner = "shell"`, and `--mode edit` never widens an explicit per-item `mode = "read-only"`)
- `--working-dir DIR` (defaults to `[defaults].working_dir` resolved relative to the checklist file, or the checklist file's directory; used for both generator expansion and subagent `cwd`)
- `--run-dir DIR` (refuses to overwrite an existing `state.json`), `--resume DIR`, `--rerun-failed` (requires `--resume`)
- `--only id1,id2`, `--retries N`, `--timeout SECONDS`
- `--stop-on-fail` (stop on first `FAIL`), `--stop-on-blocked` (stop on first `NEEDS_USER`, useful for sequential/prerequisite checklists), `--continue-on-error`, `--dry-run`

## Choosing a subagent runner

Set the default in `[defaults]` inside the checklist TOML, or override at the CLI:

| Runner | CLI used | `read-only` mode | `edit` mode | Notes |
| --- | --- | --- | --- | --- |
| `claude` (default) | `claude -p --output-format json --json-schema ... --no-session-persistence` (prompt on stdin) | `--permission-mode dontAsk --allowedTools <list> --disallowedTools Edit,Write,NotebookEdit` (default `Read,Grep,Glob`) | `--permission-mode acceptEdits` (plus `--allowedTools` if configured) | Reads PDF pages natively via `Read` (`pages="N-M"`). In both modes, add explicit patterns to `allowed_tools` when subagents need shell/web tools (e.g., `Bash(npm *)`, `Bash(node *)`, `WebFetch`, `Bash(curl *)`). |
| `codex` | `codex exec --skip-git-repo-check --output-schema ... -o ... -` | `-s read-only` | `-s workspace-write` | Works in non-git folders; writes final JSON via `-o`. No native PDF reader — for `pdf_pages`, install `pdftotext` or pre-extract pages to text files. |
| `agy` | `agy -p --output-format json --json-schema ... --disable-slash-commands -- <prompt>` | `--mode plan` | `--mode accept-edits` | Single-turn headless run. For `pdf_pages`, pre-extract pages or use `claude`. |
| `shell` | Direct `verify_cmd` argv (no LLM call) | Runs `verify_cmd` | Runs `verify_cmd` | Deterministic, zero-token checks (e.g., `git status`, `npm test`, `node --check`). Requires `verify_cmd`; exit `0` → `PASS`, non-zero → `FAIL`. |
| `custom` | `defaults.custom_cmd` argv list | User-controlled | User-controlled | Placeholders: `{prompt}`, `{prompt_file}`, `{schema_file}`, `{output_file}`, `{item_id}`, `{working_dir}`, `{model}`, `{effort}`, `{mode}`. Escape literal braces as `{{` / `}}`. |

## Checklist format (TOML)

Checklists are plain TOML (or JSON) files. Execution order is always **`[[items]]` → `[[tasks]]` → `[[generators]]` → `[[post_items]]`**. `init` copies starter templates directly from `examples/` (`basic.toml`, `audit.toml`, `pdf-proofread.toml`, `batch-edit.toml`). Item IDs, task IDs, and `id_prefix` values must match `^[A-Za-z0-9][A-Za-z0-9._-]*$` (no `/` or `..`).

### Major tasks with shared subagent sessions (`[[tasks]]`)

When a major task has many sub-items that share the same files/context (e.g., checking individual metrics one by one), group them under `[[tasks]]` with `session = "shared"` (supported on `claude` and `custom`). Python launches **one subagent per task** (`--session-id` on the first item, `--resume` on subsequent items) and still enforces the exact same `done: true` completion gate after **every** sub-item before triggering the next one:

```toml
[[tasks]]
id = "task-a"
title = "Task A — shared subagent"
session = "shared"                       # shared (default in [[tasks]]) | fresh
context = "Optional task-level context."

[[tasks.items]]
id = "a-1"
title = "Sub-item 1"
check = "Check metric 1."

[[tasks.items]]
id = "a-2"
title = "Sub-item 2"
check = "Check metric 2."
```

Each `[[tasks]]` block can contain `[[tasks.items]]` and/or `[[tasks.generators]]`, plus optional task-level `runner`, `model`, `effort`, `mode`, and `allowed_tools`. Moving to the next `[[tasks]]` block starts a fresh subagent.

```toml
name = "My Systematic Check"

# Optional shared preamble injected into every item prompt (and hashed for --resume freshness)
context = """
Authoritative pricing lives in products/pricing.csv. Flag any file that disagrees with it.
"""

[defaults]
runner = "claude"                        # claude | codex | agy | shell | custom
model = ""                               # optional; empty uses the CLI's default model
effort = "medium"                        # optional; empty omits the flag
mode = "read-only"                       # read-only | edit
allowed_tools = ["Read", "Grep", "Glob"] # optional (used by claude)
retries = 1                              # defaults to 1 in read-only mode, 0 in edit mode
timeout_seconds = 300                    # per-item timeout
stop_on_fail = false                     # true stops on the first FAIL
stop_on_blocked = false                  # true stops on the first NEEDS_USER

[[items]]
id = "check-1"
title = "Short human-readable name"
target = "README.md"                     # optional
check = "Exact instructions for what the subagent must verify."
action = "Report findings only. Do not edit files."
evidence_required = "Cite exact file paths, line numbers, or command outputs."
# verify_cmd = ["node", "--check", "{target}"]  # optional runner-executed verification argv

[[post_items]]
id = "post-synthesis"
title = "Cross-item synthesis / final integration check"
check = "Read the prior run report.md and check for cross-item contradictions or run final tests."
action = "Report cross-item findings only."
evidence_required = "Cite the item IDs or command outputs verified."
```

`[[post_items]]` use the exact same schema as `[[items]]`, run **after** all `[[items]]` and `[[generators]]`, and automatically receive the current run's `report.md` and `state.json` paths in their prompt.

### Generators (`[[generators]]`)

All generator types accept these common keys:
- `type` (required: `"glob"`, `"pdf_pages"`, or `"lines"`)
- `check` (required: instruction template)
- `title_template` (optional: item title template — note: `title_template`, not `title`)
- `id_prefix`, `action`, `evidence_required`, `verify_cmd` (optional)
- Per-generator overrides: `runner`, `model`, `effort`, `mode`, `allowed_tools`

Per-type keys & placeholders:
- **`type = "glob"`**: `pattern` (required), `exclude` (optional list of glob patterns, e.g. `["**/*.test.ts", "**/dist/**"]`). Item IDs are derived from the normalized relative path (not list index), so adding/removing files does not shift unrelated IDs on `--resume`. Placeholders: `{path}`, `{abs_path}`, `{name}`, `{stem}`, `{index}`, `{target}`, `{working_dir}`, `{item_id}`.
- **`type = "pdf_pages"`**: `pdf` (required), optional `page_count`, `start_page`, `end_page`, `pages_per_chunk` (default `1`). Auto-detection uses `pdfinfo` or macOS `mdls`; if neither is available, set `page_count = N` explicitly. Use `runner = "claude"` for native page-range reading (`pages="{page_start}-{page_end}"`). Text extraction (`pdftotext`) covers textual proofreading only and cannot verify visual layout. Placeholders: `{pdf}`, `{pdf_name}`, `{page_start}`, `{page_end}`, `{page_label}`, `{index}`, `{target}`, `{working_dir}`, `{item_id}`.
- **`type = "lines"`**: `file` (required — one item per non-empty non-`#` line). Item IDs are derived from a normalized line slug + short hash (not line number), so inserting or deleting lines does not shift unrelated IDs on `--resume`. For URL checks with `claude`, add `"WebFetch"` or `"Bash(curl *)"` to `allowed_tools`. Placeholders: `{line}`, `{index}`, `{target}`, `{working_dir}`, `{item_id}`.

Copyable `glob` and `lines` examples:

```toml
[[generators]]
type = "glob"
id_prefix = "doc"
pattern = "docs/**/*.md"
exclude = ["docs/archive/**"]
title_template = "Audit {path}"
check = "Read {path} and verify all relative links resolve."

[[generators]]
type = "lines"
id_prefix = "url"
file = "urls.txt"
allowed_tools = ["Read", "WebFetch"]
title_template = "Verify {line}"
check = "Fetch {line} and confirm it returns a valid page with no broken title."
```

In any generator template, `verify_cmd`, or `custom_cmd`, escape literal curly braces as `{{` and `}}`.

### Resume freshness, cost & time guidance

- **Resume freshness:** `state.json` hashes each item's effective prompt, shared `context`, `verify_cmd`, and settings — **not** target file or PDF contents. If you edit the underlying PDF or source files after a run, start a fresh run rather than resuming old `PASS` results.
- **Cost & time:** Each item launches a fresh subagent (so a 40-page PDF at `pages_per_chunk = 1` runs 40 calls). Tune `pages_per_chunk` (1 for strict proofreading, 2–3 for lighter passes) and pick a lighter model when appropriate; run `list` and `--dry-run` first to confirm item count.

## Completion contract

Every subagent must return a JSON object matching `result-schema.json`:

- `item_id`: must equal the exact item ID being checked.
- `done`: must be boolean `true`.
- `status`: `"PASS"`, `"FAIL"`, `"FIXED"`, or `"NEEDS_USER"`.
- `summary`: non-empty one-to-three sentence summary.
- `evidence`: non-empty agent-reported proof (quotes, page/line numbers, or observed command outputs).
- `findings`: list of `{ location, issue, severity, suggestion }` (empty list if none).
- `actions_taken`: list of actions performed (empty list for read-only checks).

All retry attempts and any `verify_cmd` runs are appended to `items/<id>.log`.

## Exit codes

- `0`: Every item completed with `PASS` or `FIXED` (nothing pending, failed, blocked, or errored).
- `2`: Every item completed cleanly (nothing pending or errored), with one or more `FAIL` or `NEEDS_USER`.
- `3`: Incomplete run — one or more items remain `PENDING` (e.g., `--only`, `--stop-on-fail`, `--stop-on-blocked`, or stale excluded items), with no `ERROR`.
- `1`: Configuration error or one or more items ended in `ERROR`.

## Agent workflow when this skill is invoked

1. Check whether `systematic` is a good fit (~8+ items, long PDF, batch edits needing `verify_cmd`, or a resumable/auditable run). If it is a small ad-hoc check (under ~8 short items), suggest prompting directly instead unless the user specifically wants a saved checklist/report.
2. Clarify what should be checked or edited (`read-only` vs. `edit`), any shared `context` / source-of-truth files, whether a closing `[[post_items]]` check or `verify_cmd` is needed, and which runner/model to use (default `claude`).
3. Create or update the project's checklist `.toml` file (start from `init --template basic|audit|pdf|edit`) and run `check_runner.py list <checklist.toml>` to confirm the exact expanded item list before spending tokens.
4. **Run long checklists in the background** (e.g. a background shell task or `nohup python3 "$RUNNER" run <checklist.toml> > run.log 2>&1 &`) so shell timeouts do not cut off multi-item runs. Capture the `Run directory:` line printed immediately at startup, monitor `report.md`, and resume with `--resume <run-dir>` if interrupted. Summarize `Actionable Findings` from `report.md`.
