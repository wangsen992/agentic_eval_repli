"""First version of using codex to run paper replication in podman

Paper replication skill is captured in the skill, therefore we can put
the harness in the skill directly, just like how Hans & Bilionis did it. 

When calling the run, we can just run this script. Specify the exact skill
used for the paper replication. Use direct agent call inside container so
no special script needs to be sent into the container, which requires installing
addition packages.
"""

import subprocess
import os
from paper_repli.clients.codex import CodexClient
from pathlib import Path
import shutil
import logging
import argparse

logger = logging.getLogger(__file__)

def build_args():
    parser = argparse.ArgumentParser(prog="codex launcher")
    parser.add_argument("--paper-repli-skill", help="paper replication skill copied into workspace")
    parser.add_argument("--target-paper", help="target paper to replicate")
    parser.add_argument("--codex-home", help="codex auth to use in container")
    parser.add_argument("--run-path", help="run directory")
    args = parser.parse_args()
    return args

if __name__ == "__main__":
    args = build_args()
    paper_path = Path(args.target_paper).resolve()
    if not paper_path.exists():
        raise FileNotFoundError(f"{paper_path.name()} not found")

    podman_image = "repli/codex:dev"
    
    cmd = ["podman", "run", "--rm", podman_image]
    result = subprocess.run(cmd)
    if result.returncode != 0:
        raise FileNotFoundError(f"{podman_image} not available. Build it first")

    # codex run workspace preparation
    run_path: Path = Path(args.run_path).resolve()
    run_path.mkdir(parents=True)
    run_workspace_path = run_path/"workspace"
    run_workspace_path.mkdir()
    paper_path.copy(run_workspace_path/"task_paper.pdf")

    codex_home_dir = Path(args.codex_home).resolve()

    skills = [
            "camoufox", 
            "read-academic-pdf", 
            args.paper_repli_skill
            ]

    src_skills_path = Path.cwd()/"skills"
    run_skills_path = run_workspace_path / ".agents" / "skills"
    run_skills_path.mkdir(parents=True)

    for s in skills:
        shutil.copytree(src_skills_path/s, run_skills_path/s)

    # launch podman container with harness script
    podman_container_name = "codex-test"
    podman_codex_home_dir = Path("/workspace/codex_home")
    podman_run_path = Path("/workspace/work")

    # the problem here is that the harness code needs to be inside the container
    # can we instead have the harness code outside the container but mapped it inside
    # to run it? 
    task_message = f"""
    read the paper in workspace, {args.paper_repli_skill} skill to replicate
    the paper. 
    Create a work_log.md file. Whenever you do something, append an update to this file
    and describe what you will do and what you have accomplished.
    After the task is complete, identify the session log for the current session, 
    copy it into current workspace.
    """
    cmd = [
            "podman", "run", "--rm",
            "-v", f"{codex_home_dir.as_posix()}:{podman_codex_home_dir.as_posix()}",
            "-v", f"{run_path.as_posix()}:{podman_run_path.as_posix()}",
            "-e", f"CODEX_HOME={podman_codex_home_dir.as_posix()}",
            "-w", podman_run_path.as_posix(),
            podman_image,
            "codex", "exec", "--skip-git-repo-check",
            task_message
            ]
    subprocess.run(cmd, stderr=subprocess.DEVNULL)
