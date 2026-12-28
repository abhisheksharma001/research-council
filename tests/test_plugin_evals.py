"""S-94: the plugin eval cases are well-formed, cost no judge call, and name skills that exist.

`claude plugin eval` reads `evals/plugin/` (cases nested under a folder that is not itself a
case). Every run is a model call on the owner's account, so the suite is never run here; these
tests pin what a file can show against the documented case format (plugin evals reference, read
2026-12-27). Whether the graders pass on a real run is S-96's question, not this module's.
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from validate_skill import parse_frontmatter, unquote  # noqa: E402

SUITE = ROOT / "evals" / "plugin"
PROMPT_KEYS = {"schema_version", "name", "description", "tags", "plugins", "runs",
               "expected_outcome", "model", "max_turns", "timeout_seconds", "allowed_tools",
               "disallowed_tools", "append_system_prompt", "env"}
GRADER_KEYS = {"type", "weight", "arm"}
OPTIONS = {"regex": {"pattern", "flags", "match", "target"},
           "tool_used": {"tool", "input_match", "min", "max"},
           "tool_order": {"before", "after"},
           "file_exists": {"path", "exists"},
           "llm": {"criteria", "focus"},
           "baseline": {"baseline_file", "criteria"}}
REQUIRED = {"regex": {"pattern"}, "tool_used": {"tool"}, "tool_order": {"before", "after"},
            "file_exists": {"path"}, "llm": set(), "baseline": {"baseline_file"}}
JUDGED = {"llm", "baseline"}
SKILLS = sorted(p.name for p in (ROOT / "skills").iterdir())


def cases(suite=SUITE):
    return sorted(p.parent for p in suite.glob("*/prompt.md"))


def problems(case):
    """Every way one case directory departs from the documented format, as plain sentences."""
    found = []
    data, body, errors = parse_frontmatter((case / "prompt.md").read_text(encoding="utf-8"))
    if data is None or errors:
        return [f"{case.name}: prompt.md frontmatter does not parse: {errors}"]
    for key in sorted(set(data) - PROMPT_KEYS):
        found.append(f"{case.name}: prompt.md key {key!r} is not a case field; an unknown key is an error")
    if not body.strip() or "TODO" in body:
        found.append(f"{case.name}: prompt.md has no prompt")
    for skill in SKILLS:
        if skill in body:
            found.append(f"{case.name}: the prompt names the skill {skill!r}; a user would not")
    graders = sorted((case / "graders").glob("*.md"))
    if not graders:
        found.append(f"{case.name}: no grader; a case without one fails to load")
    for path in graders:
        where = f"{case.name}/graders/{path.name}"
        data, body, errors = parse_frontmatter(path.read_text(encoding="utf-8"))
        if data is None or errors:
            found.append(f"{where}: frontmatter does not parse: {errors}")
            continue
        kind = unquote(data.get("type", ""))
        if kind not in OPTIONS:
            found.append(f"{where}: type {kind!r} is not a grader type")
            continue
        if kind in JUDGED:
            found.append(f"{where}: {kind} graders call a judge model; this suite is free graders only")
        for key in sorted(set(data) - GRADER_KEYS - OPTIONS[kind]):
            found.append(f"{where}: {key!r} is not an option of a {kind} grader")
        for key in sorted(REQUIRED[kind] - set(data)):
            found.append(f"{where}: a {kind} grader needs {key!r}")
        for key in ("pattern", "input_match"):
            if key in data:
                pattern = unquote(data[key])
                if "(?i)" in pattern:
                    found.append(f"{where}: inline (?i) is not supported; use flags: i")
                try:
                    re.compile(pattern)
                except re.error as e:
                    found.append(f"{where}: {key} does not compile: {e}")
        if kind == "tool_used" and unquote(data.get("tool", "")) == "Skill":
            named = re.findall(r"[a-z]+(?:-[a-z]+)+", unquote(data.get("input_match", "")))
            if not named:
                found.append(f"{where}: a Skill grader must say which skill in input_match")
            for skill in named:
                if skill not in SKILLS:
                    found.append(f"{where}: input_match names {skill!r}, which is not a skill here")
    return found


class Suite(unittest.TestCase):
    def test_suite_has_a_trigger_case_and_a_no_trigger_case(self):
        tags = {}
        for case in cases():
            data, _, _ = parse_frontmatter((case / "prompt.md").read_text(encoding="utf-8"))
            tags[case.name] = data.get("tags", "")
        self.assertTrue(any("no-trigger" in t for t in tags.values()), tags)
        self.assertTrue(any(re.search(r"(?<!no-)trigger", t) for t in tags.values()), tags)

    def test_every_case_is_well_formed(self):
        found = [line for case in cases() for line in problems(case)]
        self.assertEqual(found, [], msg="\n".join(found))

    def test_cases_sit_under_a_folder_that_is_not_itself_a_case(self):
        """Top-level names under the eval directory stay free for other tools' files."""
        self.assertFalse((SUITE / "prompt.md").exists() or (SUITE / "case.yaml").exists())
        self.assertFalse((SUITE.parent / "prompt.md").exists())

    def test_results_folder_is_ignored_by_git(self):
        self.assertIn("evals/results/", (ROOT / ".gitignore").read_text().splitlines())


class Problems(unittest.TestCase):
    """The checker itself, on cases written into a temp folder."""

    def setUp(self):
        import tempfile
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp)

    def case(self, prompt="---\nmax_turns: 5\n---\n\nWhy is the queue slow?\n", **graders):
        d = self.tmp / "a-case"
        (d / "graders").mkdir(parents=True, exist_ok=True)
        (d / "prompt.md").write_text(prompt)
        for name, text in graders.items():
            (d / "graders" / f"{name}.md").write_text(text)
        return d

    GOOD = "---\ntype: regex\npattern: 'queue'\n---\n"

    def test_a_good_case_has_no_problems(self):
        self.assertEqual(problems(self.case(ok=self.GOOD)), [])

    def test_no_grader(self):
        self.assertIn("no grader", " ".join(problems(self.case())))

    def test_unknown_prompt_key(self):
        found = problems(self.case(prompt="---\nmax_turn: 5\n---\n\nWhy?\n", ok=self.GOOD))
        self.assertEqual(len(found), 1, found)
        self.assertIn("'max_turn'", found[0])

    def test_placeholder_prompt(self):
        found = problems(self.case(prompt="---\nmax_turns: 5\n---\n\nTODO: describe\n", ok=self.GOOD))
        self.assertIn("no prompt", " ".join(found))

    def test_prompt_naming_the_skill(self):
        found = problems(self.case(prompt="---\nmax_turns: 5\n---\n\nUse research-council on this.\n",
                                   ok=self.GOOD))
        self.assertIn("names the skill", " ".join(found))

    def test_unknown_grader_type(self):
        found = problems(self.case(bad="---\ntype: python\n---\n"))
        self.assertIn("not a grader type", " ".join(found))

    def test_judged_grader_is_refused(self):
        found = problems(self.case(bad="---\ntype: llm\n---\n\nPASS if right.\n"))
        self.assertIn("judge model", " ".join(found))

    def test_option_of_another_type(self):
        found = problems(self.case(bad="---\ntype: regex\npattern: 'x'\ntool: Skill\n---\n"))
        self.assertIn("'tool' is not an option of a regex grader", " ".join(found))

    def test_missing_required_option(self):
        found = problems(self.case(bad="---\ntype: tool_used\nmin: 1\n---\n"))
        self.assertIn("needs 'tool'", " ".join(found))

    def test_pattern_that_does_not_compile(self):
        found = problems(self.case(bad="---\ntype: regex\npattern: '(unclosed'\n---\n"))
        self.assertIn("does not compile", " ".join(found))

    def test_inline_case_flag(self):
        found = problems(self.case(bad="---\ntype: regex\npattern: '(?i)queue'\n---\n"))
        self.assertIn("flags: i", " ".join(found))

    def test_skill_grader_naming_a_skill_that_is_not_here(self):
        found = problems(self.case(
            bad="---\ntype: tool_used\ntool: Skill\ninput_match: '\"skill\":\"deep-thought\"'\n---\n"))
        self.assertIn("'deep-thought', which is not a skill here", " ".join(found))

    def test_skill_grader_that_names_no_skill(self):
        found = problems(self.case(bad="---\ntype: tool_used\ntool: Skill\n---\n"))
        self.assertIn("must say which skill", " ".join(found))


if __name__ == "__main__":
    unittest.main()
