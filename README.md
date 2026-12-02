# BareBonesGameGen

A bare-bones HTML game generator. It sends your prompt, and only your prompt, to the BayLeaf API and saves the HTML it returns into `games/`.

No system prompt, no extra instructions, and no sampling parameters are added. The request contains a single user message with your text.

## Usage

Node:

```sh
npm install
node gamegen.mjs "a tiny platformer with a jumping cat"
# or: npm run gen -- "your prompt"
```

Python (no dependencies):

```sh
python3 gamegen.py "a tiny platformer with a jumping cat"
python3 gamegen.py              # asks for the prompt interactively
echo "your prompt" | python3 gamegen.py
```

## Environment variables

| Variable          | Description                                                        |
| ----------------- | ------------------------------------------------------------------ |
| `BAYLEAF_API_KEY` | Your `sk-bayleaf-...` key. Defaults to `campus` (UCSC Campus Pass). |
| `BAYLEAF_MODEL`   | Model id. Defaults to `openrouter:deepseek/deepseek-v4.1-flash-1017`. |

The Python script also reads these from a `.env` file next to it.
