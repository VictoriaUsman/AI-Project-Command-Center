from __future__ import annotations

import argparse
import asyncio
import logging
import os
import signal
import sys

import anthropic
import yaml
from dotenv import load_dotenv
from rich.console import Console
from rich.logging import RichHandler
from rich.markdown import Markdown

console = Console()


def setup_logging(verbose: bool = False):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(message)s",
        datefmt="[%X]",
        handlers=[RichHandler(rich_tracebacks=True, console=console)],
    )
    # Quiet noisy libraries
    for lib in ("httpx", "httpcore", "urllib3", "googleapiclient"):
        logging.getLogger(lib).setLevel(logging.WARNING)


async def run_once(orchestrator) -> None:
    from reports.health_report import HealthReportBuilder

    console.rule("[bold green]Project Command Center — One-time Scan[/bold green]")
    report = await orchestrator.run_daily_scan()

    builder = HealthReportBuilder()
    md = builder.build_markdown(report)
    console.print(Markdown(md))

    output_dir = orchestrator.config.get("reports", {}).get("output_dir", "./output")
    os.makedirs(output_dir, exist_ok=True)
    ts = report.generated_at.strftime("%Y%m%d_%H%M%S")
    out_path = os.path.join(output_dir, f"report_{ts}.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(md)
    console.print(f"\n[dim]Report saved to {out_path}[/dim]")


async def run_service(orchestrator, config: dict) -> None:
    from scheduler.jobs import CommandCenterScheduler

    scheduler = CommandCenterScheduler(orchestrator, config)
    scheduler.start()

    console.rule("[bold green]Project Command Center — Running[/bold green]")
    console.print(f"[dim]Project:[/dim] {config['project']['name']}")
    console.print(
        f"[dim]Next daily scan:[/dim] "
        f"{scheduler.scheduler.get_job('daily_scan').next_run_time}"
    )
    console.print("[dim]Press Ctrl+C to stop.[/dim]\n")

    stop_event = asyncio.Event()

    def _handle_shutdown(sig, frame):
        console.print("\n[yellow]Shutting down...[/yellow]")
        scheduler.stop()
        stop_event.set()

    signal.signal(signal.SIGTERM, _handle_shutdown)
    signal.signal(signal.SIGINT, _handle_shutdown)

    await stop_event.wait()


async def main() -> None:
    load_dotenv()

    parser = argparse.ArgumentParser(
        description="Project Command Center — AI-powered project monitoring agent"
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run a single scan and exit instead of starting the scheduler.",
    )
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="Path to config YAML file (default: config.yaml).",
    )
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable debug logging.")
    args = parser.parse_args()

    setup_logging(args.verbose)

    if not os.path.exists(args.config):
        console.print(f"[red]Config file not found: {args.config}[/red]")
        console.print("Copy config.yaml and fill in your settings, then re-run.")
        sys.exit(1)

    with open(args.config, encoding="utf-8") as f:
        config = yaml.safe_load(f)

    client = anthropic.AsyncAnthropic(
        api_key=os.getenv("ANTHROPIC_API_KEY"),
    )

    from agents.orchestrator import ProjectOrchestrator

    orchestrator = ProjectOrchestrator(config, client)

    if args.once:
        await run_once(orchestrator)
    else:
        await run_service(orchestrator, config)


if __name__ == "__main__":
    asyncio.run(main())
