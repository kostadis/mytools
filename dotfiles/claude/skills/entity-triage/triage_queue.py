"""Run CampaignGenerator's candidate generator on a bounded, read-only input view."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile


HELPER = Path(__file__).resolve().parents[1] / "_shared/corpus/corpus_files.py"


def reviewed_summaries(root):
    result = subprocess.run(
        [sys.executable, str(HELPER), "summaries", "--campaign-dir", str(root)],
        check=True, stdout=subprocess.PIPE, text=True,
    )
    for row in result.stdout.splitlines():
        if row.startswith("#"):
            continue
        kind, _, name = row.split("\t", 2)
        path = Path(name)
        # The summaries wing also holds operational artifacts under delta directories.
        if kind != "summaries" or any(part.startswith(".") or part == "delta" for part in path.relative_to(root).parts[:-1]):
            continue
        if path.name == "session-summary.md" or re.fullmatch(r"\d{3,}[-_].+\.md", path.name):
            yield path
            continue
        if path.suffix.lower() == ".md":
            source = path.read_text(encoding="utf-8")
            if re.search(r"^## Scenes\s*$", source, re.M) and re.search(r"^### \d+\.\d+\b", source, re.M):
                yield path


def queue(args):
    root = args.campaign_dir.resolve()
    sources = {}
    ensemble = list(root.glob("docs/ensemble/per_chapter/*/merged.json"))
    if (root / "docs/ensemble/merged.json").is_file():
        ensemble.append(root / "docs/ensemble/merged.json")
    with tempfile.TemporaryDirectory() as scratch:
        view = Path(scratch)
        def link(path, relative):
            target = view / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.symlink_to(path)

        link(root / "docs/entity_registry.yaml", "docs/entity_registry.yaml")
        if (root / "config/party.yaml").is_file():
            link(root / "config/party.yaml", "config/party.yaml")
        for path in ensemble:
            relative = str(path.relative_to(root))
            link(path, relative)
            sources[relative] = relative
        if not ensemble:
            for i, path in enumerate(reviewed_summaries(root)):
                label = f"summaries/declared-{i}/session-summary.md"
                link(path, label)
                sources[label] = str(path.relative_to(root))
            # These scene extractions are session intermediates, separate from the corpus.
            for pattern in ("summaries/*/scene_extractions/*.md", "summaries/*/scene_extractions_new/*.md",
                            "summaries/old/*/scene_extractions*/*.md"):
                for path in root.glob(pattern):
                    relative = str(path.relative_to(root))
                    link(path, relative)
                    sources[relative] = relative
        command = [sys.executable, "-m", "entity_registry.registry", "triage-candidates", str(view),
                   "--min-count", str(args.min_count)]
        if args.bible:
            command.extend(["--bible", str(args.bible.resolve())])
        result = subprocess.run(command, cwd=args.campaign_generator, check=True, text=True, stdout=subprocess.PIPE)
        data = json.loads(result.stdout)
    data["generated_from"] = sorted(set(sources.values()))
    if args.bible:
        data["generated_from"].append(str(args.bible.resolve()))
    for item in data["candidates"]:
        item["sources"] = sorted(sources.get(label, label) for label in item["sources"])
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=args.out.parent, delete=False) as output:
        temporary = Path(output.name)
        try:
            json.dump(data, output, ensure_ascii=False, indent=2)
            output.write("\n")
            output.flush()
            temporary.replace(args.out)
        finally:
            temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("campaign_dir", type=Path)
    parser.add_argument("--campaign-generator", type=Path, default=Path.home() / "src/CampaignGenerator")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--bible", type=Path)
    parser.add_argument("--min-count", type=int, default=1)
    try:
        queue(parser.parse_args())
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode)
