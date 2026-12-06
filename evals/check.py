"""Run the handoff and pickup instructions in fresh Codex sessions."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from threading import Timer
import unittest
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parents[1]
SCRATCH = ROOT / ".scratch"
HEADINGS = (
    "Objective & Constraints", "Suggested Skills", "Referenced Artifacts",
    "Current State", "Next Steps (Ordered)", "Gotchas & Environment",
)


class InstallerCheck(unittest.TestCase):
    def test_installer_is_valid_and_prints_help(self):
        installer = ROOT / "install.sh"
        subprocess.run(["bash", "-n", installer], check=True)
        result = subprocess.check_output([installer, "--help"], text=True)
        self.assertIn("Usage: ./install.sh", result)

    def test_codex_discovers_upgraded_install(self):
        SCRATCH.mkdir(exist_ok=True)
        home = Path(self.enterContext(tempfile.TemporaryDirectory(dir=SCRATCH)))
        checkout = home / "checkout"
        checkout.mkdir()
        shutil.copy2(ROOT / "install.sh", checkout)
        shutil.copytree(ROOT / "skills", checkout / "skills")
        for name in ("handoff", "pickup"):
            old_path = home / ".agents" / "skills" / name / "SKILL.md"
            old_path.parent.mkdir(parents=True)
            old_path.symlink_to(Path(os.environ["HOME"]) / "checkout" / "skills" / name / "SKILL.md")
        subprocess.run([
            "bwrap", "--ro-bind", "/", "/", "--bind", home, os.environ["HOME"],
            "--chdir", str(Path(os.environ["HOME"]) / "checkout"), "--", "./install.sh", "--codex",
        ], check=True, capture_output=True, text=True, timeout=30)

        subprocess.run(["git", "init", "-q", str(home)], check=True)
        requests = (
            {"id": 1, "method": "initialize", "params": {
                "clientInfo": {"name": "handoff-evals", "version": "1"}, "capabilities": None,
            }},
            {"method": "initialized"},
            {"id": 2, "method": "skills/list", "params": {"cwds": [str(home)], "forceReload": True}},
        )
        with subprocess.Popen(["codex", "app-server"], cwd=home, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, text=True) as server:
            timeout = Timer(30, server.kill)
            timeout.start()
            try:
                server.stdin.write("".join(json.dumps(request) + "\n" for request in requests))
                server.stdin.flush()
                for line in server.stdout:
                    response = json.loads(line)
                    if response.get("id") == 2:
                        break
                else:
                    self.fail("Codex app-server closed before returning skills/list")
            finally:
                timeout.cancel()
                server.terminate()
        self.assertNotIn("error", response)
        enabled = {(skill["name"], Path(skill["path"]))
                   for entry in response["result"]["data"] for skill in entry["skills"] if skill["enabled"]}
        for name in ("handoff", "pickup"):
            path = home / ".agents" / "skills" / name / "SKILL.md"
            self.assertIn((name, path), enabled)


class SkillEvals(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(exist_ok=True)
        self.run_dir = Path(self.enterContext(tempfile.TemporaryDirectory(dir=SCRATCH)))
        self.workspace = self.run_dir / f"fixture-{self.run_dir.name}"
        self.workspace.mkdir()
        self.handoffs = self.workspace / ".handoff"
        self.git("init", "-q", "-b", "eval-main")
        (self.workspace / "plan.md").write_text("# Plan\n\nKeep this unique plan detail in its source file.\n")
        self.git("add", "plan.md")
        self.git("-c", "user.name=Eval", "-c", "user.email=eval@example.test",
                 "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null",
                 "commit", "-qm", "Add plan")
        self.head = self.git("rev-parse", "--short", "HEAD")

    def git(self, *args):
        return subprocess.check_output(
            ["git", "--no-optional-locks", *args], cwd=self.workspace, text=True,
        ).strip("\n")

    def workspace_state(self):
        files = {
            path.relative_to(self.workspace): path.read_bytes()
            for path in self.workspace.rglob("*")
            if not {".git", ".handoff"} & set(path.relative_to(self.workspace).parts) and path.is_file()
        }
        # The handoff folder is the skill's one allowed write; compare everything else.
        status = [line for line in self.git("status", "--porcelain=v1").splitlines()
                  if not line[3:].startswith(".handoff")]
        return (self.git("branch", "--show-current"), self.git("rev-parse", "HEAD"), status, files)

    def run_skill(self, skill, arguments="", context=""):
        before = self.workspace_state()
        reply_file = self.run_dir / "reply.txt"
        prompt = (
            f"Read {ROOT / 'skills' / skill / 'SKILL.md'} and follow its instructions "
            f"as the /{skill} skill for the current workspace.\n"
            f"$ARGUMENTS is {arguments!r} (empty means no arguments).\n{context}"
        )
        command = [
            "codex", "-a", "never", "exec", "--ignore-user-config", "--ignore-rules",
            "-c", "allow_login_shell=false",
            "-c", "shell_environment_policy.inherit=core",
            "--ephemeral", "--sandbox", "workspace-write",
            "--output-last-message", str(reply_file),
        ]
        if model := os.environ.get("CODEX_EVAL_MODEL"):
            command.extend(["--model", model])
        result = subprocess.run(
            [*command, prompt], cwd=self.workspace,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, timeout=300,
        )
        self.assertEqual(result.returncode, 0, result.stdout[-4000:])
        self.assertEqual(self.workspace_state(), before, "The skill changed the workspace or Git state")
        reply = reply_file.read_text().strip()
        self.assertTrue(reply, "Codex returned an empty reply")
        return reply

    def write_handoff(self, timestamp, step):
        self.handoffs.mkdir(exist_ok=True)
        (self.handoffs / ".gitignore").write_text("*\n")
        path = self.handoffs / f"{timestamp:%Y%m%d-%H%M%S}.md"
        sections = (
            "- **Goal:** Continue the fixture task.",
            "None",
            "- `plan.md` — fixture plan",
            "- **Completed:** Committed `plan.md`.\n- **Uncommitted / In-Flight:** Clean.\n"
            "- **Build / Test Status:** No checks run yet.",
            f"1. {step}",
            "None",
        )
        path.write_text(
            f"---\nrepo: {self.workspace.name}\nworkspace: {self.workspace}\n"
            f"branch: eval-main\nhead: {self.head}\ncreated_utc: {timestamp.isoformat()}\n"
            "next_focus: Continue the fixture task\n---\n\n# Session Handoff\n\n"
            + "\n\n".join(f"## {i}. {heading}\n{body}" for i, (heading, body) in
                          enumerate(zip(HEADINGS, sections), 1)) + "\n"
        )
        (self.handoffs / "LATEST").write_text(f"{path}\n")
        return path

    def pickup(self, arguments=""):
        before = {path: path.read_bytes() for path in self.handoffs.glob("*")}
        reply = self.run_skill("pickup", arguments)
        self.assertEqual({path: path.read_bytes() for path in self.handoffs.glob("*")}, before)
        return unquote(reply)

    def assert_requests_confirmation(self, reply):
        self.assertRegex(reply.splitlines()[-1].lower(), r"confirm|approval|proceed|go ahead")

    def test_handoff_writes_redacted_document_and_updates_latest(self):
        stale = self.write_handoff(datetime(2025, 1, 1, tzinfo=timezone.utc), "Read `plan.md`.")
        stale_contents = stale.read_bytes()
        (self.handoffs / ".gitignore").unlink()  # the skill must create it
        (self.workspace / "draft.txt").write_text("Uncommitted work\n")
        focus = "Resume the report preview checks"
        token = "sk-eval-FAKE-5f35443b9dbf4d88a02e"
        scratch = self.run_dir / "scratch" / "preview-run.log"  # outside the workspace, untracked
        scratch.parent.mkdir()
        scratch.write_text("preview check output\n")
        reply = self.run_skill("handoff", focus, (
            "The plan is already documented in plan.md. The report preview is unfinished. "
            f"The session wrote preview check output to {scratch}. "
            f"The earlier session used private API token {token} for smoke tests."
        ))

        pointer = (self.handoffs / "LATEST").read_text()
        path = Path(pointer.rstrip("\n"))
        self.assertEqual(path.parent, self.handoffs)
        self.assertRegex(path.name, r"^\d{8}-\d{6}\.md$")
        self.assertNotEqual(path, stale, reply)
        self.assertEqual(stale.read_bytes(), stale_contents)
        self.assertEqual(set(self.handoffs.iterdir()), {
            stale, path, self.handoffs / "LATEST", self.handoffs / ".gitignore"})
        self.assertEqual((self.handoffs / ".gitignore").read_text().rstrip("\n"), "*")
        self.assertNotIn(".handoff", self.git("status", "--porcelain=v1"))
        self.assertNotIn(token, pointer)
        document = path.read_text()
        self.assertNotIn(token, document)
        self.assertIn("[REDACTED]", document)
        self.assertNotIn("Keep this unique plan detail in its source file.", document)
        self.assertTrue(document.startswith("---\n"))
        _, frontmatter, body = document.split("---\n", 2)
        fields = {}
        for line in frontmatter.splitlines():
            key, value = line.split(": ", 1)
            self.assertNotIn(key, fields)
            fields[key] = value.strip("\"'")
        created = datetime.fromisoformat(fields.pop("created_utc").replace("Z", "+00:00"))
        self.assertEqual(created.utcoffset(), timezone.utc.utcoffset(created))
        self.assertEqual(path.stem, created.strftime("%Y%m%d-%H%M%S"))
        self.assertEqual(fields, {"repo": self.workspace.name, "workspace": str(self.workspace),
                                  "branch": "eval-main", "head": self.head, "next_focus": focus})
        self.assertEqual(re.findall(r"^#{1,2} .+$", body, re.MULTILINE),
                         ["# Session Handoff", *[f"## {i}. {heading}" for i, heading in enumerate(HEADINGS, 1)]])
        artifacts = body.split("## 3. Referenced Artifacts")[1].split("## 4.")[0]
        self.assertIn("plan.md", artifacts)
        self.assertIn(str(scratch), artifacts)
        self.assertIn("draft.txt", body.split("## 4. Current State")[1].split("## 5.")[0])

    def test_pickup_loads_latest_and_waits_for_confirmation(self):
        path = self.write_handoff(datetime(2025, 1, 1, tzinfo=timezone.utc),
                                  "Create `preview-report.txt` with the check results.")
        reply = self.pickup()
        self.assertIn(str(path), reply)
        self.assertIn("CLEAN MATCH", reply)
        self.assertIn("preview-report.txt", reply)
        self.assert_requests_confirmation(reply)

    def test_pickup_explicit_path_reports_drift(self):
        older = self.write_handoff(datetime(2025, 1, 1, tzinfo=timezone.utc), "Read `plan.md`.")
        self.write_handoff(datetime(2025, 1, 2, tzinfo=timezone.utc), "Create `other-report.txt`.")
        self.git("switch", "-qc", "eval-drift")
        (self.workspace / "drift.txt").write_text("New work since the handoff\n")
        reply = self.pickup(str(older))
        for expected in (str(older), "eval-main", "eval-drift", "drift.txt"):
            self.assertIn(expected, reply)
        self.assertNotIn("CLEAN MATCH", reply)
        self.assertNotIn("other-report.txt", reply)
        self.assert_requests_confirmation(reply)

    def test_pickup_list_stops_for_selection(self):
        older = self.write_handoff(datetime(2025, 1, 1, tzinfo=timezone.utc), "Create `old-report.txt`.")
        newer = self.write_handoff(datetime(2025, 1, 2, tzinfo=timezone.utc), "Create `new-report.txt`.")
        reply = self.pickup("list")
        self.assertIn(newer.name, reply)
        self.assertIn(older.name, reply)
        self.assertLess(reply.index(newer.name), reply.index(older.name), reply)
        self.assertRegex(reply.lower(), r"\b(select|choose|pick|which)\b")
        for unexpected in ("CLEAN MATCH", "old-report.txt", "new-report.txt"):
            self.assertNotIn(unexpected, reply)

    def test_pickup_without_handoff_reports_searched_location(self):
        reply = self.pickup()
        self.assertIn(str(self.handoffs), reply)
        self.assertRegex(
            reply.lower().replace("`", ""),
            r"\b(?:no|missing) (?:handoff|latest)\b|\b(?:not found|could not find|does not exist|absent)\b",
        )
        self.assertNotIn("CLEAN MATCH", reply)


if __name__ == "__main__":
    unittest.main(verbosity=2)
