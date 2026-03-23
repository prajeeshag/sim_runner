import typer

from .main import install
from pathlib import Path

from cylc.flow.parsec.fileparse import read_and_proc


app = typer.Typer()


@app.command(name="install")
def install_workflow(workflow_name: str, inputdir: Path):
    install(workflow_name, inputdir)


if __name__ == "__main__":
    app()
