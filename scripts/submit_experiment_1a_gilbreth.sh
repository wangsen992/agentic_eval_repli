#!/usr/bin/env bash
#SBATCH --job-name=paper-repli
#SBATCH --account=rmaulik
#SBATCH --partition=a100-40gb
#SBATCH --nodes=1
#SBATCH --cpus-per-task=4
#SBATCH --gpus-per-node=1
#SBATCH --time=40:00:00
#SBATCH --mem=200GB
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

export PATH="$(dirname "$(realpath -s "$python_bin")"):$PATH"
run_dir="$PWD/run/experiment_1a_slurm_${SLURM_JOB_ID}"
exec srun --ntasks=1 --cpus-per-task="$SLURM_CPUS_PER_TASK" \
    "$python_bin" -u scripts/experiment_launcher.py \
    --config-name config \
    "hydra.run.dir=$run_dir" "$@"
