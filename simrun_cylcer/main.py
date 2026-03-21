from tests.conftest import src_dir
import subprocess
import shutil
from pathlib import Path
import typer
import os

app = typer.Typer()

def run_cmd(cmd: list[str]) -> None:
    try:
        result = subprocess.run(cmd, text=True, capture_output=True, check=True)
    except subprocess.CalledProcessError as e:
        print(e.stderr)
        raise typer.Abort
    print(result.stdout)

def get_rsync_cmd() -> str:
    env_rsync = os.environ.get("RSYNC_BIN")
    if env_rsync:
        if Path(env_rsync).exists():
            return env_rsync
        raise RuntimeError(f"RSYNC_BIN is set but not valid: {env_rsync}")
    rsync = shutil.which("rsync")
    if rsync:
        return rsync
    raise RuntimeError("rsync not found. Install it or set RSYNC_BIN")

def get_src_dir(workflow_name: str) -> Path:
    return Path.home() / "simrun-cylcer" / workflow_name

def rm_src(workflow_name: str):
    src_dir = get_src_dir(workflow_name)
    if src_dir.exists():
        shutil.rmtree(src_dir)

def sync_src(workflow_name: str):
    base_flow = Path(__file__).parent / "flow.cylc"
    workflow_file = Path("workflow.cylc")
    if not workflow_file.exists():
        print(f"{workflow_file} does not exist")
        raise typer.Abort()
    src_dir = get_src_dir(workflow_name)
    run_cmd([get_rsync_cmd(), "-av", "--delete", str(Path.cwd()), str(src_dir)])
    shutil.copy(workflow_file, src_dir/"flow.cylc")
    with open(src_dir/"flow.cylc", "a") as f:
        with open(base_flow, "r") as base:
            f.write(base.read())

@app.command()
def install(workflow_name: str):
    """Validate and Install a workflow"""
    src_dir = get_src_dir(workflow_name)
    if src_dir.exists():
        print(f"Error: A workflow with the name {workflow_name} already exists")
        raise typer.Abort()
    sync_src(workflow_name)

    try:
        run_cmd(["cylc", "validate", str(src_dir)])
    except typer.Abort:
        rm_src(workflow_name)
        raise
    run_cmd(["cylc", "install", str(src_dir)])

@app.command()
def clean(workflow_name: str):
    """Validate and Install a workflow"""
    run_cmd(["cylc", "clean", workflow_name, "-y"])

    src_dir = get_src_dir(workflow_name)
    if src_dir.exists():
        shutil.rmtree(src_dir)


if __name__ == "__main__":
    app()
