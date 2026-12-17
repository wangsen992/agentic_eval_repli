"""Experiment launcher for one model

It's easier when we need to host local models

example:
```python
python scripts/experiment_launcher.py \
        -m hydra/launcher=joblib \
        hydra.sweep.dir=run/experiment_1 
"""

import sys
import hydra
from omegaconf import OmegaConf, DictConfig
from pathlib import Path
import subprocess
import logging

logger = logging.getLogger(__name__)

repo_path = Path(__file__).resolve().parent.parent


@hydra.main(version_base=None, config_path="./config", config_name="experiment_1") 
def main(cfg: DictConfig):
    if cfg.get("container", "podman") == "apptainer":
        run_script = repo_path / "pi_run_apptainer.py"
    else:
        run_script = repo_path / "pi_run.py"

    run_agent(cfg, run_script, cfg.pi_dir, cfg.get('pi_model'))


def run_agent(cfg, run_script, pi_dir, pi_model):
    MAX_RUN_TIME = "2h"
    TIMEOUT_CLEANUP_GRACE = "60s"

    cmd = [
            "timeout", "--foreground", "--signal=INT",
            f"--kill-after={TIMEOUT_CLEANUP_GRACE}", MAX_RUN_TIME,
            sys.executable, "-u", run_script.as_posix(),
            "--paper-repli-skill", cfg.paper_replication_skill,
            "--target-paper", cfg.target_paper,
            "--pi-dir", pi_dir,
            "--run-path", cfg.run_path,
            "--rm-container", cfg.rm_container,
            "--max-followups", cfg.max_followups
            ]
    if pi_model:
        cmd.extend(["--pi-model", pi_model])
    with subprocess.Popen(
            cmd,
            cwd=repo_path,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            ) as proc:
        assert proc.stdout is not None
        for line in proc.stdout:
            logger.info("%s", line.rstrip("\r\n"))

        if returncode := proc.wait():
            raise subprocess.CalledProcessError(returncode, cmd)

if __name__ == "__main__":
    main()
