from cmath import e
import typer

from .main import install
from pathlib import Path

from cylc.flow.parsec.fileparse import parse
from cylc.flow.graph_parser import GraphParser
from cylc.flow.config import WorkflowConfig
from cylc.flow.cycling.integer import IntegerSequence
from optparse import Values

app = typer.Typer()


@app.command(name="install")
def install_workflow(workflow_name: str, inputdir: Path):
    install(workflow_name, inputdir)


@app.command()
def cylc_parse(fpath: Path):
    config = WorkflowConfig("test", fpath, Values())
    print(config.sequences[0].get_stop_point())
    print(config.sequences[0].get_interval())
    print(isinstance(config.sequences[0], IntegerSequence))
    edges = config.edges[config.sequences[0]]
    print(edges)


def parse_graph(parser, ele):
    print(ele)
    if isinstance(ele, list):
        for iele in ele:
            parse_graph(parser, iele)
    else:
        parser.parse_graph(ele)


if __name__ == "__main__":
    app()
