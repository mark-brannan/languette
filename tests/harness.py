"""The harness the step vocabulary and fixtures share: engines, the scrubbed
environment, a scenario's Ctx, and the hooks.json lookups."""

import json
import os
import random
import shutil
import socket
import string
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from paths import ROOT

sys.path.insert(0, str(ROOT))
from languette import host, run, scan, verdict  # noqa: E402
from hamcrest import assert_that, equal_to, has_length
from matchers import Verdict

ENGINES = ("python", "shfmt", "hook")
IN_PROCESS = {"python": ("awk",), "shfmt": ("shfmt",)}   # engine -> scan.RUNGS


def stand_in(monkeypatch, name, value):
    """Stand `value` in for scan's `name` in every languette module that holds it by that name:
    scan re-exports what its parts define, so a name has more than one home."""
    real = getattr(scan, name)
    for key, mod in list(sys.modules.items()):
        if (key == "languette" or key.startswith("languette.")) and mod is not None and vars(mod).get(name) is real:
            monkeypatch.setattr(mod, name, value)
# Never inherited from the caller's shell: each would change a verdict.
SCRUB = ("LANGUETTE_RM_ALLOW", "LANGUETTE_PERM_ALLOW", "CLAUDE_PROJECT_DIR", "CLAUDE_PLUGIN_ROOT", "GH_FAIL", "GH_TAB",
         "GH_HANG", "LANGUETTE_STUB_LOG", "CLAUDE_CODE_TMPDIR", "CLAUDE_CONFIG_DIR", "GH_RULES", "GH_PROTECTION", "GH_TIMELINE", "GH_LOGIN", "GH_THREADS", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME")


_REAL_HOME = os.environ.get("HOME")
# Ctx.arg -> the hook event it stands for.
EVENTS = {"prompt": "UserPromptSubmit", "post": "PostToolUse"}


ELSEWHERE = None                              # the run's root for directories outside $HOME
GUARD_NAMES = sorted({g.NAME for _, _, gs in run.GUARDS for g in gs})
# Every opt-in guard's option, switched on for every in-process scenario.
OPT_INS = sorted({g.OPT_IN for _, _, gs in run.GUARDS for g in gs if getattr(g, "OPT_IN", None)})




def scattered(seed, role):
    """A fresh directory under the run's root, outside $HOME: a random name
    at a random depth, seeded from `seed` (the test's id), so a failure
    reproduces. `role` keeps the scenario's directories apart: none is
    another's ancestor, and none is $HOME's."""
    rng = random.Random(f"{seed}\0{role}")
    parts = ["".join(rng.choices(string.ascii_lowercase + string.digits, k=rng.randint(3, 10)))
             for _ in range(rng.randint(1, 5))]
    d = Path(ELSEWHERE, role, *parts)
    d.mkdir(parents=True, exist_ok=True)
    return str(d)



def stamp(t=None):
    """A transcript entry's timestamp, as Claude Code writes it: of `t`, or of now."""
    return (t or datetime.now(timezone.utc)).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def tool_use(call, inp, name="Bash", **entry):
    """The transcript entry Claude Code writes for the tool_use `call`; `entry` adds to it."""
    return {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": call, "name": name, "input": inp}]}, **entry}


def tool_result(call, content, is_error=None, **entry):
    """The transcript entry for `call`'s result, with no is_error when None."""
    block = {"type": "tool_result", "tool_use_id": call, "content": content}
    if is_error is not None:
        block["is_error"] = is_error
    return {"type": "user", "message": {"role": "user", "content": [block]}, **entry}


def add_records(path, *recs):
    """Append `recs` to the transcript at `path`, made if it is not there."""
    with path.open("a") as f:
        f.writelines(json.dumps(r) + "\n" for r in recs)


def write_stub(path, body):
    """An executable /bin/sh script at `path`."""
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)


def var_tmp(kind):
    """A fresh directory under /var/tmp. Not /tmp: guard-recursive-delete allows all of /tmp,
    so every target under it would pass."""
    return os.path.realpath(tempfile.mkdtemp(prefix=f"languette-{kind}-", dir="/var/tmp"))


def row_of(out, label, err=""):
    """(mark, text) of the one row labelled `label` in a command's output."""
    rows = [ln for ln in out.splitlines() if ln[2:].startswith(label + " ")]
    assert_that(rows, has_length(1), f"one {label!r} row in:\n{out}{err}")
    return rows[0][0], rows[0][2:][len(label):].strip()


def details_of(out, label):
    """[(depth, mark, text)] for the lines indented beneath the row `label`."""
    lines = out.splitlines()
    [at] = [i for i, ln in enumerate(lines) if ln[2:].startswith(label + " ")]
    found = []
    for ln in lines[at + 1:]:
        if not ln.startswith(" "):
            break
        body = ln.lstrip(" ")
        depth = (len(ln) - len(body)) // 4
        mark, text = (body[0], body[2:]) if body[:1] in "✓!✗" else ("", body)
        found.append((depth, mark, text))
    return found


FIXTURES = ROOT / "features/fixtures/private-terms"


PINNED_HOST = "zephyr"   # the $HOSTNAME every scenario runs with, so a row means the same on every OS


def fill_names(text, home, host=PINNED_HOST):
    """{HOME}, {USER} (the home directory's last part) and {HOSTNAME} (the scenario's), as the fixtures spell them."""
    return text.replace("{HOME}", home).replace("{USER}", Path(home).name).replace("{HOSTNAME}", host)


def fixture_text(name, home, host=PINNED_HOST):
    return fill_names((FIXTURES / name.removeprefix(FIXTURES.name + "/")).read_text(), home, host)


class Ctx:
    def __init__(self, engine, seed):
        self.engine = engine
        self.guard = None                      # the guard the feature names; None for a family
        self.also = set()                      # guards the row names as rightly firing too
        self.fired = set()                     # guards other than self.guard that gave a finding
        # The payload's cwd and the hook process's own directory: unrelated
        # to each other and to $HOME, so a guard that assumes otherwise fails.
        self.cwd = self.default_cwd = scattered(seed, "cwd")
        self.process_dir = scattered(seed, "process")
        # name -> value, or None for unset. The guard's own default guards no label, so
        # scenarios that expect guard-bypass-labels to fire start from a configured list.
        self.env = {"CLAUDE_PLUGIN_OPTION_BYPASS_LABELS": "churn-ok,mixed-loops-ok",
                    # Empty by default, and then unchecked; a sample convention so the guard judges here.
                    "CLAUDE_PLUGIN_OPTION_SIGNED_COMMENTS_OPENING": "🤖 ",
                    "CLAUDE_PLUGIN_OPTION_SIGNED_COMMENTS_SIGNATURE":
                        r"🤖 \S+ · (?:low|medium|high|xhigh|max|-) · {session}"}
        self.proj = self.tmp = self.stub_log = self.bare = self.cache = None
        self.project_env = True
        self.stubs = ()                        # names of the tests/stubs first on PATH, and only those
        self.hook = None                       # the event whose hooks.json commands run, for wiring
        self.wired = None                      # the guard a wiring row is about: a command runs every guard
        self.only = None                       # the guard the hooks.json command is narrowed to
        self.arg = None                        # the hook event, as Claude Code names it, for the guard to read
        self.session = "s1"                    # session_id in the payload, for guard-github-issues; None leaves it out
        self.agent = None                      # agent_id in the payload: a subagent's call, for guard-worktrees
        self.flows = {}                        # subagent -> the workflow run that started it, if one did
        self.mode = None                       # permission_mode in the payload, for guard-cross-session-send
        self._doordir = None
        self.calls = 0                         # tool_use_id in the payload: one per call, as Claude Code gives
        self.logged = set()                    # the calls whose tool_use is in the transcript
        self.agents = {}                       # call -> the subagent whose transcript holds it, or None
        self.pending = None                    # (payload, event): a call that ran, its result not yet recorded
        self.stamped = datetime.fromtimestamp(0, timezone.utc)   # the last transcript entry's time
        self.names_transcript = True           # transcript_path in the payload, when there is a transcript
        self.stdin = self.verdict = self.scanned = None
        self.crashed = set()                   # in-process: the guards whose check raised on the last call
        self._dirs = []
        self.cleanups = []

    def mkdtemp(self):
        d = os.path.realpath(tempfile.mkdtemp(prefix="languette-", dir="/tmp"))   # macOS: /tmp is a symlink
        self._dirs.append(d)
        return d

    def system_path(self):
        """The gh stub, then the default PATH, so nothing else on the real PATH reaches the scenario."""
        return os.pathsep.join([str(ROOT / "tests/gh-only"), os.defpath])

    def stub_dir(self, *names):
        """A directory linking only the stubs named, to put first on PATH."""
        d = self.mkdtemp()
        for name in names:
            os.symlink(ROOT / "tests/stubs" / name, os.path.join(d, name))
        return d

    def transcript(self):
        """The session's main transcript, or None with no project: t.jsonl for session s1 (or
        none), t-<session>.jsonl for any other, as each session has its own."""
        if not self.proj:
            return None
        return Path(self.proj, "t.jsonl" if self.session in (None, "s1") else f"t-{self.session}.jsonl")

    def subagent_transcript(self, agent):
        """Where Claude Code writes subagent `agent`'s own calls, beside the main transcript."""
        d = self.transcript().with_suffix("") / "subagents"
        flow = self.flows.get(agent)
        return (d / "workflows" / flow if flow else d) / f"agent-{agent}.jsonl"

    def doordir(self):
        # Lazy and once per scenario: guard-github-issues' claims live under
        # $TMPDIR, and a scenario whose writes race across subprocess calls needs
        # them to survive between calls.
        if self._doordir is None:
            self._doordir = self.mkdtemp()
        return self._doordir

    def expand(self, s):
        s = s.replace("{TAB}", "\t")
        if "{PROJ}" in s:
            assert self.proj, f"test setup: {s!r} names {{PROJ}} but the scenario has no project directory"
            s = s.replace("{PROJ}", str(self.proj))
        host = self.env.get("HOSTNAME", PINNED_HOST) or socket.gethostname()   # unset: the OS's name
        s = fill_names(s, os.environ["HOME"], host).replace("{CWD}", self.default_cwd)
        s = s.replace("{UP}", "../" * self.default_cwd.count("/"))
        if "{TMP}" in s:
            self.tmp = self.tmp or self.mkdtemp()
            s = s.replace("{TMP}", self.tmp)
        return s

    def cleanup(self):
        for f in self.cleanups:
            f()
        for d in self._dirs:
            shutil.rmtree(d, ignore_errors=True)

    # --- running a guard -------------------------------------------------

    def payload(self, command):
        self.calls += 1
        p = {"tool_name": "Bash", "tool_input": {"command": self.expand(command)}, "cwd": self.expand(self.cwd),
             "session_id": self.session, "tool_use_id": f"toolu_call{self.calls}"}
        return json.dumps(self.as_sent(p))

    def as_sent(self, p):
        """`p` with what Claude Code puts in every payload: the cwd, and the mode when set."""
        p.setdefault("cwd", self.expand(self.cwd))
        if self.transcript() and self.names_transcript:
            p.setdefault("transcript_path", str(self.transcript()))
        if self.session is None:
            p.pop("session_id", None)
        if self.agent:
            p["agent_id"] = self.agent
        if self.mode is not None:
            p["permission_mode"] = self.mode
        return p

    def scenario_env(self):
        env = {k: self.expand(v) for k, v in self.env.items() if v is not None}
        if self.proj and self.project_env and "CLAUDE_PROJECT_DIR" not in self.env:
            env["CLAUDE_PROJECT_DIR"] = str(self.proj)
        if "HOSTNAME" not in self.env:
            env["HOSTNAME"] = PINNED_HOST
        if "TMPDIR" not in self.env:
            env["TMPDIR"] = self.doordir()     # the per-session state files, one place per scenario
        if "XDG_CACHE_HOME" not in self.env:
            self.cache = self.cache or self.mkdtemp()
            env["XDG_CACHE_HOME"] = self.cache
        return env

    def _log(self, rec, agent=None):
        """Append `rec` to the session's transcript, stamped, as Claude Code writes it: a
        subagent's to its own file, begun with its prompt; nothing when the scenario has none."""
        tp = self.transcript()
        if not (tp and tp.exists()):
            return
        # Later than the last by a millisecond at least: entries of two files are ordered by their stamps alone.
        self.stamped = max(datetime.now(timezone.utc), self.stamped + timedelta(milliseconds=1))
        now = stamp(self.stamped)
        if agent:
            tp = self.subagent_transcript(agent)
            if not tp.exists():
                self.brief(agent, "the task", rec.get("cwd"), now=now)
        add_records(tp, {**rec, "timestamp": now})

    def brief(self, agent, text, cwd, flow=None, now=None):
        """Begin subagent `agent`'s own transcript with its prompt, `text`; one a workflow run
        `flow` started has its file in that run's directory."""
        if flow:
            self.flows[agent] = flow
        tp = self.subagent_transcript(agent)
        tp.parent.mkdir(parents=True, exist_ok=True)
        now = now or stamp()
        tp.write_text(json.dumps({"type": "user", "isSidechain": True, "agentId": agent, "cwd": cwd,
                                  "message": {"role": "user", "content": text}, "timestamp": now}) + "\n")

    def log_result(self, p, event):
        """A call that ran: its result is recorded once it has run, so not before the next event
        (whatever a step makes in between, the call made), carrying the cwd that event comes
        from, the one the call left the session in."""
        self.flush()
        self.pending = (p, event)

    def flush(self, cwd=None):
        """Record the pending result, if any: its tool_use, when no PreToolUse logged it, then
        the result, with `cwd`, or the call's own when none is given."""
        if not self.pending:
            return
        (p, event), self.pending = self.pending, None
        call = p.get("tool_use_id") or f"toolu_post{len(self.logged)}"
        self._log_use(call, p)
        self._log(tool_result(call, "...", event == "PostToolUseFailure", cwd=cwd or p.get("cwd"),
                              toolUseResult=p.get("tool_response")), p.get("agent_id"))

    def _log_use(self, call, p):
        """Log payload `p`'s tool_use as `call`, unless it is in the transcript already."""
        if call not in self.logged:
            self.logged.add(call)
            self._log(tool_use(call, p.get("tool_input"), p.get("tool_name"), cwd=p.get("cwd")), p.get("agent_id"))

    def _logged(self, stdin):
        """`stdin` with a tool_use_id, as Claude Code always sends one, once its call or the human's
        turn is in the transcript: Claude Code writes a call's tool_use before its hooks read the
        transcript, and the approvals replay reads it there."""
        try:
            p = json.loads(stdin)
        except ValueError:
            return stdin, None
        if not isinstance(p, dict):
            return stdin, None
        self.flush(p.get("cwd") if isinstance(p.get("cwd"), str) else None)
        event = p.get("hook_event_name") or (EVENTS[self.arg] if self.arg else "PreToolUse")
        if event == "UserPromptSubmit":
            self.calls += 1
            self._log({"type": "user", "origin": {"kind": "human"}, "uuid": f"prompt{self.calls}", "cwd": p.get("cwd"),
                       "message": {"role": "user", "content": str(p.get("prompt", ""))}})
        if event == "SessionStart" and p.get("source") in ("startup", "clear") and self.transcript():
            # A new or cleared session is a new transcript, its subagents' with it.
            self.transcript().write_text("")
            shutil.rmtree(self.transcript().with_suffix(""), ignore_errors=True)
        if event == "SubagentStart" and isinstance(p.get("agent_id"), str):
            self._log({"type": "user", "cwd": p.get("cwd"), "message": {"role": "user", "content": "started"}},
                      p["agent_id"])
        if event in ("PostToolUse", "PostToolUseFailure") and isinstance(p.get("tool_name"), str):
            self.log_result(p, event)
        if event != "PreToolUse" or not isinstance(p.get("tool_name"), str):
            return stdin, None
        if not p.get("tool_use_id"):
            self.calls += 1
            p["tool_use_id"] = f"toolu_call{self.calls}"
            stdin = json.dumps(p)
        self._log_use(p["tool_use_id"], p)
        self.agents[p["tool_use_id"]] = p.get("agent_id")
        return stdin, p["tool_use_id"]

    def _refused(self, call, out):
        """A call the hook denied never runs: Claude Code records the deny as its result."""
        v = Verdict(out)
        if call and v.decision == "deny":
            self._log(tool_result(call, v.reason, True), self.agents.get(call))

    def run(self, stdin):
        stdin, call = self._logged(stdin)
        self.stdin, self.crashed = stdin, set()
        if self.engine in IN_PROCESS:
            # A hook command only shapes a subprocess; in-process it would do nothing.
            assert not self.hook, "test setup: a hook command needs the hook engine (@hook)"
            # TMPDIR fresh per scenario, so a guard's per-session file starts
            # empty; PATH and the stub log as the stubs need.
            on = {k: "true" for k in OPT_INS if k not in self.env}
            # gh is the stub unless the scenario says otherwise, so no guard that asks GitHub reaches it.
            self.stub_log = self.stub_log or self.mkdtemp()
            env = {"HOME": os.environ["HOME"], "USER": Path(os.environ["HOME"]).name, "TMPDIR": self.doordir(), **on,
                   "PATH": self.system_path(), **self.scenario_env()}
            if self.bare or self.stubs:
                env["PATH"] = self.bare or path_with(self.stub_dir(*self.stubs))
            if self.stub_log:
                env["LANGUETTE_STUB_LOG"] = self.stub_log
            if self.arg:
                # The event is in the payload, as Claude Code sends it.
                stdin = json.dumps({**json.loads(stdin), "hook_event_name": EVENTS[self.arg]})
            here = os.getcwd()
            os.chdir(self.process_dir)
            seen, docs = [], []
            try:
                self.verdict = Verdict(_respond_all(stdin, env, seen, docs))
            finally:
                os.chdir(here)
            self._refused(call, self.verdict.stdout)
            self.crashed = {g for g, _, crashed in seen if crashed}
            if self.guard and seen:
                others = {g: r for g, r, _ in seen if r and g != self.guard}
                self.fired |= others.keys()
                stray = {g: r for g, r in others.items() if g not in self.also}
                assert not stray, (f"every guard but {self.guard} should be silent; tag the row @also_<guard> "
                                   f"if it rightly trips another: {stray}")
                # The row's verdict is the named guard's own. With no finding at all, the hook
                # answered before any guard judged (no cwd, say), and that answer stands.
                event = json.loads(stdin).get("hook_event_name") or "PreToolUse"
                fields = verdict.verdict(event, [f for f in seen if f[0] == self.guard],
                                         json.loads(stdin).get("permission_mode"), lambda: docs[-1].chained,
                                         env.get(verdict.ASKS))
                self.verdict = Verdict(run._out(event, fields) if fields else "")
            return
        env = {k: v for k, v in os.environ.items() if k not in SCRUB and not k.startswith("CLAUDE_PLUGIN_OPTION_")}
        path = path_with(self.stub_dir(*self.stubs)) if self.stubs else real_path()
        if self.stub_log:
            env["LANGUETTE_STUB_LOG"] = self.stub_log
        env["PATH"] = self.bare or path
        env["TMPDIR"] = self.doordir()
        assert self.hook, "test setup: the hook engine runs a hooks.json command"
        env["CLAUDE_PLUGIN_ROOT"] = str(ROOT)
        command = hooks_json_command(self.hook, json.loads(stdin).get("tool_name"))
        if command is None:                    # no entry matches the tool: Claude Code runs nothing
            self.verdict = Verdict("")
            return
        if self.only:
            assert RUN_PY in command, command
            command = command.replace(RUN_PY, f"{RUN_PY} --guard {self.only}")
        argv = ["sh", "-c", command]
        env.update(self.scenario_env())
        try:
            r = subprocess.run(argv, input=stdin, env=env, cwd=self.process_dir, capture_output=True, text=True,
                               timeout=5)
            self.verdict = Verdict(r.stdout, r.returncode, r.stderr)
            self._refused(call, r.stdout)
        except subprocess.TimeoutExpired:
            self.verdict = Verdict("", 124, "TIMEOUT after 5 s")

    def stub_calls(self, name):
        try:
            return Path(self.stub_log, name).read_text().splitlines()
        except FileNotFoundError:
            return []


def _respond_all(stdin, env, seen, docs):
    """run.respond with every guard on; each guard's own finding goes on `seen`,
    the call's Document on `docs`."""
    real = run._respond

    def spy(*a):
        out, judged = real(*a)
        seen.extend(judged[2])
        docs.append(judged[4])
        return out, judged
    run._respond = spy
    try:
        return run.respond(stdin, env)
    finally:
        run._respond = real



def real_path():
    """The machine's PATH."""
    return os.environ["PATH"]


def path_with(first):
    """The machine's PATH behind the directory `first`."""
    return f"{first}{os.pathsep}{real_path()}"


def answered(check, answer):
    """(the Needs and Acts a guard's generator yields, in order, its result), driven by
    run.drive, the runner's own driver: each Need is answered with answer(need), and what
    answer raises is thrown into the guard, as a fact world cannot have is."""
    yielded = []

    class Scripted:
        def answer(self, need):
            yielded.append(need)
            return answer(need)
    return yielded, run.drive(check, Scripted(), yielded)


def drive(check, *answers):
    """answered, each Need answered from `answers` in order (None once they run out)."""
    rest = iter(answers)
    return answered(check, lambda need: next(rest, None))


def hooks_json():
    """hooks/hooks.json's `hooks`: event -> its entries. The one reader of the file."""
    return json.loads((ROOT / "hooks/hooks.json").read_text())["hooks"]


RUN_PY = 'python3 -I "${CLAUDE_PLUGIN_ROOT}/languette/run.py"'


def hooks_json_command(event, tool=None):
    """The one command hooks/hooks.json runs for `event` and `tool`, None when it runs none."""
    commands = [h["command"] for e in hooks_json()[event] if host.matches(e.get("matcher"), tool) for h in e["hooks"]]
    assert len(commands) <= 1, f"{len(commands)} hooks run for one {tool} call"
    return commands[0] if commands else None


class FakeHome:
    """What the doctor and install steps share: a fake HOME and a directory
    beside it for stubs, run `python3 -m languette <command>` by subprocess,
    and the rows it prints. A subclass adds its own stubs and steps."""

    def __init__(self, kind, subdirs=()):
        self.home = Path(var_tmp(f"{kind}-home"))
        for d in subdirs:
            (self.home / d).mkdir(parents=True)
        self.aside = Path(tempfile.mkdtemp(prefix=f"languette-{kind}-"))   # stubs and copies, outside HOME
        self.bin = self.aside / "bin"
        self.bin.mkdir()
        self.env = {}                          # set in the run's environment, over HOME and the rest
        self.out = self.err = self.code = self.before = None

    def snapshot(self):
        return sorted((str(p.relative_to(self.home)), p.stat().st_size) for p in self.home.rglob("*"))

    def invoke(self, args, cwd, path, stdin=None):
        """Run `python3 -m languette *args` in `cwd` with `path` after the stubs' directory on PATH,
        `stdin` as its input, nothing when None."""
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE_", "LANGUETTE_")) and k not in SCRUB}
        env.update(HOME=str(self.home), USER=self.home.name, PATH=f"{self.bin}{os.pathsep}{path}", TMPDIR=str(self.aside),
                   PYTHONPATH=str(ROOT), HOSTNAME=PINNED_HOST,
                   PYTHONDONTWRITEBYTECODE="1",   # macOS's own python3 caches bytecode under HOME/Library
                   **self.env)
        self.before = self.snapshot()
        r = subprocess.run([sys.executable, "-m", "languette", *args], cwd=cwd, env=env, capture_output=True,
                           text=True, timeout=60, input=stdin or "")
        self.out, self.err, self.code = r.stdout, r.stderr, r.returncode

    def row(self, label):
        return row_of(self.out, label, self.err)

    def assert_row(self, label, mark, text):
        assert_that(self.row(label), equal_to((mark, text)))

    def assert_exit(self, code):
        assert_that(self.code, equal_to(code), self.out + self.err)

    def assert_untouched(self):
        assert_that(self.snapshot(), equal_to(self.before))

    def cleanup(self):
        for d in (self.home, self.aside):
            shutil.rmtree(d, ignore_errors=True)
