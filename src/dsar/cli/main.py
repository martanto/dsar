"""DSAR command-line entry point.

Example:
    >>> import dsar.cli.main
"""

import click

from dsar.cli.commands.calculate import calculate


@click.group()
@click.version_option(package_name="dsar")
def main() -> None:
    """Calculate displacement seismic amplitude ratios.
    
    Example:
        >>> from click.testing import CliRunner
        >>> result = CliRunner().invoke(main, ["--help"])
        >>> result.exit_code
        0
    """


main.add_command(calculate)
