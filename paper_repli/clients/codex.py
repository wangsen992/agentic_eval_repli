
from paper_repli.clients.base import BaseClient
import subprocess
import os
from pathlib import Path

class CodexClient(BaseClient):

    def __init__(self, 
                 codex_home: str = None,
                 model: str = None):

        self.codex_home = Path(codex_home).resolve()
        self.model = model

    def run_cmd(
            self, 
            message: str, 
            resume: bool = False,
            ):

        cmd = ["codex", "exec"]
        if resume:
            cmd.append("resume")
            cmd.append("--last")
        cmd.append("--skip-git-repo-check")
        if self.model:
            cmd.extend(["--model", self.model])

        cmd.append(message)
        return cmd

    def run_envs(
            self, 
            ) -> dict:

        envs = dict()
        envs["CODEX_HOME"] = self.codex_home.as_posix()
        return envs

if __name__ == "__main__":
    client = CodexClient(model="gpt-6.1-terra", codex_home="./codex_home/")
    client.run("hi there")
    client.run("start from 0, add 1", resume=True)
    client.run("add 1 again", resume=True)
    client.run("add 1 again", resume=True)
    client.run("add 1 again", resume=True)
    client.run("add 1 again", resume=True)
