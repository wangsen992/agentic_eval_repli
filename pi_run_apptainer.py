"""Run the pi_run.py replication workflow with an Apptainer Pi SIF."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
TEXT = 'paper-replication-text-prompt-only'
ADAPT = 'paper-replication-hans-adapt'
WORK = '/workspace/work'
LOG = "\nDocument what you did in work_log.md file after every step.\nEach entry should be in the format '[timestamp] content'\n"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--paper-repli-skill', required=True, choices=[ADAPT, TEXT])
    p.add_argument('--target-paper', required=True, type=Path)
    p.add_argument('--pi-dir', required=True, type=Path, help='Writable Pi agent/config directory')
    p.add_argument('--pi-model')
    p.add_argument('--run-path', required=True, type=Path)
    p.add_argument('--max-followups', type=int, default=0)
    p.add_argument('--image', type=Path, default=ROOT / 'apptainer/pi.sif')
    p.add_argument('--rm-container', help='Compatibility only; no named container is created')
    a = p.parse_args()
    paper, agent, image, run = [x.expanduser().resolve() for x in
                                (a.target_paper, a.pi_dir, a.image, a.run_path)]
    if not image.is_file() or not paper.is_file() or not agent.is_dir():
        p.error('expected an existing --image SIF, --target-paper file, and --pi-dir directory')
    if a.max_followups < 0:
        p.error('--max-followups must be nonnegative')
    if not shutil.which('apptainer'):
        p.error('apptainer not found on PATH')
    if (run / 'workspace').exists() or (run / 'replication.jsonl').exists():
        p.error('use a fresh --run-path to avoid mixing runs')

    ws = run / 'workspace'
    skill = ROOT / 'skills' / a.paper_repli_skill
    prompts = skill / 'prompts'
    initial = (prompts / 'initial_prompt.md').read_text() + LOG
    followup = (prompts / 'followup_prompt.md').read_text() + LOG
    ws.mkdir(parents=True)
    shutil.copy2(paper, ws / 'task_paper.pdf')
    for src in [ROOT / 'skills/camoufox', ROOT / 'skills/read-academic-pdf', skill]:
        shutil.copytree(src, ws / 'skills' / ('paper-replication' if src == skill else src.name))

    # Share private home/tmp across exec calls in this run, not with the login account.
    def pi_cmd(n:int):
        cmd = [*execute, 'pi', '--session', f'{WORK}/replication_{n}.jsonl']
        if a.pi_model:
            cmd += ['--model', a.pi_model]
        return cmd

    with tempfile.TemporaryDirectory(prefix='pi-apptainer-') as scratch:
        execute = ['apptainer', 'exec', '--containall', '--no-mount', 'hostfs,bind-paths',
                   '--workdir', scratch, '--bind', f'{agent}:/workspace/pi:rw',
                   '--bind', f'{run}:{WORK}:rw', '--pwd', f'{WORK}/workspace',
                   '--bind', '/etc/resolv.conf:/etc/resolv.conf:ro',
                   '--env', 'PI_CODING_AGENT_DIR=/workspace/pi', str(image)]
        subprocess.run([*pi_cmd(0), '-p', initial], check=True)
        for attempt in range(a.max_followups):
            if a.paper_repli_skill == ADAPT:
                result = subprocess.run([*execute, 'python3', 'skills/paper-replication/scripts/paper_replication.py',
                                         'validate-completion', '--project-dir', 'case_study'])
                if result.returncode == 0:
                    break
                if result.returncode != 1:
                    result.check_returncode()
            subprocess.run([*pi_cmd(attempt+1), '-p', followup], check=True)


if __name__ == '__main__':
    main()
