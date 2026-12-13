---
name: paper-replication
description: >-
  Replicate research results from a supplied paper PDF. Use the per-paper
  harness to track figures, tables, experiments, and evidence across sessions.
---

# Paper Replication

Use this skill to turn a paper-replication request into a repo-local harness
with persistent state, validators, and reproducible entrypoints.

Default policy:
- `source_mode=pdf-only`
- `author_code_policy=forbid_by_default`
- `stack_policy=paper-driven`
- `compute_mode=auto`
- `target_progression=single-active-target`

## First move

Bootstrap or reopen the harness before doing substantive work.

**New case:** Stage the supplied PDF before bootstrap. Leave the original
untouched; the PDF indexer expects the copy at `paper/task_paper.pdf` inside
the case. Use a new case directory so an existing paper is never replaced.
From the repository root:

```bash
(
  set -eu
  pdf="/absolute/path/to/input.pdf"
  title="My Paper"
  case_dir="$PWD/case_studies/my-paper"
  mkdir -p "$(dirname "$case_dir")"
  mkdir "$case_dir"  # Fail if the case already exists; see resume below.
  mkdir "$case_dir/paper"
  staged="$case_dir/paper/task_paper.pdf"
  cp "$pdf" "$staged"
  checksum=$(shasum -a 256 < "$staged")
  checksum=${checksum%% *}
  python3 skills/paper-replication/scripts/paper_replication.py bootstrap \
    --project-dir "$case_dir" --paper-title "$title" \
    --paper-source "$staged" --source-mode pdf-only \
    --source-checksum "$checksum"
)
```

Resume an existing scaffold:

```bash
python3 ~/.codex/skills/paper-replication/scripts/paper_replication.py status \
  --project-dir ./case_studies/my-paper
```

Refresh the generated harness files in an existing scaffold:

```bash
python3 ~/.codex/skills/paper-replication/scripts/paper_replication.py \
  sync-harness \
  --project-dir ./case_studies/my-paper
```

The harness is the system of record. Keep operational state in:
- `paper_manifest.json`
- `spec/reproduction_matrix.csv`
- `todo.md`
- `spec/*.md`

Do not rely on chat history to remember target order, assumptions, or
completion status.

## Core workflow

1. Bootstrap or reopen the case-study harness.
2. Index the staged PDF and extract its text. Reuse verified figure and table
   crops when available; otherwise extract them as described below. Check
   appendix coverage and note any data sources the paper cites.
3. Fill the spec files and enumerate every target in
   `spec/reproduction_matrix.csv`, including `acceptance_mode` when a target
   should be judged by numeric, distributional, or qualitative equivalence
   instead of exact visual matching. In the target spec, cite the printed label
   and PDF page for each figure or table. For each paper-backed decision, cite
   the supporting PDF page and 1-based line range in `paper/task_paper.txt`.
   Record agent-chosen assumptions and tolerances separately.
4. Keep exactly one ACTIVE target until all rows are terminal.
5. Use the run wrapper to generate artifacts and record provenance before any
   target can be claimed.
6. Register baseline targets only after a real paper-method implementation
   exists under project code/config/spec-trace files.
7. Mark a target MATCHED only after the generated artifact exists, provenance
   exists, comparison evidence exists, and `report/main.tex` embeds it.
8. Use `validate-spec`, `validate-progress`, and `validate-report` to gate local
   consistency.
9. Compile `report/main.tex` to `report/main.pdf`, then run
   `validate-completion`. Treat the paper as done only when it passes for the
   full target set.

### Core commands

For step 2, follow [the PDF procedure](#index-the-pdf-and-extract-references).
For steps 3–9, run these commands from the workspace root. Set `case_dir` to
the case you opened in step 1 and use actual target values for the variables.

```bash
cli=skills/paper-replication/scripts/paper_replication.py
run_case() {
  local cmd="$1"
  shift
  python3 "$cli" "$cmd" --project-dir "$case_dir" "$@"
}
```

After filling the spec and matrix:

```bash
run_case validate-spec
```

Run the active target's implementation. Use the returned run ID as `run_id`.

```bash
run_case track-run --label "$target" --shell-command "$command" \
  --expected-artifact "$artifact"
```

Register the artifact from a successful, paper-faithful baseline run:

```bash
run_case register-target-artifact --target-id "$target" --run-id "$run_id" \
  --artifact-path "$artifact" --method-label "$method" --code-path "$code" \
  --config-path "$config" --paper-trace-path "$trace" --seed "$seed" \
  --implementation-kind paper-method --method-component "$component" \
  --implementation-summary "$summary" --baseline-faithful
```

Compare the artifact with the verified reference. Record the result using the
matrix acceptance mode, `figure` or `table` for `kind`, and `name=value` for
each measured metric. Repeat `--metric` as needed.

```bash
run_case record-comparison --target-id "$target" --kind "$kind" \
  --acceptance-mode "$mode" --reference-path "$reference" \
  --candidate-path "$artifact" --metric "$metric" --note "$finding"
```

Check progress after updating the matrix. Validate the report after updating
it, then check completion when all targets are matched.

```bash
run_case validate-progress
run_case validate-report
run_case validate-completion
```

## Index the PDF and extract references

From the repository root, index the PDF:

```bash
case_dir="$PWD/case_studies/my-paper"
scripts=skills/paper-replication/scripts
pdf="$case_dir/paper/task_paper.pdf"
python3 "$scripts/index_pdf.py" --project-dir "$case_dir"
```

Extract the text once and record both hashes. On resume, verify the hashes
instead of regenerating the text. Stop if verification fails.

```bash
(
  set -eu
  cd "$case_dir/paper"
  if [ ! -e task_paper.sha256 ]; then
    test ! -e task_paper.txt
    pdftotext -layout task_paper.pdf task_paper.txt
    shasum -a 256 task_paper.pdf task_paper.txt > task_paper.sha256
  fi
  shasum -a 256 -c task_paper.sha256
)
```

1. List each figure and table by its printed label and 1-based PDF page number,
   including appendices and continued tables. Identify each item by its caption,
   not an in-text citation. Indexing renders pages, not crops.
2. Check any existing extraction against that list. Reuse a crop only if the
   manifest's `pdf_sha256` matches the staged PDF, the file matches its recorded
   SHA-256, and visual inspection confirms the right item is complete. If every
   item passes, skip extraction. Otherwise crop the missing or invalid items.
3. For each page needing a crop, make a 72-dpi measuring image with Poppler.
   Use the default MediaBox, not `-cropbox`. For example, for PDF page 9:

   ```bash
   refs="$case_dir/artifacts/paper_figures"
   pdftoppm -f 9 -l 9 -r 72 -png -singlefile "$pdf" "$refs/measure-9"
   ```

   Open the PNG and measure `[left, top, right, bottom]` in pixels from its
   top-left corner. Include the caption, all panels, axes, legends and units;
   for tables include headers, rows and footnotes. Give each continuation its
   own ID and box (for example, `table-02-p2`).
4. Save a JSON plan at `$refs/crops.json` with the staged PDF's SHA-256 and
   the measured boxes. Replace the illustrative values below:

   ```json
   {"pdf_sha256": "<64-character SHA-256>", "items": [
     {"id": "fig-01", "page": 9, "box": [41, 57, 518, 205]}
   ]}
   ```

   Render into a directory that does not yet exist. For a correction or a
   partial extraction, choose a fresh output path; keep verified crops intact.

   ```bash
   out="$refs/extraction-01"
   python3 "$scripts/crop_pdf_references.py" "$pdf" "$refs/crops.json" "$out"
   ```

5. Open each PNG listed in `$out/manifest.json` and compare it with the PDF
   page. If it is clipped or belongs to the wrong item, fix the box and render
   again. Record verified crop paths and any unresolved gaps in
   `spec/paper_figure_notes.md`. These crops are references for comparison,
   never evidence that the method reproduced a result.
6. Register each verified figure and table, including reused crops. Stage the
   extraction directory under `artifacts/paper_figures/`, preserving its layout.
   Set `manifest` to its `manifest.json`. If only some entries passed review,
   append `--id ID` for each verified entry; omit it only if all passed.

   ```bash
   python3 "$scripts/index_pdf.py" --project-dir "$case_dir" \
     --register-crops "$manifest"
   ```

   Use the registered crop path as `--reference-path` when recording a visual
   comparison. Record the measured evidence separately from the crop hash.

## Anti-cheating enforcement

- Treat paper figures, tables, extracted pages, and source-tree assets as
  reference-only.
- Never copy paper-provided outputs into reproduced artifact paths.
- Use wrapper-generated run records and target provenance; do not satisfy
  `MATCHED` with loose files.
- Require comparison evidence before any figure/table can be marked `MATCHED`.
- Use exact visual matching only for targets that actually require it.
  Convergence curves and other stochastic summaries should usually be matched
  on numeric or structural equivalence.
- Treat baseline replication as paper-faithful by default. Keep improved,
  surrogate, or alternate methods separate and clearly labeled.
- Reject baseline claims that are only artifact generators, paper-pattern
  matchers, or other non-method stand-ins.
- Do not treat a clean scaffold as completion; every planned paper target must
  reach a terminal matched state before `validate-completion` can pass.

## Operating rules

- Externalize decisions. Update repo files, not just chat.
- Replace prose constraints with executable checks whenever possible.
- Treat missing paper details as explicit hypotheses with evidence, not silent
  guesses.
- Keep author code blocked unless the manifest policy is changed intentionally.
- Keep paper assets under `artifacts/paper_figures/` and reproduced artifacts
  under `artifacts/figures/` or `artifacts/tables/`.
- Delegate cluster execution to `$cluster-slurm`; do not embed SLURM
  orchestration here.
- Treat one SSH/DNS transport miss as transient. Retry the project-local
  `scripts/cluster_reproduce.py` path before writing cluster execution off as
  blocked.

If you need the file/state contract, read `references/harness-contract.md`.
If you need to choose per-target matching rules, read
`references/acceptance-modes.md`.
If you need the policy switches, read `references/policy-modes.md`.
For the minimal operator flow, read `references/quickstart.md`.
