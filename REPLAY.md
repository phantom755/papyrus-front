# Reproducing the comparisons

[Release guide](RESEARCH.md) · [Download Papyrus Wrap 0.1.0](Papyrus-Wrap-0.1.0.zip?raw=true)

Extract the ZIP first. Paths in the commands refer to the extracted package. Individual source files on this page are for inspection.

The [published tables](wrap-scores.csv) contain the saved December 21 measurements. The commands below write new results in separate directories. No download is needed to inspect the tables. The [simulated example](WRAP.md#try-a-simulated-scroll) needs no actual scroll. These directions package the original experiment for another machine. The real-data workflow was not rerun when this archive was assembled.

## Inspect the counts offline

Run this example from `papyrus-wrap` with Python. It reads only the saved CSV files and uses the standard library.

```python
from pathlib import Path
import csv

for split in ("test", "transfer", "dev", "validation"):
    path = Path("evidence") / split / "scores.csv"
    with path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    for zone in ("all", "screen"):
        for method in ("first", "smooth", "wrap", "stable"):
            group = [r for r in rows if r["method"] == method and r["zone"] == zone]
            n = sum(int(r["n"]) for r in group)
            bad = sum(int(r["bad7"]) for r in group)
            print(split, zone, method, n, f"{bad/n:.2%}")
```

For split details, use `coverage.csv` for all sites, `scores.csv` for per-method counts, `summary.csv` for weighted and site-level scores, and `settings.json` for parameters and the five frozen module hashes. `pending.json` records any missing sites. The [software record](wrap-software.json) covers all 13 original Python files from the small package. Its 18 historical checks apply to that package only.

## Replay on public surfaces

Work from a fresh copy of the `papyrus-wrap` directory. The examples here use PowerShell. Use a new Python environment, preferably on a 64-bit machine. The original cache adapter expects 150 GB of free space before fetching a block, checks available memory and limits downloads per adapter. The free-space threshold is a historical safeguard. Actual storage depends on the requested regions. The public sources can change. See the [scan credits](WRAP-SOURCES.md) and [input file list](wrap-inputs.csv).

```powershell
python -m pip install ".[research]"
$env:WRAP_LAB = Join-Path (Get-Location).Path "wrap-inputs"
$env:WRAP_WORK = Join-Path (Get-Location).Path "wrap-cache"
New-Item -ItemType Directory -Path $env:WRAP_WORK -ErrorAction Stop
Copy-Item -LiteralPath inputs -Destination $env:WRAP_LAB -Recurse -ErrorAction Stop
```

Use two new paths for the input and cache directories. The next step downloads only the 52 listed mesh components. The benchmark uses the registered t2 meshes from PHerc. 139 and the three listed surfaces from PHerc. 1447. Review the URLs before running this command.

```powershell
$ErrorActionPreference = 'Stop'
foreach ($row in (Import-Csv -LiteralPath inputs/mesh-files.csv)) {
    if ($row.url -notmatch '^https://vesuvius-challenge-open-data\.s3\.amazonaws\.com/PHerc(0139|1447)/segments/') { throw 'Unexpected mesh host or path' }
    if ($row.path -notmatch '^(community139/w[0-9]{3}|flatinputs/1447-[0-9]+)/([xyz]\.tif|meta\.json)$') { throw 'Unexpected destination' }
    $out = Join-Path $env:WRAP_LAB $row.path
    if (Test-Path -LiteralPath $out) { throw "Choose a fresh input directory for $out" }
    New-Item -ItemType Directory -Path (Split-Path -Parent $out) -Force | Out-Null
    Invoke-WebRequest -Uri $row.url -OutFile $out
    if ((Get-FileHash -LiteralPath $out -Algorithm SHA256).Hash -ne $row.sha256) { throw "Wrong digest for $out" }
}
```

The [metadata](wrap-catalog.json) and [M7 level headers](Papyrus-Wrap-0.1.0.zip?raw=true) specify native orientation, shape and spacing. The adapter reads the mesh registry in this package instead of the original workstation's sibling checkout. It checks mesh digests on load. Its online mode fetches missing compressed M7 chunks from the Vesuvius Challenge bucket and interprets a missing M7 object returning HTTP 404 as fill. Review coverage if data has moved.

```powershell
python research/extract.py 0139 47 48 49 50 51 52 56 57 58 59 --count 8 --online --cache 6
python research/extract.py 1447 58 60 62 --count 8 --online --cache 6
python research/compare.py test transfer validation dev
```

The extractor chooses eight sites per source winding using the seed in [extract.py](wrap-extract.py). The [comparison](wrap-compare.py) constructs predictions before looking up the target intersections. Look in `results/fixed` under each split. A nonempty `pending.json` means the comparison is incomplete. Existing site records and profiles are reused. Use fresh output folders after changing any inputs or code. An empty file named `STOP` in the project directory signals a stop at a checkpoint.

## Figure provenance

The [four figures](GALLERY.md) use CT and M7 sections through the first site in each indicated direction. After the complete replay, the original Windows plotting command is `python research/cuts.py`. This fetches the CT chunks it needs and writes to `private/benchmark` locally. It uses the Segoe UI and Georgia fonts installed on the original Windows machine. The released images and their block digests are in [evidence/sections](GALLERY.md). The figures show curved normal sections. No characters have been drawn on the scan.
