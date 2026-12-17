import asyncio
import json

import httpx2 as http
import typer

from llm.config import Config
from llm.providers import Session
from llm.router import route
from sql_agent.agent import answer
from sql_agent.seed import seed as create

from .host import ask as invoke
from .host import connect

app = typer.Typer(no_args_is_help=True, pretty_exceptions_enable=False)


def execute(coro):
    try:
        return asyncio.run(coro)
    except Exception as exc:  # noqa: BLE001 - CLI exception boundary
        while isinstance(exc, BaseExceptionGroup):
            exc = exc.exceptions[0]
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from None


@app.command()
def seed():
    """Create sample data once."""
    try:
        create()
    except FileExistsError:
        typer.echo("Store already exists. No changes made.")


async def respond(task, question, provider, model, no_route, write=False):
    config = Config.load(provider)
    decision = route(question, task, model, no_route)
    async with http.AsyncClient(timeout=90, trust_env=False) as client:
        session = Session(config, decision.tier, client)
        if task == "sql":
            result = (await answer(question, session)).model_dump()
        else:
            async with connect(write=write) as tools:
                result = await invoke(
                    question,
                    session,
                    tools,
                    lambda args: typer.confirm("Approve write " + json.dumps(args) + "?"),
                )
        typer.echo(
            json.dumps(
                dict(
                    result,
                    route=decision.__dict__,
                    attempts=session.attempts,
                    tokens=session.tokens,
                ),
                indent=2,
            )
        )


@app.command()
def sql(
    question: str, provider: str | None = None, model: str | None = None, no_route: bool = False
):
    """Ask a read-only store question."""
    execute(respond("sql", question, provider, model, no_route))


@app.command()
def ask(
    question: str,
    provider: str | None = None,
    model: str | None = None,
    no_route: bool = False,
    allow_write: bool = False,
):
    """Ask the MCP assistant."""
    execute(respond("ask", question, provider, model, no_route, allow_write))


@app.command()
def evaluate(live: bool = False, provider: str | None = None, model: str = "router"):
    """Run 30 SQL cases. Any miss exits 1."""
    from eval.router_eval import run

    if not execute(run(Config.load(provider) if live else None, True, model)):
        raise typer.Exit(1)


@app.command()
def benchmark(live: bool = False, provider: str | None = None):
    """Compare three strategies on 34 cases each."""
    from eval.router_eval import run

    if not execute(run(Config.load(provider) if live else None)):
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
