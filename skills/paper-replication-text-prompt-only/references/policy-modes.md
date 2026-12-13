# Policy Modes

The scaffold stores policy choices in `paper_manifest.json`.

## Source mode

- `latex-first`: default; expect a TeX tree or zip, compile the paper, and inspect actual assets/pages
- `pdf-only`: degraded fallback when TeX sources are unavailable

## Author code policy

- `forbid_by_default`: default; keep author code blocked unless intentionally changed
- `allow_with_opt_in`: permit author code only after the manifest is updated explicitly
- `allow`: unrestricted

Keep any author-code path explicit in the manifest instead of silently mixing it into the workflow.

## Stack policy

- `paper-driven`: default; follow the paper or the explicit user request
- other project-specific policies can be recorded in the manifest if needed

## Anti-cheating policy fields

The default scaffold writes these enforcement flags:
- `paper_assets_reference_only = true`
- `artifact_provenance_required = true`
- `comparison_evidence_required = true`
- `manual_artifact_claims_forbidden = true`
- `baseline_method_policy = "paper-faithful"`
- `baseline_method_evidence_required = true`
- `baseline_pattern_matching_forbidden = true`

Do not weaken these defaults unless the user explicitly changes the policy.

## Compute mode

- `auto`: default; stay local until cluster execution is warranted
- `local`: keep all runs local
- `cluster`: require delegation to `$cluster-slurm`
