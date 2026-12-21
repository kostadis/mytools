# PageIndex Query

CLI tool for querying PageIndex documents from the command line. Tree-based retrieval (no embeddings); the chat model reasons over the document tree and fetches only the sections it needs.

## Usage

```bash
# List available docs in the store
python pageindex_query.py --docs

# Show section tree
python pageindex_query.py --doc mydoc --tree

# Search titles within tree
python pageindex_query.py --doc mydoc --tree "Chapter 3"

# Print a specific section
python pageindex_query.py --doc mydoc --show "K15. Chapel"

# Ask a question
python pageindex_query.py --doc mydoc "Where is the secret door?"

# Question from stdin
echo "who is the villain?" | python pageindex_query.py --doc mydoc -

# Ask using Claude Opus (Anthropic API) instead of the local endpoint
export ANTHROPIC_API_KEY=...
python pageindex_query.py --doc mydoc --opus "Where is the secret door?"

# Any other LiteLLM provider-prefixed model works the same way
python pageindex_query.py --doc mydoc --model anthropic/claude-sonnet-4-5 "..."
```

## Model Routing

- Bare model names and `openai/...` names go to the local OpenAI-compatible endpoint (`PI_API`). If that endpoint doesn't serve the requested model, the tool falls back to one it does serve.
- Names with any other provider prefix (`anthropic/...`, `openrouter/...`, `gemini/...`) bypass `PI_API`. LiteLLM routes them directly to that provider, using its `<PROVIDER>_API_KEY` env var. The tool exits early with a clear message if that key isn't set.
- `--opus` is a shortcut for `--model anthropic/claude-opus-5-5`. Large docs at high `--max-turns` can be expensive on remote providers.

## Environment Variables

- `PI_STORE` — store directory (default: `~/src/PageIndex/results/store`)
- `PI_DOC` — default doc id (overrides nothing if `--doc` is given)
- `PI_API` — API endpoint (default: `http://192.168.1.147:8001/v1`)
- `PI_MODEL` — model name (default: `openai/qwen3.8-flash-next`; auto-falls back to whatever the endpoint serves)
- `PI_MAX_TURNS` — agent turn cap (default: 30; large docs may need more)

## Dependencies

Requires the `pageindex` package at `~/src/PageIndex`. The script adds that path to `sys.path` automatically.

## Doc Resolution

If `--doc` is not specified, the tool tries:
1. `PI_DOC` environment variable
2. First doc found in the store manifest

Use `--docs` to list available docs before querying.