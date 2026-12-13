# Harness Contract

The scaffold created by `bootstrap` is the persistence layer for the replication workflow.

## Required files

- `paper_manifest.json`: source location, checksums, policy switches, compute mode, reproduce command
- `spec/reproduction_matrix.csv`: target inventory and status table, including per-target `acceptance_mode` when exact visual matching is not the right criterion
- `todo.md`: current phase, active target, acceptance gates, open unknowns, completed items
- `spec/targets.md`
- `spec/math_audit.md`
- `spec/implementation_plan.md`
- `spec/assumptions_and_unknowns.md`
- `spec/paper_figure_notes.md`
- `report/main.tex`
- `artifacts/runs/run_index.jsonl`
- `artifacts/provenance/<target_id>.json`
- `artifacts/figures/comparison/<target_id>.json` + `.md` for figure targets
- `artifacts/tables/comparison/<target_id>.json` + `.md` for table targets

## Matrix status vocabulary

Use these canonical statuses:
- `PLANNED`
- `ACTIVE`
- `MATCHED`
- `BLOCKED`
- `SKIPPED`

Only one row may be `ACTIVE` at a time.
`MATCHED` means:
- the generated artifact exists,
- it is not a paper-reference asset,
- it has wrapper-generated run provenance,
- baseline provenance points to a paper-method implementation file, config, and spec trace inside the case study,
- baseline provenance includes `method_components` and `implementation_summary`,
- it has comparison evidence,
- and `report/main.tex` embeds it with the row's `report_anchor`.

Comparison evidence must match the row's acceptance mode:
- `exact-visual`: visual metrics plus reference/candidate paths
- `numeric-equivalence`: non-visual numeric metrics
- `distributional-equivalence`: non-visual distributional metrics
- `qualitative-structural`: a substantive note, with optional supporting metrics

## Validator expectations

- `validate-spec` fails when required files are missing, placeholder text remains, the matrix is empty, or paper inspection has not been recorded.
- `validate-progress` fails when TODO/matrix state diverges, multiple targets are active, matched artifacts are missing, provenance/comparison evidence is missing, copied paper assets appear under reproduced artifact paths, or the report omits matched targets.
- `validate-progress` also fails when baseline provenance points at missing/non-project files, no method evidence is recorded, or the implementation evidence contains forbidden paper-pattern-matching markers.
- `validate-report` checks only the report embedding contract for matched figure/table targets.
- `validate-completion` is the paper-wide stop condition. It runs the other validators, then fails unless every target row is terminal and matched, no ACTIVE target remains, `todo.md` clears the active target, and `report/main.pdf` exists.

## Provenance flow

Use:
- `track-run` to execute the real command and write the run ledger
- `register-target-artifact` to bind a target to a successful run output
- `record-comparison` or `compare-figures --target-id ...` to write comparison evidence

## Status rehydration

`status` reads only repo-local files and writes a machine-readable summary to `artifacts/status/status.json`.
Use it instead of reconstructing state from memory. The status payload includes `completion_ok`, `completion_errors`, and `incomplete_targets`; do not treat the case study as done while `completion_ok` is false.
