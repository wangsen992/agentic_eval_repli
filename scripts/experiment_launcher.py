"""Experiment launcher for one model

It's easier when we need to host local models
"""

import sys
import hydra
from omegaconf import OmegaConf, DictConfig
from pathlib import Path
import subprocess

repo_path = Path(__file__).parent.parent

run_script = repo_path / "pi_run.py"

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

@hydra.main(config_path="./config", config_name="experiment") 
def main(cfg: DictConfig):
    
    cmd = [
            sys.executable, run_script.as_posix(),
            "--paper-repli-skill", cfg.paper_replication_skill,
            "--target-paper", cfg.target_paper,
            "--pi-dir", cfg.pi_dir,
            "--pi-model", cfg.pi_model,
            "--run-path", cfg.run_path,
            "--rm-container", cfg.rm_container,
            "--max-followups", cfg.max_followups
            ]
    result = subprocess.run(
                cmd, 
                )

if __name__ == "__main__":
    main()
