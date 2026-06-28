# JARVIS — Agent Creation System
## Full Context Engineering Document
### Every rule, every file, every decision — permanent reference

---

## Table of Contents

1. [System Philosophy](#1-system-philosophy)
2. [Folder Structure](#2-folder-structure)
3. [skill.md Contract](#3-skillmd-contract)
4. [Pipeline — Stage by Stage](#4-pipeline--stage-by-stage)
5. [Permission Gate System](#5-permission-gate-system)
6. [AST Security Scanner](#6-ast-security-scanner)
7. [BaseAgent Contract](#7-baseagent-contract)
8. [Agent Router](#8-agent-router)
9. [Subprocess Sandbox](#9-subprocess-sandbox)
10. [Versioning System](#10-versioning-system)
11. [Self-Improver](#11-self-improver)
12. [Drift Detector](#12-drift-detector)
13. [Orchestrator Wiring](#13-orchestrator-wiring)
14. [Tools Registry](#14-tools-registry)
15. [Internet & System Tools](#15-internet--system-tools)
16. [UI — Skill Upload Button](#16-ui--skill-upload-button)
17. [Inbox Watcher](#17-inbox-watcher)
18. [Error Handling Matrix](#18-error-handling-matrix)
19. [Full Data Flow — Numbered](#19-full-data-flow--numbered)
20. [Env Variables & Config](#20-env-variables--config)

---

## 1. System Philosophy

Every rule in this document exists because of a specific failure mode.
Read the reason alongside the rule — the reason is the rule.

### Core Laws (never override these)

**Law 1 — Nothing touches the filesystem without a gate.**
Every `create_file`, `modify_file`, `delete_file`, `install_package` call
must pass through `PermissionGate.request()` before executing.
No exceptions. No shortcuts for "obviously safe" changes.

**Law 2 — Timeout is always DENY.**
When a PermissionGate request times out because you didn't respond,
the answer is NO. Never YES. Never maybe. Silence = denial.
Reason: you could be sleeping, in a meeting, or the TTS could have
failed silently. Assuming approval on silence would eventually cause
an unsupervised write you never saw.

**Law 3 — The LLM writes code but never runs it.**
CodeWriter produces a string. That string goes through AST scanner,
then Validator, then PermissionGate, then disk write, then import test.
The LLM output never executes in the main process directly.
Reason: LLMs hallucinate. A plausible-looking `os.system("rm -rf ~")`
passes syntax check but destroys your home directory.

**Law 4 — Generated agents run in subprocesses.**
No generated agent class runs `import`-ed into the JARVIS main process.
All agents communicate via IPC pipes.
Reason: a buggy agent can block the asyncio event loop, eat RAM,
or access `self.memory` / `self.fsm` of other agents directly.
Subprocess isolation means one bad agent can't kill JARVIS.

**Law 5 — Self-improver has a hard attempt ceiling.**
Three failures on the same error hash → quarantine.
No fourth attempt. No override.
Reason: if patch 1 and patch 2 both failed, patch 3 will too.
Continuing wastes time and risks making the agent worse.

**Law 6 — skill.md intent is the ground truth.**
The drift detector re-reads the original skill.md weekly and
compares it against what the agent currently does.
If the agent has drifted (via self-improvement) away from your
original intent, you are notified and asked to confirm the drift
or revert to a version that matches the spec.

**Law 7 — Four paths are permanently blocked.**
`.env`, `.ssh/`, git history, `permissions/` itself.
No tier, no gate, no override. Hard-coded blacklist.
Reason: these are the paths where a compromise becomes catastrophic.

---

## 2. Folder Structure

```
jarvis/
│
├── main.py                        ← orchestrator entry point
│
├── core/
│   ├── state_machine.py           ← FSM (existing)
│   └── context_assembler.py       ← prompt builder (existing)
│
├── agents/
│   ├── core/
│   │   ├── base_agent.py          ← abstract base all agents inherit
│   │   ├── skill_parser.py        ← markdown → SkillSpec
│   │   ├── architect.py           ← SkillSpec → AgentBlueprint
│   │   ├── code_writer.py         ← AgentBlueprint → raw Python string
│   │   ├── ast_scanner.py         ← security: import whitelist + call blacklist
│   │   ├── validator.py           ← py_compile + sandbox import test
│   │   ├── integrator.py          ← patches orchestrator.py safely
│   │   └── agent_factory.py       ← orchestrates the full pipeline
│   │
│   ├── router.py                  ← confidence-based dispatcher
│   ├── sandbox.py                 ← subprocess runner + IPC
│   ├── self_improver.py           ← error watcher + patch proposer
│   ├── drift_detector.py          ← weekly intent alignment check
│   ├── llm.py                     ← (existing, unchanged)
│   └── research_agent.py          ← (existing, unchanged)
│
├── skills/
│   ├── skill_spec.py              ← SkillSpec + Trigger dataclasses
│   ├── schema_validator.py        ← deterministic markdown validation
│   │
│   ├── inbox/                     ← you drop skill.md files here
│   │   └── .gitkeep
│   ├── active/                    ← generated agent .py files (live)
│   │   └── .gitkeep
│   ├── versions/                  ← versioned copies of every agent
│   │   └── .gitkeep
│   └── archive/
│       ├── retired/               ← manually retired agents
│       └── broken/                ← quarantined after 3 failed patches
│
├── permissions/
│   ├── gate.py                    ← PermissionGate class
│   └── pending/                   ← serialised Proposal objects (json)
│       └── .gitkeep
│
├── tools/
│   ├── registry.py                ← tool registry + dispatcher
│   ├── web.py                     ← web_search, fetch_url
│   ├── shell.py                   ← run_shell (gated), open_app
│   ├── files.py                   ← read_file, write_file (gated)
│   └── timer.py                   ← set_timer, cancel_timer
│
├── sensors/
│   ├── audio.py                   ← (existing)
│   ├── vision.py                  ← (existing)
│   ├── ide_monitor.py             ← (existing)
│   └── inbox_watcher.py           ← NEW: watches skills/inbox/
│
├── memory/
│   └── store.py                   ← (existing)
│
├── engine/
│   ├── alive_engine.py            ← (existing)
│   └── conversation.py            ← (existing, extended for gate approvals)
│
└── ui/
    ├── visualizer.py              ← (existing)
    └── skill_upload.py            ← NEW: upload button + status panel
```

### Naming Conventions

| Thing | Convention | Example |
|---|---|---|
| Skill name | Title Case in header | `# Skill: Weather Monitor` |
| Class name | PascalCase + Agent | `WeatherMonitorAgent` |
| File name | snake_case + _agent.py | `weather_monitor_agent.py` |
| Variable name | snake_case + _agent | `weather_monitor_agent` |
| Version file | name_vN.py | `weather_monitor_agent_v1.py` |

---

## 3. skill.md Contract

This is the format you write. Every field is documented below.
Deviate from the format → SchemaValidator rejects it before any LLM runs.

### Full Template

```markdown
# Skill: <Name Here>

## Intent
<One to three sentences. What should this agent do and why.
Be specific. "Monitor weather" is bad. 
"Check weather for Coimbatore at 8AM daily and warn me if rain 
probability exceeds 60% before I leave the house" is good.>

## Triggers
- Voice: <phrase or pattern that activates this agent>
- Voice: <additional phrase — you can have multiple>
- Scheduled: <08:00 daily | every 30 minutes | on startup>
- Proactive: <condition that causes unprompted activation>
- On-error: <another agent name — activates when that agent fails>
- File-change: <path to watch>

## Tools Needed
- web_search
- speak
- run_shell
- read_file
- write_file
- add_task
- set_timer
- open_app

## Personality
<How should this agent speak. Max 2 sentences.
"Casual. One sentence max unless asked for more."
This rule is enforced in every speak() call during code generation.>

## Self-Improve
Yes
(or No — if No, self-improver will never touch this agent)

## Notes
<Optional. Anything the architect should know. Dependencies, edge cases,
rate limits on APIs, etc.>
```

### Field Rules

**`## Intent`** — Required. Plain English. Gets passed to Architect as
the source of truth for what the agent should do. Drift detector
compares running agent behaviour against this field weekly.

**`## Triggers`** — Required. At least one trigger.
Valid trigger types: `Voice`, `Scheduled`, `Proactive`, `On-error`, `File-change`.
Unknown type → SchemaValidator rejects with a clear error message.

**`## Tools Needed`** — Required. List only tools the agent actually needs.
Unused tools in the list add attack surface for no reason.
Valid tools: `web_search`, `speak`, `run_shell`, `read_file`,
`write_file`, `add_task`, `set_timer`, `open_app`.
Unknown tool → SchemaValidator rejects.

**`## Personality`** — Optional. Defaults to "Concise and direct."
CodeWriter enforces this as a comment inside every `self.speak()` call
so the LLM generating future self-improvement patches can read it.

**`## Self-Improve`** — Optional. Defaults to `No`.
`Yes` → SelfImprover monitors this agent.
`No` → SelfImprover will never generate patches for it.
Use `No` for agents doing sensitive things (file writes, shell commands)
where you always want manual review of changes.

---

## 4. Pipeline — Stage by Stage

### Stage 0 — Inbox Detection

File: `jarvis/sensors/inbox_watcher.py`

- Uses `watchdog` library to monitor `jarvis/skills/inbox/`
- On new `.md` file: compute sha256 of file contents
- Check sha256 against `~/.jarvis/inbox_seen.json` (dedup store)
- If already seen: skip silently (handles duplicate drops)
- If new: speak "Sir, new skill file detected: {filename}. Say 'build it' to start."
- **Do nothing else.** Watcher only notifies. You must explicitly say "build it."
- On your "build it" confirmation: call `AgentFactory.run(filepath)`

### Stage 1 — Schema Validation

File: `jarvis/skills/schema_validator.py`

- Runs deterministically. No LLM. No network. Fast.
- Checks: required sections present, tools are in VALID_TOOLS,
  triggers are in VALID_TRIGGER_TYPES, name header exists
- On failure: speaks all errors clearly, does NOT proceed
- On success: returns populated `SkillSpec` dataclass
- Duration: < 50ms

### Stage 2 — Skill Parsing

File: `jarvis/agents/core/skill_parser.py`

- Receives validated `SkillSpec` from Stage 1
- Only calls LLM if intent text is ambiguous (< 6 words, or
  unresolved pronouns like "it", "this" without clear referent)
- LLM call: max 80 tokens, single sentence rewrite only
- Returns fully populated `SkillSpec` with clean intent string

### Stage 3 — Architecture Design

File: `jarvis/agents/core/architect.py`

- No LLM call. Pure logic.
- Derives class name, file name, variable name from skill name
- Scans triggers: sets `needs_scheduler`, `needs_proactive` flags
- Builds `voice_patterns` list for `can_handle()` regex matching
- Resolves required imports from tools list
- Builds exact `orchestrator_additions` lines (3-4 lines max)
- Builds `outline` string — human-readable plan shown to you
- Speaks the outline: "Sir, here is my plan: ..."
- Returns `AgentBlueprint`

### Stage 4 — Permission Gate (Plan Approval)

This is the first gate. Tier 2.

Proposal content:
```
agent:   "AgentFactory"
action:  "create_agent"
target:  "jarvis/agents/active/weather_monitor_agent.py"
diff:    <the outline string from Architect>
reason:  "You approved building WeatherMonitorAgent from weather_monitor.skill.md"
tier:    T2_VOICE
```

If you say no or 60s passes: pipeline stops. Nothing written.

### Stage 5 — Code Generation

File: `jarvis/agents/core/code_writer.py`

- Sends `AgentBlueprint` to LLM with strict system prompt
- System prompt: "output ONLY raw Python, no markdown, inherit BaseAgent,
  implement handle() and can_handle(), NEVER use os.system/eval/exec/subprocess/open(write)"
- Receives raw Python string
- Does NOT write to disk yet
- On attempt 2 or 3: includes previous attempt's AST scanner errors
  in the prompt so LLM can self-correct
- Max 3 attempts total, then pipeline fails with explanation to you

### Stage 6 — AST Security Scan

File: `jarvis/agents/core/ast_scanner.py`

Runs on the raw Python string from CodeWriter. Checks:

1. **Syntax**: `ast.parse()` — if this fails, back to Stage 5
2. **Import whitelist**: every `import` and `from X import` must be
   in the approved list. Unknown import → back to Stage 5 with error
3. **Call blacklist**: walks AST for these names:
   `os.system`, `subprocess.run`, `subprocess.Popen`, `subprocess.call`,
   `eval`, `exec`, `__import__`, `compile`, `open` (write modes only),
   `shutil.rmtree`, `os.remove`, `os.unlink`, `socket.connect`
4. **BaseAgent inheritance**: checks the class definition inherits BaseAgent
5. **Required methods**: both `handle` and `can_handle` must be defined
6. **Attribute presence**: `name`, `version`, `description`, `skill_hash`
   must be set as class attributes

Any failure → returns to Stage 5 with exact error. After 3 fails → abort.

### Stage 7 — Permission Gate (File Write)

Tier 2.

Proposal content:
```
agent:   "CodeWriter"
action:  "create_file"
target:  "jarvis/agents/active/weather_monitor_agent.py"
diff:    <first 40 lines of generated code>
reason:  "Creating WeatherMonitorAgent from approved plan"
tier:    T2_VOICE
```

### Stage 8 — Validation

File: `jarvis/agents/core/validator.py`

After you approve the write, file is written to a temp path first.

Steps:
1. `py_compile.compile(tmp_path)` — bytecode compilation check
2. Attempt `importlib.import_module` from tmp location in isolated
   subprocess — catches runtime import errors (missing deps etc.)
3. Instantiate class with mock dependencies in subprocess — catches
   `__init__` errors
4. All 3 pass: file moves to `jarvis/agents/active/`
   and a copy saved to `jarvis/skills/versions/name_v1.py`
5. Any failure: file deleted from temp, pipeline reports error to you,
   loops back to Stage 5 (attempt counter increments)

### Stage 9 — Permission Gate (Orchestrator Edit)

Tier 3 — modifying a core file.

Proposal content:
```
agent:   "Integrator"
action:  "modify_file"
target:  "jarvis/main.py"
diff:    <exact 3-4 lines being added, shown as unified diff>
reason:  "Wiring WeatherMonitorAgent into orchestrator and router"
tier:    T3_CONFIRM
```

This requires voice yes AND spoken "confirm" word.

### Stage 10 — Integration

File: `jarvis/agents/core/integrator.py`

Steps:
1. `git add -A && git commit -m "pre-patch: before WeatherMonitorAgent integration"`
   — creates rollback point
2. Read current `main.py`
3. Find injection markers (comments in orchestrator that mark safe insertion points)
4. Insert the 3-4 lines from `AgentBlueprint.orchestrator_additions`
5. Write to temp file, validate syntax
6. Dry-run: start a subprocess of `python -m jarvis.main --validate-only`
   — checks imports load without error
7. If dry-run passes: replace `main.py`, speak "WeatherMonitorAgent is live, Sir."
8. If dry-run fails: `git checkout main.py`, speak error, abort

### Stage 11 — Agent Goes Live

- Agent process starts in sandbox (see Section 9)
- Router registers the agent
- Scheduler registers if needed
- SelfImprover begins monitoring if `self_improve: Yes`
- Drift detector logs baseline from skill.md intent

---

## 5. Permission Gate System

File: `jarvis/permissions/gate.py`

### Four Tiers

```
TIER 1 — T1_AUTO
  When:    cosmetic changes only (log line, comment, docstring update)
  Action:  auto-approved, logged at INFO level
  Timeout: none

TIER 2 — T2_VOICE  
  When:    creating new files, adding imports, new agent registration
  Action:  JARVIS speaks the proposal, waits for your "yes" or "no"
  Timeout: 60 seconds → automatic DENY
  
TIER 3 — T3_CONFIRM
  When:    modifying orchestrator/main.py, installing packages,
           deleting files, any change to core/ or engine/
  Action:  JARVIS speaks proposal, waits for "yes", then asks for
           spoken word "confirm" as second factor
  Timeout: 120 seconds → automatic DENY

TIER 4 — T4_BLOCKED
  When:    target path matches blocklist (see below)
  Action:  HARD BLOCK. No speak, no ask. Log at CRITICAL. Return False.
  Override: NONE. Cannot be unlocked at runtime.
```

### Permanently Blocked Paths

```python
BLOCKED_PATHS = {
    ".env",
    ".env.local",
    ".env.production",
    ".ssh/",
    "id_rsa",
    "id_ed25519",
    "authorized_keys",
    ".git/",
    "permissions/gate.py",      # gate cannot modify itself
    "permissions/pending/",
    "pyproject.toml",
    "setup.py",
    "~/.jarvis/env.sh",
}
```

### Proposal Serialisation

Every proposal is saved to `permissions/pending/{id}.json` when created
and deleted when resolved (approved or denied).

On JARVIS restart: any pending proposals are read from disk, spoken to you,
and you must re-approve or deny them. They don't auto-expire on restart.

### Approval Listener

`ConversationEngine` is extended with:

```python
self._pending_approvals: dict[str, asyncio.Future] = {}

async def resolve_approval(self, proposal_id: str, approved: bool):
    if proposal_id in self._pending_approvals:
        self._pending_approvals[proposal_id].set_result(approved)

async def listen_for_approval(self, proposal_id: str, timeout: int) -> bool:
    future = asyncio.get_event_loop().create_future()
    self._pending_approvals[proposal_id] = future
    try:
        return await asyncio.wait_for(future, timeout=timeout)
    except asyncio.TimeoutError:
        return False   # DENY on timeout
    finally:
        self._pending_approvals.pop(proposal_id, None)
```

When intent detection sees "yes" / "no" / "confirm" and a proposal
is pending: it calls `resolve_approval()` instead of routing to LLM.

---

## 6. AST Security Scanner

File: `jarvis/agents/core/ast_scanner.py`

### Import Whitelist

Only these top-level modules are allowed in generated agent code:

```python
IMPORT_WHITELIST = {
    # Standard library — safe subset
    "asyncio", "logging", "re", "json", "time", "datetime",
    "dataclasses", "typing", "pathlib", "hashlib", "math",
    "collections", "itertools", "functools", "enum", "abc",

    # JARVIS internal — always allowed
    "jarvis.agents.core.base_agent",
    "jarvis.skills.skill_spec",
    "jarvis.tools.web",
    "jarvis.tools.shell",
    "jarvis.tools.files",
    "jarvis.tools.timer",

    # Third-party safe subset
    "httpx",          # read-only network requests (shell tool handles writes)
    "bs4",
}
```

### Call Blacklist

AST walker checks for these as `ast.Call` nodes:

```python
CALL_BLACKLIST = {
    # Shell execution
    "os.system", "os.popen", "os.execv", "os.execve",
    "subprocess.run", "subprocess.Popen", "subprocess.call",
    "subprocess.check_output", "subprocess.check_call",

    # Dynamic code execution
    "eval", "exec", "compile", "__import__",
    "importlib.import_module",   # agents must not import new things at runtime

    # Filesystem writes (must go through tools/files.py → gate)
    "open",                      # flagged only when mode is 'w', 'a', 'x', 'wb'
    "shutil.rmtree", "shutil.move", "shutil.copy",
    "os.remove", "os.unlink", "os.rmdir", "os.rename",
    "pathlib.Path.unlink", "pathlib.Path.rmdir",
    "pathlib.Path.rename", "pathlib.Path.write_text",
    "pathlib.Path.write_bytes",

    # Network (must go through tools/web.py)
    "socket.socket", "socket.connect",
    "urllib.request.urlopen", "urllib.request.urlretrieve",
}
```

### Scan Result

```python
@dataclass
class ScanResult:
    ok: bool
    errors: list[str]      # human-readable, passed back to CodeWriter on retry
    warnings: list[str]    # logged but don't block (e.g. unused import)
```

---

## 7. BaseAgent Contract

File: `jarvis/agents/core/base_agent.py`

Every generated agent must satisfy this interface exactly.
AST scanner checks this structurally before the file reaches disk.

### Required Class Attributes

```python
class MyAgent(BaseAgent):
    name: str = "my_agent"           # snake_case, unique across all agents
    version: str = "1.0"             # major.minor, bumped by self-improver
    description: str = "..."         # one sentence, used by router for disambiguation
    skill_hash: str = "abc123"       # sha256[:16] of original skill.md
```

### Required Methods

```python
async def handle(self, trigger: str, context: dict) -> AgentResult:
    """
    trigger: the raw string that activated this agent
    context: {
        "screen": ScreenContext,
        "memory_summary": str,
        "fsm_state": str,
        "active_file": str,
        "active_url": str,
    }
    Returns AgentResult with success, output, optional speak, optional follow_up
    """

def can_handle(self, trigger: str, context: dict) -> float:
    """
    Must be synchronous. Called on EVERY utterance by the router.
    Return 0.0 if definitely can't handle.
    Return 1.0 if perfectly matches.
    Router threshold: 0.7 — below this, never wins.
    """
```

### AgentResult

```python
@dataclass
class AgentResult:
    success: bool
    output: str                       # raw output (stored to memory)
    speak: Optional[str] = None       # TTS text (None = don't speak)
    follow_up: Optional[str] = None   # next tool/trigger to chain
    metadata: dict = field(default_factory=dict)
```

### Constructor Signature

```python
def __init__(self, memory, fsm, gate, speak_fn):
```

All four arguments are injected by AgentFactory. Generated agents must
accept exactly these four and call `super().__init__(memory, fsm, gate, speak_fn)`.

### Error Handling

Generated agents must NOT catch `Exception` broadly.
Catch specific exceptions and let unknowns bubble up to the sandbox runner.
The sandbox runner calls `agent.on_error(exception, context)` which
increments the failure counter watched by SelfImprover.

---

## 8. Agent Router

File: `jarvis/agents/router.py`

### How Routing Works

1. User utterance arrives at `ConversationEngine`
2. Before intent detection, router is asked first
3. Router calls `can_handle(trigger, context)` on every registered agent
4. Results sorted descending by score
5. Decision:

```
Highest score >= 0.7, clear winner (next score < 0.65):
    → dispatch to that agent

Tie (top two scores within 0.05 of each other):
    → speak "Sir, both WeatherAgent and ResearchAgent could handle this.
      Which do you want?"
    → wait for your clarification
    → route to named agent

All scores < 0.7:
    → no registered agent handles this
    → fall through to LLM casual handler

Score = 0.0 from all agents:
    → immediate fallthrough, no ask
```

### Conflict Prevention

Only one agent can hold the "speaking" lock at a time.
Router acquires this lock before dispatching.
If a research agent callback tries to speak while WeatherAgent is speaking:
it queues, waits for lock release, then speaks.
No audio overlap ever.

### Registration

```python
router.register(agent_instance)      # add to routing pool
router.deregister(agent_name)        # remove by name (used during quarantine)
router.list_agents()                 # returns list of (name, version, status)
```

---

## 9. Subprocess Sandbox

File: `jarvis/agents/sandbox.py`

### Architecture

```
JARVIS main process
    │
    │  asyncio.subprocess (stdin/stdout IPC)
    │  JSON-encoded messages
    │
    ▼
Agent subprocess (one per agent)
    └── runs agent.handle() in isolation
```

### Message Protocol

Main → Subprocess (trigger message):
```json
{
  "type": "trigger",
  "trigger": "what's the weather",
  "context": { "screen": {...}, "memory_summary": "...", ... }
}
```

Subprocess → Main (result message):
```json
{
  "type": "result",
  "success": true,
  "output": "...",
  "speak": "Rain expected at 3PM, Sir.",
  "follow_up": null
}
```

Subprocess → Main (error message):
```json
{
  "type": "error",
  "exception": "httpx.ConnectTimeout",
  "traceback": "...",
  "attempt": 1
}
```

### Resource Limits

Applied via `resource` module before agent subprocess starts:

```python
resource.setrlimit(resource.RLIMIT_AS,  (512 * 1024 * 1024, -1))  # 512MB RAM
resource.setrlimit(resource.RLIMIT_CPU, (10, 10))                  # 10s CPU
```

### Timeout

Each `handle()` call has a 30-second wall-clock timeout.
If exceeded: subprocess killed, error reported to SelfImprover.

### Health Check

Sandbox runner pings each agent subprocess every 60 seconds.
No pong in 5 seconds → subprocess considered dead → restarted.
Three consecutive restarts within 10 minutes → agent quarantined.

---

## 10. Versioning System

File: managed by `integrator.py` and `self_improver.py`

### Version Store

```
jarvis/skills/versions/
├── weather_monitor_agent_v1.py    ← original generated file
├── weather_monitor_agent_v2.py    ← after first self-improve patch
└── weather_monitor_agent_v3.py    ← after second patch
```

`jarvis/agents/active/weather_monitor_agent.py` is always a symlink
pointing to the latest version in `versions/`.

### Version Metadata

Each version file has a header comment block:

```python
# JARVIS Agent Version Header
# agent:        WeatherMonitorAgent
# version:      2
# created:      2025-06-21T08:30:00
# parent:       weather_monitor_agent_v1.py
# change:       self-improver patch — handle API format change
# patch_reason: httpx.JSONDecodeError on line 47, 3 occurrences
# approved_by:  user voice (2025-06-21T08:29:45)
# skill_hash:   abc123def456
```

### Rollback Command

You say: "JARVIS, roll back WeatherAgent"
Router detects "roll back" + agent name intent.
Conversation engine:
1. Lists available versions and speaks them
2. Asks which version or "previous"
3. On your confirmation: repoints symlink, restarts subprocess
4. Speaks: "WeatherAgent rolled back to v1, Sir."

No LLM involved in rollback. Pure file operation through PermissionGate (T2).

---

## 11. Self-Improver

File: `jarvis/agents/self_improver.py`

### Activation Conditions

Only activates if:
- `skill_spec.self_improve == True` for this agent
- Same error hash seen 3+ times within 24 hours

### Error Hash

```python
def _hash_error(error: Exception, traceback_str: str) -> str:
    # Normalize: strip line numbers, memory addresses, timestamps
    normalized = re.sub(r"line \d+", "line X", traceback_str)
    normalized = re.sub(r"0x[0-9a-f]+", "0xADDR", normalized)
    normalized = re.sub(r"\d{4}-\d{2}-\d{2}", "DATE", normalized)
    return hashlib.md5(normalized[:300].encode()).hexdigest()[:12]
```

Two errors are the "same" if their normalized hash matches.
Different line numbers of the same root cause produce the same hash.

### Patch Generation

When 3 failures confirmed:

1. Read current agent file (from `agents/active/` — latest version)
2. Read original `skill.md` (stored in `skills/` alongside the agent)
3. Collect last 3 error tracebacks
4. LLM call with:
   ```
   System: "You are a Python bug fixer. Output ONLY the fixed Python file.
            No explanation. No markdown. Must maintain BaseAgent interface.
            Must not introduce new imports beyond the whitelist."
   User:   "Agent file:\n{current_code}\n\nOriginal intent:\n{intent}\n\n
            Errors:\n{error_1}\n{error_2}\n{error_3}"
   ```
5. Result goes through full AST scanner
6. Result goes through full Validator
7. Proposal to PermissionGate (T2 — new file version)
8. If approved: new version written, symlink updated, agent restarted

### Attempt Tracking

```python
@dataclass
class ImprovementAttempt:
    agent_name: str
    error_hash: str
    attempt_number: int        # 1, 2, or 3
    patch_approved: bool
    outcome: str               # "fixed" | "still_failing" | "worse"
    timestamp: float
```

Stored in `~/.jarvis/improvement_log.json`

### Hard Ceiling

```python
MAX_ATTEMPTS_PER_ERROR = 3

if attempt_number >= MAX_ATTEMPTS_PER_ERROR:
    await self._quarantine(agent_name, error_hash)
    return
```

### Quarantine

1. Deregister from router
2. Kill subprocess
3. Move `agents/active/agent_name.py` symlink to `skills/archive/broken/`
4. Speak: "Sir, WeatherAgent failed 3 patch attempts on the same error.
   I've quarantined it. Manual review needed. Say 'show me the error'
   to hear the traceback."
5. Log at CRITICAL

---

## 12. Drift Detector

File: `jarvis/agents/drift_detector.py`

### Schedule

Runs every 7 days for each active agent with `self_improve: Yes`.
Also runs manually: "JARVIS, check if WeatherAgent has drifted."

### Detection Method

1. Read original `skill.md` intent section
2. Read current agent's `handle()` method source code
3. LLM call:
   ```
   System: "You are an intent alignment checker. Reply with one word:
            ALIGNED or DRIFTED. Then one sentence explanation."
   User:   "Original intent:\n{intent}\n\nCurrent handle() code:\n{code}"
   ```
4. If DRIFTED: speak the explanation, ask permission to realign
5. Realignment: run CodeWriter again from original blueprint,
   propose as new version through full pipeline

### Drift vs Improvement

Drift = agent does something inconsistent with original intent.
Improvement = agent does original intent better.

Detector asks LLM to distinguish:
- "Agent now handles rain AND snow" → improvement (still about weather)
- "Agent now also adds calendar events" → drift (outside original intent)

On ambiguous cases: ask you to decide.

---

## 13. Orchestrator Wiring

File: `jarvis/main.py`

### Injection Markers

Orchestrator has comment markers that Integrator uses as insertion points.
These are permanent, never removed:

```python
class JarvisOrchestrator:
    def __init__(self):
        # ... existing init ...

        # ── AGENT INJECTION POINT: IMPORTS ──────────────────────────────────
        # Integrator adds: from jarvis.agents.active.X import Y
        # ────────────────────────────────────────────────────────────────────

        self.permission_gate = PermissionGate(
            speak_fn=speak_text,
            approval_listener_fn=self.conversation.listen_for_approval,
        )
        self.router = AgentRouter()
        self.scheduler = AgentScheduler()

        # ── AGENT INJECTION POINT: REGISTRATION ─────────────────────────────
        # Integrator adds: self.X = XAgent(memory=..., fsm=..., gate=..., speak_fn=...)
        # Integrator adds: self.router.register(self.X)
        # ────────────────────────────────────────────────────────────────────
```

Integrator does regex search for `AGENT INJECTION POINT: IMPORTS` and
`AGENT INJECTION POINT: REGISTRATION`, inserts below the comment line.
Never modifies any other line of the file.

### Rollback Safety

Before every orchestrator edit:
```bash
git add jarvis/main.py
git commit -m "pre-patch: before {AgentName} integration"
```

On dry-run failure:
```bash
git checkout HEAD -- jarvis/main.py
```

On successful integration:
```bash
git add jarvis/main.py
git commit -m "integrate: {AgentName} v1 wired into orchestrator"
```

---

## 14. Tools Registry

File: `jarvis/tools/registry.py`

All tools that generated agents can call are registered here.
Agents never call external APIs directly — they call tool functions
which handle rate limiting, error handling, and permission checking.

### Tool Interface

Every tool function signature:
```python
async def tool_name(
    param: type,
    ...,
    agent_name: str,     # injected by registry for audit logging
) -> ToolResult
```

```python
@dataclass
class ToolResult:
    ok: bool
    data: Any
    error: Optional[str] = None
    cost_ms: int = 0      # execution time, logged for performance monitoring
```

### Tool: `web_search`

```python
# jarvis/tools/web.py

async def web_search(query: str, max_results: int = 3, agent_name: str = "") -> ToolResult:
    # DuckDuckGo HTML endpoint — no API key
    # max_results capped at 5 regardless of argument
    # Returns ToolResult(ok=True, data=["snippet1", "snippet2", ...])
    # Rate limit: 1 request/2 seconds per agent
    # On failure: ToolResult(ok=False, error="...")
```

### Tool: `fetch_url`

```python
async def fetch_url(url: str, max_chars: int = 1000, agent_name: str = "") -> ToolResult:
    # httpx GET, strip HTML to text
    # max_chars hard cap: 2000 regardless of argument
    # Blocked domains: none (agents can fetch any public URL)
    # On timeout (10s): ToolResult(ok=False, error="timeout")
```

### Tool: `run_shell`

```python
# jarvis/tools/shell.py

async def run_shell(command: str, reason: str, agent_name: str = "") -> ToolResult:
    # ALWAYS goes through PermissionGate T2 before executing
    # command must be in SHELL_COMMAND_WHITELIST or gate auto-denies
    # SHELL_COMMAND_WHITELIST: {"git status", "git log", "ls", "cat", "echo",
    #     "pwd", "date", "python --version", "node --version", "uv run ..."}
    # Blocked patterns: rm, rmdir, dd, mkfs, chmod 777, curl | sh, wget | sh
    # Timeout: 10 seconds
    # Returns stdout (max 500 chars) + returncode
```

### Tool: `read_file`

```python
async def read_file(path: str, agent_name: str = "") -> ToolResult:
    # Reads file, returns content (max 2000 chars)
    # Blocked paths: same as PermissionGate.BLOCKED_PATHS
    # No PermissionGate required for read — reading is safe
    # Relative paths resolved from JARVIS_ROOT
```

### Tool: `write_file`

```python
async def write_file(path: str, content: str, reason: str, agent_name: str = "") -> ToolResult:
    # ALWAYS goes through PermissionGate T2 before writing
    # Blocked paths: same as PermissionGate.BLOCKED_PATHS
    # Creates parent directories if needed
    # Backs up existing file to ~/.jarvis/backups/ before overwriting
```

### Tool: `speak`

Not a function — `self.speak(text)` is injected into every agent.
Maps directly to `speak_text()` in audio.py.
Goes through speaking lock (only one agent speaks at a time).

### Tool: `set_timer`

```python
async def set_timer(seconds: int, label: str, callback_trigger: str, agent_name: str = "") -> ToolResult:
    # Schedules a future trigger via AgentScheduler
    # callback_trigger: string passed to router when timer fires
    # Max timer: 86400 seconds (24 hours)
    # Returns timer_id for cancellation
```

---

## 15. Internet & System Tools

### Internet Access

Agents access the internet exclusively through `tools/web.py`.

`web_search` → DuckDuckGo HTML scrape (no key needed)
`fetch_url` → httpx GET with text extraction

No agent can open raw sockets. AST scanner blocks `socket.socket`.
No agent can run `curl` or `wget`. `run_shell` whitelist blocks these.

### System Access

Agents access the system exclusively through `tools/shell.py`.

Shell commands must be in the whitelist.
Any command outside the whitelist → gate auto-denies without asking you.
Reason: you shouldn't have to approve "ls" every time, but you should
never have an agent run something unexpected without you seeing it.

### Package Installation

No generated agent can install packages.
`pip install` and `uv pip install` are not in the shell whitelist.
Any package needed by an agent must be listed in `## Notes` section of skill.md.
AgentFactory checks deps before code generation and speaks:
"Sir, this skill needs httpx. It's already installed." or
"Sir, this skill needs aiohttp. That's not installed. Shall I install it?"
→ PermissionGate T3 for package installs.

---

## 16. UI — Skill Upload Button

File: `jarvis/ui/skill_upload.py`

### Implementation

PyQt6 widget rendered in the JARVIS visualizer window.
One button: "Upload Skill"
File picker opens on click, filtered to `*.md` files only.
Selected file is copied to `jarvis/skills/inbox/` on confirm.
Status panel below the button shows pipeline progress in real time.

### Status Panel States

```
● Waiting          — no skill file loaded
● Validating       — schema check running
✗ Validation failed — errors shown below
● Parsing intent   — LLM cleaning up intent
● Designing        — architect building blueprint
⏳ Awaiting approval — gate waiting for your voice
● Writing code     — LLM generating Python
● Scanning         — AST security check
● Validating code  — py_compile + import test
⏳ Awaiting approval — gate waiting for file write confirm
● Integrating      — orchestrator being patched
✓ Live             — agent running
✗ Quarantined      — see error below
```

### Voice-Only Flow

If you prefer not to use the UI button, say:
"JARVIS, build a skill" or "JARVIS, I have a new skill for you"

JARVIS speaks: "Sir, what should I call this skill and what should it do?"
You describe it conversationally.
JARVIS generates the skill.md content, reads it back to you for approval,
then runs the exact same pipeline from Stage 1 onward.
The markdown is saved to `skills/inbox/` with a generated filename
so the version history is preserved.

---

## 17. Inbox Watcher

File: `jarvis/sensors/inbox_watcher.py`

### Dedup Store

`~/.jarvis/inbox_seen.json` — a dict of `{sha256_hash: filepath}`
Persists across JARVIS restarts.
On startup: watched files are re-checked but only new hashes trigger notification.

### Watched Events

`watchdog` `FileCreatedEvent` and `FileMovedEvent` on `jarvis/skills/inbox/`
`FileModifiedEvent` is also watched: if you modify an existing skill.md
and drop it again, the new hash triggers a fresh build prompt.

### What the Watcher Does NOT Do

- It does NOT auto-start the pipeline
- It does NOT read or parse the file
- It does NOT call any LLM
- It only speaks a notification and records the filepath for when you say "build it"

"Build it" in `ConversationEngine` resolves to the most recently notified
skill file. If multiple files are pending: JARVIS lists them and asks which one.

---

## 18. Error Handling Matrix

| Stage | Failure | Recovery | Max Retries |
|---|---|---|---|
| Schema Validation | Bad format | Speak errors, stop | 0 (fix and re-drop) |
| Skill Parser | LLM ambiguity | Speak clarification question | 1 |
| Architect | Logic error | Log + speak, abort | 0 |
| Permission Gate | Timeout | Auto-DENY, speak cancelled | 0 (you re-initiate) |
| Permission Gate | You say no | DENY, speak cancelled | 0 |
| Code Writer | Bad Python | AST error → retry with error in prompt | 3 |
| Code Writer | Fails 3x | Abort, speak all errors to you | — |
| AST Scanner | Violation | Back to Code Writer | 3 (shared with above) |
| Validator | py_compile fail | Back to Code Writer | 3 (shared) |
| Validator | Import fail | Back to Code Writer | 3 (shared) |
| Integrator | Dry-run fail | git checkout, abort, speak error | 0 |
| Integrator | Write fail | Speak error, rollback | 0 |
| Sandbox | Agent crash | on_error() called, SelfImprover notified | — |
| Sandbox | Timeout (30s) | Kill, on_error(), restart | 3 restarts before quarantine |
| SelfImprover | Patch fails AST | Back to patch generation | 3 total |
| SelfImprover | 3 patch attempts | Quarantine agent | — |
| Drift Detector | LLM error | Log warning, skip cycle | 0 (try next week |

---

## 19. Full Data Flow — Numbered

```
 1. You write weather_monitor.skill.md
 2. You drop it in jarvis/skills/inbox/
 3. InboxWatcher: compute sha256, check dedup store
 4. InboxWatcher: "Sir, new skill: weather_monitor.skill.md. Say build it."
 5. You say "build it"
 6. ConversationEngine: routes to AgentFactory.run("inbox/weather_monitor.skill.md")
 7. SchemaValidator: parse sections, validate tools/triggers
    → FAIL: speak errors, stop
    → PASS: return SkillSpec
 8. SkillParser: check if intent is ambiguous
    → AMBIGUOUS: LLM rewrite (max 80 tokens), update spec.intent
    → CLEAR: proceed
 9. Architect: build AgentBlueprint, build outline string
10. Architect: speak outline to you
11. PermissionGate T2: "Sir, here's the plan. Approve? [60s]"
    → DENY/TIMEOUT: speak cancelled, stop
    → APPROVE: continue
12. CodeWriter: LLM generates raw Python (attempt 1)
13. ASTScanner: check imports + call blacklist + interface
    → FAIL: add error to next attempt prompt, goto 12 (attempt 2)
    → attempt 3 fails: abort, speak all errors, stop
    → PASS: continue
14. PermissionGate T2: "Create weather_monitor_agent.py — N lines. Approve? [60s]"
    → DENY/TIMEOUT: speak cancelled, stop
    → APPROVE: write to temp path
15. Validator: py_compile + subprocess import + mock init
    → FAIL: delete temp, add error to prompt, goto 12
    → PASS: move temp to agents/active/, copy to versions/v1
16. PermissionGate T3: "3-line change to main.py. Medium risk. Approve? [120s]"
    → DENY/TIMEOUT: speak cancelled, stop (agent file exists but not wired in)
    → APPROVE: wait for "confirm" word
    → CONFIRM: continue
17. Integrator: git commit pre-patch snapshot
18. Integrator: insert 3 lines at injection markers
19. Integrator: dry-run subprocess python -m jarvis.main --validate-only
    → FAIL: git checkout main.py, speak error, stop
    → PASS: replace main.py, git commit integration
20. AgentFactory: start agent subprocess via Sandbox
21. Router: register agent
22. Scheduler: register if needed
23. SelfImprover: begin watching if self_improve=Yes
24. DriftDetector: log baseline intent
25. JARVIS speaks: "WeatherMonitorAgent is live, Sir. First check at 8AM."

--- Runtime: normal operation ---

26. You say "what's the weather"
27. Router: calls can_handle() on all agents
28. WeatherMonitorAgent.can_handle() returns 0.92
29. ResearchAgent.can_handle() returns 0.31
30. Router: clear winner, dispatch to WeatherMonitorAgent subprocess
31. Sandbox: send trigger JSON to subprocess stdin
32. WeatherMonitorAgent.handle(): calls web_search("weather Coimbatore today")
33. web_search: DuckDuckGo request, return snippets
34. handle(): parse result, build one-sentence response per personality rule
35. handle(): return AgentResult(speak="Partly cloudy, 28°C. No rain today, Sir.")
36. Sandbox: receive result JSON from subprocess stdout
37. Router: acquire speaking lock
38. speak_text("Partly cloudy, 28°C. No rain today, Sir.")
39. Router: release speaking lock
40. Memory: log turn

--- Error scenario ---

41. handle() raises httpx.ConnectTimeout
42. Sandbox runner: catch, send error JSON to main process
43. Sandbox runner: call agent.on_error(exception, context)
44. SelfImprover: receive on_error notification
45. SelfImprover: hash the error, check occurrence count
46. Count = 1: log, do nothing
47. Count = 2: log, speak "Sir, WeatherAgent is having network issues."
48. Count = 3: trigger patch generation
49. SelfImprover: read current agent file + original skill.md intent
50. SelfImprover: LLM generates patch
51. ASTScanner: scan patch
52. Validator: validate patch
53. PermissionGate T2: "WeatherAgent patch ready — update to v2. Approve? [60s]"
    → DENY: log, increment attempt counter
    → APPROVE: write v2, update symlink, restart subprocess
54. Failure on v2 as well:
55. SelfImprover: patch attempt 2 generates v3
56. v3 also fails: MAX_ATTEMPTS reached
57. SelfImprover: quarantine agent
58. Speak: "WeatherAgent quarantined after 3 failed patches. Manual review needed."
```

---

## 20. Env Variables & Config

All JARVIS configuration via environment variables.
Loaded from `~/.jarvis/env.sh` (sourced before starting JARVIS).

### Existing Variables (unchanged)

```bash
export PIPER_BIN="~/.jarvis/piper/piper"
export PIPER_MODEL="~/.jarvis/models/en_US-hfc_male-medium.onnx"
export JARVIS_LLM_MODEL="~/.jarvis/models/qwen2.5-coder-3b-instruct.Q4_K_M.gguf"
export JARVIS_GPU_LAYERS="18"
export JARVIS_CTX="4096"
export JARVIS_VISION_INTERVAL="22"
export JARVIS_LOG_LEVEL="INFO"
export JARVIS_GREET="1"
```

### New Variables (agent creation system)

```bash
# Agent creation system
export JARVIS_SKILLS_DIR="$HOME/jarvis/jarvis/skills"
export JARVIS_AGENTS_ACTIVE_DIR="$HOME/jarvis/jarvis/agents/active"
export JARVIS_VERSIONS_DIR="$HOME/jarvis/jarvis/skills/versions"
export JARVIS_INBOX_DIR="$HOME/jarvis/jarvis/skills/inbox"
export JARVIS_INBOX_SEEN="$HOME/.jarvis/inbox_seen.json"

# Permission gate
export JARVIS_GATE_T2_TIMEOUT="60"      # seconds, then auto-deny
export JARVIS_GATE_T3_TIMEOUT="120"
export JARVIS_GATE_PENDING_DIR="$HOME/jarvis/jarvis/permissions/pending"

# Self-improver
export JARVIS_IMPROVE_MAX_ATTEMPTS="3"
export JARVIS_IMPROVE_WINDOW_H="24"     # hours to count same-hash errors
export JARVIS_IMPROVE_LOG="$HOME/.jarvis/improvement_log.json"
export JARVIS_BROKEN_DIR="$HOME/jarvis/jarvis/skills/archive/broken"

# Drift detector
export JARVIS_DRIFT_INTERVAL_DAYS="7"

# Sandbox
export JARVIS_SANDBOX_RAM_MB="512"
export JARVIS_SANDBOX_TIMEOUT_S="30"
export JARVIS_SANDBOX_CPU_S="10"

# Router
export JARVIS_ROUTER_THRESHOLD="0.7"    # minimum score to win routing
export JARVIS_ROUTER_TIE_MARGIN="0.05"  # scores within this → ask user

# Agent scheduler
export JARVIS_SCHEDULER_TICK_S="30"     # how often scheduler checks for due triggers
```

### Injection Marker Format (for copy-paste into main.py)

Add these two comment blocks to `JarvisOrchestrator.__init__()`:

```python
        # ── AGENT INJECTION POINT: IMPORTS ──────────────────────────────────
        # ────────────────────────────────────────────────────────────────────

        # ... your existing code ...

        # ── AGENT INJECTION POINT: REGISTRATION ─────────────────────────────
        # ────────────────────────────────────────────────────────────────────
```

These exact strings are what Integrator regex-searches for.
Do not rename them. Do not add spaces inside the `──` line.

---

## Quick Reference

### skill.md Minimum Valid File

```markdown
# Skill: My Agent

## Intent
Check Coimbatore weather at 8AM and warn me if rain probability exceeds 60%.

## Triggers
- Voice: what's the weather
- Scheduled: 08:00 daily

## Tools Needed
- web_search
- speak

## Self-Improve
Yes
```

### Pipeline One-liner

```
inbox → validate → parse → architect → GATE → codegen → AST → GATE
→ validate_code → GATE(T3) → integrate → sandbox → router → live
```

### Gate Tier One-liner

```
T1=auto  T2=voice(60s→deny)  T3=voice+confirm(120s→deny)  T4=hardblock
```

### SelfImprover One-liner

```
3 errors same hash → patch → AST → validate → GATE → write | 3 fails → quarantine
```

### Rollback One-liner

```
"roll back AgentName" → list versions → your choice → repoint symlink → restart subprocess
```

---

*This document is the single source of truth for the JARVIS agent creation system.
Every implementation decision in every file should be traceable to a rule here.
If a rule is missing, add it here before adding it to the code.*
