"""DSAR command-line entry point."""

import click

from dsar.cli.commands.calculate import calculate


@click.group()
@click.version_option(package_name="dsar")
def main() -> None:
    """Calculate displacement seismic amplitude ratios."""


main.add_command(calculate)
