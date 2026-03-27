import os
import sysconfig


def get_venv_executable(name: str) -> str:
    bin_dir = sysconfig.get_path("scripts")
    exe = os.path.join(bin_dir, name)
    if not os.path.isfile(exe):
        raise FileNotFoundError(f"{name} not found in {bin_dir}")
    return exe


def get_cylc_executable() -> str:
    return get_venv_executable("cylc")


def get_sqlite3_executable() -> str:
    return "sqlite3"
