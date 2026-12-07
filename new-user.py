#!/usr/bin/python3

import argparse
import json
import subprocess
from collections import UserDict
from pathlib import Path


def execute(cmd, check=True):
    print("\033[32m\033[1m" + " ".join(cmd) + "\033[0m")
    ret = subprocess.run(cmd, check=False).returncode
    if check and ret: raise OSError("Fail to execute")
    return ret


class UserCfg(UserDict):
    registered = {"name", "passwd", "email"}

    def __init__(self, file):
        with open(file) as f:
            super().__init__(json.load(f))
        # Check if all keys are registered
        for k, v in self.items():
            if k not in self.registered: raise ValueError(f"Invalid key {k}.")
            if not v: raise ValueError(f'Empty value for "{k}".')

    def generate(self):
        # git
        execute(["git", "config", "--global", "credential.helper", "store"])
        execute(["git", "config", "--global", "user.name", self["name"]])
        execute(["git", "config", "--global", "user.email", self["email"]])
        # ssh
        file = Path.home() / ".ssh/id_rsa"
        execute(["ssh-keygen", "-t", "rsa", "-C", self["email"], "-N", self["passwd"], "-f", str(file)])
        # ssh-copy-id <user>@<host>


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("json", type=str)
    args = parser.parse_args()

    # python new-user.py user-tongzj.json
    ucfg = UserCfg(args.json)
    ucfg.generate()
