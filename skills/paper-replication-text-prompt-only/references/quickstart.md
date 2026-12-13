# Quickstart

Use this skill when a paper replication task is too long or too stateful to trust a single prompt.

## Standard sequence

1. Bootstrap the case-study harness.
2. Run `inspect-paper`.
3. Fill the spec docs and `spec/reproduction_matrix.csv`, choosing `acceptance_mode` per target when exact visual matching is not the right goal.
4. Use `status` to rehydrate after interruptions or context compaction.
5. Keep one ACTIVE target at a time.
6. Use `track-run`, `register-target-artifact`, and comparison evidence before moving any target to `MATCHED`.
7. Register baseline targets only after a real paper-method implementation exists under project code/config/spec-trace files.
8. Use `validate-spec`, `validate-progress`, and `validate-report` before claiming local progress.
9. Use `validate-completion` as the actual paper-wide done gate.

## Minimal commands

```bash
python3 ~/.codex/skills/paper-replication/scripts/paper_replication.py bootstrap \
  --project-dir ./case_studies/example-paper \
  --paper-title "Example Paper" \
  --paper-source /absolute/path/to/paper-source-tree

python3 ~/.codex/skills/paper-replication/scripts/paper_replication.py inspect-paper \
  --project-dir ./case_studies/example-paper

python3 ~/.codex/skills/paper-replication/scripts/paper_replication.py status \
  --project-dir ./case_studies/example-paper

python3 ~/.codex/skills/paper-replication/scripts/paper_replication.py sync-harness \
  --project-dir ./case_studies/example-paper

python3 ~/.codex/skills/paper-replication/scripts/paper_replication.py track-run \
  --project-dir ./case_studies/example-paper \
  --label "baseline fig1" \
  --shell-command "python3 scripts/run_fig1.py" \
  --expected-artifact artifacts/figures/fig1.png

python3 ~/.codex/skills/paper-replication/scripts/paper_replication.py validate-completion \
  --project-dir ./case_studies/example-paper
```

## When to reopen state

Run `status` at the start of a new session, after a failed experiment, after a context compaction event, or before moving to a new target.
If `validate-progress` passes but `status` still reports incomplete targets, continue the target sequence until `validate-completion` passes.
Run `sync-harness` when an existing case study needs the current generated harness files without replacing project-specific implementation code.

## Reference-only paper assets

Use paper assets only for comparison.
Do not copy rendered paper pages, figure files, or source-tree assets into reproduced artifact paths.
Do not use deterministic paper-pattern generators or other stand-ins as baseline method implementations.
Do not treat SSIM or curve shape alone as success for targets whose real claim is numeric convergence or structural behavior.
