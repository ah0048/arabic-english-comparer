# EGX name screening API

A local FastAPI service and EGX interface for comparing Arabic and English names.
ArabNamer 0.1.3 is installed in the virtual environment; there is no local library checkout.

## Install and run

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
```

Start either mode by double-clicking its Windows launcher or running it in PowerShell:

```powershell
.\scripts\run-api.cmd
# Or, to serve the API with the UI:
.\scripts\run-with-ui.cmd
```

Use one launcher at a time on the default port. Press Ctrl+C to stop it.
For a different port: `.\scripts\run-with-ui.cmd --port 8001` (use that port in the URLs below).
The scripts use the local virtual environment without needing activation and work
when launched from another directory. API-only mode disables `/` and `/static`;
Swagger remains available at `/docs`.

For Bash on Linux/macOS, first create a native virtual environment:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
bash scripts/run-api.sh
# Or, to serve the API with the UI:
bash scripts/run-with-ui.sh
# Optional custom port:
bash scripts/run-with-ui.sh --port 8001
```

The Bash scripts also support Git Bash with the existing Windows virtual environment.
For Linux/macOS or WSL, create a virtual environment using that platform's Python;
the Windows environment cannot be reused as a native Linux/macOS environment.

- Interface: http://127.0.0.1:8000/
- Interactive API documentation: http://127.0.0.1:8000/docs
- Health: `GET /health`

## Compare two names

`POST /match`

```json
{
  "application_name": "Mohammed Ali",
  "blacklist_name": "محمد علي",
  "threshold": 85,
  "scorer": "full"
}
```

## Screen against a list

`POST /screen`

```json
{
  "application_name": "Mohammed Ali",
  "blacklist": ["محمد علي", "Mohammed Ali", "Omar Khalil"]
}
```

Accepts up to 500 names. Entries can also be objects such as
`{"id": "1", "name": "Mohammed Ali"}`. String entries receive positional IDs.
Responses include canonical Arabic names, similarity scores, review-candidate flags
and processing milliseconds. Unsupported blacklist entries are returned as unresolved
with null scores. Unsupported application names return HTTP 422.

## Generate English spellings from Arabic

`POST /transliterate/arabic-to-english`

```json
{
  "name": "أحمد خالد محمد حرحش",
  "max_variants": 100
}
```

The helper reverses ArabNamer's installed dictionary and retains its listed English
spellings for each normalized Arabic part. Known compound phrases such as
`عبد الرحمن` use the longest dictionary phrase. Unknown parts are romanized
offline by Uroman with the Arabic language code. The original Arabic vowel marks
are preserved for this fallback: `حرحش` produces `hrhsh`, while `حَرحَش` produces
`harhash`. Missing short vowels cannot reliably be inferred from unvowelled input.

Responses include each part's source (`dictionary` or `uroman`), alternatives,
full-name `variants`, `returned_count`, `total_combinations` (a decimal string),
`truncated`, `fallback_used`, warnings and processing time. `max_variants` is
1–1,000, default 100. The response counts Cartesian combinations before full-name
deduplication; only the requested prefix is generated, without materializing the
entire product. Order is deterministic, not a confidence ranking.

These are listed dictionary alternatives plus one approximate fallback spelling
per unknown part. They are not all possible real-world spellings, and dictionary
entries may themselves contain uncommon or incorrect variants.

The UI includes an **Arabic → English spellings** panel with per-part sources,
combination limits and JSON export.

## Matching behavior

Defaults: hybrid engine, full-name scorer, threshold 85. Use `scorer: "native"`
to try the original library's partial-name scoring. English names on either side
are converted to Arabic; Arabic names are normalized directly. This supports both
application/blacklist orientations. Select `strategy: "english"` on `/match` or
`/screen` to compare against our reverse-dictionary/Uroman English variants instead.
The English input is kept in Latin script, and the Arabic side is expanded. Both
Arabic and English input orientations and same-script comparisons are supported.

Matching checks at most `max_variants` combinations per Arabic name (1–100,
default 100), and returns the best score among the checked pairs. It exposes the
actual `application_compared` and `blacklist_compared` strings, `fallback_used`
and `variants_truncated`. Arabic representation fields can be null for Latin
inputs in English mode. Scores from the two strategies are not calibrated against
each other. Limits may omit relevant spellings; approximate fallback is not a
verified passport spelling. The original Arabic strategy remains the default.

Input cleanup removes stray Arabic vowel marks from Latin names before dictionary
lookup, fixing the leading-kasra issue in `ِAhmed`. Diacritics on Arabic names are
preserved for unknown-name romanization.

The model loads once per worker, uses one thread, and inference runs offline.
Model access is serialized. List screening converts the application once per request.
Names and blacklist entries are not persisted by the application.
Scores flag candidates for review; they are not identity probabilities.

## Project structure

- `app/main.py`: API routes and startup.
- `app/helpers/name_matching.py`: reusable matching helper.
- `app/helpers/english_variants.py`: reverse dictionary, compounds and Uroman fallback.
- `app/helpers/text_normalization.py`: input cleanup and script detection.
- `app/static/`: UI, EGX banner/logo, and Cairo fonts from Coding_Front.
- `.venv/`: installed dependencies and bundled ArabNamer model/dictionary.
- `requirements.txt`: runtime dependencies.
- `scripts/`: Windows CMD and Bash launchers for API-only and API-with-UI modes.
- `licenses/`: upstream MIT and CC-BY-4.0 notices.

Upstream ArabNamer: https://github.com/sayedyousef/arabnamer by Elsayed Yousef.
Library code is MIT; its dictionary and model are CC-BY-4.0.

This project uses the universal romanizer software 'uroman' written by Ulf Hermjakob,
USC Information Sciences Institute (2015-2020).
Uroman documentation: https://github.com/isi-nlp/uroman.
Its MIT notice is retained in `licenses/uroman-MIT.txt`.
