---
name: systematic
description: Run a large or repeatable job as a checklist that a Python script, not the agent, walks one item at a time. Each item gets its own fresh subagent (Claude, Codex, Antigravity or any CLI) or a shell command, and must return a structured result before the next one starts, so no item is skipped or merged, interrupted runs resume, and the exit code and report give exact counts. Works for any list of discrete items, such as auditing files or docs, checking rows in a CSV or JSONL file, proofreading pages, batch edits or migrations, link checks, release checklists and research questions. Use when the user invokes systematic, or has roughly eight or more separate items that each need the same careful treatment and an auditable record. For one deliverable that needs a plan and review, use builder instead.
---

# Systematic

For Code Polishy `direct-only`, set `RUNNER` to the verified `check_runner.py`
from `scriptPaths`. Keep outputs outside the pinned tree. Do not use global
copies or repeat skill selection in workers.

**What it does that a plain agent does not:** a script owns the loop, not the
agent. The script lists every item up front, gives each one to a fresh
subagent (or a shell command), refuses to move on until that item returns a
well-formed result, and records it. An agent working through a long list in
one conversation can skip, merge or lose track of items; here every item is
accounted for, the run can resume after an interruption, and `report.md` and
the exit code say exactly what passed, failed or is still pending.

The runner is `scripts/check_runner.py` in this skill's folder (zero
dependencies, Python 3.11+). It takes a TOML or JSON checklist you can edit
and check into git.

## When to use it

Each LLM item starts a fresh CLI process (~5–15s overhead per item, plus
writing the checklist). Rule of thumb; item size and audit needs matter more
than raw count:

- **Prompt an agent directly when:**
  - The job is small and ad hoc (**under ~8 short items**). On a 6-file
    (~40-line) benchmark, one direct prompt found the same 4/4 defects in
    14.6s vs. 61.8s for `systematic`, though its prose summary miscounted the
    total.
  - The work is **one holistic piece of reasoning** that needs every file in
    one context.
- **Use `systematic` when** you need what it guarantees: every item run and
  recorded, `--resume`, per-item logs, exact status counts, deterministic exit
  codes, runner-executed `verify_cmd` / `shell` gates, or a repeatable
  checklist in git. Fresh per-item context is *intended* to reduce skimming on
  long jobs, but that has not been benchmarked yet; don't promise it.
- **Use `builder` instead** for one deliverable (a feature, a document, a
  migration plan) that needs a plan, a worker and a review. `systematic` is for
  many separate items given the same treatment. They compose: builder can use
  a systematic run as one of its checks.
- For cross-item audits, put source-of-truth paths in top-level `context` and
  add a closing `[[post_items]]` synthesis item.

## How the loop works

1. Expands `[[items]]`, `[[tasks]]`, `[[generators]]` (`glob`, `lines`,
   `records`, `pdf_pages`) and `[[post_items]]` up front, against one working
   directory.
2. Runs one item at a time. By default each item gets a new subagent process
   with only the shared `context` and that item's instructions and target.
   (Opt-in `[[tasks]]` with `session = "shared"` reuse one conversation across
   that task's items; see below.)
3. Requires a JSON result with `done: true`, the matching `item_id`, a valid
   `status`, and non-empty `summary` and `evidence`.
4. If the item has `verify_cmd` and reports success, the runner executes that
   command itself and turns a non-zero exit into `FAIL`. A `verify_cmd` that
   cannot run at all (missing program, timeout) is an `ERROR` and halts the run.
5. Halts on runner or schema errors (unless `--continue-on-error`), and saves
   `state.json` and `report.md` (with an **Actionable Findings** roll-up)
   after every item.

## What it guarantees, and what it does not

- **Guarantees:** no item is silently skipped; unresolved runner or schema
  errors halt the run by default; every completed item has a schema-checked
  status, summary and agent-reported evidence; every `verify_cmd` and `shell`
  item is actually executed by the runner; runs are PID-locked, resumable, and
  leave full per-item logs.
- **Does not guarantee:** that the agent's judgment or evidence is true.
  Evidence is checked for shape, not truth: an agent that writes "n/a" still
  passes. Only `verify_cmd` and `shell` items are verified by the runner. Nor
  does it guarantee better recall than one prompt. For high-stakes checks, use
  a strong model, add `verify_cmd` wherever a command can decide, write
  concrete `evidence_required` prompts, and read `Actionable Findings`.
- **Not exactly-once in `edit` mode:** retrying an edit item after a timeout
  or bad result can repeat a change, and a failed `verify_cmd` leaves the edit
  on disk. Start `edit` runs from a clean git tree, write idempotent edit
  prompts, and note that `edit` items default to `retries = 0`.

## Quick start

Requires **Python 3.11+** (`tomllib` is in the standard library; no `pip install` needed).

```bash
RUNNER=<this skill folder>/scripts/check_runner.py   # e.g. ~/.claude/skills/systematic/...

# 1. Verify installed subagent CLIs (add --smoke to run a live 1-item check)
python3 "$RUNNER" doctor
python3 "$RUNNER" doctor --smoke --runner claude

# 2. Scaffold an editable TOML checklist from examples/ (basic | audit | records | edit | pdf),
#    writing in the runner that matches your agent
python3 "$RUNNER" init ./my-checks.toml --template basic --runner codex

# 3. Preview every expanded item (items -> generators -> post_items)
python3 "$RUNNER" list ./my-checks.toml

# 4. Dry-run without creating files or launching subagents
python3 "$RUNNER" run ./my-checks.toml --dry-run

# 5. Run step-by-step (uses [defaults].runner unless overridden)
python3 "$RUNNER" run ./my-checks.toml --runner <claude|codex|agy|custom>

# 6. Resume an interrupted run (default run folder: <working dir>/.systematic-runs/<slug>-<ts>-<id>;
#    the working dir defaults to the checklist's folder)
python3 "$RUNNER" run ./my-checks.toml --resume ./.systematic-runs/<run-id>
python3 "$RUNNER" run ./my-checks.toml --resume ./.systematic-runs/<run-id> --rerun-failed
```

### Placeholders available everywhere

- `{run_dir}`: this run's folder, bound at run time. Use it for per-item output files (`{run_dir}/outputs/{item_id}.md`) so files left from an earlier run can never satisfy a `verify_cmd`. The default run folder is `.systematic-runs/...` inside the working directory (git-ignored, so copy outputs you want to keep), where sandboxed `codex`/`agy` edit runs can write. If you pass `--run-dir`, keep it inside the working directory for those runners. In explicit `[[items]]`, `{item_id}` is also replaced in the item's text.
- `runner_args`: extra flags for the CLI, e.g. `runner_args = ["-c", "sandbox_workspace_write.network_access=true"]` to give Codex network access in `edit` mode. Check your CLI's own flags; the runner passes them through unchanged.

### Common flags for `run`

- `--runner claude|codex|agy|shell|custom`, `--model MODEL`, `--effort LEVEL`, `--mode read-only|edit` (note: `--runner` never overrides explicit per-item `runner = "shell"`, and `--mode edit` never widens an explicit per-item `mode = "read-only"`)
- `--working-dir DIR` (defaults to `[defaults].working_dir` resolved relative to the checklist file, or the checklist file's directory; used for both generator expansion and subagent `cwd`)
- `--run-dir DIR` (refuses to overwrite an existing `state.json`), `--resume DIR`, `--rerun-failed` (requires `--resume`)
- `--only id1,id2`, `--retries N`, `--timeout SECONDS`
- `--stop-on-fail` (stop on first `FAIL`), `--stop-on-blocked` (stop on first `NEEDS_USER`, useful for sequential/prerequisite checklists), `--continue-on-error`, `--dry-run`

## Choosing a subagent runner

Set the default in `[defaults]` inside the checklist TOML, or override at the CLI. If no runner is set, the default is `claude`; set `runner` explicitly when your agent is Codex, Antigravity or something else (`list` and `run` print a note when the runner is only implied).

Live-tested on 2026-11-28 with one read-only item each (`doctor --smoke`): Claude Code 2.1.331, Codex CLI 0.171.0, Antigravity CLI 1.5.14. If Codex's sandbox cannot start (common in containers without user namespaces, e.g. `bwrap: ... Operation not permitted`), its items come back `NEEDS_USER`; fix the sandbox, or for read-only runs in a disposable environment pass `runner_args = ["--dangerously-bypass-approvals-and-sandbox"]`. Run `doctor --smoke --runner <cli>` after upgrading a CLI.

Feature support differs by runner: `allowed_tools` and native PDF page reading work only on `claude` (other runners ignore `allowed_tools` and use their own sandbox mode, with a warning); shared task sessions work on `claude` and `custom`, and a checklist that asks for them on another runner is rejected by `list` and `--dry-run` before any tokens are spent.


| Runner | CLI used | `read-only` mode | `edit` mode | Notes |
| --- | --- | --- | --- | --- |
| `claude` (default) | `claude -p --output-format json --json-schema ... --no-session-persistence` (prompt on stdin) | `--permission-mode dontAsk --allowedTools <list> --disallowedTools Edit,Write,NotebookEdit` (default `Read,Grep,Glob`) | `--permission-mode acceptEdits` (plus `--allowedTools` if configured) | Reads PDF pages natively via `Read` (`pages="N-M"`). In both modes, add explicit patterns to `allowed_tools` when subagents need shell/web tools (e.g., `Bash(npm *)`, `Bash(node *)`, `WebFetch`, `Bash(curl *)`). |
| `codex` | `codex exec --skip-git-repo-check --output-schema ... -o ... -` | `-s read-only` | `-s workspace-write` | Works in non-git folders; writes final JSON via `-o`. No native PDF reader — for `pdf_pages`, install `pdftotext` or pre-extract pages to text files. |
| `agy` | `agy -p --output-format json --json-schema ... --disable-slash-commands -- <prompt>` | `--mode plan` | `--mode accept-edits` | Single-turn headless run. For `pdf_pages`, pre-extract pages or use `claude`. |
| `shell` | Direct `verify_cmd` argv (no LLM call) | Runs `verify_cmd` | Runs `verify_cmd` | Deterministic, zero-token checks (e.g., `git status`, `npm test`, `node --check`). Requires `verify_cmd`; exit `0` → `PASS`, non-zero → `FAIL`. |
| `custom` | `defaults.custom_cmd` argv list | User-controlled | User-controlled | Placeholders: `{prompt}`, `{prompt_file}`, `{schema_file}`, `{output_file}`, `{item_id}`, `{working_dir}`, `{model}`, `{effort}`, `{mode}`, `{session_id}`, `{session_resume}` (`true`/`false`, for shared tasks). The command must write the result JSON to `{output_file}` or print it to stdout (the file wins if both). Example: `custom_cmd = ["my-agent", "--prompt-file", "{prompt_file}", "--output", "{output_file}"]`; `init --runner custom` writes a stub to replace. Escape literal braces as `{{` / `}}`. |

## Checklist format (TOML)

Checklists are plain TOML (or JSON) files. Execution order is always **`[[items]]` → `[[tasks]]` → `[[generators]]` → `[[post_items]]`**. `init` copies starter templates directly from `examples/` (`basic.toml`, `audit.toml`, `records-batch.toml`, `batch-edit.toml`, `pdf-proofread.toml`). Item IDs, task IDs, and `id_prefix` values must match `^[A-Za-z0-9][A-Za-z0-9._-]*$` (no `/` or `..`). Every item needs a `title` and a `check`; for work items that are not checks, write `instructions` instead of `check` (same meaning). If `action` is omitted, the default follows the mode: report-only in `read-only`, do-the-work in `edit`. The `records` template (`init --template records`) shows a work batch: one item per CSV row, each writing its own output file, returning `DONE`, with `verify_cmd` confirming the file exists.

### Major tasks with shared subagent sessions (`[[tasks]]`)

When a major task has many sub-items that share the same files/context (e.g., checking individual metrics one by one), group them under `[[tasks]]`. Tasks default to `session = "fresh"` (a new subagent per item, like everywhere else). Set `session = "shared"` (supported on `claude` and `custom`) to have Python launch **one subagent conversation per task**. That trades isolation for continuity: later items in the task see earlier items' history. The runner passes `--session-id` on the first item and `--resume` on later ones, and still enforces the exact same `done: true` completion gate after **every** sub-item before triggering the next one:

```toml
[[tasks]]
id = "task-a"
title = "Task A — shared subagent"
session = "shared"                       # fresh (default) | shared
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

Each `[[tasks]]` block can contain `[[tasks.items]]` and/or `[[tasks.generators]]`, plus optional task-level `runner`, `model`, `effort`, `mode`, and `allowed_tools`. Moving to the next `[[tasks]]` block starts a fresh subagent. If a shared item is invalidated on `--resume`, every item in that task reruns in a new conversation, so history stays consistent. Shell tasks (`runner = "shell"`) need only `verify_cmd`, not `check`.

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
runner_args = []                         # optional extra CLI flags appended for claude/codex/agy (also per task, item or generator)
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
- `type` (required: `"glob"`, `"lines"`, `"records"`, or `"pdf_pages"`)
- `check` or its alias `instructions` (instruction template; required unless the generator runs `runner = "shell"`)
- `title_template` (optional: item title template — note: `title_template`, not `title`)
- `id_prefix`, `action`, `evidence_required`, `verify_cmd` (optional)
- Per-generator overrides: `runner`, `model`, `effort`, `mode`, `allowed_tools`

Per-type keys & placeholders:
- **`type = "glob"`**: `pattern` (required), `exclude` (optional list of glob patterns, e.g. `["**/*.test.ts", "**/dist/**"]`). Item IDs are derived from the normalized relative path (not list index), so adding/removing files does not shift unrelated IDs on `--resume`. Placeholders: `{path}`, `{abs_path}`, `{name}`, `{stem}`, `{index}`, `{target}`, `{working_dir}`, `{item_id}`.
- **`type = "pdf_pages"`**: `pdf` (required), optional `page_count`, `start_page`, `end_page`, `pages_per_chunk` (default `1`). Auto-detection uses `pdfinfo` or macOS `mdls`; if neither is available, set `page_count = N` explicitly. Use `runner = "claude"` for native page-range reading (`pages="{page_start}-{page_end}"`). Text extraction (`pdftotext`) covers textual proofreading only and cannot verify visual layout. Placeholders: `{pdf}`, `{pdf_name}`, `{page_start}`, `{page_end}`, `{page_label}`, `{index}`, `{target}`, `{working_dir}`, `{item_id}`.
- **`type = "records"`**: `file` (required: `.csv` with a header row, `.jsonl`, or a `.json` array of objects; set `format = "csv"|"jsonl"|"json"` for other extensions), optional `id_field` (a column whose value becomes the item ID; otherwise IDs come from the record's content, so edits elsewhere don't shift them). One item per record, for data checks, batch content, research questions or any list of structured inputs. Placeholders: `{record[field]}` (any column or key), `{record_json}`, `{file}`, `{index}`, `{target}`, `{working_dir}`, `{item_id}`.
- **`type = "lines"`**: `file` (required — one item per non-empty line; lines starting with `#` are skipped unless `ignore_comments = false`). Item IDs are derived from a normalized line slug + short hash (not line number), so inserting or deleting lines does not shift unrelated IDs on `--resume`. For URL checks with `claude`, add `"WebFetch"` or `"Bash(curl *)"` to `allowed_tools`; with other runners, pass the CLI's network flag through `runner_args`, or use a `shell` item such as `curl -fsI {line}`. Placeholders: `{line}`, `{index}`, `{target}`, `{working_dir}`, `{item_id}`.

Copyable `glob`, `lines` and `records` examples:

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

[[generators]]
type = "records"
id_prefix = "product"
file = "products.csv"                    # columns: sku, name, price
id_field = "sku"
title_template = "Product {record[sku]}"
check = "Confirm the product page for {record[name]} lists price {record[price]}. Return PASS or FAIL."
```

In any generator template, `verify_cmd`, or `custom_cmd`, escape literal curly braces as `{{` and `}}`.

### Resume freshness, cost & time guidance

- **Resume freshness:** `state.json` hashes each item's effective prompt, shared `context`, `verify_cmd`, and settings — **not** target file or PDF contents. If you edit the underlying PDF or source files after a run, start a fresh run rather than resuming old `PASS` results.
- **Cost & time:** Items run one after another, and each LLM item is one subagent call (40 records or files means 40 calls; at 30s–2min each that is roughly 20–80 minutes). `list` and `--dry-run` print the item count and a rough time estimate; run them first, and for long runs pick a lighter model or split the list. For `pdf_pages`, `pages_per_chunk` (1 for strict passes, 2–3 for lighter ones) trades thoroughness for fewer calls. Shell items cost no tokens.

## Completion contract

Every subagent must return a JSON object matching `result-schema.json`:

- `item_id`: must equal the exact item ID being checked.
- `done`: must be boolean `true`.
- `status`: `"PASS"` (checked, clean), `"DONE"` (work item completed; for tasks that are not pass/fail checks), `"FAIL"`, `"FIXED"` (edit mode only; rejected in read-only runs), or `"NEEDS_USER"`.
- `summary`: non-empty one-to-three sentence summary.
- `evidence`: non-empty agent-reported proof (quotes, page/line numbers, or observed command outputs).
- `findings`: list of `{ location, issue, severity, suggestion }` (empty list if none).
- `actions_taken`: list of actions performed (empty list for read-only checks).

All retry attempts and any `verify_cmd` runs are appended to `items/<id>.log`.

## Exit codes

- `0`: Every item completed with `PASS`, `DONE` or `FIXED` (nothing pending, failed, blocked, or errored).
- `2`: Every item completed cleanly (nothing pending or errored), with one or more `FAIL` or `NEEDS_USER`.
- `3`: Incomplete run — one or more items remain `PENDING` (e.g., `--only`, `--stop-on-fail`, `--stop-on-blocked`, or stale excluded items), with no `ERROR`.
- `1`: Configuration error or one or more items ended in `ERROR`.

## Agent workflow when this skill is invoked

1. Check whether `systematic` is a good fit (~8+ separate items that need the same treatment, or a run that must be resumable and auditable). If the job is one deliverable that needs planning and review, suggest `builder`. If it is a small ad-hoc check (under ~8 short items), suggest prompting directly instead unless the user specifically wants a saved checklist/report.
2. Clarify what should be checked or edited (`read-only` vs. `edit`), any shared `context` / source-of-truth files, whether a closing `[[post_items]]` check or `verify_cmd` is needed, and which runner/model to use (match the user's agent; the checklist default is `claude`).
3. Create or update the project's checklist `.toml` file (start from `init --template basic|audit|records|edit|pdf --runner <your agent CLI>`; use `records` for work batches over CSV/JSONL rows) and run `check_runner.py list <checklist.toml>` to confirm the exact expanded item list before spending tokens.
4. **Run long checklists in the background** (e.g. a background shell task or `nohup python3 "$RUNNER" run <checklist.toml> > run.log 2>&1 &`) so shell timeouts do not cut off multi-item runs. Capture the `Run directory:` line printed immediately at startup, monitor `report.md`, and resume with `--resume <run-dir>` if interrupted. Stopping the runner (Ctrl-C, SIGTERM or SIGHUP) kills the current subagent and saves state, so a resume never races a leftover agent. Summarize `Actionable Findings` from `report.md`.
5. **Report to the user.** Start with the counts (how many passed, failed, need a decision, are still pending). Then list the `Needs your decision` items from `report.md`. **How to word it.** Write for a busy reader who will act after one read. Use short, simple sentences and plain words. Lead with the outcome. Then list each decision the user must make: the options, and for each one what it means for them, for and against, with your recommendation. Leave out process detail unless they ask. Give each part its own short heading so the reader can scan it, for example **Outcome**, **Decisions**, **Details**. When a picture explains it faster, such as a score trend, a status breakdown or a before-and-after, show one: use the host app's way to show a chart or image if it has one, and otherwise a small table or a plain-text bar chart.
