#!/usr/bin/python3

from __future__ import annotations

import argparse
import os
import subprocess
from collections import UserDict
from pathlib import Path

import yaml


def execute(cmd, check=True):
    print(cmd)
    subprocess.run(cmd, check=check)


def parse_seq(value: str) -> list[int]:
    """ Parse a sequence string like "1-3,5,7-8" to a list of integers [1,2,3,5,7,8] """
    value = str(value).replace(" ", "").split(",")
    ret = []
    for p in filter(None, value):
        if "-" in p:
            s, e = map(int, p.split("-"))
            ret.extend(range(s, e + 1))
        else:
            ret.append(int(p))
    return ret


class DockerCmd(UserDict):
    registered = {"file", "image", "name", "port", "volume", "env", "workdir", "options"}

    def __init__(self, cfg: Path):
        cfg = cfg.absolute()
        os.chdir(cfg.parent)
        with cfg.open() as f:
            super().__init__(yaml.safe_load(f))
        if not set(self.keys()).issubset(self.registered):
            raise ValueError(f"Invalid keys: {set(self.keys()) - self.registered}")
        # build Dockerfile
        file = Path(self.get("file"))
        if file:
            if not file.is_file(): raise FileNotFoundError(f"File not found: {file.absolute()}")
            execute(["docker", "build", "-t", str(self["image"]), "-f", str(file), "."])
        # name
        self.setdefault("name", cfg.stem)
        # port
        self["port"] = parse_seq(self.get("port", ""))
        # volume
        self["volume"] = [f"{k}:{v}" for k, v in self.get("volume", {}).items()]
        self["volume"].sort()
        # other
        # self["cpus"] = float(self.get("cpus", os.cpu_count()))
        # self["gpus"] = self.get("gpus", "all")

    def export(self) -> list[str]:
        cmd = ["docker", "run"]
        # other
        if self.get("name"): cmd.append(f"--name={self['name']}")
        if self.get("workdir"): cmd.append(f"--workdir={self['workdir']}")
        # cmd += f"--cpus {self['cpus']} --gpus {self['gpus']} "
        if self.get("options"): cmd.extend(self["options"])
        # port: <1st>:22
        ports = self["port"]
        if ports:
            cmd.extend(["-p", f"{ports[0]}:22"])
            ports = ports[1:]
        for p in ports:
            cmd.extend(["-p", f"{p}:{p}"])
        # volume
        for v in self["volume"]: cmd.extend(["-v", v])
        # env
        for k, v in self.get("env", {}).items(): cmd.extend(["-e", f"{k}={v}"])
        # image
        cmd.append(str(self["image"]))
        return cmd


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("config", type=str, help="Docker container configuration file (YAML)")
    args = parser.parse_args()

    dcmd = DockerCmd(Path(args.config))
    execute(dcmd.export())
