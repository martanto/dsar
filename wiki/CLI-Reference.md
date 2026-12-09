# CLI reference

Use `dsar calculate` for explicit dates, or the separate `calculate` executable
for today and recent days. All dates include both endpoints. Examples below
use a uv project; in an activated environment, omit the `uv run` prefix.
Replace `/path/to/sds` with the directory containing your archive's year folders.

## Commands

| Command | Short description | Required arguments | How to use |
| --- | --- | --- | --- |
| `dsar` | Show the command group. | None | `uv run dsar --help` |
| `dsar --version` | Print the installed package version. | None | `uv run dsar --version` |
| `dsar calculate` | Calculate an inclusive date range. | `--nslc`, `--sds-dir`, `--start-date`, `--end-date` | See [date range example](#calculate-a-date-range). |
| `calculate` | Show the relative-date command group. | None | `uv run calculate --help` |
| `calculate today` | Calculate today's local calendar date. | `--nslc`, `--sds-dir` | See [today example](#calculate-today). |
| `calculate previous` | Calculate N local calendar days ending today. | `--nslc`, `--sds-dir`, `--days` | See [recent days example](#calculate-recent-days). |

`today` is equivalent to `previous --days 1`. These are subcommands of the
standalone `calculate` executable, not subcommands of `dsar calculate`.

## Command-specific arguments

| Command | Argument | Type / accepted values | Default | Short description |
| --- | --- | --- | --- | --- |
| `dsar calculate` | `--start-date` | Date: `YYYY-MM-DD` | Required | First archive day, inclusive. |
| `dsar calculate` | `--end-date` | Date: `YYYY-MM-DD` | Required | Last archive day; must be on or after the start date. |
| `calculate previous` | `--days` | Integer, at least 1 | Required | Number of days including today; must fit within the calendar date range. |

## Shared options

These options apply to `dsar calculate`, `calculate today`, and
`calculate previous`. Boolean flags are enabled by their presence.

| Argument | Type / accepted values | Default | Short description | Example |
| --- | --- | --- | --- | --- |
| `--nslc` | String: `NETWORK.STATION.LOCATION.CHANNEL` | Required | Alphanumeric waveform codes; location may be empty. | `--nslc VG.OJN..EHZ` |
| `--sds-dir` | Existing readable directory | Required | SDS root containing year directories. | `--sds-dir "/path/to/sds"` |
| `--channel-type` | One alphanumeric character | `D` | SDS data type. | `--channel-type D` |
| `--lower-bands` | Pair of finite positive floats, `LOW < HIGH` | `4.5,8.0` | Numerator cutoffs in Hz after integration. | `--lower-bands 2,4` |
| `--higher-bands` | Pair of finite positive floats, `LOW < HIGH` | `8.0,16.0` | Denominator cutoffs in Hz after integration. | `--higher-bands 4,16` |
| `--window` | Positive fixed pandas interval | `10min` | Resampling window for median amplitudes. | `--window 1h` |
| `--minimum-completion-ratio` | Float in [0, 1] | `0.5` | Minimum finite, unmasked sample fraction of a full day. | `--minimum-completion-ratio 0.8` |
| `--output-dir` | Directory path | `output` beneath root or working directory | Output root; relative paths resolve against `--root-dir` or working directory. | `--output-dir results` |
| `--root-dir` | Directory path | Working directory | Anchor for relative output paths. | `--root-dir "/work/dsar"` |
| `--overwrite` | Boolean flag | `False` | Recalculate existing daily CSVs. | `--overwrite` |
| `--n-jobs` | Nonzero integer | `1` | Worker request; negative values follow joblib conventions. Effective count reserves two CPUs. | `--n-jobs 4` |
| `--verbose` | Boolean flag | `False` | Enable additional processing messages. | `--verbose` |
| `--help` | Boolean flag | `False` | Display help for the selected command and exit. | `calculate today --help` |

The CLI band options keep the pre-integration highpass at 0.1 Hz and four
filter corners. There is no CLI plotting command or configuration-file option.
Use the [Python API](API-Reference) to restore settings or plot results.

## Calculate a date range

```shell
uv run dsar calculate --nslc VG.OJN..EHZ --start-date 2025-01-01 --end-date 2025-01-31 --sds-dir "/path/to/sds"
```

This processes January 1 through January 31. For location `00`, use
`VG.OJN.00.EHZ` instead. On Windows, a quoted archive root can be
`--sds-dir "D:\Data\SDS"`.

## Calculate today

```shell
uv run calculate today --nslc VG.OJN..EHZ --sds-dir "/path/to/sds"
```

Uses the machine's local calendar date to select a UTC archive day. An ongoing
day can be skipped if it does not yet meet the completeness threshold.

## Calculate recent days

```shell
uv run calculate previous --days 3 --nslc VG.OJN..EHZ --sds-dir "/path/to/sds"
```

On December 9, this selects December 7, 8, and 9. Calendar arithmetic handles
month boundaries, year boundaries, and leap days.

## Customize processing

```shell
uv run dsar calculate --nslc VG.OJN..EHZ --start-date 2025-01-01 --end-date 2025-01-31 --sds-dir "/path/to/sds" --lower-bands 2,4 --higher-bands 4,16 --window 1h --n-jobs 4 --output-dir results --overwrite --verbose
```

## Configuration files

Every run saves `config.yaml` beneath its band and window directory. Restore
it using `DSAR.from_config("path/to/config.yaml")` in Python. Neither executable
accepts `--config`; use CLI options to select settings for a command-line run.

## Outputs and exit codes

| Result | Output / behavior |
| --- | --- |
| Daily CSV | `output/{NSLC}/{BANDS}Hz_{WINDOW}/daily/{YYYY-MM-DD}.csv`; existing daily files are reused unless overwritten. |
| Combined CSV | `output/{NSLC}/{BANDS}Hz_{WINDOW}/{NSLC}_{START_DATE}_{END_DATE}.csv`. |
| Configuration | `config.yaml` beside the combined CSV. |
| Standard output | `Combined CSV: ...` on successful completion. |
| Exit 0 | Command completed, including a run with no qualifying data. |
| Exit 2 | Invalid command usage or option values. |
| Exit 1 | Processing errors converted to Click errors, such as filesystem failures. |

The default band and window directory is `4.5-8.0_8.0-16.0Hz_10min`.
Daily CSVs contain `values`; the current combined output uses `mean` for plotting.
The index is named `datetime` and represents timezone-naive UTC timestamps.
