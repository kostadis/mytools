# Markdown → 5etools preservation prototypes

These are archived snapshots of the Python experiments used to validate the
source-preserving design. They are **not the planned production Rust engine**.
The scripts are copied unchanged from private, ignored pilot directories.
Purchased PDF/Markdown text, model responses and generated JSON are not included.

The core approach assigns source IDs, asks models only for formatting decisions,
and copies original text into 5etools JSON. Source mapping checks detect missing,
changed, duplicated and reordered content. Exact separator ownership and the
reviewed formatting fixes were explored in later snapshots.

| Directory | Experiment |
|---|---|
| `preservation-pilot-01` | Shared inventory, source-copy assembler/verifier; Terra CLI classification. |
| `preservation-pilot-02-inkling` | Eight concurrent Inkling decision requests with no-thinking controls. |
| `preservation-pilot-03-clef` | Clef fixed-choice decisions; shared source-copy assembly. |
| `preservation-pilot-04-fine-boundaries` | Refined source ranges for three known mixed passages. |
| `preservation-pilot-05-formatting` | Reviewed quote, scene and list assembly; exact whitespace/marker ownership and real rendered HTML checks. |
| `winshare-config-pilot-01` | Four-page CIFS/Poppler/Clef/Inkling/renderer configuration test. |
| `full-adventure-pilot-01` | Complete nine-page second adventure; preservation and corruption checks. |

## Reproduction constraints

These scripts are experimental runners, not a general-purpose CLI. They retain
machine-specific source paths, service endpoints and selected example IDs so the
recorded experiments can be understood precisely. Some runners depend on earlier
pilot inputs/results. In particular, the refined/grouped formatting snapshots
have reviewed rules for the original example; applying them to arbitrary books
is not supported.

To replay a snapshot, supply the appropriate private input and prerequisite
artifacts in the corresponding prototype directory, or continue using the
original ignored `source-selection-data/` copy. The local fixture files are
ignored by this directory's `.gitignore`; do not force-add purchased material.
Run from `pdf-translators/` so local imports resolve. A live runner may make
model requests and write output; inspect its paths before running it.

Dependencies are Python 3, the existing converter validators, Node and the local
5etools fork. Some runners additionally use OpenAI's Python client, Codex CLI or
Poppler. Clef uses its SystemOne fixed-choice API; Inkling requires all three
native no-thinking controls recorded in the scripts. No credentials are stored
in these files.

## What the experiments established

- Source-copy assembly preserves source prose independently of model decisions.
- The first experiment retained 97/97 passages; refined input retained 114/114.
- The deterministic formatting example reconstructed all 21,532 decoded source
  characters, including structural records. Four private-use bullet markers were
  explicitly retained in the ledger while standard list bullets supplied display.
- The fresh full-adventure experiment retained 145/145 passages and 19,705 decoded
  source characters, and passed real renderer checks. Formatting still needs work.
- Native Inkling no-thinking behavior and stock Clef fixed-choice requests worked.

These are bounded experimental results, not a guarantee of PDF extraction fidelity
or automatic formatting accuracy. The production implementation still needs the
Rust engine, generalized formatting/routing, cache/resume and safe publication.

See the [approved design](../docs/superpowers/specs/2026-11-24-preserving-markdown-5etools-design.md)
and [implementation plan](../docs/superpowers/plans/2026-11-24-preserving-markdown-5etools.md).
