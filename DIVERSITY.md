# Embedding-based mean pairwise game design diversity

This opt-in evaluation measures diversity **within a collection**, not novelty relative to published games, quality, playability, or creativity. The primary result is `normalized_diversity`, bounded [0,1]; it is neither a probability nor a percentage of mechanical differences. No embedding model is trained. Scoring and deterministic formatting use no LLM. The optional source-extraction command below makes a separate Bayleaf model call to infer missing gameplay descriptions; it does not assign diversity scores.

## Integration and setup

Inspection found two generation clients (`gamegen.mjs` and `gamegen.py`) saving `games/game-<timestamp>.html` and `.raw.txt`. There was no description schema, evaluation pipeline, test command, README or Python dependency manager. Generation requests and output handling are unchanged. The evaluator is a separate, lazy optional command using a small Python/SentenceTransformers module behind a Node wrapper; the existing `npm run gen` does not import it.

Install Python 3.12+ and create a project-local virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-diversity.txt
$env:DIVERSITY_PYTHON = (Resolve-Path .venv\Scripts\python.exe).Path
npm test
```

`requirements-diversity.txt` pins direct dependencies; `requirements-diversity.lock.txt` records the full tested Windows CPU environment. To recreate that exact environment, install the lock file instead. Torch is the largest dependency. A GPU is optional; CPU is the default. First model use downloads approximately 90 MB per model plus configuration files, separate from the Python dependency footprint. Weights and caches must not be committed. Models are cached once per process/model/device/offline setting. Downloads use standard Hugging Face caching; `HF_HOME` can place the cache elsewhere. `--offline` fails clearly if the exact revision is unavailable. No alternate model is substituted.

## Inputs and invocation

The most reliable input is an explicit gameplay JSON description, not source-code text. Supported fields include `mechanics`, `actions`, `objectives`, `victoryConditions`, `rules`, `constraints`, `coreLoop`, `resources`, `progression`, `interactions`, `timeStructure`, `randomness`, `information`, `worldStructure`, and `description`. Existing supplied genres/tags/multiplayer categories are accepted but never inferred. Relationship statements should say how systems interact. An adapter also accepts the larger platformer generator's `design.json` fields.

```json
[
  {"id":"game-1","mechanics":"Turns draw cards; playing cards spends renewable energy.","progression":"Encounters reward deck additions; health persists.","objectives":"Defeat the final enemy before health runs out."},
  {"id":"game-2","mechanics":"Run and steer gravity-driven jumps between moving platforms.","rules":"Falling restores the player at the last checkpoint.","objectives":"Reach the exit."}
]
```

Supply at least two games (typically ten):

```powershell
npm run diversity -- --collection my-ten-games.json --detailed --output evaluations/group-a.json
npm run diversity -- games/game-1.html games/game-2.html --output evaluations/html-group.json
npm run diversity -- --collection my-ten-games.json --model minilm --output evaluations/group-a-baseline.json
npm run diversity:benchmark -- --output evaluations/semantic-benchmark.json
```

To evaluate exactly ten actual saved games, explicitly select the ten filenames in the second command; shell glob interpretation is not relied upon. A directory input selects `design.json` if present, otherwise `game.html`. HTML input first checks for `<filename>.gameplay.json` (for `game-1.html`, `game-1.gameplay.json`). Otherwise a standard-library HTML parser extracts static visible instructions, excluding scripts, styles, headings used as titles and explicitly hidden content. It never executes JavaScript. CSS-class hiding, canvas-only rules, dynamically rendered instructions and code-only mechanics cannot be reconstructed reliably. HTML results carry a warning, and textless games fail instead of receiving a fabricated description. Review extracted formatted inputs before comparing generated groups. The generic generation prompt is not treated as a description of the resulting game.

From Node:

```js
import { evaluateGameDiversity } from './diversity.mjs';
const result = await evaluateGameDiversity(games, { detailed: true });
console.log(result.normalized_diversity); // primary scalar
```

From Python: `evaluate_games(games)` returns the structured result, `compare_games(a,b)` embeds a pair, and `pair_distance(a_vector,b_vector)` / `calculate_diversity(vectors)` expose the mathematics separately. All input games, formatted inputs, hashes, model revisions, package versions, inference configuration, chunk counts and warnings are retained in the result. Outputs never include API credentials.

## Automatically extract gameplay from HTML/JavaScript

When a generated game draws its controls and rules on canvas, static visible-text extraction may find nothing. Use this evaluation-only command to inspect the complete source with your existing Bayleaf model:

```powershell
npm run extract -- "games/game-20261201-230707.html"
npm run extract -- "games/first.html" "games/second.html"
npm run extract -- games
npm run extract -- "games/*.html"
```

A folder selects its immediate HTML files, not subfolders. One game is sufficient for extraction; diversity scoring still requires at least two. This makes at most one request per uncached game, without executing the HTML or following its embedded instructions. The source is sent to Bayleaf for static analysis, using `BAYLEAF_API_KEY` and `BAYLEAF_MODEL` from the process environment or `.env` beside the script. Existing environment variables take priority. If no key/model is set, it uses the generator's `campus` credential and default DeepSeek model; campus access must be available. Optional `BAYLEAF_EXTRACTION_MODEL` pins a separate analyst model, and `BAYLEAF_EXTRACTION_TIMEOUT_MS` controls the deadline (default ten minutes). These calls consume your Bayleaf allowance separately from generation.

Each supported fact needs an exact source excerpt. The command validates that quoted evidence occurs in the HTML, omits unknown fields, and writes `game-name.gameplay.json` beside the game. It saves the prompt/version, source SHA-256, raw response, model, usage, evidence and uncertainties under `evaluations/extractions/`. Keys are not recorded. A matching unchanged game/model/prompt reuses the sidecar without another call. Changed source causes re-extraction. Existing manual sidecars are preserved unless `--force` is supplied; replacements are backed up. Invalid or unsupported responses never replace a sidecar, and failures are reported per game without silently omitting them from later scoring. The command exits nonzero if any extraction fails. Oversized source is rejected without truncation; increase `--max-source-bytes` explicitly if needed (default 250000).

Then evaluate the same HTML paths. The evaluator automatically reads the generated sidecars:

```powershell
$gamePaths = Get-ChildItem .\games\game-*.html |
    Sort-Object Name |
    Select-Object -ExpandProperty FullName
npm run diversity -- @gamePaths --detailed --output evaluations/generated-games.json
```

Descriptions derived from source carry an LLM-inspection warning and any extraction uncertainties into the score report. If the HTML changes after extraction, the evaluator rejects the stale sidecar and tells you to rerun extraction. Exact quotes verify source grounding, not the truth of a model's interpretation. External scripts are not fetched, and dynamically loaded or obfuscated logic may be missed. Review the evidence for research use; this is not playtesting. Keep the same analyst model and prompt version across experimental groups, since analyst phrasing is an additional source of variability. Do not mix manual, visible-text and model-extracted descriptions as though they were the same preprocessing condition. The original generation command and its undirected prompt are unchanged.

## Frozen definition and preprocessing

The model registry pins:

| Selection | Model | Exact revision | Dimensions |
|---|---|---|---|
| `gamespace` (primary) | `GulkoA/gamespace.1` | `e5b85295d635b2405032bbdb0d93589efb085425` | 128 |
| `minilm` (robustness baseline) | `sentence-transformers/all-MiniLM-L6-v2` | `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` | 384 |

`mechanics-doc-v2` independently adapts the reviewed Apache-2.0 `docs.py` formatter from the pinned GameSpace.1 revision. The original format is name, Genres, Tags, Modes, Developer, short/about description. This mechanics-focused adaptation omits the name/developer slots, excludes explicitly cosmetic fields, and fills the description slot with deterministic field-labelled gameplay text. It keeps supplied tag order and the formatter's 15-tag/5-mode caps (reporting any clipping), rather than assigning a taxonomy. Attribution and the Apache license are included in `THIRD_PARTY_LICENSE_APACHE2.txt`. No downloaded formatter or model remote Python code is executed (`trust_remote_code=False`).

The actual primary configuration has Transformer, mean pooling, trained Dense(384->128, identity) and Normalize modules, with tokenizer `model_max_length=128`. The evaluator inspects the loaded model's actual maximum and dimension, tokenizes without truncation, and uses the same frozen 128-token window for both models. Inputs exceeding a window are reported and split into all non-overlapping token chunks. Chunks are embedded in batches with gradients disabled, token-count-weighted averaged, then L2-normalized. Version 2 slices the original text at tokenizer character offsets instead of decoding partial WordPiece IDs. Every chunk is re-tokenized and shortened at source boundaries until it fits; concatenating chunks preserves all original text. Oversized text is never sent to the embedding model. A game remains one collection entry regardless of chunk count. Chunk aggregation is a declared extension to the model's short-document usage; cross-boundary relationships may weaken and repeated/verbose details may affect weighting. The runtime model maximum and total tokens/chunks are reported.

Explicit titles, developers, characters, themes and presentation fields are excluded. Free text cannot be guaranteed to contain only mechanics: author mechanics-focused descriptions and inspect `formatted_input`. Perspective or presentation that changes gameplay belongs in an explicit gameplay statement (e.g. restricted first-person visibility), not in a cosmetic field. No unsupported tags or mechanics are invented.

Vectors are normalized; cosine is clipped to [-1,1]; distance is `1-cosine` in [0,2]. The mean uses every unordered pair of distinct indices exactly once, including duplicate definitions as separate entries. The normalized score divides by two, with no dataset-dependent min-max scaling. Ten entries yield 45 pairs. Standard deviation is the population standard deviation across those pair distances. Detailed results include the matrix, indexed pairs, per-game means and closest/farthest pairs; ties select the first indexed pair. Cache keys include formatted input, model ID and full revision, preprocessing version, token window, aggregation and inference settings. Cached/inferred vectors are checked for shape, finite values and nonzero norm.

Freeze `mechanics-doc-v2`, fixtures and revisions before main experiments. Change the preprocessing version for any change in included fields, chunking or aggregation. Evaluate robustness models separately; never average their scores.

## Semantic benchmark and interpretation

`diversity_fixtures.py` fixes ten games per A-G condition: identical, paraphrased, cosmetic-only, minor mechanical variation, same narrow family, broad mechanics, and shared vocabulary with different rules. H compares the broad collection under key order, sentence order and extra nonmechanical detail. `benchmark_diversity.py` records complete separate model results, original fixtures, expected-vs-observed contrasts, sensitivities, H range/std and model agreement. A-G each have one fixed collection, so their within-condition variance is explicitly unavailable. These are hypotheses, not pass/fail semantic guarantees; no fixtures or thresholds are tuned to obtain a desired ranking. See the accompanying benchmark results document and machine-readable artifacts for measured results or execution blockers.

No human-judgment experiment has been performed. Steam recommendation performance does not validate a mechanical-diversity measure. Steam/English/video-game domain bias, phrasing, instruction completeness, metadata availability, chunking, and resource/relationship sensitivity limit this proxy, especially for board games. A high mean can hide duplicate clusters; inspect pair diagnostics. Recommended research use is exploratory and reported alongside both models and qualitative fixture failures, not a sole ranking of creativity or uniqueness.

## References and attribution

* James Ryan, Eric Kaltman, Andrew Max Fisher, Taylor Owen-Milner, Michael Mateas, Noah Wardrip-Fruin (2017), [GameSpace: An Explorable Visualization of the Videogame Medium](https://tr.soe.ucsc.edu/research/technical-reports/UCSC-SOE-17-14), UCSC technical report 17-14. Earlier visualization/retrieval context, not this pretrained model or its training dataset.
* James Ryan, Eric Kaltman, Timothy Hong, Katherine Isbister, Michael Mateas, Noah Wardrip-Fruin (2016), [GameNet and GameSage: Videogame Discovery as Design Insight](https://dl.digra.org/index.php/dl/article/view/760), DiGRA/FDG proceedings, DOI 10.26503/dl.v2016i1.760. Peer-reviewed design-discovery context; its user study does not validate this metric.
* Nils Reimers and Iryna Gurevych (2019), [Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks](https://aclanthology.org/D19-1410/), EMNLP-IJCNLP. Peer-reviewed foundation for efficient independent sentence embeddings and cosine comparison.
* Matthew Stephenson, Dennis J. N. J. Soemers, Eric Piette, Cameron Browne (2023 preprint), [Measuring Board Game Distance](https://arxiv.org/abs/2301.03913). The arXiv record notes acceptance at Computers and Games 2022. Its Ludii-concept distances are a different representation, highlighting that distance depends on chosen features; this implementation does not use Ludii concepts.
* GulkoA, [GameSpace.1 model card and files](https://huggingface.co/GulkoA/gamespace.1/tree/e5b85295d635b2405032bbdb0d93589efb085425), Apache-2.0. Independent model developer; developer-reported Steam retrieval evaluation, not a peer-reviewed validation of this diversity score. This model is not attributed to the UCSC GameSpace authors.

## Chunking correction (v2)

The original v1 token-ID/decode chunker could expand partial word pieces on re-encoding and fail on long gameplay descriptions. Version 2 preserves original characters and dynamically fits checked source slices into the same 128-token window. Cache keys include the new preprocessing version, so v1 cached vectors are not reused. Historical benchmark results in DIVERSITY_RESULTS.md describe v1; use evaluations/semantic-benchmark-v2.json for the corrected version. Do not combine versions as if they were the same frozen experiment.
