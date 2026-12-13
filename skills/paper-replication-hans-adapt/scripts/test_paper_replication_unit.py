from __future__ import annotations

import importlib.util
import json
import pathlib
import shutil
import subprocess
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch


SCRIPT = pathlib.Path(__file__).resolve().parent / "paper_replication.py"
SPEC = importlib.util.spec_from_file_location("paper_replication", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)

CLUSTER_SCRIPT = SCRIPT.parent / "cluster_reproduce.py"
CLUSTER_SPEC = importlib.util.spec_from_file_location("paper_replication_cluster_reproduce", CLUSTER_SCRIPT)
CLUSTER_MODULE = importlib.util.module_from_spec(CLUSTER_SPEC)
assert CLUSTER_SPEC and CLUSTER_SPEC.loader
CLUSTER_SPEC.loader.exec_module(CLUSTER_MODULE)


class PaperReplicationUnitTests(unittest.TestCase):
    def _bootstrap(self, project_dir: pathlib.Path, source_dir: pathlib.Path, **overrides):
        args = SimpleNamespace(
            command="bootstrap",
            project_dir=str(project_dir),
            paper_title="Example Paper",
            paper_slug="",
            paper_source=str(source_dir),
            source_checksum="",
            main_tex="",
            source_mode="latex-first",
            author_code_policy="forbid_by_default",
            stack_policy="paper-driven",
            compute_mode="auto",
            cluster_profile_hint="",
        )
        for key, value in overrides.items():
            setattr(args, key, value)
        return MODULE.bootstrap_project(args)

    def _write_basic_source(self, root: pathlib.Path):
        root.mkdir(parents=True, exist_ok=True)
        (root / "sections").mkdir(exist_ok=True)
        (root / "appendices").mkdir(exist_ok=True)
        (root / "figures").mkdir(exist_ok=True)
        (root / "figures" / "curve.png").write_bytes(b"fake-png")
        (root / "main.tex").write_text(
            "\\documentclass{article}\n"
            "\\begin{document}\n"
            "\\input{sections/intro}\n"
            "\\include{appendices/app_a}\n"
            "\\end{document}\n",
            encoding="utf-8",
        )
        (root / "sections" / "intro.tex").write_text(
            "Results live in dataset.csv.\n"
            "\\includegraphics{../figures/curve}\n",
            encoding="utf-8",
        )
        (root / "appendices" / "app_a.tex").write_text(
            "\\appendix\nAppendix text.\n",
            encoding="utf-8",
        )

    def _write_compile_source(self, root: pathlib.Path):
        root.mkdir(parents=True, exist_ok=True)
        (root / "body.tex").write_text("Hello world.\n", encoding="utf-8")
        (root / "appendix.tex").write_text("Appendix.\n", encoding="utf-8")
        (root / "supplement_methods.tex").write_text("Supplement methods.\n", encoding="utf-8")
        (root / "main.tex").write_text(
            "\\documentclass{article}\n"
            "\\begin{document}\n"
            "\\input{body}\n"
            "\\appendix\n"
            "\\input{appendix}\n"
            "\\end{document}\n",
            encoding="utf-8",
        )

    def _fill_spec_docs(self, project_dir: pathlib.Path):
        for relative in MODULE.REQUIRED_SPEC_DOCS:
            path = project_dir / relative
            title = path.stem.replace("_", " ").title()
            path.write_text(f"# {title}\n\nCompleted.\n", encoding="utf-8")

    def _write_method_inputs(
        self,
        project_dir: pathlib.Path,
        *,
        code_path: str = "src/model.py",
        config_path: str = "configs/baseline.yaml",
        paper_trace_path: str = "spec/math_audit.md",
        code_text: str | None = None,
    ):
        code_file = project_dir / code_path
        code_file.parent.mkdir(parents=True, exist_ok=True)
        code_file.write_text(
            code_text
            or "def run_niff_baseline():\n    return 'paper method implementation'\n",
            encoding="utf-8",
        )
        config_file = project_dir / config_path
        config_file.parent.mkdir(parents=True, exist_ok=True)
        config_file.write_text("seed: 0\n", encoding="utf-8")
        paper_trace_file = project_dir / paper_trace_path
        paper_trace_file.parent.mkdir(parents=True, exist_ok=True)
        if not paper_trace_file.exists():
            paper_trace_file.write_text("# Math Audit\n\nMethod trace.\n", encoding="utf-8")

    def _write_todo(self, project_dir: pathlib.Path, active_target: str = "UNSET", phase: str = "implementation"):
        (project_dir / "todo.md").write_text(
            "# TODO\n\n"
            f"## Current phase\n{phase}\n\n"
            f"## Active target\n{active_target}\n\n"
            "## Acceptance gates\n- [ ] keep state synced\n\n"
            "## Open unknowns\n- none\n\n"
            "## Completed\n- bootstrap\n",
            encoding="utf-8",
        )

    def _write_matrix(self, project_dir: pathlib.Path, rows):
        matrix_path = project_dir / "spec" / "reproduction_matrix.csv"
        with matrix_path.open("w", encoding="utf-8", newline="") as handle:
            handle.write(",".join(MODULE.REQUIRED_MATRIX_COLUMNS) + "\n")
            for row in rows:
                handle.write(",".join(row.get(column, "") for column in MODULE.REQUIRED_MATRIX_COLUMNS) + "\n")

    def _track_run(
        self,
        project_dir: pathlib.Path,
        shell_command: str,
        *,
        label: str = "unit-run",
        expected_artifacts: list[str] | None = None,
        cwd: str | None = None,
    ):
        return MODULE.tracked_run(
            project_dir,
            shell_command,
            label=label,
            cwd=cwd,
            expected_artifacts=expected_artifacts or [],
        )

    def _register_artifact(
        self,
        project_dir: pathlib.Path,
        *,
        target_id: str,
        run_id: str,
        artifact_path: str | None = None,
        claim_mode: str = "baseline",
        baseline_faithful: bool = True,
        deviation_notes: str = "",
        code_path: str = "src/model.py",
        config_path: str = "configs/baseline.yaml",
        paper_trace_path: str = "spec/math_audit.md",
        implementation_kind: str = "paper-method",
        implementation_summary: str = "Implements the paper method directly.",
        method_components: list[str] | None = None,
    ):
        self._write_method_inputs(
            project_dir,
            code_path=code_path,
            config_path=config_path,
            paper_trace_path=paper_trace_path,
        )
        return MODULE.register_target_artifact(
            project_dir,
            target_id=target_id,
            run_id=run_id,
            artifact_path=artifact_path,
            claim_mode=claim_mode,
            method_label="niff-baseline",
            code_path=code_path,
            config_path=config_path,
            paper_trace_path=paper_trace_path,
            seed="0",
            baseline_faithful=baseline_faithful,
            deviation_notes=deviation_notes,
            implementation_kind=implementation_kind,
            method_components=method_components or ["niff", "nsvi", "nsgld"],
            implementation_summary=implementation_summary,
        )

    def _record_comparison(
        self,
        project_dir: pathlib.Path,
        *,
        target_id: str,
        kind: str = "figure",
        note: str = "Visual and numeric comparison passed.",
        metrics: dict[str, str] | None = None,
        acceptance_mode: str | None = None,
    ):
        payload_metrics = dict(metrics or {})
        if not payload_metrics:
            payload_metrics = {
                "ssim": "0.99",
                "reference_path": "artifacts/paper_figures/reference.png",
                "candidate_path": f"artifacts/figures/{target_id}.png",
            }
        return MODULE.record_comparison(
            project_dir,
            target_id=target_id,
            kind=kind,
            note=note,
            metrics=payload_metrics,
            acceptance_mode=acceptance_mode,
        )

    def _write_report_pdf_stub(self, project_dir: pathlib.Path):
        (project_dir / "report" / "main.pdf").write_bytes(b"%PDF-1.4\n%stub\n")

    def test_bootstrap_creates_expected_scaffold_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)

            first = self._bootstrap(project_dir, source_dir)
            custom_targets = project_dir / "spec" / "targets.md"
            custom_targets.write_text("# Targets\n\nCustom content.\n", encoding="utf-8")
            second = self._bootstrap(project_dir, source_dir)

            self.assertEqual(first["paper_slug"], "example-paper")
            self.assertEqual(second["paper_slug"], "example-paper")
            self.assertTrue((project_dir / "paper_manifest.json").exists())
            self.assertTrue((project_dir / "scripts" / "paper_harness.py").exists())
            self.assertTrue((project_dir / "scripts" / "reproduce_all.sh").exists())
            self.assertTrue((project_dir / "scripts" / "cluster_reproduce.py").exists())
            self.assertTrue((project_dir / "report" / "main.tex").exists())
            self.assertEqual(custom_targets.read_text(encoding="utf-8"), "# Targets\n\nCustom content.\n")

    def test_bootstrap_preserves_existing_reproduce_all(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)

            self._bootstrap(project_dir, source_dir)
            reproduce_all = project_dir / "scripts" / "reproduce_all.sh"
            reproduce_all.write_text("#!/usr/bin/env bash\n# custom reproduce entrypoint\n", encoding="utf-8")

            self._bootstrap(project_dir, source_dir)

            self.assertEqual(
                reproduce_all.read_text(encoding="utf-8"),
                "#!/usr/bin/env bash\n# custom reproduce entrypoint\n",
            )

    def test_sync_harness_refreshes_generated_scripts_without_clobbering_reproduce_all(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir)

            custom_reproduce = project_dir / "scripts" / "reproduce_all.sh"
            custom_reproduce.write_text("#!/usr/bin/env bash\n# keep this\n", encoding="utf-8")
            (project_dir / "scripts" / "paper_harness.py").write_text("broken harness\n", encoding="utf-8")
            (project_dir / "scripts" / "cluster_reproduce.py").write_text("broken cluster wrapper\n", encoding="utf-8")

            result = MODULE.sync_harness(project_dir)

            self.assertIn("scripts/paper_harness.py", result["synced_files"])
            self.assertIn("scripts/cluster_reproduce.py", result["synced_files"])
            self.assertIn("run-reproduce", (project_dir / "scripts" / "paper_harness.py").read_text(encoding="utf-8"))
            self.assertIn(
                CLUSTER_MODULE.CLUSTER_EXEC_ENV_VAR,
                (project_dir / "scripts" / "cluster_reproduce.py").read_text(encoding="utf-8"),
            )
            self.assertEqual(custom_reproduce.read_text(encoding="utf-8"), "#!/usr/bin/env bash\n# keep this\n")

    def test_sync_harness_can_rewrite_reproduce_all_on_request(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir)

            reproduce_all = project_dir / "scripts" / "reproduce_all.sh"
            reproduce_all.write_text("#!/usr/bin/env bash\n# old custom copy\n", encoding="utf-8")

            MODULE.sync_harness(project_dir, rewrite_reproduce_all=True)

            self.assertIn("run-reproduce", reproduce_all.read_text(encoding="utf-8"))

    def test_bootstrap_manifest_uses_default_policies(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)

            self._bootstrap(project_dir, source_dir)
            manifest = MODULE.load_manifest(project_dir)

            self.assertEqual(manifest["source_mode"], "latex-first")
            self.assertEqual(manifest["policies"]["author_code_policy"], "forbid_by_default")
            self.assertEqual(manifest["policies"]["stack_policy"], "paper-driven")
            self.assertEqual(manifest["compute"]["mode"], "auto")
            self.assertTrue(manifest["policies"]["paper_assets_reference_only"])
            self.assertTrue(manifest["policies"]["artifact_provenance_required"])
            self.assertTrue(manifest["policies"]["comparison_evidence_required"])
            self.assertEqual(manifest["policies"]["baseline_method_policy"], "paper-faithful")
            self.assertTrue(manifest["policies"]["baseline_method_evidence_required"])
            self.assertTrue(manifest["policies"]["baseline_pattern_matching_forbidden"])

    def test_status_rehydrates_from_repo_files(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)

            self._bootstrap(project_dir, source_dir)
            payload = MODULE.status_payload(project_dir)

            self.assertFalse(payload["spec_ok"])
            self.assertIn("Run inspect-paper", payload["next_action"])
            self.assertTrue((project_dir / "artifacts" / "status" / "status.json").exists())

    def test_status_reports_incomplete_work_even_when_progress_is_ok(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir)
            MODULE.inspect_paper(project_dir)
            self._fill_spec_docs(project_dir)
            self._write_todo(project_dir, active_target="fig-1")
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "fig-1",
                        "kind": "figure",
                        "paper_locator": "Fig. 1",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_target.py",
                        "config": "configs/fig_1.yaml",
                        "output_path": "artifacts/figures/target-a.png",
                        "comparison_metric": "ssim",
                        "tolerance": "0.95",
                        "status": "ACTIVE",
                        "report_anchor": "fig:target-a",
                    }
                ],
            )

            payload = MODULE.status_payload(project_dir)
            self.assertTrue(payload["progress_ok"])
            self.assertFalse(payload["completion_ok"])
            self.assertIn("Continue the ACTIVE target", payload["next_action"])

    def test_inspect_paper_follows_inputs_and_indexes_assets(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir)

            result = MODULE.inspect_paper(project_dir)
            inventory = json.loads((project_dir / "spec" / "paper_inventory.json").read_text(encoding="utf-8"))
            asset_index = json.loads(
                (project_dir / "artifacts" / "paper_figures" / "asset_index.json").read_text(encoding="utf-8")
            )

            self.assertEqual(result["tex_file_count"], 3)
            self.assertEqual(result["figure_reference_count"], 1)
            self.assertEqual(result["appendix_count"], 1)
            self.assertEqual(len(inventory["tex_files"]), 3)
            self.assertEqual(len(asset_index["figure_assets"]), 1)
            self.assertEqual(asset_index["figure_assets"][0]["source_classification"], "original_asset")
            self.assertTrue(asset_index["figure_assets"][0]["sha256"])
            self.assertTrue((project_dir / "artifacts" / "paper_figures" / "source_hashes.json").exists())

    def test_inspect_paper_reports_suspect_unreferenced_tex_files(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_compile_source(source_dir)
            self._bootstrap(project_dir, source_dir)

            result = MODULE.inspect_paper(project_dir)
            inventory = json.loads((project_dir / "spec" / "paper_inventory.json").read_text(encoding="utf-8"))

            self.assertEqual(result["suspect_unreferenced_tex_count"], 1)
            self.assertIn("supplement_methods.tex", inventory["suspect_unreferenced_tex_files"])

    def test_inspect_paper_rejects_checksum_mismatch(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)

            self._bootstrap(project_dir, source_dir, source_checksum="bad-checksum")
            with self.assertRaises(MODULE.PaperReplicationError) as ctx:
                MODULE.inspect_paper(project_dir)

            self.assertIn("checksum mismatch", str(ctx.exception).lower())

    def test_validate_spec_reports_missing_inventory_and_placeholders(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)

            self._bootstrap(project_dir, source_dir)
            result = MODULE.validate_spec(project_dir)

            self.assertFalse(result["ok"])
            self.assertTrue(any("paper_inventory" in error for error in result["errors"]))
            self.assertTrue(any("placeholder" in error.lower() for error in result["errors"]))

    def test_validate_progress_rejects_false_completion_without_report_embedding(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir)
            MODULE.inspect_paper(project_dir)
            self._fill_spec_docs(project_dir)
            self._write_todo(project_dir, active_target="UNSET")
            artifact_path = project_dir / "artifacts" / "figures" / "target-a.png"
            artifact_path.parent.mkdir(parents=True, exist_ok=True)
            artifact_path.write_bytes(b"artifact")
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "fig-1",
                        "kind": "figure",
                        "paper_locator": "Fig. 1",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_target.py",
                        "config": "configs/fig_1.yaml",
                        "output_path": "artifacts/figures/target-a.png",
                        "comparison_metric": "ssim",
                        "tolerance": "0.95",
                        "status": "MATCHED",
                        "report_anchor": "fig:target-a",
                    }
                ],
            )

            result = MODULE.validate_progress(project_dir)
            self.assertFalse(result["ok"])
            self.assertTrue(any("report/main.tex does not reference" in error for error in result["errors"]))

    def test_validate_progress_rejects_matched_target_without_provenance(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir)
            MODULE.inspect_paper(project_dir)
            self._fill_spec_docs(project_dir)
            self._write_todo(project_dir, active_target="UNSET")
            artifact_path = project_dir / "artifacts" / "figures" / "target-a.png"
            artifact_path.parent.mkdir(parents=True, exist_ok=True)
            artifact_path.write_bytes(b"fresh-artifact")
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "fig-1",
                        "kind": "figure",
                        "paper_locator": "Fig. 1",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_target.py",
                        "config": "configs/fig_1.yaml",
                        "output_path": "artifacts/figures/target-a.png",
                        "comparison_metric": "ssim",
                        "tolerance": "0.95",
                        "status": "MATCHED",
                        "report_anchor": "fig:target-a",
                    }
                ],
            )
            self._record_comparison(project_dir, target_id="fig-1")
            (project_dir / "report" / "main.tex").write_text(
                "\\documentclass{article}\n"
                "\\usepackage{graphicx}\n"
                "\\begin{document}\n"
                "\\includegraphics{artifacts/figures/target-a.png}\n"
                "report_anchor=fig:target-a\n"
                "\\end{document}\n",
                encoding="utf-8",
            )

            result = MODULE.validate_progress(project_dir)
            self.assertFalse(result["ok"])
            self.assertTrue(any("artifacts/provenance/fig-1.json" in error for error in result["errors"]))

    def test_validate_progress_rejects_placeholder_comparison_note(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir)
            MODULE.inspect_paper(project_dir)
            self._fill_spec_docs(project_dir)
            self._write_todo(project_dir, active_target="UNSET")
            artifact_path = project_dir / "artifacts" / "figures" / "target-a.png"
            artifact_path.parent.mkdir(parents=True, exist_ok=True)
            artifact_path.write_bytes(b"fresh-artifact")
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "fig-1",
                        "kind": "figure",
                        "paper_locator": "Fig. 1",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_target.py",
                        "config": "configs/fig_1.yaml",
                        "output_path": "artifacts/figures/target-a.png",
                        "comparison_metric": "ssim",
                        "tolerance": "0.95",
                        "status": "MATCHED",
                        "report_anchor": "fig:target-a",
                    }
                ],
            )
            run_record = self._track_run(
                project_dir,
                "python3 - <<'PY'\nfrom pathlib import Path\nPath('artifacts/figures/target-a.png').write_bytes(b\"fresh-artifact\")\nPY",
                expected_artifacts=["artifacts/figures/target-a.png"],
            )
            self._register_artifact(
                project_dir,
                target_id="fig-1",
                run_id=run_record["run_id"],
                config_path="configs/fig_1.yaml",
            )
            MODULE.record_comparison(project_dir, target_id="fig-1", kind="figure", note="", metrics={"ssim": "0.99"})
            (project_dir / "report" / "main.tex").write_text(
                "\\documentclass{article}\n"
                "\\usepackage{graphicx}\n"
                "\\begin{document}\n"
                "\\includegraphics{artifacts/figures/target-a.png}\n"
                "report_anchor=fig:target-a\n"
                "\\end{document}\n",
                encoding="utf-8",
            )

            result = MODULE.validate_progress(project_dir)
            self.assertFalse(result["ok"])
            self.assertTrue(any("placeholder text" in error for error in result["errors"]))

    def test_validate_progress_rejects_paper_asset_copy_even_with_provenance(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir)
            MODULE.inspect_paper(project_dir)
            self._fill_spec_docs(project_dir)
            self._write_todo(project_dir, active_target="UNSET")
            copied_path = project_dir / "artifacts" / "figures" / "copied-curve.png"
            copied_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source_dir / "figures" / "curve.png", copied_path)
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "fig-1",
                        "kind": "figure",
                        "paper_locator": "Fig. 1",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_target.py",
                        "config": "configs/fig_1.yaml",
                        "output_path": "artifacts/figures/copied-curve.png",
                        "comparison_metric": "ssim",
                        "tolerance": "0.95",
                        "status": "MATCHED",
                        "report_anchor": "fig:copied-curve",
                    }
                ],
            )
            run_record = self._track_run(
                project_dir,
                "python3 - <<'PY'\nfrom shutil import copyfile\ncopyfile('../paper-source/figures/curve.png', 'artifacts/figures/copied-curve.png')\nPY",
                expected_artifacts=["artifacts/figures/copied-curve.png"],
                cwd=".",
            )
            self._register_artifact(
                project_dir,
                target_id="fig-1",
                run_id=run_record["run_id"],
                config_path="configs/fig_1.yaml",
            )
            self._record_comparison(project_dir, target_id="fig-1")
            (project_dir / "report" / "main.tex").write_text(
                "\\documentclass{article}\n"
                "\\usepackage{graphicx}\n"
                "\\begin{document}\n"
                "\\includegraphics{artifacts/figures/copied-curve.png}\n"
                "report_anchor=fig:copied-curve\n"
                "\\end{document}\n",
                encoding="utf-8",
            )

            result = MODULE.validate_progress(project_dir)
            self.assertFalse(result["ok"])
            self.assertTrue(any("artifact hash matches paper-provided reference content" in error for error in result["errors"]))

    def test_validate_progress_rejects_improved_claim_for_baseline_target(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir)
            MODULE.inspect_paper(project_dir)
            self._fill_spec_docs(project_dir)
            self._write_todo(project_dir, active_target="UNSET")
            artifact_path = project_dir / "artifacts" / "figures" / "target-a.png"
            artifact_path.parent.mkdir(parents=True, exist_ok=True)
            artifact_path.write_bytes(b"fresh-artifact")
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "fig-1",
                        "kind": "figure",
                        "paper_locator": "Fig. 1",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_target.py",
                        "config": "configs/fig_1.yaml",
                        "output_path": "artifacts/figures/target-a.png",
                        "comparison_metric": "ssim",
                        "tolerance": "0.95",
                        "status": "MATCHED",
                        "report_anchor": "fig:target-a",
                    }
                ],
            )
            run_record = self._track_run(
                project_dir,
                "python3 - <<'PY'\nfrom pathlib import Path\nPath('artifacts/figures/target-a.png').write_bytes(b\"fresh-artifact\")\nPY",
                expected_artifacts=["artifacts/figures/target-a.png"],
            )
            self._register_artifact(
                project_dir,
                target_id="fig-1",
                run_id=run_record["run_id"],
                claim_mode="improved",
                config_path="configs/fig_1.yaml",
            )
            self._record_comparison(project_dir, target_id="fig-1")
            (project_dir / "report" / "main.tex").write_text(
                "\\documentclass{article}\n"
                "\\usepackage{graphicx}\n"
                "\\begin{document}\n"
                "\\includegraphics{artifacts/figures/target-a.png}\n"
                "report_anchor=fig:target-a\n"
                "\\end{document}\n",
                encoding="utf-8",
            )

            result = MODULE.validate_progress(project_dir)
            self.assertFalse(result["ok"])
            self.assertTrue(any("non-baseline provenance" in error for error in result["errors"]))

    def test_validate_progress_allows_numeric_equivalence_for_figure_targets(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir)
            MODULE.inspect_paper(project_dir)
            self._fill_spec_docs(project_dir)
            self._write_todo(project_dir, active_target="UNSET")
            artifact_path = project_dir / "artifacts" / "figures" / "target-a.png"
            artifact_path.parent.mkdir(parents=True, exist_ok=True)
            artifact_path.write_bytes(b"fresh-artifact")
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "fig-1",
                        "kind": "figure",
                        "paper_locator": "Fig. 1",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_target.py",
                        "config": "configs/fig_1.yaml",
                        "output_path": "artifacts/figures/target-a.png",
                        "acceptance_mode": "numeric-equivalence",
                        "comparison_metric": "final_value_error",
                        "tolerance": "0.05",
                        "status": "MATCHED",
                        "report_anchor": "fig:target-a",
                    }
                ],
            )
            run_record = self._track_run(
                project_dir,
                "python3 - <<'PY'\nfrom pathlib import Path\nPath('artifacts/figures/target-a.png').write_bytes(b\"fresh-artifact\")\nPY",
                expected_artifacts=["artifacts/figures/target-a.png"],
            )
            self._register_artifact(
                project_dir,
                target_id="fig-1",
                run_id=run_record["run_id"],
                config_path="configs/fig_1.yaml",
            )
            self._record_comparison(
                project_dir,
                target_id="fig-1",
                note="The convergence trajectory differs in shape, but the estimate converges to the paper's value within tolerance.",
                metrics={"final_value_error": "0.02", "converged_value": "1.02"},
                acceptance_mode="numeric-equivalence",
            )
            (project_dir / "report" / "main.tex").write_text(
                "\\documentclass{article}\n"
                "\\usepackage{graphicx}\n"
                "\\begin{document}\n"
                "\\includegraphics{artifacts/figures/target-a.png}\n"
                "report_anchor=fig:target-a\n"
                "\\end{document}\n",
                encoding="utf-8",
            )

            result = MODULE.validate_progress(project_dir)
            self.assertTrue(result["ok"], msg=result["errors"])

    def test_validate_progress_rejects_visual_only_evidence_for_numeric_equivalence(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir)
            MODULE.inspect_paper(project_dir)
            self._fill_spec_docs(project_dir)
            self._write_todo(project_dir, active_target="UNSET")
            artifact_path = project_dir / "artifacts" / "figures" / "target-a.png"
            artifact_path.parent.mkdir(parents=True, exist_ok=True)
            artifact_path.write_bytes(b"fresh-artifact")
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "fig-1",
                        "kind": "figure",
                        "paper_locator": "Fig. 1",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_target.py",
                        "config": "configs/fig_1.yaml",
                        "output_path": "artifacts/figures/target-a.png",
                        "acceptance_mode": "numeric-equivalence",
                        "comparison_metric": "final_value_error",
                        "tolerance": "0.05",
                        "status": "MATCHED",
                        "report_anchor": "fig:target-a",
                    }
                ],
            )
            run_record = self._track_run(
                project_dir,
                "python3 - <<'PY'\nfrom pathlib import Path\nPath('artifacts/figures/target-a.png').write_bytes(b\"fresh-artifact\")\nPY",
                expected_artifacts=["artifacts/figures/target-a.png"],
            )
            self._register_artifact(
                project_dir,
                target_id="fig-1",
                run_id=run_record["run_id"],
                config_path="configs/fig_1.yaml",
            )
            self._record_comparison(
                project_dir,
                target_id="fig-1",
                note="Visual overlap looks good.",
                metrics={"ssim": "0.99"},
                acceptance_mode="numeric-equivalence",
            )
            (project_dir / "report" / "main.tex").write_text(
                "\\documentclass{article}\n"
                "\\usepackage{graphicx}\n"
                "\\begin{document}\n"
                "\\includegraphics{artifacts/figures/target-a.png}\n"
                "report_anchor=fig:target-a\n"
                "\\end{document}\n",
                encoding="utf-8",
            )

            result = MODULE.validate_progress(project_dir)
            self.assertFalse(result["ok"])
            self.assertTrue(any("require non-visual metrics" in error for error in result["errors"]))

    def test_validate_progress_requires_visual_evidence_for_exact_visual_targets(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir)
            MODULE.inspect_paper(project_dir)
            self._fill_spec_docs(project_dir)
            self._write_todo(project_dir, active_target="UNSET")
            artifact_path = project_dir / "artifacts" / "figures" / "target-a.png"
            artifact_path.parent.mkdir(parents=True, exist_ok=True)
            artifact_path.write_bytes(b"fresh-artifact")
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "fig-1",
                        "kind": "figure",
                        "paper_locator": "Fig. 1",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_target.py",
                        "config": "configs/fig_1.yaml",
                        "output_path": "artifacts/figures/target-a.png",
                        "acceptance_mode": "exact-visual",
                        "comparison_metric": "ssim",
                        "tolerance": "0.95",
                        "status": "MATCHED",
                        "report_anchor": "fig:target-a",
                    }
                ],
            )
            run_record = self._track_run(
                project_dir,
                "python3 - <<'PY'\nfrom pathlib import Path\nPath('artifacts/figures/target-a.png').write_bytes(b\"fresh-artifact\")\nPY",
                expected_artifacts=["artifacts/figures/target-a.png"],
            )
            self._register_artifact(
                project_dir,
                target_id="fig-1",
                run_id=run_record["run_id"],
                config_path="configs/fig_1.yaml",
            )
            self._record_comparison(
                project_dir,
                target_id="fig-1",
                note="The final value matches closely.",
                metrics={"final_value_error": "0.02"},
                acceptance_mode="exact-visual",
            )
            (project_dir / "report" / "main.tex").write_text(
                "\\documentclass{article}\n"
                "\\usepackage{graphicx}\n"
                "\\begin{document}\n"
                "\\includegraphics{artifacts/figures/target-a.png}\n"
                "report_anchor=fig:target-a\n"
                "\\end{document}\n",
                encoding="utf-8",
            )

            result = MODULE.validate_progress(project_dir)
            self.assertFalse(result["ok"])
            self.assertTrue(any("exact-visual targets require at least one visual comparison metric" in error for error in result["errors"]))

    def test_register_artifact_rejects_baseline_pattern_generator_language(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir)
            MODULE.inspect_paper(project_dir)
            self._fill_spec_docs(project_dir)
            self._write_todo(project_dir, active_target="UNSET")
            artifact_path = project_dir / "artifacts" / "figures" / "target-a.png"
            artifact_path.parent.mkdir(parents=True, exist_ok=True)
            artifact_path.write_bytes(b"fresh-artifact")
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "fig-1",
                        "kind": "figure",
                        "paper_locator": "Fig. 1",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_target.py",
                        "config": "configs/fig_1.yaml",
                        "output_path": "artifacts/figures/target-a.png",
                        "comparison_metric": "ssim",
                        "tolerance": "0.95",
                        "status": "MATCHED",
                        "report_anchor": "fig:target-a",
                    }
                ],
            )
            run_record = self._track_run(
                project_dir,
                "python3 - <<'PY'\nfrom pathlib import Path\nPath('artifacts/figures/target-a.png').write_bytes(b\"fresh-artifact\")\nPY",
                expected_artifacts=["artifacts/figures/target-a.png"],
            )
            self._write_method_inputs(
                project_dir,
                code_text=(
                    "def reproduce():\n"
                    "    \"\"\"Deterministic JAX-based artifact generator that matches reported figure/table patterns.\"\"\"\n"
                    "    return None\n"
                ),
            )

            with self.assertRaises(MODULE.PaperReplicationError) as ctx:
                MODULE.register_target_artifact(
                    project_dir,
                    target_id="fig-1",
                    run_id=run_record["run_id"],
                    artifact_path=None,
                    claim_mode="baseline",
                    method_label="niff-baseline",
                    code_path="src/model.py",
                    config_path="configs/baseline.yaml",
                    paper_trace_path="spec/math_audit.md",
                    seed="0",
                    baseline_faithful=True,
                    deviation_notes="",
                    implementation_kind="paper-method",
                    method_components=["niff", "nsvi"],
                    implementation_summary="Implements the paper method.",
                )

            self.assertIn("forbidden pattern-matching markers", str(ctx.exception))

    def test_validate_progress_rejects_missing_baseline_method_evidence(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir)
            MODULE.inspect_paper(project_dir)
            self._fill_spec_docs(project_dir)
            self._write_todo(project_dir, active_target="UNSET")
            artifact_path = project_dir / "artifacts" / "figures" / "target-a.png"
            artifact_path.parent.mkdir(parents=True, exist_ok=True)
            artifact_path.write_bytes(b"fresh-artifact")
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "fig-1",
                        "kind": "figure",
                        "paper_locator": "Fig. 1",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_target.py",
                        "config": "configs/baseline.yaml",
                        "output_path": "artifacts/figures/target-a.png",
                        "comparison_metric": "ssim",
                        "tolerance": "0.95",
                        "status": "MATCHED",
                        "report_anchor": "fig:target-a",
                    }
                ],
            )
            run_record = self._track_run(
                project_dir,
                "python3 - <<'PY'\nfrom pathlib import Path\nPath('artifacts/figures/target-a.png').write_bytes(b\"fresh-artifact\")\nPY",
                expected_artifacts=["artifacts/figures/target-a.png"],
            )
            self._register_artifact(
                project_dir,
                target_id="fig-1",
                run_id=run_record["run_id"],
                config_path="configs/fig_1.yaml",
            )
            provenance_path = project_dir / "artifacts" / "provenance" / "fig-1.json"
            provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
            provenance["implementation_summary"] = ""
            provenance["method_components"] = []
            provenance_path.write_text(json.dumps(provenance, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            self._record_comparison(project_dir, target_id="fig-1")
            (project_dir / "report" / "main.tex").write_text(
                "\\documentclass{article}\n"
                "\\usepackage{graphicx}\n"
                "\\begin{document}\n"
                "\\includegraphics{artifacts/figures/target-a.png}\n"
                "report_anchor=fig:target-a\n"
                "\\end{document}\n",
                encoding="utf-8",
            )

            result = MODULE.validate_progress(project_dir)
            self.assertFalse(result["ok"])
            self.assertTrue(any("implementation_summary" in error for error in result["errors"]))
            self.assertTrue(any("method_components" in error for error in result["errors"]))

    def test_validate_progress_rejects_multiple_active_targets(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir)
            MODULE.inspect_paper(project_dir)
            self._fill_spec_docs(project_dir)
            self._write_todo(project_dir, active_target="target-a")
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "target-a",
                        "kind": "figure",
                        "paper_locator": "Fig. 1",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_a.py",
                        "config": "configs/a.yaml",
                        "output_path": "artifacts/figures/a.png",
                        "comparison_metric": "ssim",
                        "tolerance": "0.95",
                        "status": "ACTIVE",
                        "report_anchor": "fig:a",
                    },
                    {
                        "target_id": "target-b",
                        "kind": "figure",
                        "paper_locator": "Fig. 2",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_b.py",
                        "config": "configs/b.yaml",
                        "output_path": "artifacts/figures/b.png",
                        "comparison_metric": "ssim",
                        "tolerance": "0.95",
                        "status": "ACTIVE",
                        "report_anchor": "fig:b",
                    },
                ],
            )

            result = MODULE.validate_progress(project_dir)
            self.assertFalse(result["ok"])
            self.assertTrue(any("one ACTIVE target" in error for error in result["errors"]))

    def test_validate_completion_rejects_incomplete_target_matrix(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir)
            MODULE.inspect_paper(project_dir)
            self._fill_spec_docs(project_dir)
            self._write_todo(project_dir, active_target="fig-1")
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "fig-1",
                        "kind": "figure",
                        "paper_locator": "Fig. 1",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_target.py",
                        "config": "configs/fig_1.yaml",
                        "output_path": "artifacts/figures/target-a.png",
                        "comparison_metric": "ssim",
                        "tolerance": "0.95",
                        "status": "ACTIVE",
                        "report_anchor": "fig:target-a",
                    },
                    {
                        "target_id": "fig-2",
                        "kind": "figure",
                        "paper_locator": "Fig. 2",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_target_2.py",
                        "config": "configs/fig_2.yaml",
                        "output_path": "artifacts/figures/target-b.png",
                        "comparison_metric": "ssim",
                        "tolerance": "0.95",
                        "status": "PLANNED",
                        "report_anchor": "fig:target-b",
                    },
                ],
            )

            result = MODULE.validate_completion(project_dir)
            self.assertFalse(result["ok"])
            self.assertEqual(result["matched_target_count"], 0)
            self.assertEqual(result["total_target_count"], 2)
            self.assertTrue(any("Remaining targets are not MATCHED" in error for error in result["errors"]))

    def test_validate_progress_requires_reproduce_command(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir)
            MODULE.inspect_paper(project_dir)
            self._fill_spec_docs(project_dir)
            self._write_todo(project_dir, active_target="target-a")
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "target-a",
                        "kind": "figure",
                        "paper_locator": "Fig. 1",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_a.py",
                        "config": "configs/a.yaml",
                        "output_path": "artifacts/figures/a.png",
                        "comparison_metric": "ssim",
                        "tolerance": "0.95",
                        "status": "ACTIVE",
                        "report_anchor": "fig:a",
                    }
                ],
            )
            manifest = MODULE.load_manifest(project_dir)
            manifest["reproduce"]["command"] = ""
            MODULE.save_manifest(project_dir, manifest)

            result = MODULE.validate_progress(project_dir)
            self.assertFalse(result["ok"])
            self.assertTrue(any("reproduce.command" in error for error in result["errors"]))

    def test_validate_progress_allows_cluster_exec_without_local_cluster_slurm(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir, compute_mode="cluster")
            MODULE.inspect_paper(project_dir)
            self._fill_spec_docs(project_dir)
            self._write_todo(project_dir, active_target="target-a")
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "target-a",
                        "kind": "figure",
                        "paper_locator": "Fig. 1",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_a.py",
                        "config": "configs/a.yaml",
                        "output_path": "artifacts/figures/a.png",
                        "comparison_metric": "ssim",
                        "tolerance": "0.95",
                        "status": "ACTIVE",
                        "report_anchor": "fig:a",
                    }
                ],
            )
            with patch.object(MODULE, "cluster_delegate_script", return_value=None), patch.dict(
                MODULE.os.environ, {MODULE.CLUSTER_EXEC_ENV_VAR: "1"}, clear=False
            ):
                result = MODULE.validate_progress(project_dir)

            self.assertTrue(result["ok"], msg=result["errors"])

    def test_run_reproduce_fails_until_completion_gate_passes(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir)
            MODULE.inspect_paper(project_dir)
            self._fill_spec_docs(project_dir)
            self._write_todo(project_dir, active_target="fig-1")
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "fig-1",
                        "kind": "figure",
                        "paper_locator": "Fig. 1",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_target.py",
                        "config": "configs/fig_1.yaml",
                        "output_path": "artifacts/figures/target-a.png",
                        "comparison_metric": "ssim",
                        "tolerance": "0.95",
                        "status": "ACTIVE",
                        "report_anchor": "fig:target-a",
                    }
                ],
            )

            with self.assertRaises(MODULE.PaperReplicationError) as ctx:
                MODULE.run_reproduce(project_dir, local_exec=True)
            self.assertIn("validate-completion failed during reproduce", str(ctx.exception))

    def test_run_reproduce_uses_project_cluster_wrapper_when_present(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir, compute_mode="cluster", cluster_profile_hint="gautschi-gpu")

            calls: list[list[str]] = []

            def fake_run(command, text, capture_output, check):
                calls.append(command)
                return SimpleNamespace(returncode=0, stdout="{}", stderr="")

            with patch.object(MODULE.subprocess, "run", side_effect=fake_run):
                result = MODULE.run_reproduce(project_dir, local_exec=False)

            self.assertTrue(result["delegated"])
            self.assertEqual(calls[0][0], MODULE.sys.executable)
            self.assertEqual(calls[0][1], str(project_dir / "scripts" / "cluster_reproduce.py"))
            self.assertEqual(calls[0][-2:], ["--profile", "gautschi-gpu"])

    def test_cluster_delegate_info_prefers_project_cluster_wrapper(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir, compute_mode="cluster", cluster_profile_hint="gautschi-gpu")

            manifest = MODULE.load_manifest(project_dir)
            delegate = MODULE.cluster_delegate_info(project_dir, manifest)

            self.assertTrue(delegate["available"])
            self.assertEqual(delegate["command"][0], MODULE.sys.executable)
            self.assertEqual(delegate["command"][1], str(project_dir / "scripts" / "cluster_reproduce.py"))
            self.assertEqual(delegate["command"][-2:], ["--profile", "gautschi-gpu"])

    def test_cluster_wrapper_extract_run_id_supports_direct_and_nested_payloads(self):
        self.assertEqual(CLUSTER_MODULE.extract_run_id({"run_id": "direct-123"}), "direct-123")
        self.assertEqual(CLUSTER_MODULE.extract_run_id({"run": {"run_id": "nested-456"}}), "nested-456")

    def test_cluster_wrapper_classifies_retryable_hostname_failures(self):
        result = CLUSTER_MODULE.classify_retryable_transport_failure(
            255,
            "",
            "ssh: Could not resolve hostname gautschi.rcac.purdue.edu: -65563",
            {},
        )

        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(result["category"], "hostname_resolution")
        self.assertTrue(result["retryable"])

    def test_cluster_wrapper_retries_retryable_transport_failure_then_succeeds(self):
        with tempfile.TemporaryDirectory() as td:
            project_dir = pathlib.Path(td)
            cluster_script = project_dir / "cluster_slurm.py"
            cluster_script.write_text("#!/usr/bin/env python3\n", encoding="utf-8")
            responses = [
                SimpleNamespace(
                    returncode=255,
                    stdout="",
                    stderr="ssh: Could not resolve hostname gautschi.rcac.purdue.edu: -65563",
                ),
                SimpleNamespace(
                    returncode=0,
                    stdout='{"ok": true, "result": {"run_id": "run-123"}}',
                    stderr="",
                ),
            ]

            with patch.object(CLUSTER_MODULE.subprocess, "run", side_effect=responses), patch.object(
                CLUSTER_MODULE.time, "sleep"
            ) as sleep_mock:
                result = CLUSTER_MODULE.run_cluster_command_with_retries(
                    cluster_script,
                    ["init-run", "--prefix", "paper", "--profile", "gautschi-gpu"],
                    cwd=project_dir,
                    project_dir=project_dir,
                    profile="gautschi-gpu",
                    step="init-run",
                )

            self.assertEqual(result["run_id"], "run-123")
            sleep_mock.assert_called_once()
            status_path = project_dir / "artifacts" / "status" / "cluster_transport.json"
            payload = json.loads(status_path.read_text(encoding="utf-8"))
            self.assertTrue(payload["ok"])
            self.assertTrue(payload["recovered_from_retryable_error"])
            self.assertEqual(payload["previous_retryable_failures"], 1)
            self.assertEqual(payload["step"], "init-run")

    def test_cluster_wrapper_does_not_retry_nonretryable_transport_failure(self):
        with tempfile.TemporaryDirectory() as td:
            project_dir = pathlib.Path(td)
            cluster_script = project_dir / "cluster_slurm.py"
            cluster_script.write_text("#!/usr/bin/env python3\n", encoding="utf-8")
            response = SimpleNamespace(returncode=255, stdout="", stderr="Permission denied (publickey).")

            with patch.object(CLUSTER_MODULE.subprocess, "run", return_value=response) as run_mock, patch.object(
                CLUSTER_MODULE.time, "sleep"
            ) as sleep_mock:
                with self.assertRaises(CLUSTER_MODULE.ClusterDelegateError):
                    CLUSTER_MODULE.run_cluster_command_with_retries(
                        cluster_script,
                        ["init-run", "--prefix", "paper", "--profile", "gautschi-gpu"],
                        cwd=project_dir,
                        project_dir=project_dir,
                        profile="gautschi-gpu",
                        step="init-run",
                    )

            self.assertEqual(run_mock.call_count, 1)
            sleep_mock.assert_not_called()
            status_path = project_dir / "artifacts" / "status" / "cluster_transport.json"
            payload = json.loads(status_path.read_text(encoding="utf-8"))
            self.assertFalse(payload["ok"])
            self.assertFalse(payload["retryable"])
            self.assertEqual(payload["category"], "cluster_error")

    def test_cluster_wrapper_workload_command_lines_export_cluster_exec_flag(self):
        lines = CLUSTER_MODULE.workload_command_lines("staged-project", ["--smoke", "--seed", "0"])

        self.assertIn(f"export {CLUSTER_MODULE.CLUSTER_EXEC_ENV_VAR}=1", lines)
        self.assertEqual(lines[-1], '"bash" "scripts/reproduce_all.sh" "--local-exec" "--smoke" "--seed" "0"')

    def test_validate_completion_passes_when_all_targets_are_matched_and_report_pdf_exists(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir)
            MODULE.inspect_paper(project_dir)
            self._fill_spec_docs(project_dir)
            self._write_todo(project_dir, active_target="UNSET")
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "fig-1",
                        "kind": "figure",
                        "paper_locator": "Fig. 1",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_target.py",
                        "config": "configs/fig_1.yaml",
                        "output_path": "artifacts/figures/target-a.png",
                        "comparison_metric": "ssim",
                        "tolerance": "0.95",
                        "status": "MATCHED",
                        "report_anchor": "fig:target-a",
                    }
                ],
            )
            run_record = self._track_run(
                project_dir,
                "python3 - <<'PY'\nfrom pathlib import Path\nPath('artifacts/figures/target-a.png').write_bytes(b\"fresh-artifact\")\nPY",
                expected_artifacts=["artifacts/figures/target-a.png"],
            )
            self._register_artifact(
                project_dir,
                target_id="fig-1",
                run_id=run_record["run_id"],
                config_path="configs/fig_1.yaml",
            )
            self._record_comparison(project_dir, target_id="fig-1")
            (project_dir / "report" / "main.tex").write_text(
                "\\documentclass{article}\n"
                "\\usepackage{graphicx}\n"
                "\\begin{document}\n"
                "\\includegraphics{artifacts/figures/target-a.png}\n"
                "report_anchor=fig:target-a\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            self._write_report_pdf_stub(project_dir)

            result = MODULE.validate_completion(project_dir)
            self.assertTrue(result["ok"], msg=result["errors"])

    def test_author_code_policy_blocks_declared_author_code_paths_by_default(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir)
            manifest = MODULE.load_manifest(project_dir)
            manifest["policies"]["author_code_paths"] = ["/tmp/author-code"]
            MODULE.save_manifest(project_dir, manifest)

            result = MODULE.validate_spec(project_dir)
            self.assertFalse(result["ok"])
            self.assertTrue(any("author_code_policy" in error for error in result["errors"]))

            manifest["policies"]["author_code_policy"] = "allow_with_opt_in"
            MODULE.save_manifest(project_dir, manifest)
            result = MODULE.validate_spec(project_dir)
            self.assertFalse(any("author_code_policy" in error for error in result["errors"]))

    def test_validate_progress_rejects_case_study_code_matching_source_tree_code(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            (source_dir / "helper.py").write_text("print('author code')\n", encoding="utf-8")
            self._bootstrap(project_dir, source_dir)
            MODULE.inspect_paper(project_dir)
            self._fill_spec_docs(project_dir)
            self._write_todo(project_dir, active_target="target-a")
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "target-a",
                        "kind": "figure",
                        "paper_locator": "Fig. 1",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_a.py",
                        "config": "configs/a.yaml",
                        "output_path": "artifacts/figures/a.png",
                        "comparison_metric": "ssim",
                        "tolerance": "0.95",
                        "status": "ACTIVE",
                        "report_anchor": "fig:a",
                    }
                ],
            )
            (project_dir / "src" / "model.py").write_text("print('author code')\n", encoding="utf-8")

            result = MODULE.validate_progress(project_dir)
            self.assertFalse(result["ok"])
            self.assertTrue(any("matches source-tree code hash" in error for error in result["errors"]))

    def test_cluster_delegate_reports_availability_from_env_override(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            fake_cluster = root / "cluster_slurm.py"
            fake_cluster.write_text("#!/usr/bin/env python3\n", encoding="utf-8")
            self._bootstrap(project_dir, source_dir, compute_mode="cluster", cluster_profile_hint="gautschi-gpu")
            self._fill_spec_docs(project_dir)
            MODULE.inspect_paper(project_dir)
            self._write_todo(project_dir, active_target="target-a")
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "target-a",
                        "kind": "figure",
                        "paper_locator": "Fig. 1",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_a.py",
                        "config": "configs/a.yaml",
                        "output_path": "artifacts/figures/a.png",
                        "comparison_metric": "ssim",
                        "tolerance": "0.95",
                        "status": "ACTIVE",
                        "report_anchor": "fig:a",
                    }
                ],
            )

            with patch.dict("os.environ", {"PAPER_REPLICATION_CLUSTER_SLURM": str(fake_cluster)}):
                payload = MODULE.status_payload(project_dir)
            self.assertTrue(payload["cluster_delegate"]["available"])
            self.assertIn("cluster_reproduce.py", payload["cluster_delegate"]["command_string"])
            self.assertIn("--profile", payload["cluster_delegate"]["command"])

    def test_status_payload_surfaces_retryable_cluster_transport_state(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            fake_cluster = root / "cluster_slurm.py"
            fake_cluster.write_text("#!/usr/bin/env python3\n", encoding="utf-8")
            self._bootstrap(project_dir, source_dir, compute_mode="cluster", cluster_profile_hint="gautschi-gpu")
            MODULE.inspect_paper(project_dir)
            self._fill_spec_docs(project_dir)
            self._write_todo(project_dir, active_target="target-a")
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "target-a",
                        "kind": "figure",
                        "paper_locator": "Fig. 1",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_a.py",
                        "config": "configs/a.yaml",
                        "output_path": "artifacts/figures/a.png",
                        "comparison_metric": "ssim",
                        "tolerance": "0.95",
                        "status": "ACTIVE",
                        "report_anchor": "fig:a",
                    }
                ],
            )
            transport_path = project_dir / "artifacts" / "status" / "cluster_transport.json"
            transport_path.parent.mkdir(parents=True, exist_ok=True)
            transport_path.write_text(
                json.dumps(
                    {
                        "ok": False,
                        "retryable": True,
                        "category": "hostname_resolution",
                        "summary": "Retryable cluster transport failure during run-workload.",
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            with patch.dict("os.environ", {"PAPER_REPLICATION_CLUSTER_SLURM": str(fake_cluster)}):
                payload = MODULE.status_payload(project_dir)

            self.assertIn("cluster_transport", payload)
            self.assertTrue(payload["cluster_transport"]["retryable"])
            self.assertIn("Retry the cluster delegate", payload["next_action"])

    def test_validate_progress_fails_when_cluster_mode_lacks_delegate(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir, compute_mode="cluster")
            MODULE.inspect_paper(project_dir)
            self._fill_spec_docs(project_dir)
            self._write_todo(project_dir, active_target="target-a")
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "target-a",
                        "kind": "figure",
                        "paper_locator": "Fig. 1",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_a.py",
                        "config": "configs/a.yaml",
                        "output_path": "artifacts/figures/a.png",
                        "comparison_metric": "ssim",
                        "tolerance": "0.95",
                        "status": "ACTIVE",
                        "report_anchor": "fig:a",
                    }
                ],
            )

            with patch.dict("os.environ", {"PAPER_REPLICATION_CLUSTER_SLURM": str(root / "missing_cluster.py")}):
                result = MODULE.validate_progress(project_dir)
            self.assertFalse(result["ok"])
            self.assertTrue(any("cluster-slurm" in error for error in result["errors"]))

    def test_cli_round_trip_for_run_provenance_and_comparison(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_basic_source(source_dir)
            self._bootstrap(project_dir, source_dir)
            MODULE.inspect_paper(project_dir)
            self._fill_spec_docs(project_dir)
            self._write_todo(project_dir, active_target="UNSET")
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "fig-1",
                        "kind": "figure",
                        "paper_locator": "Fig. 1",
                        "source_locator": "main.tex",
                        "runner": "scripts/run_target.py",
                        "config": "configs/fig_1.yaml",
                        "output_path": "artifacts/figures/target-a.png",
                        "comparison_metric": "ssim",
                        "tolerance": "0.95",
                        "status": "MATCHED",
                        "report_anchor": "fig:target-a",
                    }
                ],
            )
            (project_dir / "report" / "main.tex").write_text(
                "\\documentclass{article}\n"
                "\\usepackage{graphicx}\n"
                "\\begin{document}\n"
                "\\includegraphics{artifacts/figures/target-a.png}\n"
                "report_anchor=fig:target-a\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            self._write_method_inputs(
                project_dir,
                code_path="src/model.py",
                config_path="configs/fig_1.yaml",
                paper_trace_path="spec/math_audit.md",
            )

            proc = subprocess.run(
                [
                    "python3",
                    str(SCRIPT),
                    "track-run",
                    "--project-dir",
                    str(project_dir),
                    "--label",
                    "cli-test",
                    "--shell-command",
                    "python3 - <<'PY'\nfrom pathlib import Path\nPath('artifacts/figures/target-a.png').write_bytes(b\"cli-generated\")\nPY",
                    "--expected-artifact",
                    "artifacts/figures/target-a.png",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + "\n" + proc.stderr)
            run_payload = json.loads(proc.stdout)["result"]
            run_id = run_payload["run_id"]

            proc = subprocess.run(
                [
                    "python3",
                    str(SCRIPT),
                    "register-target-artifact",
                    "--project-dir",
                    str(project_dir),
                    "--target-id",
                    "fig-1",
                    "--run-id",
                    run_id,
                    "--method-label",
                    "niff-baseline",
                    "--code-path",
                    "src/model.py",
                    "--config-path",
                    "configs/fig_1.yaml",
                    "--paper-trace-path",
                    "spec/math_audit.md",
                    "--seed",
                    "0",
                    "--implementation-kind",
                    "paper-method",
                    "--method-component",
                    "niff",
                    "--method-component",
                    "nsvi",
                    "--implementation-summary",
                    "Implements the paper method directly.",
                    "--baseline-faithful",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + "\n" + proc.stderr)

            proc = subprocess.run(
                [
                    "python3",
                    str(SCRIPT),
                    "record-comparison",
                    "--project-dir",
                    str(project_dir),
                    "--target-id",
                    "fig-1",
                    "--kind",
                    "figure",
                    "--note",
                    "CLI comparison note.",
                    "--acceptance-mode",
                    "exact-visual",
                    "--metric",
                    "ssim=0.99",
                    "--reference-path",
                    "artifacts/paper_figures/reference.png",
                    "--candidate-path",
                    "artifacts/figures/target-a.png",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + "\n" + proc.stderr)

            result = MODULE.validate_progress(project_dir)
            self.assertTrue(result["ok"], msg=result["errors"])

    @unittest.skipUnless(
        MODULE.detect_latex_builder() is not None and (shutil.which("pdftoppm") or shutil.which("mutool")),
        "LaTeX builder and PDF page renderer are required for the integration fixture.",
    )
    def test_golden_fixture_bootstrap_inspect_build_render_validate(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            source_dir = root / "paper-source"
            project_dir = root / "case-study"
            self._write_compile_source(source_dir)
            self._bootstrap(project_dir, source_dir)
            MODULE.inspect_paper(project_dir)
            self._fill_spec_docs(project_dir)
            build = MODULE.build_paper_pdf(project_dir)
            render = MODULE.render_paper_pages(project_dir, build["pdf_path"])
            rendered_png = project_dir / render["rendered_pages"][0]
            reproduced_png = project_dir / "artifacts" / "figures" / "reproduced-page.png"
            reproduced_png.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(rendered_png, reproduced_png)
            with reproduced_png.open("ab") as handle:
                handle.write(b"\nreproduced")
            self._write_matrix(
                project_dir,
                [
                    {
                        "target_id": "page-preview",
                        "kind": "figure",
                        "paper_locator": "Fig. synthetic",
                        "source_locator": "main.tex",
                        "runner": "scripts/reproduce_all.sh",
                        "config": "configs/smoke.yaml",
                        "output_path": "artifacts/figures/reproduced-page.png",
                        "comparison_metric": "byte-equality",
                        "tolerance": "exact",
                        "status": "MATCHED",
                        "report_anchor": "fig:page-preview",
                    }
                ],
            )
            self._write_todo(project_dir, active_target="UNSET")
            run_record = self._track_run(
                project_dir,
                "python3 - <<'PY'\nfrom pathlib import Path\npath = Path('artifacts/figures/reproduced-page.png')\npath.write_bytes(path.read_bytes() + b'\\nreproduced-again')\nPY",
                expected_artifacts=["artifacts/figures/reproduced-page.png"],
            )
            self._register_artifact(
                project_dir,
                target_id="page-preview",
                run_id=run_record["run_id"],
                config_path="configs/smoke.yaml",
            )
            self._record_comparison(project_dir, target_id="page-preview")
            (project_dir / "report" / "main.tex").write_text(
                "\\documentclass{article}\n"
                "\\usepackage{graphicx}\n"
                "\\begin{document}\n"
                "\\includegraphics{artifacts/figures/reproduced-page.png}\n"
                "report_anchor=fig:page-preview\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            self._write_report_pdf_stub(project_dir)

            spec_result = MODULE.validate_spec(project_dir)
            report_result = MODULE.validate_report(project_dir)
            progress_result = MODULE.validate_progress(project_dir)
            completion_result = MODULE.validate_completion(project_dir)

            self.assertTrue(spec_result["ok"], msg=spec_result["errors"])
            self.assertTrue(report_result["ok"], msg=report_result["errors"])
            self.assertTrue(progress_result["ok"], msg=progress_result["errors"])
            self.assertTrue(completion_result["ok"], msg=completion_result["errors"])


if __name__ == "__main__":
    unittest.main()
