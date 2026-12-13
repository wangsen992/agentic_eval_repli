
from paper_repli.clients.base import BaseClient
import subprocess
import os
from pathlib import Path

class PiClient(BaseClient):

    def __init__(self, 
                 pi_coding_agent_dir: str,
                 model: str = None):

        self.pi_coding_agent_dir = Path(pi_coding_agent_dir).resolve()
        if not self.pi_coding_agent_dir.exists():
            raise FileExistsError(f"{self.pi_coding_agent_dir.as_posix()} does not exist")
        self.model = model

    def run_cmd(
            self, 
            message: str, 
            resume: bool = False,
            ):

        cmd = ["pi", "-p"]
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
        envs["PI_CODING_AGENT_DIR"] = self.pi_coding_agent_dir.as_posix()
        return envs
        
if __name__ == "__main__":
    client = PiClient("./agents/codex/.pi", model="openai-codex/gpt-6.2-sol")
    # env must include all 
    client.run("hi there")
    client.run("start from 0, add 1", resume=True)
    client.run("add 1 again", resume=True)
    client.run("add 1 again", resume=True)
    client.run("add 1 again", resume=True)
    client.run("add 1 again", resume=True)
