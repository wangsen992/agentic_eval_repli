# Cluster Integration

This skill does not embed SLURM logic. It delegates cluster execution to `$cluster-slurm`.

## Boundary

- `paper-replication` owns the per-paper harness, validators, and reproduction-state files.
- `$cluster-slurm` owns profile selection, submit/wait/poll behavior, log retrieval, and artifact transfer.

## Expected manifest fields

Set these in `paper_manifest.json` when cluster execution is needed:
- `compute.mode = "cluster"`
- `compute.cluster_profile_hint = "<profile>"` when an explicit profile is required

## Delegation behavior

`status` reports whether `$cluster-slurm` is discoverable and, when it is, exposes the recommended project-local cluster wrapper command for the current case study.

`scripts/reproduce_all.sh` calls the local harness by default.
When the manifest says `compute.mode=cluster`, the harness delegates through `scripts/cluster_reproduce.py`. That wrapper stages the case study, exports `PAPER_REPLICATION_RUNNING_IN_CLUSTER_EXEC=1` inside the staged job, submits through `$cluster-slurm`, waits for completion, and downloads figure/table artifacts back into the project.
The wrapper also records `artifacts/status/cluster_transport.json`. A retryable SSH/DNS transport failure there means retry the cluster delegate path before treating cluster execution as blocked.

If you need to refresh an older case study onto the current generated harness files, run:

```bash
python3 ~/.codex/skills/paper-replication/scripts/paper_replication.py sync-harness \
  --project-dir ./case_studies/my-paper
```
