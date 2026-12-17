"""Start one optional vLLM server around the entire agent sweep."""
import subprocess
import sys
from pathlib import Path

import hydra
from omegaconf import DictConfig

from local_pi_config import local_profile

REPO = Path(__file__).resolve().parent.parent


def run_experiment(cfg, pi_dir=None):
    cmd = [sys.executable, '-u', str(REPO / 'scripts/run_experiment.py'),
           '--config-name', cfg.experiment, '-m', 'hydra/launcher=joblib',
           f'++container={cfg.container}', f'hydra.sweep.dir={cfg.run_path}/agents']
    if pi_dir is not None:
        cmd.append(f'pi_dir={pi_dir}')
    subprocess.run(cmd, cwd=REPO, check=True)


@hydra.main(version_base=None, config_path='config', config_name='config')
def main(cfg: DictConfig):
    if cfg.get('vllm'):
        with local_profile(REPO, cfg.run_path, cfg.vllm) as pi_dir:
            run_experiment(cfg, pi_dir)
    else:
        run_experiment(cfg)


if __name__ == '__main__':
    main()
