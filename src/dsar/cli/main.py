"""DSAR command-line entry point."""

import click


@click.command()
@click.version_option(package_name="dsar")
def main() -> None:
    """Calculate displacement seismic amplitude ratios."""
