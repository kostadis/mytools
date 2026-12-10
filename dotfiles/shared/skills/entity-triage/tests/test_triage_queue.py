"""Exercise the queue adapter without installing CampaignGenerator or mneme."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ADAPTER = Path(__file__).resolve().parents[1] / "triage_queue.py"


class TriageQueueTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.campaign = self.root / "campaign"
        self.out = self.root / "queue.json"
        self.campaign.mkdir()
        (self.campaign / ".mneme").mkdir()
        self.summary = "reviewed/001-session-the ice cave.md"
        self.write(self.summary, "Declared")
        self.write("summaries/2026/session-summary.md", "Undeclared")
        self.write("reviewed/delta/002-session-draft.md", "Scratch")
        self.write("docs/entity_registry.yaml", "campaign: test")
        self.extraction = "summaries/2026/scene_extractions/01.md"
        self.write(self.extraction, "Intermediate")
        self.toc = self.root / "toc.json"
        self.toc.write_text(json.dumps({"valid": True, "kinds": {"summaries": {"files": [
            {"path": self.summary}, {"path": "reviewed/delta/002-session-draft.md"},
        ]}}}))
        mneme = self.root / "mneme"
        mneme.write_text('#!/bin/sh\ncat "$TRIAGE_TEST_TOC"\n')
        mneme.chmod(0o755)
        self.env = {**os.environ, "MNEME_BIN": str(mneme), "TRIAGE_TEST_TOC": str(self.toc)}
        package = self.root / "entity_registry"
        package.mkdir()
        (package / "__init__.py").touch()
        (package / "registry.py").write_text(
            "import json, sys\nfrom pathlib import Path\n"
            "view = Path(sys.argv[2])\n"
            "assert sys.argv[1] == 'triage-candidates'\n"
            "files = list(view.glob('summaries/*/session-summary.md'))\n"
            "files.extend(view.glob('summaries/*/scene_extractions/*.md'))\n"
            "print(json.dumps({'candidates': [dict(surface=p.read_text(), "
            "sources=[str(p.relative_to(view))]) for p in files]}))\n"
        )

    def write(self, relative, content):
        path = self.campaign / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def generate(self):
        return subprocess.run(
            [sys.executable, str(ADAPTER), str(self.campaign), "--out", str(self.out),
             "--campaign-generator", str(self.root)],
            env=self.env, capture_output=True, text=True,
        )

    def test_only_selected_inputs_with_original_provenance(self):
        result = self.generate()
        self.assertEqual(result.returncode, 0, result.stderr)
        queue = json.loads(self.out.read_text())
        self.assertEqual(queue["generated_from"], sorted([self.summary, self.extraction]))
        self.assertEqual({c["surface"]: c["sources"] for c in queue["candidates"]}, {
            "Declared": [self.summary], "Intermediate": [self.extraction],
        })

    def test_refusal_preserves_previous_queue(self):
        self.toc.write_text('{"valid": false}')
        self.out.write_bytes(b"previous queue")
        result = self.generate()
        self.assertEqual(result.returncode, 2)
        self.assertIn("REFUSE:", result.stderr)
        self.assertEqual(self.out.read_bytes(), b"previous queue")


if __name__ == "__main__":
    unittest.main()
