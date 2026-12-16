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

repo_path = Path(__file__).parent.parent

run_script = repo_path / "pi_run.py"
MAX_RUN_TIME = "2h"
TIMEOUT_CLEANUP_GRACE = "60s"

# Choose array of models, papers, harnesses, whether start vllm, 
# 
#  --paper-repli-skill PAPER_REPLI_SKILL
#                        paper replication skill copied into workspace
#  --target-paper TARGET_PAPER
#                        target paper to replicate
#  --pi-dir PI_DIR       pi auth to use in container
#  --pi-model PI_MODEL   model to use in container
#  --run-path RUN_PATH   run directory
#  --rm-container RM_CONTAINER
#                        remove container image
#  --max-followups MAX_FOLLOWUPS
#                        num of follow-up prompts

@hydra.main(config_path="./config", config_name="experiment_1") 
def main(cfg: DictConfig):

    if 'local_llm' in cfg:
        llm_cmd = [
                 sys.executable, "-m", "llm_local.serve_vllm",
                 f"vllm={cfg.local_llm.vllm}",
                 f"hydra.run.dir={cfg.run_path}"
                ]
        p_llm = subprocess.Popen(
                    llm_cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    )

    
    cmd = [
            "timeout", "--foreground", "--signal=INT",
            f"--kill-after={TIMEOUT_CLEANUP_GRACE}", MAX_RUN_TIME,
            sys.executable, "-u", run_script.as_posix(),
            "--paper-repli-skill", cfg.paper_replication_skill,
            "--target-paper", cfg.target_paper,
            "--pi-dir", cfg.pi_dir,
            "--pi-model", cfg.pi_model,
            "--run-path", cfg.run_path,
            "--rm-container", cfg.rm_container,
            "--max-followups", cfg.max_followups
            ]
    with subprocess.Popen(
            cmd,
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
