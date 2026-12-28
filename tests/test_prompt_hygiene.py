"""S-102: what the shipped prompts must not contain, per Anthropic's current prompting pages.

Two things a file can show (pages read 2026-12-27, quoted in the research note of that date):
a request that the model write its reasoning into the reply can be refused on Claude Fable 5.2,
Opus 5.6 and Sonnet 5.6 (refusal category reasoning_extraction), and shouted emphasis written
for older models makes current ones over-apply the rule. Whether a prompt behaves well on a
model is not something a file can show; that is S-96.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REASONING = re.compile(
    r"step[- ]by[- ]step|chain[- ]of[- ]thought|show (?:me )?your (?:reasoning|work|thinking)"
    r"|explain your (?:reasoning|thinking)|(?:write|print|output|include|share) (?:out )?your "
    r"(?:reasoning|thinking|thought process)|think (?:out loud|aloud)|<thinking>", re.I)
SHOUTED = re.compile(r"\b(?:CRITICAL|IMPORTANT|MUST|NEVER|ALWAYS|ULTRATHINK)\b")
FENCE = re.compile(r"```.*?```", re.S)


def prompt_files(root=ROOT):
    """Every file a model reads as instructions: skills, their references, roles, loaders."""
    found = sorted((root / "skills").rglob("*.md")) + sorted((root / "agents").glob("*.md"))
    return found + sorted((root / ".devin" / "skills").rglob("*.md"))


def problems(text):
    """Plain sentences for each thing in one prompt that the current pages advise against.

    Fenced blocks are skipped: they hold commands and record examples, where EARS keywords
    such as SHALL and JSON field names are data, not instructions to the reader.
    """
    prose = FENCE.sub("", text)
    found = []
    for match in REASONING.finditer(prose):
        found.append(f"asks for reasoning in the reply: {match.group(0)!r}")
    for match in SHOUTED.finditer(prose):
        found.append(f"shouted emphasis: {match.group(0)!r}")
    return found


class ShippedPrompts(unittest.TestCase):
    def test_the_walk_finds_the_skills_the_roles_and_the_loaders(self):
        names = {str(p.relative_to(ROOT)) for p in prompt_files()}
        for expected in ("skills/research-council/SKILL.md", "skills/code-writer-council/SKILL.md",
                         "skills/research-council/references/council.md", "agents/reflection.md",
                         ".devin/skills/research-council/SKILL.md"):
            self.assertIn(expected, names)

    def test_no_shipped_prompt_asks_for_reasoning_or_shouts(self):
        found = [f"{p.relative_to(ROOT)}: {line}" for p in prompt_files()
                 for line in problems(p.read_text(encoding="utf-8"))]
        self.assertEqual(found, [], msg="\n".join(found))


class Problems(unittest.TestCase):
    def test_plain_instructions_are_clean(self):
        self.assertEqual(problems("Reply with one JSON object and nothing else. Never promote."), [])

    def test_a_request_for_reasoning_in_the_reply(self):
        for text in ("Explain your reasoning before the verdict.", "Think step by step.",
                     "Write out your thought process, then answer.", "Put it in <thinking> tags."):
            self.assertEqual(len(problems(text)), 1, text)

    def test_shouted_emphasis(self):
        self.assertEqual(problems("CRITICAL: you MUST run the check."),
                         ["shouted emphasis: 'CRITICAL'", "shouted emphasis: 'MUST'"])

    def test_lower_case_rules_are_not_shouting(self):
        self.assertEqual(problems("The LLM never promotes. A cap must hold."), [])

    def test_fenced_examples_are_not_instructions(self):
        self.assertEqual(problems("Run:\n```\nWHEN x THEN y SHALL z; IMPORTANT=1\n```\n"), [])


class ModelGuidance(unittest.TestCase):
    """The README's Claude paragraph links pages that were opened, and the skill names no id."""

    def test_readme_links_the_three_model_pages(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for slug in ("prompting-claude-fable-5-2", "prompting-claude-opus-5-6",
                     "prompting-claude-sonnet-5-6"):
            self.assertIn(f"platform.claude.com/docs/en/build-with-claude/prompt-engineering/{slug}", readme)

    def test_no_prompt_file_carries_an_api_model_id(self):
        """Model choice is the host's; an id in a prompt goes stale and invites a wrong call."""
        found = [str(p.relative_to(ROOT)) for p in prompt_files()
                 if re.search(r"\b(?:claude-(?:fable|opus|sonnet|haiku)-\d|gpt-\d[\w.-]*)\b",
                              p.read_text(encoding="utf-8"))]
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
