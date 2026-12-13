
from paper_repli.clients.base import BaseClient
import subprocess
import os
from pathlib import Path

class ClaudeClient(BaseClient):

    def __init__(self, 
                 model: str = None):

        self.model = model

    def run_cmd(
            self, 
            message: str, 
            resume: bool = False,
            ):

        cmd = ["claude", "-p"]
        if resume:
            cmd.append("--continue")
        if self.model:
            cmd.extend(["--model", self.model])

        cmd.append(message)
        return cmd

    def run_envs(
            self, 
            ) -> dict:

        envs = dict()
        return envs


if __name__ == "__main__":
    client = ClaudeClient(model="claude-sonnet-5-5")
    client.run("hi there")
    client.run("start from 0, add 1", resume=True)
    client.run("add 1 again", resume=True)
    client.run("add 1 again", resume=True)
    client.run("add 1 again", resume=True)
    client.run("add 1 again", resume=True)
