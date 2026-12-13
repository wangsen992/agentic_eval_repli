
import os
import subprocess
from abc import ABC, abstractmethod

class BaseClient(ABC):

    @abstractmethod
    def run_envs(
            self, 
            ) -> dict:

        return dict()

    @abstractmethod
    def run_cmd(
            self, 
            message: str, 
            resume: bool
            ) -> list:

        return []
    
    def run(
            self,
            message: str, 
            resume: bool = False
            ):
        """Run with local cli, will not work with containers
        
        For container, this will need to be overwritten. 
        """
        subprocess.run(
                self.run_cmd(message, resume=resume), 
                env=os.environ | self.run_envs(),
                stderr=subprocess.DEVNULL
                )

