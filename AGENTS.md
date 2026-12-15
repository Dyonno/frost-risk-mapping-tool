# Frost risk mapping research

Start with [project context and decisions](docs/PROJECT_CONTEXT.md) and the [runbook](docs/WORKFLOWS.md). Keep new decisions in that context file. The root [development specification](SKILL.md) describes the original design and legacy baseline. Prefer the workflows below for Australian research.

## Choose by task

| Task | Python module |
|---|---|
| [DPIRD station weather](.agents/skills/dpird-weather/SKILL.md) | [dpird](frost_workflows/dpird.py) |
| [Farm boundaries and raster alignment](.agents/skills/farm-geospatial-preparation/SKILL.md) | [geo](frost_workflows/geo.py) |
| [Match passes to local nights](.agents/skills/satellite-event-matching/SKILL.md) | [events](frost_workflows/events.py) |
| [ECOSTRESS thermal imagery](.agents/skills/ecostress-acquisition/SKILL.md) | [ecostress](frost_workflows/ecostress.py) |
| [Sentinel-2 vegetation context](.agents/skills/sentinel2-imagery/SKILL.md) | [sentinel](frost_workflows/sentinel.py) |
| [Terrain and drainage diagnostics](.agents/skills/terrain-analysis/SKILL.md) | [terrain](frost_workflows/terrain.py) |
| [Validate terrain associations](.agents/skills/spatial-model-validation/SKILL.md) | [validate](frost_workflows/validate.py) |
| [Himawari regional cooling, experimental](.agents/skills/himawari-acquisition/SKILL.md) | [himawari](frost_workflows/himawari.py) |

Use only the relevant steps. Run modules from the repository root. Leave skills here unless explicitly asked to install elsewhere. Share code through frost_workflows and keep acquisition separate from interpretation.

## Rules for contributors

- Treat this repository as public. Keep property files, event tables, maps, exact locations, logins, signed URLs and local logs outside version control. Inspect the staged diff and file list before pushing. Use synthetic tests.
- Distinguish regional weather, satellite surface temperature, crop-height exposure and observed crop damage. Report the date convention, valid area, missing data and independent event count. A missing image gives no evidence about frost.
- Preserve baseline results and MIT attribution. Avoid transferring the legacy aspect and lapse assumptions into local models. Reproduce the baseline on identical observations before adding features.
- Run `python -m pytest -q` after installing requirements-skills.txt. Stage specific files only. Legacy CLI tests can rewrite generated output folders. Never include those changes in a research patch.
