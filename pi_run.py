"""First version of using pi to run paper replication in podman

Paper replication skill is captured in the skill, therefore we can put
the harness in the skill directly, just like how Hans & Bilionis did it. 

When calling the run, we can just run this script. Specify the exact skill
used for the paper replication. Use direct agent call inside container so
no special script needs to be sent into the container, which requires installing
addition packages.
"""

import subprocess
import os
from pathlib import Path
import shutil
import logging
import argparse
import random
import string

logger = logging.getLogger(__file__)

def random_string_gen(n=6):
    characters = string.ascii_letters + string.digits
    return "".join(random.choices(characters, k=n))

def build_args():
    parser = argparse.ArgumentParser(prog="pi launcher")
    parser.add_argument("--paper-repli-skill", help="paper replication skill copied into workspace")
    parser.add_argument("--target-paper", help="target paper to replicate")
    parser.add_argument("--pi-dir", help="pi auth to use in container")
    parser.add_argument("--pi-model", help="model to use in container",
                        default=None)
    parser.add_argument("--run-path", help="run directory")
    parser.add_argument("--rm-container", help="remove container image", type=bool,
                        default=True)
    parser.add_argument("--max-followups", help="num of follow-up prompts",
                        type=int, default=0)
    args = parser.parse_args()
    return args

def run_loop_hans_adapt(
        skill_path: Path,
        iterations=0,
        ):
    """run loop

    assume available in scope: pi_cmd, exec_cmd, harness_dir
    """
    log_message = """
    Document what you did in work_log.md file after every step. 
    Each entry should be in the format '[timestapm] content'
    """

    with open(skill_path/"prompts"/"initial_prompt.md", 'r') as f:
        task_message = f.read()
        task_message += log_message
    with open(skill_path/"prompts"/"followup_prompt.md", 'r') as f:
        followup_message = f.read()
        followup_message += log_message

    # initial prompt
    subprocess.run([*pi_cmd, task_message], check=True)

    validate = [*exec_cmd, "python3",
                str(harness_dir / "scripts/paper_replication.py"),
                "validate-completion", "--project-dir", "case_study"]
    for attempt in range(iterations):
        result = subprocess.run(validate)
        if result.returncode == 0:
            break
        if result.returncode != 1 or attempt == iterations:
            result.check_returncode()
        subprocess.run([*pi_cmd, followup_message], check=True)

def run_loop_hans_adapt_2(iterations=0):

    # We need to put the messages in individual skills here. that's easier to 
    # do without having to manage the complexity in this script
    repli_skill_path = src_skills_path/args.paper_repli_skill
    log_message = """
    Document what you did in work_log.md file after every step. 
    Each entry should be in the format '[timestapm] content'
    """

    with open(repli_skill_path/"prompts"/"initial_prompt.md", 'r') as f:
        task_message = f.read()
        task_message += log_message
    with open(repli_skill_path/"prompts"/"followup_prompt.md", 'r') as f:
        followup_message = f.read()
        followup_message += log_message

    # initial prompt
    subprocess.run([*pi_cmd, task_message], check=True)

    validate = [*exec_cmd, "python3",
                str(harness_dir / "scripts/paper_replication.py"),
                "validate-completion", "--project-dir", "case_study"]
    for attempt in range(iterations):
        result = subprocess.run(validate)
        if result.returncode == 0:
            break
        if result.returncode != 1 or attempt == iterations:
            result.check_returncode()
        subprocess.run([*pi_cmd, followup_message], check=True)


if __name__ == "__main__":
    args = build_args()
    paper_path = Path(args.target_paper).resolve()
    if not paper_path.exists():
        raise FileNotFoundError(f"{paper_path.name()} not found")

    podman_image = "repli/pi:dev"
    
    cmd = ["podman", "run", "--rm", podman_image]
    result = subprocess.run(cmd)
    if result.returncode != 0:
        raise FileNotFoundError(f"{podman_image} not available. Build it first")

    # pi run workspace preparation
    run_path: Path = Path(args.run_path).resolve()
    run_path.mkdir(parents=True, exist_ok=True)
    run_workspace_path = run_path/"workspace"
    run_workspace_path.mkdir()
    paper_path.copy(run_workspace_path/"task_paper.pdf")

    pi_dir = Path(args.pi_dir).resolve()

    skills = [
            "camoufox", 
            "read-academic-pdf", 
            args.paper_repli_skill
            ]

    src_skills_path = Path.cwd()/"skills"
    run_skills_path = run_workspace_path /  "skills"
    run_skills_path.mkdir(parents=True)

    # The Hans prompts and SKILL.md use this name inside the workspace.
    harness_dir = Path("skills/paper-replication")
    for s in skills:
        dest = harness_dir.name if s == args.paper_repli_skill else s
        shutil.copytree(src_skills_path/s, run_skills_path/dest)

    # launch podman container with harness script
    podman_container_name = "pi-run-"+ random_string_gen(6)
    podman_pi_dir = Path("/workspace/pi")
    podman_run_path = Path("/workspace/work")

    # the problem here is that the harness code needs to be inside the container
    # can we instead have the harness code outside the container but mapped it inside
    # to run it? 


    # command to start the container
    cmd = [
            "podman", "run", "-d",
            "--name", podman_container_name,
            "-v", f"{pi_dir.as_posix()}:{podman_pi_dir.as_posix()}",
            "-v", f"{run_path.as_posix()}:{podman_run_path.as_posix()}",
            "-e", f"PI_CODING_AGENT_DIR={podman_pi_dir.as_posix()}",
            "-w", (podman_run_path / "workspace").as_posix(),
            podman_image, "sleep", "infinity",
            ]
    subprocess.run(cmd, check=True)

    # prepare the cmd
    exec_cmd = ["podman", "exec", podman_container_name]
    pi_cmd = [
            *exec_cmd, 
            "pi", "--session", str(podman_run_path / "replication.jsonl"),
            ]
    if args.pi_model:
        pi_cmd.extend(["--model", args.pi_model])
    pi_cmd.append("-p")

    # actual harness code
    try:
        if args.paper_repli_skill ==  "paper-replication-hans-adapt":
            run_loop_hans_adapt(
                    skill_path=src_skills_path/"paper-replication-hans-adapt",
                    iterations=args.max_followups
                    )
    finally:
        # kill and remove container if needed
        subprocess.run(["podman", "stop", podman_container_name], check=True)
        if args.rm_container:
            subprocess.run(["podman", "container", "rm", podman_container_name], check=True)
    # Question: it seems the models do not strictly use figures or tables as targets.
