# BareBonesGameGen

A simple CLI tool to generate single-file HTML games from a prompt and measure how diverse those games are. (For technical details on the diversity metric and models, see [DIVERSITY.md](DIVERSITY.md).)

---

## Setup

### Node (required for generation and extraction)

```powershell
npm install
```

Add your BayLeaf settings in `.env` (optional if using defaults):

```env
BAYLEAF_API_KEY=campus
BAYLEAF_MODEL=openrouter:deepseek/deepseek-v4.1-flash-1017
```

### Python (only needed for diversity scoring and benchmarking)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-diversity.txt
```

> The first time you run diversity or benchmarking, it downloads the embedding models (~90 MB each).

---

## 1. Generate Games

Run either the Node or Python script with your prompt. Your prompt is sent directly to the model with no extra system instructions, and the generated HTML is saved to `games/game-YYYYMMDD-HHMMSS.html` (alongside a `.raw.txt` log).

```powershell
# Node
npm run gen -- "Make a single-file HTML arcade game"

# Python
python gamegen.py "Make a single-file HTML arcade game"
```

To generate multiple games in a row in PowerShell (with a 1-second pause so filenames don't collide):

```powershell
1..10 | ForEach-Object { npm run gen -- "Make a single-file HTML arcade game"; Start-Sleep -Seconds 1 }
```

---

## 2. Measure Diversity of Generated Games

### Optional: Extract gameplay descriptions first

If your generated games draw everything on a `<canvas>`, extract their gameplay rules into `.gameplay.json` sidecar files first so the evaluator has something to read:

```powershell
npm run extract -- games
```

### Score a set of games

Pass at least 2 games (HTML files or a JSON file like `example-ten-games.json`):

```powershell
# Score all generated HTML games in games/
$gamePaths = Get-ChildItem .\games\game-*.html | Sort-Object Name | Select-Object -ExpandProperty FullName
npm run diversity -- @gamePaths --detailed --output evaluations/generated-games.json

# Or score a JSON collection
npm run diversity -- --collection example-ten-games.json --detailed --output evaluations/example.json
```

This outputs a `normalized_diversity` score from `0` (identical) to `1` (maximally different) based on how similar the games' mechanics are.

---

## 3. Run the Benchmark

Run the built-in benchmark to see how the two embedding models (`gamespace` and `minilm`) score 10 pre-written test collections (ranging from identical games, paraphrases, and cosmetic reskins to completely different genres):

```powershell
npm run diversity:benchmark
```

It saves the full comparison report to `evaluations/semantic-benchmark.json`.

---

## 4. Run Tests

```powershell
npm test
```
