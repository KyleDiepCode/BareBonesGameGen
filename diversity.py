"""Embedding-based mean pairwise game design diversity, not quality or novelty.

Formatter adapted from GulkoA/gamespace.1 docs.py (Apache-2.0), revision below.
No downloaded Python code is executed. Model loading always disables remote code.
"""
from __future__ import annotations
import argparse
from functools import lru_cache
import hashlib
from html import unescape
from html.parser import HTMLParser
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import re
import sys
import time

PREPROCESSING_VERSION = "mechanics-doc-v2"
MODELS = {
    "gamespace": {"id": "GulkoA/gamespace.1", "revision": "e5b85295d635b2405032bbdb0d93589efb085425", "dimensions": 128},
    "minilm": {"id": "sentence-transformers/all-MiniLM-L6-v2", "revision": "1110a243fdf4706b3f48f1d95db1a4f5529b4d41", "dimensions": 384},
}
MODES = {"Single-player", "Multi-player", "Co-op", "Online Co-op", "LAN Co-op", "Shared/Split Screen Co-op", "PvP", "Online PvP", "Shared/Split Screen PvP", "MMO", "VR Support", "VR Only", "Cross-Platform Multiplayer"}
FIELDS = ("mechanics", "actions", "objectives", "victoryConditions", "rules", "constraints", "coreLoop", "resources", "progression", "interactions", "timeStructure", "randomness", "information", "worldStructure", "gameplay", "description", "short", "about")
EXCLUDED = {"id", "title", "name", "developers", "developer", "presentation", "theme", "characters", "artStyle", "noveltyNotes", "evidence", "acceptance"}

def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()

def clean(value):
    return " ".join(unescape(str(value)).split())

def flatten(value):
    if isinstance(value, str):
        return clean(value)
    if isinstance(value, (list, tuple)):
        return "; ".join(filter(None, (flatten(item) for item in value)))
    if isinstance(value, dict):
        return "; ".join(f"{key}: {flatten(value[key])}" for key in sorted(value) if key not in EXCLUDED and flatten(value[key]))
    if isinstance(value, (int, float, bool)):
        return str(value)
    return ""

def preprocess_game(game):
    """Deterministic metadata formatter; titles/developers and cosmetic fields omitted.

    Description text is not semantically rewritten: supplied prose should already
    describe mechanics. No names/genres/tags are inferred by an AI classifier.
    """
    warnings = []
    if isinstance(game, str):
        game = {"description": game}
    if not isinstance(game, dict):
        raise ValueError("Each game must be a gameplay description or JSON object.")
    parts = []
    for field, label, limit in (("genres", "Genres", None), ("tags", "Tags", 15), ("categories", "Modes", 5)):
        entries = game.get(field, [])
        if not isinstance(entries, list) or any(not isinstance(v, str) for v in entries):
            raise ValueError(f"{field} must be a list of supplied strings.")
        entries = [clean(v) for v in entries if clean(v) and (field != "categories" or v in MODES)]
        if limit and len(entries) > limit:
            warnings.append(f"{field} limited to {limit} entries by the reviewed docs.py format.")
        if entries:
            parts.append(f"{label}: {', '.join(entries[:limit])}.")
    content = []
    for field in FIELDS:
        if text := flatten(game.get(field)):
            content.append(f"{field}: {text}")
    # Adapter for design.json in the larger sibling platformer pipeline.
    for field in ("movement", "combat", "world", "progression", "failure", "subgenre"):
        if text := flatten(game.get("identity", {}).get(field)):
            content.append(f"{field}: {text}")
    for field in ("signatureMechanics", "controls", "requirements", "levelPlan"):
        if text := flatten(game.get(field)):
            content.append(f"{field}: {text}")
    if not content:
        raise ValueError("No gameplay information found. Supply mechanics/description JSON; titles alone cannot be evaluated.")
    # Preserve original short/about prose in the model's description slot; labels
    # for other fields keep relations between mechanics explicit and reproducible.
    parts.append(". ".join(content))
    if game.get("_html_instructions"):
        warnings.append("HTML visible instructions only; game logic, hidden objectives and mechanics are not inferred. Review or supply a gameplay JSON sidecar.")
    if metadata := game.get("_extraction"):
        warnings.append("Gameplay was inferred by an LLM from static HTML/JavaScript, not playtested. Exact evidence excerpts do not prove that each interpretation is correct; review the extraction audit.")
        warnings.extend(f"Source extraction uncertainty: {item}" for item in metadata.get("uncertainties", []))
    warnings.append("Free-text names, references, marketing or narrative cannot be reliably removed without semantic annotation; author mechanics-only descriptions.")
    return {"text": " ".join(parts), "warnings": warnings}

class InstructionsParser(HTMLParser):
    OMIT = {"script", "style", "head", "svg", "canvas", "h1", "template", "noscript"}
    def __init__(self):
        super().__init__(); self.stack = []; self.text = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        blocked = tag in self.OMIT or "hidden" in attrs or attrs.get("aria-hidden") == "true" or bool(re.search(r"display\s*:\s*none|visibility\s*:\s*hidden", attrs.get("style", ""), re.I))
        if tag not in {"br", "hr", "img", "input", "meta", "link", "area", "source", "wbr", "embed"}:
            self.stack.append((tag, blocked))
    def handle_endtag(self, tag):
        for index in range(len(self.stack)-1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]; break
    def handle_data(self, data):
        if not any(blocked for _, blocked in self.stack) and clean(data):
            self.text.append(clean(data))

def load_game(file):
    file = Path(file)
    if file.is_dir():
        file = file / ("design.json" if (file / "design.json").is_file() else "game.html")
    sidecar = file.with_suffix(".gameplay.json")
    if file.suffix.lower() in {".html", ".htm"} and sidecar.exists():
        game = json.loads(sidecar.read_text(encoding="utf-8"))
        metadata = game.get("_extraction", {})
        if metadata.get("sourceSha256") and metadata["sourceSha256"] != hashlib.sha256(file.read_bytes()).hexdigest():
            raise ValueError(f"Gameplay sidecar is stale for {file}. Rerun npm run extract -- on this game before evaluating.")
        return game
    if file.suffix.lower() == ".json":
        return json.loads(file.read_text(encoding="utf-8"))
    text = file.read_text(encoding="utf-8")
    if file.suffix.lower() in {".html", ".htm"}:
        parser = InstructionsParser(); parser.feed(text)
        return {"id": str(file), "description": " ".join(parser.text), "_html_instructions": True}
    return {"id": str(file), "description": text}

def normalized_vectors(embeddings):
    import numpy as np
    try:
        vectors = np.asarray(embeddings, dtype=np.float64)
    except (TypeError, ValueError) as error:
        raise ValueError("Embeddings must be a rectangular numeric matrix.") from error
    if vectors.ndim != 2 or len(vectors) < 2 or not vectors.shape[1]:
        raise ValueError("At least two nonempty game embeddings are required.")
    if not np.isfinite(vectors).all():
        raise ValueError("Embeddings must contain finite values.")
    # Scale before norm to avoid overflow for finite, very large vectors.
    scales = np.max(np.abs(vectors), axis=1, keepdims=True)
    if np.any(scales == 0):
        raise ValueError("Zero-norm embeddings are invalid.")
    vectors = vectors / scales
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)

def calculate_diversity(embeddings, detailed=False):
    import numpy as np
    vectors = normalized_vectors(embeddings)
    distances = 1 - np.clip(vectors @ vectors.T, -1., 1.)
    # Eliminate only machine-roundoff self/identical differences, not real values.
    distances[np.abs(distances) < 1e-15] = 0
    np.fill_diagonal(distances, 0.)
    indices = np.triu_indices(len(vectors), 1)
    pairs = distances[indices]
    raw = float(np.mean(np.sort(pairs)))
    result = {"game_count": len(vectors), "pair_count": len(pairs), "raw_diversity": raw, "normalized_diversity": raw/2, "min_pairwise_distance": float(pairs.min()), "max_pairwise_distance": float(pairs.max()), "median_pairwise_distance": float(np.median(pairs)), "std_pairwise_distance": float(pairs.std(ddof=0))}
    if detailed:
        lo, hi = int(pairs.argmin()), int(pairs.argmax())
        result.update(distance_matrix=distances.tolist(), pairwise_distances=[{"i": int(i), "j": int(j), "raw": float(d), "normalized": float(d/2)} for i, j, d in zip(*indices, pairs)], average_distance_per_game=(distances.sum(axis=1)/(len(vectors)-1)).tolist(), most_similar_pair=[int(indices[0][lo]), int(indices[1][lo])], most_dissimilar_pair=[int(indices[0][hi]), int(indices[1][hi])])
    return result

def pair_distance(a, b):
    result = calculate_diversity([a, b])
    return {"raw_distance": result["raw_diversity"], "normalized_distance": result["normalized_diversity"]}

@lru_cache(maxsize=4)
def load_model(name, device, offline):
    if name not in MODELS:
        raise ValueError(f"Select one of {list(MODELS)}; no model substitution is allowed.")
    try:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer(MODELS[name]["id"], revision=MODELS[name]["revision"], device=device, trust_remote_code=False, local_files_only=offline)
    except Exception as error:
        raise RuntimeError(f"Cannot load pinned {name} model. Install requirements-diversity.txt and obtain the pinned model files; no fallback used. {error}") from error
    if model.get_embedding_dimension() != MODELS[name]["dimensions"]:
        raise RuntimeError("Pinned model output dimensionality does not match the reviewed configuration.")
    model.eval()
    return model

def chunks_for(text, model):
    # Both comparisons use the same reviewed 128-token window. Never increase a
    # model's actual maximum; fail rather than silently change the experiment.
    if model.max_seq_length < 128:
        raise RuntimeError("Model maximum sequence length is below the frozen 128-token preprocessing window.")
    tokenizer = model.tokenizer
    # Count long documents without the misleading warning that the complete
    # document will be sent to the model. Only checked chunks are embedded.
    encoded = tokenizer(text, add_special_tokens=False, truncation=False,
                        return_offsets_mapping=True, verbose=False)
    tokens, offsets = encoded["input_ids"], encoded["offset_mapping"]
    budget = 128 - tokenizer.num_special_tokens_to_add(pair=False)
    if not tokens or budget < 1:
        raise ValueError("No embeddable text or no space for content tokens.")
    chunks = []
    start, first_token = 0, 0
    while start < len(text):
        while first_token < len(offsets) and offsets[first_token][1] <= start:
            first_token += 1
        end_token = min(first_token + budget, len(offsets))
        end = len(text) if end_token == len(offsets) else offsets[end_token-1][1]
        while True:
            if end <= start:
                raise RuntimeError("Tokenizer could not create a nonempty bounded source chunk.")
            # Slice ORIGINAL characters: decoding partial WordPiece IDs can
            # introduce literal ## markers and inflate or alter the next input.
            piece = text[start:end]
            actual = tokenizer.encode(piece, add_special_tokens=True,
                                      truncation=False, verbose=False)
            if len(actual) <= 128:
                break
            if end_token <= first_token + 1:
                raise RuntimeError("A source span cannot fit the model window without losing text.")
            end_token -= 1
            end = offsets[end_token-1][1]
        chunks.append((piece, len(actual) - tokenizer.num_special_tokens_to_add(pair=False)))
        start = end
    return chunks, len(tokens)

def evaluate_games(games, model_name="gamespace", detailed=False, device="cpu", batch_size=32, cache_dir=None, offline=False):
    import numpy as np
    if len(games) < 2:
        raise ValueError("At least two games are required.")
    if batch_size < 1:
        raise ValueError("batch_size must be positive.")
    started = time.perf_counter()
    documents = [preprocess_game(game) for game in games]
    model = load_model(model_name, device, offline)
    config = {**MODELS[model_name], "preprocessing_version": PREPROCESSING_VERSION, "window_tokens": 128, "aggregation": "token-count-weighted mean of chunk embeddings, then L2 normalize", "device": device, "batch_size": batch_size, "actual_max_seq_length": model.max_seq_length, "trust_remote_code": False}
    vectors, diagnostics, pending = {}, [], {}
    cache = Path(cache_dir) if cache_dir else None
    if cache: cache.mkdir(parents=True, exist_ok=True)
    for index, document in enumerate(documents):
        chunks, count = chunks_for(document["text"], model)
        key = digest(json.dumps({"text": document["text"], "config": config}, sort_keys=True))
        diagnostic = {"index": index, "id": games[index].get("id", index) if isinstance(games[index], dict) else index, "input_hash": digest(document["text"]), "formatted_input": document["text"], "token_count": count, "chunk_count": len(chunks), "truncation_detected": count + 2 > model.max_seq_length, "warnings": document["warnings"] + (["Input exceeds one frozen 128-token window; all chunks retained, with relationships across boundaries potentially weakened."] if len(chunks)>1 else [])}
        diagnostics.append(diagnostic)
        cached = cache / f"{key}.json" if cache else None
        if cached and cached.exists():
            vector = np.asarray(json.loads(cached.read_text())["embedding"], dtype=float)
            if vector.shape != (config["dimensions"],) or not np.isfinite(vector).all() or not np.linalg.norm(vector):
                raise ValueError(f"Invalid cached embedding: {cached}")
            vectors[key] = vector
        elif key not in pending:
            pending[key] = (chunks, cached)
        diagnostic["cache_key"] = key
    if pending:
        import torch
        texts = [text for chunks, _ in pending.values() for text, _ in chunks]
        with torch.inference_mode():
            embeddings = model.encode(texts, batch_size=batch_size, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
        offset = 0
        for key, (chunks, cached) in pending.items():
            subset = embeddings[offset:offset+len(chunks)]; offset += len(chunks)
            vector = np.average(subset.astype(np.float64), axis=0, weights=[weight for _, weight in chunks])
            if vector.shape != (config["dimensions"],) or not np.isfinite(vector).all() or not np.linalg.norm(vector):
                raise ValueError("Invalid inferred embedding.")
            vector /= np.linalg.norm(vector)
            vectors[key] = vector
            if cached:
                temporary = cached.with_suffix(f".{os.getpid()}.tmp")
                temporary.write_text(json.dumps({"embedding": vector.tolist()}), encoding="utf-8"); temporary.replace(cached)
    result = calculate_diversity([vectors[d["cache_key"]] for d in diagnostics], detailed)
    versions = {}
    for package in ("numpy", "torch", "sentence-transformers", "transformers", "huggingface-hub"):
        try: versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError: versions[package] = "not installed"
    result.update(metric="embedding-based mean pairwise game design diversity", model_identifier=config["id"], model_revision=config["revision"], preprocessing_version=PREPROCESSING_VERSION, inference=config, inputs=diagnostics, original_inputs=games, warnings=sorted({warning for d in diagnostics for warning in d["warnings"]}), dependency_versions=versions, python_version=platform.python_version(), elapsed_seconds=time.perf_counter()-started, distance_definition="clip cosine to [-1,1]; D=1-cosine; normalized=D/2; mean over i<j; duplicates retained")
    return result

def compare_games(a, b, **options):
    return evaluate_games([a, b], **options)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="*", help="Gameplay JSON, HTML, text, or generated run folders")
    parser.add_argument("--collection", help="JSON array of game definitions")
    parser.add_argument("--model", choices=MODELS, default="gamespace")
    parser.add_argument("--detailed", action="store_true")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--cache-dir", default="evaluations/embedding-cache")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--output")
    args = parser.parse_args()
    if bool(args.collection) == bool(args.inputs): parser.error("Use either input paths or --collection, not both.")
    games = json.loads(sys.stdin.read() if args.collection == "-" else Path(args.collection).read_text(encoding="utf-8")) if args.collection else [load_game(file) for file in args.inputs]
    if not isinstance(games, list): parser.error("Collection must be a JSON array.")
    try:
        result = evaluate_games(games, args.model, args.detailed, args.device, args.batch_size, args.cache_dir, args.offline)
    except (ValueError, RuntimeError, ImportError) as error:
        parser.exit(1, f"Diversity evaluation failed: {error}\n")
    rendered = json.dumps(result, indent=2, allow_nan=False)
    if args.output:
        target = Path(args.output); target.parent.mkdir(parents=True, exist_ok=True); target.write_text(rendered+"\n", encoding="utf-8")
    print(rendered)

if __name__ == "__main__": main()
