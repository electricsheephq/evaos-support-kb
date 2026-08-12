from __future__ import annotations
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_IDS = {"hermes-docs", "gbrain-docs", "paperclip-docs", "pipedream-docs", "evaos-help"}


class RepositoryTests(unittest.TestCase):
    def test_no_retired_product_content(self):
        pattern = re.compile(r"\bopenclaw\b", re.I)
        for source_id in SOURCE_IDS:
            for path in (ROOT / "sources" / source_id).rglob("*.md"):
                self.assertIsNone(pattern.search(path.read_text(errors="replace")), path)

    def test_skill_is_source_scoped(self):
        skill = (ROOT / "skills/evaos-support/SKILL.md").read_text()
        self.assertIn("--source <source-id>", skill)
        self.assertIn("Never use an unqualified", skill)
        for source_id in SOURCE_IDS:
            self.assertIn(source_id, skill)

    def test_lifecycle_contract(self):
        update = (ROOT / "scripts/update.sh").read_text()
        self.assertIn("--no-federated", update)
        self.assertIn('sync --repo "$repo_dir" --src-subpath "sources/$source_id" --source "$source_id"', update)
        self.assertIn('sync --repo "$pipedream_cache" --source "$source_id"', update)
        self.assertIn('anchored_path="$repo_dir/sources/$source_id"', update)
        self.assertIn('embed --stale --source "$source_id"', update)
        self.assertIn("fetch.py --source pipedream-docs", update)
        self.assertNotIn("scripts/fetch.py\n", update)
        self.assertNotIn("build_manifest.py", update)
        self.assertNotIn("v0.45.2.0", update)
        self.assertIn('"/eva-brain/"', (ROOT / "scripts/doctor.sh").read_text())

    def test_source_confusion_cases_are_complete(self):
        cases = json.loads((ROOT / "evals/source-confusion.json").read_text())
        self.assertEqual({case["expectedSource"] for case in cases}, SOURCE_IDS)
        for case in cases:
            self.assertNotIn(case["expectedSource"], case["forbiddenSources"])

    def test_source_confusion_eval(self):
        completed = subprocess.run(
            ["python3", "evals/run.py"], cwd=ROOT, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("5/5 passed", completed.stdout)

    def test_pipedream_corpus_is_not_tracked(self):
        completed = subprocess.run(
            ["git", "ls-files", "sources/pipedream-docs"], cwd=ROOT, text=True,
            stdout=subprocess.PIPE, check=True,
        )
        tracked = completed.stdout.splitlines()
        self.assertTrue(all(path.endswith("SOURCE.md") for path in tracked), tracked)
        self.assertFalse(any((ROOT / "sources/pipedream-docs").glob("page-*.md")))
        self.assertFalse((ROOT / "sources/pipedream-docs/local-cache").exists())

    def test_offline_manifest_reports_pipedream_cache_state(self):
        manifest = json.loads((ROOT / "kb-manifest.json").read_text())
        pipedream = next(s for s in manifest["sources"] if s["id"] == "pipedream-docs")
        self.assertIn("localFetchPresent", pipedream)
        self.assertIsInstance(pipedream["localFetchPresent"], bool)

    def test_skill_replacement_preserves_rollback_and_rejects_file(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            repo = root / "repo"
            hermes = root / "hermes"
            shutil.copytree(ROOT / "skills", repo / "skills")
            skill = hermes / "skills/evaos-support"
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text("old skill\n")
            env = {
                **os.environ,
                "EVAOS_SUPPORT_KB_DIR": str(repo),
                "HERMES_HOME": str(hermes),
            }
            result = subprocess.run(
                ["bash", str(ROOT / "scripts/install-skill.sh")],
                env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Never use an unqualified", (skill / "SKILL.md").read_text())
            rollbacks = list((hermes / "skills").glob("evaos-support.rollback.*"))
            self.assertEqual(rollbacks, [])
            rollback = hermes / "skills/evaos-support.rollback"
            self.assertEqual((rollback / "SKILL.md").read_text(), "old skill\n")

            unrelated = hermes / "skills/evaos-support.rollback.keep-me"
            unrelated.mkdir()
            (unrelated / "sentinel").write_text("preserve\n")
            (repo / "skills/evaos-support/SKILL.md").write_text("newer skill\n")
            result = subprocess.run(
                ["bash", str(ROOT / "scripts/install-skill.sh")],
                env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Never use an unqualified", (rollback / "SKILL.md").read_text())
            self.assertEqual((unrelated / "sentinel").read_text(), "preserve\n")
            self.assertEqual(list((hermes / "skills").glob("evaos-support.rollback.pending.*")), [])
            self.assertTrue(rollback.is_dir())

            shutil.rmtree(skill)
            skill.write_text("unexpected file\n")
            result = subprocess.run(
                ["bash", str(ROOT / "scripts/install-skill.sh")],
                env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(skill.read_text(), "unexpected file\n")

    def test_noop_client_update_keeps_checkout_clean_and_skips_sync(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            repo = root / "repo"
            shutil.copytree(
                ROOT, repo,
                ignore=shutil.ignore_patterns(".git", ".tmp", "__pycache__", "*.pyc"),
            )
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.name", "test"], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@localhost"], check=True)
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-qm", "fixture"], check=True)

            cache = root / "pipedream-cache"
            cache.mkdir()
            subprocess.run(["git", "init", "-q", str(cache)], check=True)
            subprocess.run(["git", "-C", str(cache), "config", "user.name", "test"], check=True)
            subprocess.run(["git", "-C", str(cache), "config", "user.email", "test@localhost"], check=True)
            (cache / "FETCH_STATE.json").write_text("{}\n")
            subprocess.run(["git", "-C", str(cache), "add", "."], check=True)
            subprocess.run(["git", "-C", str(cache), "commit", "-qm", "cache"], check=True)

            fake_bin = root / "bin"
            fake_bin.mkdir()
            fake = fake_bin / "gbrain"
            fake.write_text(
                """#!/usr/bin/env python3
import json, os, sys
repo=os.environ["EVAOS_SUPPORT_KB_DIR"]
cache=os.environ["EVAOS_PIPEDREAM_CACHE_DIR"]
anchor_dir=os.environ["GBRAIN_ANCHOR_DIR"]
ids=["hermes-docs","gbrain-docs","paperclip-docs","pipedream-docs","evaos-help"]
if sys.argv[1:3] == ["sources","list"]:
    print(json.dumps({"sources":[{
        "id":i,
        "federated":False,
        "local_path":cache if i=="pipedream-docs" else (
            f"{repo}/sources/{i}" if os.path.exists(f"{anchor_dir}/{i}") else repo
        )
    } for i in ids]}))
else:
    with open(os.environ["GBRAIN_TEST_LOG"],"a") as out:
        out.write(" ".join(sys.argv[1:])+"\\n")
    if sys.argv[1] == "sync":
        source_id=sys.argv[sys.argv.index("--source")+1]
        if source_id != "pipedream-docs":
            os.makedirs(anchor_dir, exist_ok=True)
            open(f"{anchor_dir}/{source_id}","w").close()
"""
            )
            fake.chmod(0o755)
            log = root / "gbrain.log"
            env = {
                **os.environ,
                "PATH": f"{fake_bin}:{os.environ['PATH']}",
                "EVAOS_SUPPORT_KB_DIR": str(repo),
                "EVAOS_PIPEDREAM_CACHE_DIR": str(cache),
                "EVAOS_SUPPORT_KB_STATE_DIR": str(root / "state"),
                "HERMES_HOME": str(root / "hermes"),
                "GBRAIN_TEST_LOG": str(log),
                "GBRAIN_ANCHOR_DIR": str(root / "anchors"),
                "EVAOS_SUPPORT_KB_SKIP_PULL": "1",
                "EVAOS_SUPPORT_KB_SKIP_PIPEDREAM_FETCH": "1",
                "EVAOS_SUPPORT_KB_SKIP_DOCTOR": "1",
            }
            for _ in range(2):
                result = subprocess.run(
                    ["bash", "scripts/update.sh"], cwd=repo, env=env, text=True,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                status = subprocess.check_output(
                    ["git", "-C", str(repo), "status", "--porcelain"], text=True,
                )
                self.assertEqual(status, "")
            calls = log.read_text().splitlines()
            self.assertEqual(sum(line.startswith("sync --repo") for line in calls), 5)
            self.assertEqual(sum("--src-subpath" in line for line in calls), 4)
            self.assertEqual(sum("pipedream-cache --source pipedream-docs" in line for line in calls), 1)
            self.assertEqual(
                {path.name for path in (root / "anchors").iterdir()},
                {"hermes-docs", "gbrain-docs", "paperclip-docs", "evaos-help"},
            )
            self.assertEqual(sum(line.startswith("embed --stale --source") for line in calls), 5)

    def test_weekly_workflow_opens_deterministic_pr(self):
        workflow = (ROOT / ".github/workflows/weekly-refresh-check.yml").read_text()
        self.assertIn("contents: write", workflow)
        self.assertIn("pull-requests: write", workflow)
        self.assertIn("automation/weekly-support-kb-refresh", workflow)
        self.assertIn("gh pr create", workflow)
        self.assertIn("gh pr edit", workflow)
        self.assertIn('git push --force-with-lease origin "HEAD:$REFRESH_BRANCH"', workflow)
        self.assertNotIn("git push origin main", workflow)
        self.assertIn("git status --porcelain -- sources/pipedream-docs", workflow)


if __name__ == "__main__":
    unittest.main()
