"""`languette doctor`: say whether languette protects Claude Code on this
machine, one row per check, each ✓, ! or ✗. Exits 1 on any ✗, so CI can run it.
Beside the guards it reports Claude Code's sandbox and Read deny rules, read only.

The doctor reads settings and runs programs, so it sits outside the pure
steps of the guard pipeline (docs/design/guard-pipeline.md): no guard imports
it. Its checks write nothing. Two probes each send one command to an installed hook as
a JSON payload, the way Claude Code would: a command that does not parse, to
require-well-formed, and a recursive delete of a fake path, to
guard-recursive-delete. Nothing here ever runs either command.
Only trusted hooks get a probe: the plugin's own hooks.json and by-hand
entries in the user's ~/.claude/settings.json. A project's settings arrive
with whatever was checked out, so their hooks are counted, never run.
Anything it cannot read, or reads in a shape it does not know, is a ! row,
never a traceback. A ✗ never stops a later check; the exit is decided after the
last row. For guard-private-terms it also writes: --init-redacted-terms and
--init-blocked-terms a missing file, --restore-redacted-terms the defaults into
one on a yes; --redact prints what a post would become. Every other config, each option and
each file under .languette/, is judged by its guard's own loader (languette/loaders.py); an
option it refuses is offered back at its default as a diff, written through `languette config`
on a yes; the user's own ask-first and deny-always lists are judged the same way, and a broken one
gets the way to mend it. So are the two allow lists read from the environment, the doctor's own.
Standard library only.
"""

import json
import os
import re
import shutil
import string
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from languette import host, messages, scan, terms, world
from languette.host import Unreadable, installed_options

OK, WARN, FAIL = host.OK, host.WARN, host.FAIL
# A probe is (row label, guard, command): the command goes to the guard's hook as a payload.
PARSE = ("parse check", "require-well-formed", 'echo "unclosed')
CANARY = ("fail-closed", "guard-recursive-delete", "rm -rf /fake/languette-doctor")
PROBES = (PARSE, CANARY)
REASON_MAX = 100                   # characters of a deny reason the parse check row shows
HOOK_TIMEOUT = 600                 # seconds: Claude Code's default for a command hook
WAIT_MAX = 60                      # seconds the doctor waits on a probe, whatever the hook's limit
# Forge clients, gh first: name -> (sign-in probe, whether it must list a login, note). gh's
# note shows when the guards cannot read through it; another client's when the agent can act through it.
FORGES = {
    "gh": (("auth", "status"), False, "some guards ask instead"),
    "glab": (("auth", "status"), False, "partly guarded (see issue #288)"),
    "tea": (("whoami",), False, "not yet guarded (see issue #288)"),
    "fj": (("auth", "list"), True, "not yet guarded (see issue #288)"),
}
BY_HAND = re.compile(r"languette/run\.py")


def _said(code):
    """A paragraph that starts as message `code` does, up to its last blank, each blank before
    it any text on one line."""
    parts = [(text, name) for text, name, _, _ in string.Formatter().parse(messages.MESSAGES[code])]
    while parts and parts[-1][1] is None:
        parts.pop()                            # the text after the last blank is not read
    return "^" + "".join(re.escape(text) + ("[^\n]*?" if i < len(parts) - 1 else "")
                         for i, (text, _) in enumerate(parts))


# A deny that came from the wrapper or the loader, not the guard: run.py is missing, a guard
# failed to import, the syntax check crashed, or the payload was refused. Fail-closed, but nothing judged.
FALLBACK = re.compile("|".join([re.escape(messages.FAILS_CLOSED),
                                *map(_said, ("guard_load_failed", "payload_unreadable", "syntax_check_crashed",
                                             "backup_refused"))]))
# The note on a call let through because a guard raised.
CRASHED = re.compile(_said("guard_crashed") + r"[^\n]*?\)(?=, so )", re.M)


def _runs_for_bash(entry):
    """Whether Claude Code runs a PreToolUse entry for a Bash call, which every probe is."""
    matcher = entry.get("matcher") if isinstance(entry, dict) else None
    try:
        return host.matches(matcher, "Bash")
    except (TypeError, re.error):              # not a matcher Claude Code would load
        return False


def _commands(settings, for_bash=False):
    """Every hook command string in a settings object, skipping shapes Claude Code would not load;
    with for_bash, only those a Bash call runs before it."""
    hooks = settings.get("hooks") if isinstance(settings, dict) else None
    hooks = hooks if isinstance(hooks, dict) else {}
    for entries in ((hooks.get("PreToolUse"),) if for_bash else hooks.values()):
        for e in (entries if isinstance(entries, list) else ()):
            if for_bash and not _runs_for_bash(e):
                continue
            for h in (e.get("hooks") if isinstance(e, dict) and isinstance(e.get("hooks"), list) else ()):
                if isinstance(h, dict) and isinstance(h.get("command"), str):
                    yield h


# --- gather: every read, every program run ---------------------------------

def shfmt_version(path):
    try:
        r = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=scan.SHFMT_TIMEOUT)
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r"(\d+)\.(\d+)", r.stdout)
    return f"{m[1]}.{m[2]}" if m else None


def signed_in(path, args, lists):
    """True, False, or None when the client did not answer. `args` exits 0 when signed in;
    when `lists`, it exits 0 either way and prints a login only when there is one."""
    try:
        r = subprocess.run([path, *args], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.returncode == 0 and not (lists and not r.stdout.strip())


def one_line(reason):
    """A deny reason on one short line: its first sentence, the parenthesised detail if it has one."""
    first = " ".join(reason.split()).split(". ")[0].rstrip(".")
    m = re.search(r"\((.+)\)", first)
    text = m[1] if m else first
    return text if len(text) <= REASON_MAX else text[:REASON_MAX - 1] + "…"


def probe(command, env, cwd, limit, sent):
    """Send `sent` to a hook command as Claude Code would, under /bin/sh:
    (denied, why it was denied or what went wrong, milliseconds). `sent` is a payload only."""
    payload = json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": sent},
                          "cwd": cwd, "session_id": "languette-doctor"})
    wait = min(limit, WAIT_MAX)
    start = time.monotonic()
    try:
        r = subprocess.run(["/bin/sh", "-c", command], input=payload, capture_output=True, text=True, env=env,
                           cwd=cwd, timeout=wait)
    except subprocess.TimeoutExpired:
        return False, f"the hook command ran past {wait} s", None
    except OSError as e:
        return False, f"the hook command could not start ({e.strerror or e})", None
    ms = round((time.monotonic() - start) * 1000)
    if r.returncode == 2:                      # Claude Code reads exit 2 as a block
        return True, one_line(r.stderr) or "no reason given", ms
    try:
        out = json.loads(r.stdout)["hookSpecificOutput"] if r.stdout.strip() else {}
        decision, reason = out.get("permissionDecision"), out.get("permissionDecisionReason")
    except (ValueError, KeyError, TypeError, AttributeError):
        return False, f"the hook printed something that is not a decision (exit {r.returncode})", ms
    # The hooks.json command for Bash runs every guard Bash has and joins their denies, so another's
    # own fail-closed deny can sit beside the probed guard's: only a deny that is all
    # fallback means no guard judged the probe.
    judged = [p for p in reason.split("\n\n") if not FALLBACK.search(p)] if isinstance(reason, str) else []
    if decision == "deny" and isinstance(reason, str) and not judged:
        return False, f"only the fallback denied it, so the guard never judged it: {reason.split('. ')[0]}", ms
    if decision == "deny":
        return True, (one_line(judged[0]) if judged else "") or "no reason given", ms
    note = out.get("additionalContext")
    crash = CRASHED.search(note) if isinstance(note, str) else None
    if decision is None and crash:
        return False, f"the hook let it through because a guard crashed: {crash[0]}", ms
    return False, f"the hook {'let it through silently' if decision is None else 'answered ' + str(decision)}" \
                  f" (exit {r.returncode})", ms


# --- rows ------------------------------------------------------------------

def gates(hooks):
    """Option name -> its gate, `=` (on unless false) or `!=` (on only if true), as run.py
    reads them, and the first hook a Bash call runs for each probed guard, from a hooks.json
    object. A command that names no guard (the plugin's) runs every guard Bash has, so it
    takes every probe."""
    pre = hooks.get("hooks") if isinstance(hooks, dict) else None
    if not isinstance(pre, dict):
        raise Unreadable("hooks.json has a shape the doctor does not know")
    try:
        from languette import run
        found = run.gates()
    except BaseException as e:  # noqa: BLE001 -- run.py exits when a guard will not import
        raise Unreadable(f"the guards did not load ({type(e).__name__}: {e})")
    probed = {}
    for h in _commands(hooks, for_bash=True):
        if "languette/run.py" not in h["command"]:
            continue
        for _, guard, _ in PROBES:
            if f"--guard {guard}" in h["command"] or "--guard" not in h["command"]:
                probed.setdefault(guard, h)
    return found, probed


def is_on(gate, value):
    if value is None:
        return gate == "="
    v = host.env_value(value)
    return v != "false" if gate == "=" else v == "true"


def by_hand(files):
    """path -> by-hand languette hook commands in that settings file."""
    return {p: [h for h in _commands(s) if BY_HAND.search(h["command"])]
            for p, s in files.items() if not isinstance(s, Unreadable)}


def _titles(root):
    """Option name -> its one-line title from the install's plugin.json; {} when it will not say."""
    try:
        conf = host.read_json(Path(root) / ".claude-plugin/plugin.json").get("userConfig")
    except (Unreadable, AttributeError):
        return {}
    return {k: v["title"] for k, v in conf.items() if isinstance(v, dict) and isinstance(v.get("title"), str)} \
        if isinstance(conf, dict) else {}


def line(mark, text, *children):
    """A detail line beneath a row: its mark ("" for a bare line), text and its own lines."""
    return mark, text, list(children)


def worst(marks):
    return FAIL if FAIL in marks else WARN if WARN in marks else OK


def _release(v):
    """A release's version as numbers to order by, None for anything else."""
    return tuple(map(int, v.split("."))) if v and re.fullmatch(r"\d+(\.\d+)+", v) else None


def version_row(inst, command):
    """The version row for a plugin install: the languette command's version (None when unknown)
    beside the plugin's, and what brings the older one level. A plugin at a commit is placed by
    the release its own tree names."""
    v = str(inst.get("version") or "")
    commit = bool(host.SHA.fullmatch(v))
    plugin = f"plugin at commit {v[:7]}, from main; not a release" if commit else f"plugin {v or 'at an unknown version'}"
    both = f"command {command or 'at an unknown version'}, {plugin}"
    root = inst.get("installPath")
    ours, theirs = _release(command), _release((host.tree_version(root) if root else None) if commit else v)
    if ours is None or theirs is None:
        return WARN, "version", f"{both}; whether they match is unknown", []
    if theirs < ours:
        scope = inst.get("scope") or "user"
        update = f"claude plugin update {inst.get('id') or host.PLUGIN}" + (f" --scope {scope}" if scope != "user" else "")
        return WARN, "version", f"{both}; the plugin's guards are behind the command", [
            line("", f"to update the plugin: {update}, then restart Claude Code")]
    if theirs > ours:
        return WARN, "version", f"{both}; the command is behind the plugin", [
            line("", "to update the command: brew upgrade languette, or pipx upgrade languette")]
    if commit:
        return WARN, "version", both, []
    return OK, "version", f"{both}; not checked against the latest release", []


def check(cwd):
    """[(mark, label, text, [detail lines])] for this machine, from cwd, in the order printed:
    version, shell parser, the probes, Claude Code with its guards beneath, the forge clients,
    the terms files. A ✗ never stops a later check."""
    files = host.settings_files(cwd)
    user_path = host.user_settings()
    hand = {p: hs for p, hs in by_hand(files).items() if hs}
    try:
        inst = host.in_effect(host.installs(files), cwd)
        problem = None
    except Unreadable as e:
        inst, problem = None, str(e)

    options = {}
    claude = None                            # the Claude Code row
    probed, env, not_run = {}, None, {}      # guard -> trusted hook; guard -> why its probe did not run
    # A probe's environment is an allowlist, not the doctor's own.
    base_env = {k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR") if k in os.environ}
    if inst:
        where = f"plugin {host.version(inst)}, {inst.get('scope', '?')} scope"
        root = str(inst.get("installPath") or "")
        if hand:
            names = ", ".join(host.tilde(p) for p in hand)
            claude = (FAIL, "Claude Code", f"{where}, and by-hand run.py hooks in {names}: every guard "
                                           "runs twice; remove the by-hand entries", [])
        elif inst.get("enabled") is False:
            claude = (FAIL, "Claude Code", f"{where}, is disabled: claude plugin enable {inst.get('id')}", [])
        try:
            options = host.plugin_options(files, inst)
        except Unreadable as e:
            options, opt_problem = {}, str(e)
        else:
            opt_problem = None
        try:
            if not root:
                raise Unreadable("the install names no installPath")
            found, probed = gates(host.read_json(Path(root) / "hooks/hooks.json"))
        except Unreadable as e:
            found, hooks_problem = {}, str(e)
        else:
            hooks_problem = None
        if claude is None:
            if hooks_problem or opt_problem:
                claude = (WARN, "Claude Code", f"{where}; {hooks_problem or opt_problem}, so which guards "
                                               "are on is unknown", [])
            else:
                on = [k for k, g in found.items() if is_on(g, options.get(k))]
                # Disabled: a default-on guard turned off, or an opt-in set to a value that leaves it off.
                off = sorted(k for k, g in found.items() if k not in on and (
                    g == "=" or options.get(k) is not None and host.env_value(options[k]) != "false"))
                titles = _titles(root)
                claude = (OK, "Claude Code", where, [
                    line(OK, f"guards enabled: {len(on)}"),
                    line(WARN if off else OK, f"guards disabled: {len(off)}",
                         *(line(WARN, f"(off) {k}: {titles.get(k, '')}".rstrip()) for k in off))])
        for _, guard, sent in PROBES:
            key = guard.replace("-", "_")
            if inst.get("enabled") is False:
                not_run[guard] = "the plugin is disabled, so its hooks do not run; the probe did not run"
            elif not is_on(found.get(key, "="), options.get(key)):
                not_run[guard] = f"{guard} is off, so `{sent}` would go through; the probe did not run"
        # The probes are the doctor's own calls, not the user's: they stay out of the decision record.
        unrecorded = {**options, "record_decisions": False, "record_raw_commands": False}
        env = {**base_env, "CLAUDE_PLUGIN_ROOT": root, **host.option_env(unrecorded)}
    elif hand:
        names = ", ".join(host.tilde(p) for p in hand)
        count = len({m for hs in hand.values() for h in hs for m in re.findall(r"--guard ([\w-]+)", h["command"])})
        claude = (OK, "Claude Code", f"by hand, {count} guard{'' if count == 1 else 's'} in {names}", [])
        # Only the user's own file supplies a command to run: a project's settings
        # come with whatever repository was checked out, and the doctor runs in CI.
        for _, guard, _ in PROBES:
            flag = f"--guard {guard}"
            hook = next((h for h in hand.get(user_path, []) if flag in h["command"]), None)
            if hook:
                probed[guard] = hook
            elif any(flag in h["command"] for hs in hand.values() for h in hs):
                not_run[guard] = (f"the by-hand {guard} hook is in a project's settings, and the doctor runs no "
                                  "command a project supplies; the probe did not run")
        env = base_env
    elif problem:
        claude = (WARN, "Claude Code", problem, [])
    else:
        claude = (FAIL, "Claude Code", "languette is not installed for this directory", [])

    rows = []
    if inst:
        rows.append(version_row(inst, host.command_version()))
    elif hand:
        rows.append((WARN, "version", "installed by hand; not checked", []))

    try:
        path = scan.shfmt()
    except scan.Unparseable as e:
        rows.append((WARN, "shell parser", f"shfmt did not answer: {e}", []))
    else:
        if path:
            rows.append((OK, "shell parser", f"shfmt {shfmt_version(path) or '(version unread)'}", []))
        else:
            fallback = "bash -n checks the parse" if shutil.which("bash") else "the built-in lexer reads commands"
            rows.append((WARN, "shell parser", f"no shfmt {'.'.join(map(str, scan.SHFMT_MIN))} or newer on PATH; "
                                               f"{fallback} instead", []))

    for p in PROBES:
        label, guard, sent = p
        hook = probed.get(guard)
        if guard in not_run:
            rows.append((WARN, label, not_run[guard], []))
        elif hook is None:
            # A by-hand install may carry only some guards; a plugin's hooks.json carries both.
            absent = f"no {guard} hook {'in the install' if inst or hand else 'installed'} to send the probe to"
            rows.append((FAIL if p == CANARY or inst else WARN, label, absent, []))
        else:
            t = hook.get("timeout")
            limit = t if isinstance(t, (int, float)) and not isinstance(t, bool) and t > 0 else HOOK_TIMEOUT
            denied, what, ms = probe(hook["command"], env, cwd, limit, sent)
            how = "through the hook command as installed"
            if denied and p == PARSE:
                rows.append((OK, label, f"`{sent}` was denied: {what}, {ms} ms", []))
            elif denied:
                rows.append((OK, label, f"`{sent}` was denied {how}, {ms} ms of {limit:g} s", []))
            else:
                rows.append((FAIL, label, f"`{sent}` was not denied {how}: {what}", []))
    rows.append(claude)
    rows += beside_rows(cwd)

    paths = {name: shutil.which(name) for name in FORGES}
    # The probes may reach the network: in parallel, a dead one costs one timeout, not one per client.
    with ThreadPoolExecutor() as pool:
        answers = {name: pool.submit(signed_in, path, *FORGES[name][:2]) for name, path in paths.items() if path}
    for name, (_, _, note) in FORGES.items():
        if name not in answers:
            if name == "gh":
                rows.append((WARN, name, f"not installed; {note}", []))
            continue
        signed = answers[name].result()
        state = {True: "signed in", False: "installed, not signed in", None: "installed, not answering"}[signed]
        quiet = signed is True if name == "gh" else signed is False
        rows.append((OK, name, state, []) if quiet else (WARN, name, f"{state}; {note}", []))
    try:
        configs = configs_row(options, cwd)
    except BaseException as e:  # noqa: BLE001 -- run.py exits when a guard will not import
        configs = (WARN, "configs", f"the guards did not load ({type(e).__name__}: {e})", [])
    # A config that denies every command is the first thing to mend.
    return ([configs] if configs[2].startswith(DENIES_ALL) else []) + rows + \
        ([] if configs[2].startswith(DENIES_ALL) else [configs]) + terms_rows(options)


def render(rows):
    """The lines printed for rows: a row, then its detail lines indented beneath it."""
    def details(lines, depth):
        for mark, text, sub in lines:
            yield f"{'    ' * depth}{mark + ' ' if mark else '  '}{text}"
            yield from details(sub, depth + 1)
    for mark, label, text, lines in rows:
        yield f"{mark} {label:<13} {text}"
        yield from details(lines, 1)


# --- what stands beside the guards: Claude Code's sandbox and Read deny rules ---
# Report only: these are another tool's settings, read as Claude Code reads them
# (docs/design/doctor.md, "Beside the guards"); the doctor never writes them. A line says
# whether a setting is on, never that the machine is safe.

# sandbox.<key> -> (Claude Code's default, the line when on, the line when off, the mark when on).
SANDBOX = {
    "allowUnsandboxedCommands": (True, "a command the sandbox blocks may retry outside it",
                                 "a command the sandbox blocks is not retried outside it", WARN),
    "failIfUnavailable": (False, "Claude Code will not start where the sandbox cannot",
                          "where the sandbox cannot start, commands run outside it", OK),
}
# sandbox.<key> -> what it costs when on: the settings Claude Code itself names as loosening its sandbox.
LOOSENS = {
    "filesystem.disabled": "filesystem confinement is off",
    "allowNestedUserNamespaces": "sandboxed commands can get around file deny rules",
    "enableWeakerNestedSandbox": "the host's /proc is exposed",
    "enableWeakerNetworkIsolation": "the network lock is loosened",
    "allowAppleEvents": "macOS automation is not isolated",
}
UNREAD = "not read, and may override this: managed-settings.d, MDM, server-managed settings, --settings"
READ_REACH = "the Read tool and file commands Claude Code recognises, such as cat; not a script that opens the file itself"
# What a Read deny rule is checked against: (as shown, the path tried, from cwd and $HOME).
SECRETS = ((".env here", lambda cwd, h: Path(cwd) / ".env"),
           ("~/.ssh", lambda cwd, h: h / ".ssh/id_ed25519"))
READ_RULE = re.compile(r"Read(?:\((.*)\))?")


def _sandbox(layers, key):
    """(value, path) of sandbox.<key> from the highest file that sets it, (None, None) when none
    does; Unreadable when a file above any that sets it cannot be read. A false
    allowUnsandboxedCommands in the user's or managed settings holds over a project's true."""
    found = None
    for scope, path, s in layers:
        if isinstance(s, Unreadable):
            if found is None or (key == "allowUnsandboxedCommands" and scope in ("managed", "user")):
                raise s
            continue
        v = _at(s, f"sandbox.{key}")
        if not isinstance(v, bool):
            continue
        if found is None:
            found = (v, path)
        elif key == "allowUnsandboxedCommands" and v is False and scope in ("managed", "user"):
            return v, path
    return found or (None, None)


def _unread():
    """The sources above the files read that may override what the row says: ! where a drop-in is there."""
    dropins = host.managed_dropins()
    if dropins:
        return line(WARN, f"{host.tilde(dropins[0].parent)} holds {len(dropins)} file{'' if len(dropins) == 1 else 's'} "
                          "the doctor does not merge; they may override this")
    return line("", UNREAD)


def _at(settings, dotted):
    """settings[a][b]... for "a.b...", None where a step is missing or not an object."""
    for k in dotted.split("."):
        settings = settings.get(k) if isinstance(settings, dict) else None
    return settings


def _loosened(layers):
    """Detail lines for each setting that loosens a sandbox that is on: Claude Code's own list."""
    lines = []
    for key, cost in LOOSENS.items():
        try:
            v, at = _sandbox(layers, key)
        except Unreadable as e:                 # one line for the lot, not one per key
            lines.append(line(WARN, f"settings that loosen the sandbox unknown: {e}"))
            break
        if v:
            lines.append(line(WARN, f"{key} on, in {host.tilde(at)}: {cost}"))
    excluded = [c for _, _, s in layers if not isinstance(s, Unreadable)
                for c in (_at(s, "sandbox.excludedCommands") or []) if isinstance(c, str)]
    if excluded:                                # lists merge across files
        lines.append(line(WARN, f"excludedCommands: {', '.join(dict.fromkeys(excluded))} may run outside the sandbox"))
    for scope, path, s in layers:               # read from managed settings alone
        allowed = _at(s, "sandbox.enabledPlatforms") if scope == "managed" else None
        if isinstance(allowed, list) and host.platform() not in allowed:
            lines.append(line(WARN, f"enabledPlatforms excludes {host.platform()}, in {host.tilde(path)}: "
                                    "the sandbox is off on this platform"))
    return lines


def _glob(pattern):
    """A gitignore pattern as a regular expression over the path below its anchor."""
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif pattern[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return out


def _covers(rule, scope, cwd, h, path):
    """Whether a Read deny pattern, from a file of `scope`, matches `path` or a directory above it,
    anchored as Claude Code anchors it: //abs, ~/home, /the settings source, else cwd, at any depth
    for a bare name or one directory."""
    if rule in (None, ""):
        return True
    if rule.startswith("//"):
        base, rest = "/", rule[2:]
    elif rule.startswith("~/"):
        base, rest = str(h), rule[2:]
    elif rule.startswith("/"):
        base, rest = str(host.config_dir() if scope == "user" else cwd), rule[1:]
    else:
        rest = rule[2:] if rule.startswith("./") else rule
        base = str(cwd)
        if "/" not in rest.removesuffix("/**").strip("/"):
            rest = "**/" + rest
    rx = re.compile(re.escape(base.rstrip("/")) + "/" + _glob(rest.rstrip("/")))
    p = Path(path)
    return any(rx.fullmatch(str(q)) for q in (p, *p.parents))


def _read_denies(layers):
    """[(scope, [patterns, a bare Read as None])] for each file's permissions.deny, in order."""
    out = []
    for scope, _, s in layers:
        perms = s.get("permissions") if isinstance(s, dict) else None
        deny = perms.get("deny") if isinstance(perms, dict) else None
        rules = [m[1] for r in (deny if isinstance(deny, list) else ()) if isinstance(r, str)
                 for m in [READ_RULE.fullmatch(r.strip())] if m]
        out.append((scope, rules))
    return out


def _denied(found, cwd, h, path):
    """Whether any file's Read deny rules cover `path`; a later `!` rule carves out of the same file's."""
    for scope, rules in found:
        hit = False
        for r in rules:
            if r and r.startswith("!"):
                # Read from cwd even after /, ~/ or //, so such a carve-out carves nothing.
                hit = hit and (r[1:2] in ("/", "~") or not _covers(r[1:], scope, cwd, h, path))
            elif _covers(r, scope, cwd, h, path):
                hit = True
        if hit:
            return True
    return False


def beside_rows(cwd):
    """The sandbox row and the read deny row, from the settings files Claude Code reads here. A
    setting no file sets reads "unknown": a source the doctor cannot see may set it."""
    found = host.layers(cwd)
    h = host.home()
    rows = []
    try:
        on, where = _sandbox(found, "enabled")
    except Unreadable as e:
        rows.append((WARN, "sandbox", f"unknown: {e}", []))
    else:
        if on is None:
            rows.append((WARN, "sandbox", "unknown: no settings file sets sandbox.enabled; "
                                          "Claude Code's default is off (/sandbox)", []))
        elif not on:
            rows.append((WARN, "sandbox", f"off, in {host.tilde(where)}: the guards judge commands, "
                                          "nothing confines what they let through (/sandbox)", [_unread()]))
        else:
            lines = []
            for key, (default, said_on, said_off, mark_on) in SANDBOX.items():
                try:
                    v, at = _sandbox(found, key)
                except Unreadable as e:
                    lines.append(line(WARN, f"{key} unknown: {e}"))
                    continue
                if v is None:
                    lines.append(line(WARN, f"{key} unknown: no settings file sets it; Claude Code's default is "
                                            f"{'on' if default else 'off'}, so {said_on if default else said_off}"))
                else:
                    mark = mark_on if v else (OK if mark_on == WARN else WARN)
                    lines.append(line(mark, f"{key} {'on' if v else 'off'}: {said_on if v else said_off}"))
            lines += [*_loosened(found), _unread()]
            rows.append((worst([m for m, _, _ in lines]), "sandbox", f"on, in {host.tilde(where)}", lines))
    bad = [(scope, p, s) for scope, p, s in found if isinstance(s, Unreadable)]
    denies = _read_denies(found)
    n = sum(len(rules) for _, rules in denies)
    covered = {label: _denied(denies, cwd, h, at(cwd, h)) for label, at in SECRETS}
    missed = [label for label, hit in covered.items() if not hit]
    count = f" ({n} rule{'' if n == 1 else 's'})" if n else ""
    hits = [label for label, hit in covered.items() if hit]
    if not missed:
        text = f"Read deny rules cover {' and '.join(hits)}{count}"
    elif bad:                                  # deny rules merge, so only a miss is unknown
        text = f"unknown for {' or '.join(missed)}: {bad[0][2]}"
    elif hits:
        text = f"Read deny rules cover {', '.join(hits)}, not {' or '.join(missed)}{count}"
    else:
        text = f"no Read deny rule covers {' or '.join(missed)}{count}"
    rows.append((WARN if missed else OK, "read deny", text, [line("", READ_REACH)] if hits else []))
    return rows


# --- every other config, through its guard's own loader ---------------------

DENIES_ALL = "every Bash command is denied"
OWN_ENV = "read from this shell's environment; a value set only in Claude Code's settings is not seen here"
SIGNATURE_EXAMPLE = "🤖 .+ · {session}"   # a last line like `🤖 claude-opus-5-5 · high · 5a74df74`


def refused_options(options):
    """name -> why its guard refuses the value, for each installed option but the terms files,
    which have rows of their own."""
    from languette import loaders
    env = host.guard_env(options)
    own = {terms.option_name(k) for k in terms.KINDS}
    found = {k: loaders.option(k, host.env_value(v), env) for k, v in options.items()
             if isinstance(k, str) and k not in own and v is not None}
    return {k: why for k, why in found.items() if why}


def configs_row(options, cwd):
    """(mark, "configs", text, lines): each installed option, each file under .languette/, each
    of the user's own lists and each allow list in the environment judged by its guard's own
    loader. A file that does not load is a ✗ while its guard is on, since every
    Bash command is denied until it does; off, a !. An allow list its guard refuses is marked the
    same way. A file no guard reads is a !, and so is an approve_label the user's ask-first list
    and the repo's share."""
    from languette import loaders
    from languette.engine import one_line   # a repo's file supplies the loader's message
    lines, deny_all, refused = [], [], refused_options(options)
    for name, why in refused.items():
        lines.append(line(FAIL, f"{name}: {why}", line("", "to put it back to its default: languette doctor --fix")))
    if is_on("", options.get("guard_signed_comments")) and not host.env_value(options.get("signed_comments_signature") or ""):
        lines.append(line(WARN, "guard-signed-comments is on with no signed_comments_signature: only the account is checked",
                          line("", f"to check the signature too: languette config signed_comments_signature='{SIGNATURE_EXAMPLE}'")))
    env = host.guard_env(options)
    bad_allow = 0
    for name, entries, opt, why in loaders.allow_lists(env):
        if why is None:
            lines.append(line(OK, f"{name}: {', '.join(entries)}", line("", OWN_ENV)))
        elif is_on("=", options.get(opt)):
            bad_allow += 1
            lines.append(line(FAIL, f"{name}: {one_line(why)}", line("", OWN_ENV)))
        else:
            lines.append(line(WARN, f"{name}: {one_line(why)}; {opt} is off, so nothing reads it", line("", OWN_ENV)))
    try:
        files = loaders.repo_files(cwd, env)
        user = loaders.user_files(env)
        shared = loaders.shared_labels(cwd, env)
    except Exception as e:  # noqa: BLE001 -- what the doctor cannot read is a ! row
        return FAIL if bad_allow else WARN, "configs", f".languette/ could not be read ({type(e).__name__}: {one_line(str(e))})", lines
    for path, opt, why in user + files:
        where = host.tilde(path)
        mend = [line("", f"to fix: edit {where} until `languette doctor` shows it ✓, or move it aside "
                         "to stop it denying")] if (path, opt, why) in user else []
        if opt is None:
            lines.append(line(WARN, f"{where}: no guard reads it"))
        elif why is None:
            lines.append(line(OK, where))
        elif is_on("=", options.get(opt)):
            deny_all.append(where)
            lines.append(line(FAIL, f"{where}: {one_line(why)}", *mend))
        else:
            lines.append(line(WARN, f"{where}: {one_line(why)}; {opt} is off, so nothing reads it", *mend))
    for label, where in shared.items():
        names = " and ".join(host.tilde(p) for p in where)
        lines.append(line(WARN, f"approve_label '{one_line(label)}' is in both {names}: one click pays for a run of both",
                          line("", f"to fix: give one of them its own approve_label, in {host.tilde(where[-1])} "
                                   f"or {host.tilde(where[0])}")))
    if deny_all:
        return FAIL, "configs", f"{DENIES_ALL} until {', '.join(deny_all)} loads", lines
    if refused or bad_allow:
        counts = [f"{n} {what}{'' if n == 1 else 's'} its guard refuses"
                  for n, what in ((len(refused), "option"), (bad_allow, "allow list")) if n]
        return FAIL, "configs", "; ".join(counts), lines
    n = len(files)
    text = f"every option and {n} file{'' if n == 1 else 's'} under .languette/ load as their guards read them" \
        if n else "every option loads as its guard reads it; no .languette/ files"
    if user:
        text += f"; {len(user)} user list{'' if len(user) == 1 else 's'}"
    return worst([m for m, _, _ in lines]), "configs", text, lines


def fix(cwd, yes):
    """Offer each option its guard refuses back at its default, as a diff, and write it through
    `languette config` on a yes: `yes` (--fix), else y at a terminal. Exits 1 when the write fails."""
    from languette import config
    options = installed_options(cwd)
    old = {k: host.env_value(options[k]) for k in refused_options(options)}
    if not old:
        if yes:
            print(f"{OK} no option its guard refuses; nothing to write")
        return 0
    try:
        schema = config.options(config.plugin(cwd))[0]
    except config.Refused as e:
        print(f"{FAIL} {e.args[0]}: {e.args[1]}; nothing written")
        return 1
    new = {k: config.default(schema[k]) for k in old if k in schema}
    if not new:
        print(f"{FAIL} {', '.join(old)}: not in the installed plugin's options; nothing written")
        return 1
    where = host.tilde(host.user_settings())
    print(f"--- {where}\n+++ {where}")
    for k, v in new.items():
        print(f"-{k}={old[k]}\n+{k}={v}")
    if not yes:
        if not sys.stdin.isatty():
            print(f"{WARN} to write it: languette doctor --fix")
            return 0
        if not host.confirm("Write it?"):
            print(f"{WARN} left as it was")
            return 0
    return config.main(unset=list(new))


# --- guard-private-terms' files, through the guard's own loader --------------

# What each accepted re: is timed over; shown, never the verdict.
SAMPLE = Path(__file__).resolve().parent / "rules/timing-sample.md"
FIRST = 32                                 # characters of a refused line shown beneath its reason
LABELS = {"redacted": "redacted terms", "blocked": "blocked terms"}


def _terms(options):
    """(penv, kind -> (text, path, whether an option named it, the exception or None)): each terms
    file read as the guard reads it, and the environment its $NAMEs are filled from."""
    from languette.run import drive          # run.py exits when a guard will not import
    env = host.guard_env(options)
    w = world.World(env, {})
    penv = drive(terms.environment(env), w, [])
    return penv, {kind: drive(terms.read(kind, env), w, []) for kind in terms.KINDS}


def _ms(rx, text):
    start = time.perf_counter()
    rx.sub("", text)
    return (time.perf_counter() - start) * 1000


def _file_lines(kind, text, path, penv):
    """(the detail lines for a terms file that loaded, its entry count): the count, every line the
    guard would refuse with the start of that line beneath it, and its re: lines counted and timed."""
    found = list(terms.entries(text, kind, penv))
    bad = [(n, raw, item) for n, raw, item in found if isinstance(item, terms.BadTerms)]
    good = [item for _, _, item in found if isinstance(item, terms.Term)]
    count = f"{len(found)} entr{'y' if len(found) == 1 else 'ies'}"
    out = [line(WARN if not found else OK, f"{host.tilde(path)} ({count})")]
    for n, raw, err in bad:
        first = raw if len(raw) <= FIRST else raw[:FIRST - 1] + "…"
        out.append(line(FAIL, f"line {n}: {err.why}", line("", first)))
    invalid = sum(err.is_re for _, _, err in bad)
    res = sum(t.is_re for t in good) + invalid
    if res:
        try:
            import pkgutil
            sample = pkgutil.get_data("languette", "rules/timing-sample.md").decode("utf-8")
        except (OSError, AttributeError):
            sample = None
        times = [_ms(t.rx, sample) for t in good if t.is_re and t.rx] if sample is not None else []
        timed = f" (min={min(times):.2f}ms, max={max(times):.2f}ms, avg={sum(times) / len(times):.2f}ms)" \
            if times else ""
        out.append(line(FAIL if invalid else OK, f"{res} regular expression{'' if res == 1 else 's'}"
                        f"{f', {invalid} invalid' if invalid else ''}{timed}"))
    return out, count


def terms_rows(options):
    """A row per terms file, as the guard would read it: the entries in it counted, each line it
    would refuse named, its re: lines timed; what loads but is empty is a !; what does not load is
    a ✗, since every public post is denied until it does; off, the files are reported and nothing
    is a ✗."""
    on = is_on("=", options.get("guard_private_terms"))
    penv, read = _terms(options)
    rows = []
    for kind, label in LABELS.items():
        text, path, named, err = read[kind]
        option, where = terms.option_name(kind), host.tilde(path)
        if err:
            why = "is a directory" if isinstance(err, ValueError) and os.path.isdir(path) else terms.why_not(err)
            until = "does" if why == "does not exist" else "is fixed"
            text_ = (f"{option} is {where}, which {why}: every public post is denied until it {until}" if named
                     else f"{where} {why}: every public post is denied until it {until}")
            rows.append((FAIL if on else WARN, label, text_ if on else f"off, and {where} {why}", []))
        elif text is None and not on:
            rows.append((OK, label, f"off, and none at {where}", []))
        elif text is None and kind == "redacted":
            rows.append((WARN, label, f"none at {where}: nothing is redacted",
                         [line(WARN, "run `languette doctor --init-redacted-terms` to write the defaults")]))
        elif text is None:
            rows.append((WARN, label, f"none at {where}, and {option} is unset: no term is blocked", []))
        else:
            lines, count = _file_lines(kind, text, path, penv)
            if on:
                rows.append((worst([m for m, _, _ in lines]), label, "enabled", lines))
            else:
                bad = any(m == FAIL for m, _, _ in lines)
                rows.append((WARN if bad else OK, label, f"off, and {where} ({count})", []))
    return rows


def _loaded(kind, text, path, penv):
    """The kind's terms, or None after printing each line the guard would refuse."""
    found = list(terms.entries(text, kind, penv))
    bad = [item for _, _, item in found if isinstance(item, terms.BadTerms)]
    for err in bad:
        print(f"{FAIL} {host.tilde(path)} {err}")
    return None if bad else [item for _, _, item in found]


def redact(file, options):
    """Print `file`, stdin for none or "-", as a post would leave through the files as loaded, then
    which blocked terms it holds. Exits 1 when any, or when a file would not load."""
    try:
        text = sys.stdin.read() if file in (None, "-") else Path(file).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        print(f"{FAIL} {file} {terms.why_not(e)}")
        return 1
    penv, read = _terms(options)
    loaded = {}
    for kind, (body, path, _, err) in read.items():
        if err:
            print(f"{FAIL} {host.tilde(path)} {terms.why_not(err)}")
            return 1
        loaded[kind] = [] if body is None else _loaded(kind, body, path, penv)
        if loaded[kind] is None:
            return 1
    print(terms.redact(text, terms.pairs(loaded["redacted"])).rstrip("\n"))
    found = terms.hits(text, loaded["blocked"])
    print("blocked: " + (terms.named(found) if found else "none"))
    return 1 if found else 0


def _defaults():
    return terms.defaults(terms.shipped_text())


def write_initial(kind, env):
    """(mark, text): write the kind's file where the guard reads it, the redacted file with every
    default, the blocked one with a header and no terms; None where a file is already there.
    `env` is the guard's environment, the installed options in it (_env, or the hook's own)."""
    path, _ = terms.where(kind, env)
    if not path or os.path.lexists(path):
        return None
    where = host.tilde(path)
    if kind == "redacted":
        groups = _defaults()
        body, what = terms.initial(groups), f"{len(groups)} defaults"
    else:
        body = terms.header("blocked") + "\n# A term that denies a whole public post: find, a message for the agent, comment.\n"
        what = "no terms yet"
    try:
        world.write_new(path, body)
    except FileExistsError:
        return None
    except OSError as e:
        return FAIL, f"{where} cannot be written ({e.strerror or e})"
    return OK, f"wrote {where} ({what})"


def default_terms_rows(options):
    """[(mark, label, text)]: the default redacted terms file written where the plugin's
    `options` say the guard reads it, as --init-redacted-terms does; a file already there is left
    alone and says nothing."""
    env = host.guard_env(options)
    if not terms.where("redacted", env)[0]:
        return []
    done = write_initial("redacted", env)
    return [(done[0], "redacted terms", done[1])] if done else []


def init(kind, options):
    """Write the kind's file, never over one that exists."""
    env = host.guard_env(options)
    done = write_initial(kind, env)
    if done is None:
        path, _ = terms.where(kind, env)
        repair = "; to repair it: languette doctor --restore-redacted-terms" if kind == "redacted" else ""
        done = FAIL, f"{host.tilde(path)} exists{repair}"
    print(f"{done[0]} {done[1]}")
    return 1 if done[0] == FAIL else 0


def restore(options):
    """Repair the defaults in the redacted terms file: show the diff, write it on a yes."""
    import difflib
    path, _ = terms.where("redacted", host.guard_env(options))
    where = host.tilde(path)
    try:
        text = Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        print(f"{FAIL} none at {where}; to create it: languette doctor --init-redacted-terms")
        return 1
    except (OSError, UnicodeDecodeError) as e:
        print(f"{FAIL} {where} {terms.why_not(e)}")
        return 1
    new, notes = terms.restore(text, _defaults())
    for note in notes:
        print(f"{WARN if 'edited' in note else OK} {note}")
    if new == text:
        print(f"{OK} {where} holds every default as it is now; nothing to write")
        return 0
    sys.stdout.writelines(difflib.unified_diff(text.splitlines(True), new.splitlines(True), where, where))
    if not host.confirm("Write it?"):
        print(f"{WARN} {where} left as it was")
        return 0
    # Whole or untouched: a cut-off write would leave the only file that redacts half gone.
    tmp = f"{path}.{os.getpid()}.tmp"
    try:
        Path(tmp).write_text(new, encoding="utf-8")
        os.replace(tmp, path)
    except OSError as e:
        print(f"{FAIL} {where} cannot be written ({e.strerror or e})")
        return 1
    print(f"{OK} wrote {where}")
    return 0


def main(args=None):
    """`args`: the parsed doctor options (redact, init_redacted_terms, init_blocked_terms,
    restore_redacted_terms, fix); none runs the checks, then offers the fix for any option its
    guard refuses."""
    try:
        sys.stdout.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass
    try:
        cwd = os.getcwd()
    except OSError as e:
        print(f"{FAIL} {'doctor':<13} the current directory is unreadable ({e.strerror or e})")
        return 1
    if args is not None:
        if args.redact is not False:
            return redact(args.redact, installed_options(cwd))
        if args.init_redacted_terms:
            return init("redacted", installed_options(cwd))
        if args.init_blocked_terms:
            return init("blocked", installed_options(cwd))
        if args.restore_redacted_terms:
            return restore(installed_options(cwd))
        if args.fix:
            return fix(cwd, True)
    rows = check(cwd)
    for text in render(rows):
        print(text)
    problems = sum(mark == FAIL for mark, _, _, _ in rows)
    code = 1 if problems else 0
    print(f"{problems} problem{'' if problems == 1 else 's'}; exit {code}")
    return max(code, fix(cwd, False))
