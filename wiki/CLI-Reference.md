# CLI reference

## Commands

`dsar calculate` processes inclusive explicit dates. The standalone
`calculate today` and `calculate previous --days N` use the local calendar date.
`--days` includes today.

## Shared options

The generated help below lists defaults and required options. Frequency bands
are positive increasing cutoffs in Hz. Use two dots for an empty location.

## dsar

```text
Usage: dsar [OPTIONS] COMMAND [ARGS]...

  Calculate displacement seismic amplitude ratios.

  Example:     >>> from click.testing import CliRunner     >>> result =
  CliRunner().invoke(main, ["--help"])     >>> result.exit_code     0

Options:
  --version  Show the version and exit.
  --help     Show this message and exit.

Commands:
  calculate  Calculate and save daily and combined DSAR for an inclusive...
```

## dsar calculate

```text
Usage: dsar calculate [OPTIONS]

  Calculate and save daily and combined DSAR for an inclusive date range.

  Example:     >>> from click.testing import CliRunner     >>> result =
  CliRunner().invoke(calculate, ["--help"])     >>> result.exit_code     0

Options:
  --nslc NETWORK.STATION.LOCATION.CHANNEL
                                  Waveform identifier; use two dots for an
                                  empty location (VG.OJN..EHZ).  [required]
  --sds-dir DIRECTORY             SDS archive root containing the year
                                  directories.  [required]
  --channel-type TEXT             SDS data type.  [default: D]
  --lower-bands LOW,HIGH          Numerator cutoffs in Hz after integration
                                  (default: 4.5,8.0).
  --higher-bands LOW,HIGH         Denominator cutoffs in Hz after integration
                                  (default: 8.0,16.0).
  --window TEXT                   Resampling interval.  [default: 10min]
  --minimum-completion-ratio FLOAT RANGE
                                  Minimum observed fraction of a full day.
                                  [default: 0.5; 0<=x<=1]
  --output-dir DIRECTORY          Output root; defaults to output beneath
                                  root-dir or the working directory.
  --root-dir DIRECTORY            Base directory for relative output paths;
                                  defaults to the working directory.
  --overwrite                     Recalculate existing daily CSV files.
  --n-jobs INTEGER                Nonzero worker request; -1 requests all
                                  CPUs, capped to reserve two CPUs.  [default:
                                  1]
  --verbose                       Log additional processing details.
  --start-date [%Y-%m-%d]         First archive day (inclusive), YYYY-MM-DD.
                                  [required]
  --end-date [%Y-%m-%d]           Last archive day (inclusive), YYYY-MM-DD.
                                  [required]
  --help                          Show this message and exit.
```

## calculate today

```text
Usage: calculate today [OPTIONS]

  Calculate today (equivalent to previous --days 1).

  Example:     >>> from click.testing import CliRunner     >>> result =
  CliRunner().invoke(today, ["--help"])     >>> result.exit_code     0

Options:
  --nslc NETWORK.STATION.LOCATION.CHANNEL
                                  Waveform identifier; use two dots for an
                                  empty location (VG.OJN..EHZ).  [required]
  --sds-dir DIRECTORY             SDS archive root containing the year
                                  directories.  [required]
  --channel-type TEXT             SDS data type.  [default: D]
  --lower-bands LOW,HIGH          Numerator cutoffs in Hz after integration
                                  (default: 4.5,8.0).
  --higher-bands LOW,HIGH         Denominator cutoffs in Hz after integration
                                  (default: 8.0,16.0).
  --window TEXT                   Resampling interval.  [default: 10min]
  --minimum-completion-ratio FLOAT RANGE
                                  Minimum observed fraction of a full day.
                                  [default: 0.5; 0<=x<=1]
  --output-dir DIRECTORY          Output root; defaults to output beneath
                                  root-dir or the working directory.
  --root-dir DIRECTORY            Base directory for relative output paths;
                                  defaults to the working directory.
  --overwrite                     Recalculate existing daily CSV files.
  --n-jobs INTEGER                Nonzero worker request; -1 requests all
                                  CPUs, capped to reserve two CPUs.  [default:
                                  1]
  --verbose                       Log additional processing details.
  --help                          Show this message and exit.
```

## calculate previous

```text
Usage: calculate previous [OPTIONS]

  Calculate the last DAYS calendar days, including today.

  Example:     >>> from click.testing import CliRunner     >>> result =
  CliRunner().invoke(previous, ["--help"])     >>> result.exit_code     0

Options:
  --nslc NETWORK.STATION.LOCATION.CHANNEL
                                  Waveform identifier; use two dots for an
                                  empty location (VG.OJN..EHZ).  [required]
  --sds-dir DIRECTORY             SDS archive root containing the year
                                  directories.  [required]
  --channel-type TEXT             SDS data type.  [default: D]
  --lower-bands LOW,HIGH          Numerator cutoffs in Hz after integration
                                  (default: 4.5,8.0).
  --higher-bands LOW,HIGH         Denominator cutoffs in Hz after integration
                                  (default: 8.0,16.0).
  --window TEXT                   Resampling interval.  [default: 10min]
  --minimum-completion-ratio FLOAT RANGE
                                  Minimum observed fraction of a full day.
                                  [default: 0.5; 0<=x<=1]
  --output-dir DIRECTORY          Output root; defaults to output beneath
                                  root-dir or the working directory.
  --root-dir DIRECTORY            Base directory for relative output paths;
                                  defaults to the working directory.
  --overwrite                     Recalculate existing daily CSV files.
  --n-jobs INTEGER                Nonzero worker request; -1 requests all
                                  CPUs, capped to reserve two CPUs.  [default:
                                  1]
  --verbose                       Log additional processing details.
  --days INTEGER RANGE            Number of calendar days including today;
                                  must fit in the calendar date range.  [x>=1;
                                  required]
  --help                          Show this message and exit.
```

## Outputs and exit codes

Successful processing prints the combined CSV path and exits with zero.
Invalid options exit with Click usage errors; processing errors report a message.
Daily CSVs, combined CSV and `config.yaml` are written beneath the output root.
Configuration files can be restored with `DSAR.from_config()` in Python;
the CLI does not provide a configuration-file option.
