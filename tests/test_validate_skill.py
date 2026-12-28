import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import validate_skill  # noqa: E402

REAL = ROOT / "skills" / "research-council"


def write_skill(tmp, dirname, frontmatter, body="# x\n"):
    d = Path(tmp) / dirname
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(f"---\n{frontmatter}\n---\n{body}", encoding="utf-8")
    return d


class ValidateSkillTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_real_skill_is_valid(self):
        self.assertEqual(validate_skill.validate(REAL), [])

    def test_cli_prints_ok_and_exits_zero(self):
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "validate_skill.py"), str(REAL)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.strip(), "OK")

    def test_uppercase_name_rejected(self):
        d = write_skill(self.tmp, "Research-Council", "name: Research-Council\ndescription: x")
        errs = validate_skill.validate(d)
        self.assertTrue(any(e.startswith("name:") and "lowercase" in e for e in errs), errs)

    def test_name_must_match_directory(self):
        d = write_skill(self.tmp, "other-dir", "name: research-council\ndescription: x")
        errs = validate_skill.validate(d)
        self.assertTrue(any("must match directory" in e for e in errs), errs)

    def test_missing_description_rejected(self):
        d = write_skill(self.tmp, "a-skill", "name: a-skill")
        errs = validate_skill.validate(d)
        self.assertTrue(any(e.startswith("description:") for e in errs), errs)

    def test_unknown_key_rejected(self):
        d = write_skill(self.tmp, "a-skill", "name: a-skill\ndescription: x\nversion: 1.0")
        errs = validate_skill.validate(d)
        self.assertTrue(any("unknown key 'version'" in e for e in errs), errs)

    def test_metadata_nested_value_rejected(self):
        d = write_skill(self.tmp, "a-skill", "name: a-skill\ndescription: x\nmetadata:\n  manifest:\n    deep: 1")
        errs = validate_skill.validate(d)
        self.assertTrue(errs, "nested metadata must be rejected")

    def test_body_over_500_lines_rejected(self):
        d = write_skill(self.tmp, "a-skill", "name: a-skill\ndescription: x", body="line\n" * 501)
        errs = validate_skill.validate(d)
        self.assertTrue(any(e.startswith("body:") for e in errs), errs)

    def test_cli_exit_one_names_rule(self):
        d = write_skill(self.tmp, "a-skill", "name: A-Skill\ndescription: x")
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "validate_skill.py"), str(d)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAIL name:", r.stdout)


class CurrentSpecTests(unittest.TestCase):
    """S-91: the body budget, and the keys Claude Code adds to the specification."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def cli(self, *args):
        return subprocess.run([sys.executable, str(ROOT / "scripts" / "validate_skill.py"), *args],
                              capture_output=True, text=True)

    def test_body_over_the_character_budget_is_rejected_under_500_lines(self):
        body = ("x" * 99 + "\n") * 201
        self.assertLessEqual(len(body.splitlines()), 500)
        d = write_skill(self.tmp, "a-skill", "name: a-skill\ndescription: x", body=body)
        errs = validate_skill.validate(d)
        self.assertEqual(len(errs), 1, errs)
        self.assertIn("20100 characters", errs[0])
        self.assertIn("references/", errs[0])

    def test_body_at_the_budget_is_accepted(self):
        d = write_skill(self.tmp, "a-skill", "name: a-skill\ndescription: x",
                        body="x" * validate_skill.MAX_BODY_CHARS)
        self.assertEqual(validate_skill.validate(d), [])

    def test_every_shipped_skill_fits_the_body_budget(self):
        for skill in sorted((ROOT / "skills").iterdir()):
            _, body, _ = validate_skill.parse_frontmatter((skill / "SKILL.md").read_text())
            self.assertLessEqual(len(body), validate_skill.MAX_BODY_CHARS, skill.name)

    def test_portable_profile_names_a_claude_code_key_instead_of_calling_it_unknown(self):
        d = write_skill(self.tmp, "a-skill",
                        "name: a-skill\ndescription: x\ndisable-model-invocation: true")
        errs = validate_skill.validate(d)
        self.assertEqual(len(errs), 1, errs)
        self.assertIn("'disable-model-invocation' is a Claude Code key", errs[0])
        self.assertIn("--host claude-code", errs[0])
        self.assertNotIn("unknown key", errs[0])

    def test_claude_code_host_accepts_its_own_keys(self):
        front = "name: a-skill\ndescription: x\n" + "\n".join(
            f"{key}: x" for key in sorted(validate_skill.CLAUDE_CODE_KEYS))
        d = write_skill(self.tmp, "a-skill", front)
        self.assertEqual(validate_skill.validate(d, host="claude-code"), [])
        self.assertEqual(len(validate_skill.validate(d)), len(validate_skill.CLAUDE_CODE_KEYS))

    def test_claude_code_host_still_rejects_a_key_nobody_reads(self):
        d = write_skill(self.tmp, "a-skill", "name: a-skill\ndescription: x\nversion: 1.0")
        errs = validate_skill.validate(d, host="claude-code")
        self.assertTrue(any("unknown key 'version'" in e for e in errs), errs)

    def test_cli_host_flag(self):
        d = write_skill(self.tmp, "a-skill", "name: a-skill\ndescription: x\nargument-hint: x")
        self.assertEqual(self.cli(str(d)).returncode, 1)
        ok = self.cli("--host", "claude-code", str(d))
        self.assertEqual((ok.returncode, ok.stdout.strip()), (0, "OK"), ok.stdout + ok.stderr)
        self.assertEqual(self.cli("--host", "cursor", str(d)).returncode, 2)

    def test_shipped_and_loader_skills_are_portable(self):
        """What the export and the Devin loaders carry must pass the reference profile."""
        for skill in [*sorted((ROOT / "skills").iterdir()),
                      *sorted((ROOT / ".devin" / "skills").iterdir())]:
            self.assertEqual(validate_skill.validate(skill), [], skill)

    def test_the_six_specification_keys_are_the_portable_set(self):
        self.assertEqual(validate_skill.ALLOWED_KEYS, {"name", "description", "license",
                                                       "compatibility", "metadata", "allowed-tools"})
        self.assertFalse(validate_skill.ALLOWED_KEYS & validate_skill.CLAUDE_CODE_KEYS)


if __name__ == "__main__":
    unittest.main()
