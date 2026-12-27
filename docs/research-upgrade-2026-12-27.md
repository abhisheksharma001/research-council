# Currency research, 2026-12-27

Question: what has changed around this plugin since its last look outward (2026-09-25), and
where does the repository lag? Scope: the Agent Skills format, Claude Code's plugin, subagent,
hook, workflow and eval conventions, Devin's skill loading, and how current research agents are
built and measured. The steps this note feeds are S-90 to S-101 in `docs/spec-v1.md`.

This was a reading session, not a script-backed run: no goal.json, no journal, no budget. One
model, one context, no helpers. Every source was read on 2026-12-27.

## How to read the labels

- **read**: the page was opened in this session and the sentence is taken from it.
- **ran**: a command was run in this checkout with Claude Code 2.1.358 and the output is quoted.
- **unverified**: the claim comes from a search-result summary only. The page itself was not
  opened, so it is a lead, not a finding (invariant 2).

Three hosts could not be reached from the session's network: agentskills.io, docs.devin.ai and
arxiv.org. The Agent Skills specification was read from its source repository instead. Devin's
pages and every arXiv paper below are therefore unverified.

An earlier research pass dated 2026-09-25 (hypotheses, falsification, ranking noise, council
against single agent, report structure, evaluation) sits on the unmerged branch
s73-self-upgrade-research with steps S-73 to S-86 built on it. It is not on main, so this note
does not repeat it and does not cite it as merged. Step numbers here start at S-90 to stay clear
of those branches.

## 1. Agent Skills specification

Sources:
[specification source](https://raw.githubusercontent.com/agentskills/agentskills/main/docs/specification.mdx),
[reference validator](https://raw.githubusercontent.com/agentskills/agentskills/main/skills-ref/src/skills_ref/validator.py).

- read: six frontmatter fields and no others. `name` (required, 1-64, lowercase letters, digits
  and hyphens, no leading, trailing or doubled hyphen, equal to the folder name), `description`
  (required, 1-1024), `license`, `compatibility` (1-500), `metadata` (string to string),
  `allowed-tools` (space-separated, still marked experimental).
- read: the reference validator rejects any other key as an unexpected field, and its limits
  are the same three numbers: 64, 1024, 500.
- read: progressive disclosure in three levels. Name and description, about 100 tokens, load at
  startup for every skill. The SKILL.md body, "under 5,000 tokens recommended", loads when the
  skill activates. Files under scripts, references and assets load only when needed. Keep the
  body under 500 lines and keep file references one level deep.
- read: the reference validator NFKC-normalises the name and accepts Unicode letters. Ours
  accepts ASCII only, which is the stricter reading and stays.

Against the repository: `scripts/validate_skill.py` already enforced the six keys, the three
limits and the 500 lines. It had no check for the 5,000-token recommendation. Fixed in S-91.

## 2. Claude Code skills

Source: [skills](https://code.claude.com/docs/en/skills).

- read: Claude Code reads fourteen more frontmatter keys than the specification:
  `when_to_use`, `argument-hint`, `arguments`, `disable-model-invocation`, `user-invocable`,
  `disallowed-tools`, `model`, `effort`, `context`, `agent`, `background`, `hooks`, `paths`,
  `shell`. "Claude Code ignores a field it doesn't recognize without reporting an error."
- read: description plus `when_to_use` is cut at 1,536 characters in the skill listing, and the
  whole listing has a budget of 1% of the model's context window; when it overflows, the least
  used skills lose their descriptions first.
- read: after a conversation is compacted Claude Code re-attaches each invoked skill "keeping
  the first 5,000 tokens of each", with 25,000 tokens shared between all of them. The page's
  own advice: "put the most important instructions near the top of SKILL.md".
- read: when a rule "must hold every time", the page says to move it out of the skill and into
  a hook, because a hook runs "whether or not Claude is following the skill".
- read: `${CLAUDE_SKILL_DIR}`, `${CLAUDE_PLUGIN_ROOT}`, `${CLAUDE_PLUGIN_DATA}` and
  `${CLAUDE_SESSION_ID}` are substituted in a plugin skill's body. The plugin variables are
  not in the environment of commands Claude runs through the Bash tool.
- read: a plugin skill is invoked as plugin-name:skill-name; the bare name also works unless
  another command uses it.

Against the repository: the three skill bodies are 5,663, 10,640 and 12,193 characters on main, so all
fit the 5,000-token budget at four characters a token, with no guard keeping it so. Both
council skills print "Rules that never change" as their last section, the part compaction
drops first once a body grows past the budget. The runtime preflight locates the checkout by
walking up from SKILL.md, which works in every host; the plugin-root variable would be shorter
but only exists in Claude Code. A skill that used one of the fourteen keys was reported by our
validator as an "unknown key", which is wrong twice: the key is known, and the real problem is
that the skill stops being portable. Both fixed in S-91.

## 3. Claude Code plugin manifest, marketplace and validation

Sources: [plugin manifest reference](https://code.claude.com/docs/en/plugins-reference),
[marketplace reference](https://code.claude.com/docs/en/plugins/marketplace-reference).

- read: `name` is the only required manifest key. Recognised metadata now includes
  `displayName`, `homepage`, `repository`, `keywords`, `engines`, `dependencies`, `network`,
  `userConfig`, and five keys read only by Anthropic's plugin directory: `icon`,
  `documentationUrl`, `supportUrl`, `privacyPolicyUrl`, `termsOfServiceUrl`.
- read: an unrecognised top-level key "is stripped and the plugin loads". A typo is silent.
- read: standard layout now also has hooks, monitors, output styles, themes, workflows, a bin
  folder and MCP and LSP configuration beside skills and agents. A plugin with a bin folder is
  not installed by claude.ai or Cowork.
- read: "A CLAUDE.md at the plugin root isn't loaded as context, and claude plugin validate
  warns when it finds one."
- read: `claude plugin validate` is "the authoritative check"; `--strict` turns warnings into
  failures for CI.
- read: marketplace.json requires `name`, `owner`, `plugins`; top-level `description` is read
  and its absence is a warning. When an entry and the manifest both set a version the manifest
  wins and validation warns, which is the choice S-45 already made.
- ran: `claude plugin validate .` on main printed "Validation passed with warnings" with two
  warnings: ICON_MISSING ("Add a square PNG ... 512 to 2048 px on each side, under 2 MB") and
  the root CLAUDE.md. The same command lists what the plugin provides: three skills and six
  agents, each under the plugin's name.

Against the repository: `.claude-plugin/plugin.json` had no homepage, repository, keywords or
icon. Fixed in S-92, which removes the icon warning. The CLAUDE.md warning cannot be removed
while the plugin root is the repository root, because that file is the contributor rulebook;
`--strict` therefore still fails, and S-101 records the choice.

## 4. Versions and updates

Source: [plugin loading reference](https://code.claude.com/docs/en/plugins/loading).

- read: "a manifest that pins \"version\": \"1.0.0\" keeps every user on the cached copy until
  its author changes the string, however many commits they push. To let users track commits
  instead, leave version out of both the manifest and the entry."
- read: with no version field, a plugin at a relative path inside a Git-hosted marketplace
  takes the commit SHA of the installed directory as its version.
- read: auto-update is off by default for marketplaces other than Anthropic's own.

Against the repository: the manifest has said 0.2.0 since S-34 (2026-09-17). Thirty steps have
merged since (`git log cfde0ee..main`: S-38 to S-72, including the judge seam and the
code-writer-council) and the string never moved. Anyone who installed with the two README commands is still running the
September copy and `claude plugin update` tells them they are current. This is the largest gap
found and it is a release-policy choice, not a code fix: S-95.

## 5. Subagents

Source: [subagents](https://code.claude.com/docs/en/sub-agents).

- read: "plugin subagents don't support the hooks, mcpServers, or permissionMode frontmatter
  fields. These fields are ignored when loading agents from a plugin." `initialPrompt` is
  ignored too.
- read: a plugin's agent appears "under their scoped name, such as my-plugin:code-reviewer".
- read: new keys since the role files were written: `disallowedTools`, `maxTurns`, `effort`,
  `omitClaudeMd`, `isolation`, `memory`, `autoCompactWindow`. Unknown keys are ignored silently.
- read: "By default, a subagent can spawn subagents of its own, up to three layers below the
  main conversation"; an agent whose tools list omits Agent cannot.
- read: "In version 2.1.63, the Task tool was renamed to Agent."

Against the repository: all six role files list tools without Agent, so none can spawn. None
uses an ignored key. But `skills/research-council/references/council.md` told the Supervisor to
spawn "Generation" and never gave the type name an installed plugin registers,
research-council:generation; a bare name resolves only to a copy somebody placed in their own
agents folder. Fixed in S-93, with a guard that no role file ever leans on an ignored key.

## 6. Hooks

Source: [hooks reference](https://code.claude.com/docs/en/hooks) (first 100,000 characters of
a longer page).

- read: a plugin ships hooks in a hooks.json file under a hooks folder; a PreToolUse command
  hook gets session id, working directory, tool name and tool input on stdin, and blocks the
  call with exit code 2 or a JSON deny decision.
- read: plugin hooks "also run inside subagents", with the agent type in the input.
- read: the default timeout of a command hook is 600 seconds.
- not found in the part read: the tool name a PreToolUse matcher sees for a subagent spawn.

Against the repository: "run budget.py check before every subagent spawn" is prose in two
skills. The return-only channel already enforces it in `scripts/council.py`; the native path
does not. A hook could, but only with a per-session pointer to the active run, or an abandoned
run would block every later spawn in that workspace. Designed, not built: S-97.

## 7. Dynamic workflows and the bundled deep-research command

Source: [workflows](https://code.claude.com/docs/en/workflows).

- read: a workflow is a JavaScript file that "holds the loop, the branching, and the
  intermediate results itself"; `agent()` takes a JSON schema and retries a reply that fails it
  up to five times. A plugin ships them in a workflows folder and they run as
  plugin-name:workflow-name.
- read: limits are 16 concurrent agents by default, 1,000 agent calls a run, no user input
  mid-run, no clock and no randomness inside the script.
- read: Claude Code now bundles a deep-research command that "fans out web searches on a
  question across several angles, fetches and cross-checks the sources it finds, votes on each
  claim, and returns a cited report". A claim the verifiers could not check is listed "as
  unverified instead of counting it as refuted".
- read: runs over 25 agents or 1.5 million projected tokens get an advisory warning only.

Against the repository: the council's stage order is prose the Supervisor follows; a workflow
would make the order code, which is the direction every script here already takes. It would
also spawn agents outside `scripts/budget.py`, so it touches invariant 4: S-98, needs a
decision. Separately, every Claude Code user now has a built-in research command, so the
README has to say what this plugin adds over it (a frozen goal, user-set caps, competing
explanations, excerpt-level evidence records) and when the built-in is enough: S-99.

## 8. Plugin evals

Source: [plugin evals](https://code.claude.com/docs/en/plugin-evals).

- read: `claude plugin eval` (2.1.269 or later) runs each case three times with the plugin and
  three times without, and reports the difference: "If a case scores 1.0 both with and without
  the plugin, the plugin isn't what made it pass."
- read: a case is a folder with prompt.md and at least one grader file. Six grader types;
  regex, tool_used, tool_order and file_exists "cost nothing", llm and baseline call a judge.
  "There are no custom-code graders."
- read: "Every eval run and every judge grader is a real model call on your account."
- read: the page's own advice for a first suite is a `tool_used: Skill` grader, because the
  usual first finding is that the skill does not trigger on natural phrasing.
- ran: `claude plugin eval init --bare first-case` in a scratch plugin wrote the two template
  files and made no model call. `claude plugin eval --help` shows reports are published to
  claude.ai by default unless `--no-publish` is passed.

Against the repository: nothing measures whether the three skills trigger, or what the plugin
adds over no plugin. The unmerged S-84 branches build a separate harness for answer quality;
this is the host's own tool for the trigger question and the two do not overlap. Cases written
and format-checked in S-94; running them costs model usage and is S-96.

## 9. Devin

- unverified: Devin scans each cloned repository for SKILL.md under several folders and its
  current page recommends an agents-prefixed skills folder ahead of the devin-prefixed one this
  repository uses; the localized copies of the page list different sets of folders.
- unverified: Devin reads `name`, `description` and `allowed-tools`, and adds a `triggers`
  key whose value `["user"]` stops automatic invocation.

Source for both: search summary of
[the Devin skills page](https://docs.devin.ai/product-guides/skills), page not opened. Nothing
changes here until it is: S-100.

## 10. Research agents: how they are built and measured

- read: [open_deep_research](https://raw.githubusercontent.com/langchain-ai/open_deep_research/main/README.md)
  splits the work across four model roles (summarise search results, research, compress
  findings, write the report) and reports itself on Deep Research Bench, "100 PhD-level
  research tasks", scored by an LLM judge against expert reports: RACE 0.4344 for its
  submission at 207,005,549 tokens and $87.83. Its README gives cost beside every score.
- unverified: Deep Research Bench has a second component, FACT, that checks whether a cited
  source supports the claim ([repository listing](https://docsearch.algolia.com/mcp/docs/repo/ayanami0730/deep_research_bench)).
- unverified: DRACO found agents now do well on presentation and "continue to struggle with
  factual accuracy" ([arXiv 2602.11685](https://arxiv.org/abs/2602.11685)).
- unverified: citation hallucination between 11% and 57% across deployed systems, and deeper
  search lowering factual accuracy while citation metrics stay flat
  ([arXiv 2605.06635](https://arxiv.org/abs/2605.06635)).

What carries over, from the opened sources only: publish cost beside every quality number, and
compare against the host's own baseline. The bundled deep-research command (section 7) is that
baseline now, and it already votes on claims and labels the unchecked ones, which narrows what
this plugin can claim to add. S-96 makes it the third arm.

## Gaps, in the order they matter

| # | Gap | Evidence | Step |
|---|---|---|---|
| 1 | Installed users are pinned to the September copy | section 4 | S-95, open, owner decides |
| 2 | Nothing measures triggering or the plugin's contribution | section 8 | S-94 done; S-96 open, needs a spend go |
| 3 | The Supervisor is never told the scoped subagent type | section 5 | S-93 done |
| 4 | Manifest lacks listing fields and an icon | section 3 | S-92 done |
| 5 | No body-size guard; Claude Code keys reported as unknown | sections 1, 2 | S-91 done |
| 6 | Budget check before a native spawn is prose | section 6 | S-97, open |
| 7 | Stage order is prose; workflows exist | section 7 | S-98, open, needs a decision |
| 8 | README does not place the plugin beside the built-in command | section 7 | S-99, open |
| 9 | Devin's recommended folder may have moved | section 9 | S-100, open, source unread |
| 10 | Strict validation cannot pass at the repository root | section 3 | S-101, open, needs a decision |

## Not changed, and why

- The portable profile stays the default. The export and the Devin loaders must pass the
  reference validator, which rejects every Claude Code key.
- No `engines` field: the manifest reference says versions 2.0.15 to 2.1.75 reject a manifest
  that has it, and nothing here needs a minimum yet.
- No role file gains `maxTurns`, `effort` or `omitClaudeMd`. Each would change how a role runs
  and none has an observed failure behind it.
- The preflight keeps walking up from SKILL.md instead of using the plugin-root variable,
  because the same file is exported to hosts that do not substitute it.
