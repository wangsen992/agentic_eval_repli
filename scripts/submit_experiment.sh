#!/usr/bin/env bash
#SBATCH --job-name=paper-repli
#SBATCH --constraint=cpu
#SBATCH --qos=regular
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=40
#SBATCH --time=18:00:00
#SBATCH --output=slurm-%x-%j.out

set -euo pipefail

# Submit from the repository root: sbatch -A ACCOUNT scripts/submit_experiment.sh
cd "${SLURM_SUBMIT_DIR:?Submit this script with sbatch from the repository root}"
if [[ ! -f scripts/experiment_launcher.py ]]; then
    echo "Submit this script from the repository root." >&2
    exit 1
fi

python_bin=${EXPERIMENT_PYTHON:-./venv/bin/python}
if [[ ! -x "$python_bin" ]]; then
    echo "Python not executable: $python_bin (set EXPERIMENT_PYTHON to override)." >&2
    exit 1
fi

sweep_dir="run/experiment_1_slurm_${SLURM_JOB_ID}"
exec srun --ntasks=1 --cpus-per-task="$SLURM_CPUS_PER_TASK" \
    "$python_bin" -u scripts/experiment_launcher.py \
    -m hydra/launcher=joblib hydra.launcher.n_jobs=10 \
    "hydra.sweep.dir=$sweep_dir" "$@"
