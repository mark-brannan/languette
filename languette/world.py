"""The one module that touches the disk, subprocesses, the clock or the network.

The runner (run.py) holds one World per payload and asks it for each Need a
guard yields (languette.verdict.Need lists the kinds), then, after the verdict,
does each Act (languette.verdict.Act) and spends what the findings ask for
(languette.verdict.spend). World owns the budget: one timeout per kind of
fact, the ruleset cache, the wait before an approval is spent.
Standard library only.
"""

import fcntl
import glob
import json
import os
import re
import shutil
import socket
import stat
import subprocess
import tempfile
import time
from datetime import datetime
from urllib.parse import quote, urlsplit

from languette import paths
from languette import scan as sw, terms
from languette.verdict import short

GIT_TIMEOUT = 5
FORGE_TIMEOUT = 10
PR_LIST_TIMEOUT = 25                # past the `timeout 20` guard-git-stacked-base wraps gh pr list in
SPENT = ".languette-ask"            # appended to the transcript path: the spends' log, never read
# Seconds the approvals spend waits before its last read: past Claude Code's
# transcript write timer (100 ms), so a call queued before this hook began is on disk.
# An assumption about Claude Code, observed and not pinned to a version or its source:
# a call's tool_use reaches the transcript before, or within this long of, its
# PreToolUse hooks starting. Re-check it when Claude Code moves; if it fails, two
# parallel calls can both read one yes and both be let through.
SETTLE = 0.2
RECORDS = "decisions.jsonl"         # under $XDG_STATE_HOME/languette
RECORDS_MAX = 8 << 20               # bytes; past it the file becomes .1, the old .1 goes
RECORDS_WAIT = 0.1                  # seconds a writer waits on the lock before dropping its record
# A control character: never written into a record line, never read from one.
_CTRL = re.compile(r"[\x00-\x1f\x7f]")
KINDS = frozenset("git forge-api pr-list which read path physical clock ruleset-cache approvals worktree run door "
                  "send-state hostname".split())
ACTS = {"ruleset-keep": "_ruleset_keep", "send-keep": "_send_keep", "worktree-keep": "_wt_keep",
        "worktree-leave": "_wt_leave", "door-open": "_door_open", "door-spend": "_door_spend",
        "terms-init": "_terms_init", "send-fail": "_send_fail"}
# What the runner spends after the verdict (languette.verdict.spend), kind -> method.
SPENDS = {"approvals": "_claim", "door": "_door_take"}
DOOR = "languette-guard-github-issues."   # + the session id, under $TMPDIR
SEND_STATE = "languette-guard-cross-session-send."   # + session id, under $TMPDIR
SEND_SUBAGENTS_MAX = 500            # names and ids kept per session; the oldest go first
# What a failed write, or a first write that is not a session start, leaves:
# no subagents known, the door open.
SEND_LOST = '{"subagents": [], "read": "an unknown tool (this session\'s state was lost)"}'
# What a state hook that crashed or objected leaves, as hooks.json's sh fallback does.
SEND_FAILED = '{"subagents": [], "read": "an unknown tool (a state hook failed)"}'


class World:
    def __init__(self, env, payload):
        self.env, self.payload = env, payload
        self._seen = None                      # the transcripts' History (scan), read once
        self._logins = None                    # tea's logins, read once (None: not yet)
        # (payload, door open) -> ({label: runs}, door taken): what the runner would have spent
        # for a past call (run.py sets it); the approvals replay asks it of each.
        self.wants_of = None
        self.door_tools = None                 # the tool-name pattern of a call that can take the door (run.py)
        self._wants = {}                       # (past call, door open) -> wants_of's answer

    def answer(self, need):
        if need.kind not in KINDS:
            raise ValueError(f"no such fact: {need!r}")
        return getattr(self, "_" + need.kind.replace("-", "_"))(*need.args)

    # --- facts -----------------------------------------------------------

    def _stdout(self, argv, cwd, timeout):
        """The stripped stdout of `argv` when it exits 0 with some, else None."""
        try:
            r = subprocess.run(argv, cwd=cwd, env=self.env, capture_output=True, text=True,
                               timeout=timeout, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError):
            return None
        out = r.stdout.strip()
        return out if r.returncode == 0 and out else None

    def _git(self, prog, cwd, *argv):
        return self._stdout([prog, *argv], cwd, GIT_TIMEOUT)

    def _forge_api(self, forge, host, path):
        """(HTTP status, parsed body) for the API `path` on `forge` (a scan.FORGES
        key) at `host`, asked through the forge's client; (None, None) when it
        cannot say. The client's own host needs no --hostname."""
        row = sw.FORGES[forge]
        if row["server"] == "login":
            return self._login_api(row["cli"], host, path)
        argv = [row["cli"], "api", *(() if host == row["host"] else ("--hostname", host)), path]
        try:
            r = subprocess.run(argv, env=self.env, capture_output=True, text=True,
                               timeout=FORGE_TIMEOUT, stdin=subprocess.DEVNULL)
            body = json.loads(r.stdout)
        except (OSError, subprocess.SubprocessError, ValueError):
            return None, None
        if r.returncode == 0:
            return 200, body
        # gh puts the status in the body; GitLab leads its message with it ("404 Not Found").
        said = body.get("status") or str(body.get("message") or "")[:3] if isinstance(body, dict) else ""
        return (int(said), body) if isinstance(said, str) and said.isdigit() else (None, None)

    def _tea_logins(self):
        """tea's logins, read once per World: a list of dicts, [] when it cannot say."""
        if self._logins is None:
            try:
                logins = json.loads(self._stdout(["tea", "logins", "list", "--output", "json"], None, FORGE_TIMEOUT) or "")
            except ValueError:
                logins = None
            self._logins = [l for l in logins if isinstance(l, dict)] if isinstance(logins, list) else []
        return self._logins

    def _login_api(self, cli, host, path):
        """_forge_api through a client that names a server by its login, not its host (tea),
        and exits 0 whatever the status: the first login whose URL is on `host`, and the
        status from the line --include writes to stderr."""
        def on_host(l):
            try:                           # a URL urlsplit refuses (an unclosed IPv6 bracket) is on no host
                return (urlsplit(str(l.get("url") or "")).hostname or "") == host
            except ValueError:
                return False
        login = next((l["name"] for l in self._tea_logins() if isinstance(l.get("name"), str) and l["name"]
                      and on_host(l)), None)
        if login is None:
            return None, None
        try:
            r = subprocess.run([cli, "api", "--include", "--login", login, path], env=self.env,
                               capture_output=True, text=True, timeout=FORGE_TIMEOUT, stdin=subprocess.DEVNULL)
            body = json.loads(r.stdout)
        except (OSError, subprocess.SubprocessError, ValueError):
            return None, None
        status = re.search(r"^HTTP/[0-9.]+ ([0-9]{3})\b", r.stderr, re.M)
        return (int(status[1]), body) if r.returncode == 0 and status else (None, None)

    def _pr_list(self, cwd, *argv):
        return self._stdout(list(argv), cwd, PR_LIST_TIMEOUT)

    def _hostname(self):
        return socket.gethostname()

    def _which(self, name):
        return shutil.which(name, path=os.pathsep.join(os.get_exec_path(self.env)))

    def _read(self, path, limit=None, tail=False):
        """The text of the regular file `path`. Opened non-blocking, so a FIFO
        cannot stall the hook into its timeout; a file that is not regular, or
        is past `limit` bytes, is a ValueError naming why, and one that is not
        UTF-8 the UnicodeDecodeError. With `tail`, a file past `limit` is not
        refused: its last `limit` bytes are read, from the first whole line in them."""
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise ValueError("is not a regular file")
        except BaseException:
            os.close(fd)
            raise
        with os.fdopen(fd, "rb") as f:
            cut = False
            if tail and limit is not None:     # the end as it is now: a file that grew since fstat is still not refused
                end = f.seek(0, os.SEEK_END)
                cut = end > limit
                if cut:                        # one byte before: a line that starts at the cut is whole
                    f.seek(end - limit - 1)
                else:
                    f.seek(0)
            data = f.read(-1 if limit is None else limit + 1)
        if cut:
            return data.partition(b"\n")[2].decode("utf-8")
        if limit is not None and not tail and len(data) > limit:
            raise ValueError(f"is over {limit} bytes")
        return data.decode("utf-8")

    def _path(self, op, path):
        if op not in ("isdir", "isfile", "islink", "exists", "lexists", "realpath"):
            raise ValueError(f"no path fact {op!r}")
        return getattr(os.path, op)(path)

    def _physical(self, p):
        rest = ""
        while p != "/" and not os.path.lexists(p):
            head, _, base = p.rpartition("/")
            rest = "/" + base + rest
            p = head or "/"
        r = os.path.realpath(p)
        return ("" if r == "/" else r) + rest

    def _run(self, cwd, timeout, *argv):
        r = subprocess.run(list(argv), cwd=cwd, env=self.env, capture_output=True, timeout=timeout,
                           stdin=subprocess.DEVNULL)
        dec = lambda b: b.decode("utf-8", "surrogateescape")
        return r.returncode, dec(r.stdout), dec(r.stderr)

    def _session_file(self, prefix, session):
        return paths.session_file(self.env, prefix, session)

    def _door_file(self, session):
        return self._session_file(DOOR, session)

    def _door_spend(self, session):
        door = self._door_file(session)
        for f in (door, door + ".held"):
            try:
                os.unlink(f)
            except FileNotFoundError:
                pass

    def _door_open(self, session):
        self._door_spend(session)
        os.close(os.open(self._door_file(session), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))

    def _door(self, session):
        """guard-github-issues' door for one session, read: a file under $TMPDIR
        that a human turn opens (the door-open act), one identifier write claims
        after the verdict (the door spend, _door_take), and the write's post hook
        spends (door-spend). True when the door stands open; else the id the
        standing claim holds ("" when there is none)."""
        door = self._door_file(session)
        held = door + ".held"
        if os.path.lexists(door):
            return True
        if not os.path.isfile(held):
            return ""
        try:
            with open(held, encoding="utf-8", errors="replace") as f:
                return f.read()
        except OSError:
            return ""

    def _door_take(self, op, session, call):
        """The door spend: `claim` takes the open door for this call, `take` the
        standing claim over; True when this call won it, False when another did
        first. A taker renames the file to a name of its own (atomic: one racer
        wins) and stamps its id in a file made fresh, so a link planted at the
        door or the claim is removed, never written through."""
        door = self._door_file(session)
        if op == "claim":
            return self._take(door, door, call)
        if op == "take":
            return self._take(door + ".held", door, call)
        raise ValueError(f"no door op {op!r}")

    @staticmethod
    def _take(src, door, call):
        mine, held = f"{door}.claim.{os.getpid()}", door + ".held"
        try:
            os.rename(src, mine)
        except OSError:
            return False
        for f in (mine, held):
            try:
                os.unlink(f)
            except FileNotFoundError:
                pass
        fd = os.open(mine, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(call)
        os.rename(mine, held)
        return True

    def _clock(self):
        return time.time()

    def _ruleset_file(self, slug, branch):
        base = self.env.get("XDG_CACHE_HOME") or os.path.join(self.env.get("HOME") or "/", ".cache")
        return os.path.join(base, "languette", "rulesets", slug, quote(branch, safe=""))

    def _ruleset_cache(self, slug, branch):
        f = self._ruleset_file(slug, branch)
        try:
            with open(f) as fh:
                return os.fstat(fh.fileno()).st_mtime, fh.read().strip()
        except (OSError, ValueError):              # unreadable or garbled: a miss
            return None

    def _ruleset_keep(self, slug, branch, text):
        f = self._ruleset_file(slug, branch)
        try:
            os.makedirs(os.path.dirname(f), exist_ok=True)
            with open(f, "w") as fh:
                fh.write(text + "\n")
        except OSError:
            pass                               # a cache that can't be written only costs a later ask

    # --- guard-worktrees' per-session record -----------------------------
    # ${TMPDIR:-/tmp}/languette-guard-worktrees.<session>[.<agent>] lists the
    # toplevels this session reached by a vouched route, one "<top>\t<inode of
    # top/.git>" per line; <record>.arrive is what the previous call left for
    # this one, an `add<TAB><path>` line among it for a `git worktree add`.
    # Every failure to read or write leaves the guard's rule as strict as the
    # cwd alone.

    def _worktree(self, op, *args):
        if op not in ("arrive", "kept", "recorded", "scratchpad"):
            raise ValueError(f"no worktree fact {op!r}")
        return getattr(self, "_wt_" + op)(*args)

    @staticmethod
    def _wt_mine(f):
        """A regular file owned by this user, not a symlink."""
        try:
            st = os.lstat(f)
        except OSError:
            return False
        return os.path.isfile(f) and not os.path.islink(f) and st.st_uid == os.geteuid()

    @staticmethod
    def _wt_inode(top):
        try:
            return os.stat(os.path.join(top, ".git")).st_ino
        except OSError:
            return None

    @staticmethod
    def _wt_made_since(top, since):
        """The inode of top/.git when it is a regular gitfile changed no earlier
        than `since` (ns, the same kernel clock), else None."""
        try:
            st = os.lstat(os.path.join(top, ".git"))
            if not stat.S_ISREG(st.st_mode) or st.st_ctime_ns < since:
                return None
            with open(os.path.join(top, ".git"), "rb") as f:
                return st.st_ino if f.read(8) == b"gitdir: " else None
        except OSError:
            return None

    def _wt_arrive(self, rec, own_top):
        """(usable, adopt): the record is this user's; and this call reached
        `own_top` by a vouched route (the session's first call, or an arrival
        the previous call left: `enter`, or a path under own_top). The arrival
        is consumed exactly once; an `add` line in it is recorded now if a
        gitfile made since the arrival was left stands at its path, and is
        otherwise dropped."""
        adopt = False
        if not os.path.lexists(rec):
            try:                               # O_EXCL: two first calls racing must not truncate each other
                os.close(os.open(rec, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600))
                adopt = True
            except OSError:
                pass
        if not self._wt_mine(rec):
            return False, False
        arrival, lines, left = rec + ".arrive", [], None
        if self._wt_mine(arrival):
            try:
                left = os.lstat(arrival).st_ctime_ns
                with open(arrival, encoding="utf-8") as f:
                    lines = f.read().splitlines()
            except (OSError, UnicodeDecodeError):
                lines = []
        for a in lines:
            if a.startswith("add\t"):
                top = a[4:]
                ino = None if _CTRL.search(top) or not top.startswith("/") else self._wt_made_since(top, left)
                if ino is not None:
                    self._wt_append(rec, top, ino)
            elif own_top and not adopt and (a == "enter" or (a and (a + "/").startswith(own_top + "/"))):
                adopt = True
        try:
            os.unlink(arrival)
        except OSError:
            pass
        return True, adopt

    def _wt_kept(self, rec):
        """The record exists and is this user's: guard-worktrees has seen this session."""
        return self._wt_mine(rec)

    def _wt_recorded(self, rec, top):
        if not self._wt_mine(rec):
            return False
        ino = self._wt_inode(top)
        if ino is None:
            return False
        try:
            with open(rec, encoding="utf-8") as f:
                return f"{top}\t{ino}" in f.read().splitlines()
        except OSError:
            return False

    def _wt_keep(self, rec, top):
        ino = self._wt_inode(top)
        if ino is not None:
            self._wt_append(rec, top, ino)

    @staticmethod
    def _wt_append(rec, top, ino):
        """One "<top>\t<ino>" line; a top with a control character is never written."""
        if _CTRL.search(top):
            return
        try:
            with open(rec, "a", encoding="utf-8") as f:
                f.write(f"{top}\t{ino}\n")
        except OSError:
            pass

    @staticmethod
    def _wt_leave(rec, text):
        """Create <rec>.arrive afresh, private, never following a link left at that name."""
        f = rec + ".arrive"
        try:
            os.unlink(f)
        except FileNotFoundError:
            pass
        except OSError:
            return
        try:
            fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except OSError:
            return
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")

    def _wt_scratchpad(self, sid):
        """The session's scratchpad directory, or None."""
        for root in paths.host_tmp_roots(self.env):
            for d in sorted(glob.glob(os.path.join(glob.escape(root), "claude-*", "*", glob.escape(sid), "scratchpad"))):
                if os.path.isdir(d):
                    return d
        return None

    def _call(self):
        call = self.payload.get("tool_use_id")
        return call if isinstance(call, str) and call else None

    def _replay(self, labels):
        """({label: the yeses this call may still spend}, {yes id: the call that spent it}),
        from the transcripts alone, by the credit rule: the user's yeses to each of `labels`,
        less those spent by the calls after them and before this one, in transcript order
        (scan), whose result does not show they never ran. A call with no
        result yet counts as spent. What a past call spent is what the runner would have
        spent for it (self.wants_of): every guard's labels at once, one yes per run, the
        oldest first, and a yes that answered two labels spent for both. A past issue write
        that took the human turn's door spent no yes. Raises OSError when the payload names
        no transcript or it cannot be read."""
        if self.wants_of is None:
            raise ValueError("no runner to replay the past calls with")
        hist = self._scan()
        own = hist.own(self._call())
        pool, used, door = {label: [] for label in labels}, {}, False
        for key, kind, *rest in hist.events:
            if key >= own:
                break
            if kind == "prompt":
                door = True
            elif kind == "yes":
                ask_id, answer = rest
                for label in labels:
                    if _said(answer, label):
                        pool[label].append(ask_id)
            elif kind == "call" and rest[0] not in hist.never_ran and (
                    any(pool.values()) or (door and self._may_take_door(rest[1]))):
                if (rest[0], door) not in self._wants:     # the spend's second read judges none again
                    self._wants[rest[0], door] = self.wants_of(self._past(*rest), door)
                wants, took = self._wants[rest[0], door]
                door = door and not took
                picks = {i for label, n in wants.items() if label in pool for i in pool[label][:n]}
                for i in picks:
                    used[i] = rest[0]
                for label in pool:
                    pool[label] = [i for i in pool[label] if i not in picks]
        return pool, used

    def _may_take_door(self, tool):
        """Whether a past call of this tool could have taken the door; without the
        runner's pattern (door_tools), any call could."""
        return self.door_tools is None or self.door_tools.match(tool or "") is not None

    def _past(self, call, name, inp, cwd):
        """The PreToolUse payload a past call was judged on, as near as the transcript gives it."""
        p = {k: self.payload[k] for k in ("session_id", "transcript_path", "permission_mode") if k in self.payload}
        return {**p, "hook_event_name": "PreToolUse", "tool_name": name, "tool_input": inp, "tool_use_id": call,
                "cwd": cwd if isinstance(cwd, str) and cwd else self.payload.get("cwd")}

    def _approvals(self, wants):
        """The approvals this tool call may spend, per label of `wants`
        ({approve_label: runs}): the user's yeses, less the ones earlier calls spent
        (_replay). Read only, and nothing is written. Raises OSError when the payload
        names no transcript or it cannot be read."""
        return self._replay(wants)[0]

    def _claim(self, wants):
        """The approvals spend: True when every label of `wants` ({approve_label:
        runs}, every asking guard's together) still has its runs' worth, False when
        one fell short (a parallel call spent it since the guard looked). The
        transcript is the record of the spend, this call's tool_use and result in
        it. The read waits SETTLE first, past Claude Code's transcript write timer,
        and reads afresh, so a parallel call queued before this hook began is on
        disk and counts, and of two the earlier in transcript order wins. Raises
        OSError as _approvals does. A spend is then logged (_log_spend)."""
        time.sleep(SETTLE)
        self._seen = None
        approved = self._replay(wants)[0]
        if short(approved, wants):
            return False
        self._log_spend(wants, approved)
        return True

    def _log_spend(self, wants, approved):
        """Append what this call spent to <transcript>.languette-ask, one JSON line per
        yes: a log, which no guard reads. Whole lines, under an exclusive lock. Raises
        OSError when it cannot be written: the runner denies a spend it cannot record."""
        call, now = self._call(), time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        lines = "".join(json.dumps({"t": now, "label": label, "approval": i, "call": call}) + "\n"
                        for label, n in wants.items() for i in approved[label][:n])
        fd = os.open(self._transcript() + SPENT, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.write(lines)

    def _send_file(self, session):
        return self._session_file(SEND_STATE, session)

    def _send_state(self, session):
        """guard-cross-session-send's state for `session`: {"subagents": [the
        names and ids of this session's subagents], "read": the tool that read
        untrusted content in this session, or None}. Raises OSError or
        ValueError when it is missing, a link, someone else's, open to others,
        or garbled."""
        fd = os.open(self._send_file(session), os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, encoding="utf-8") as f:
            _own(f)
            fcntl.flock(f, fcntl.LOCK_SH)
            st = json.load(f)
        if not (isinstance(st, dict) and isinstance(st.get("subagents"), list)
                and (st.get("read") is None or isinstance(st.get("read"), str))):
            raise ValueError("guard-cross-session-send state has the wrong shape")
        return st

    def _send_keep(self, session, op, arg):
        """Update that state under an exclusive lock: op "clear" writes a closed
        door with no subagents (a new or cleared session), "read" opens it naming `arg`, "names"
        records the subagent names and ids in `arg`. Only "clear" makes a
        closed door: a file another op creates starts as SEND_LOST. A link
        planted at the path is removed, never written through. A write that
        fails leaves SEND_LOST in its place where it can."""
        path = self._send_file(session)
        try:
            if os.path.islink(path):
                os.unlink(path)
            fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "r+", encoding="utf-8") as f:
                _own(f)
                fcntl.flock(f, fcntl.LOCK_EX)
                text = f.read()
                try:
                    st = json.loads(text) if text.strip() else None
                except ValueError:
                    st = None
                if not isinstance(st, dict) or not isinstance(st.get("subagents"), list):
                    st = json.loads(SEND_LOST)
                if op == "clear":
                    st = {"subagents": [], "read": None}   # a fresh context has no subagents yet
                elif op == "read":
                    st["read"] = arg
                elif op == "names":
                    st["subagents"] = ([s for s in st["subagents"] if s not in arg] + list(arg))[-SEND_SUBAGENTS_MAX:]
                else:
                    raise ValueError(f"no send-keep op {op!r}")
                f.seek(0)
                f.truncate()
                f.write(json.dumps(st) + "\n")
        except Exception:
            try:
                os.unlink(path)
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                with os.fdopen(fd, "w") as f:
                    f.write(SEND_LOST + "\n")
            except OSError:
                pass
            raise

    def _send_fail(self, session):
        """Replace that state with SEND_FAILED, made afresh: a link planted at the path is
        removed, never written through."""
        path = self._send_file(session)
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(SEND_FAILED + "\n")

    # --- acts ------------------------------------------------------------

    def _terms_init(self):
        """Write the default redacted terms file where the guard reads it, when none is there,
        as `languette doctor --init-redacted-terms` does. The plugin's options are in this environment."""
        path, _ = terms.where("redacted", self.env)
        if not path or os.path.lexists(path):
            return
        write_new(path, terms.initial(terms.defaults(self._read(terms.DEFAULTS))))

    def act(self, a):
        """Do one Act. Silent on any failure: an act comes after the verdict and
        never changes it."""
        try:
            getattr(self, ACTS[a.kind])(*a.args)
        except Exception:  # noqa: BLE001
            pass

    def spend(self, kind, *args):
        """Spend one thing a finding asked for (SPENDS): True when it is spent,
        False when a parallel call took it first. Unlike an act, it raises: the
        runner turns a spend that fails into a deny."""
        return getattr(self, SPENDS[kind])(*args)

    def keep(self, rec):
        """Append one decision record (languette.record). Silent on any failure:
        a record never changes the verdict, nor holds it up past RECORDS_WAIT.
        Lines go in whole under an exclusive lock, so parallel hooks cannot
        interleave them; rotation happens under the same lock, and a writer that
        waited on a file rotated away from it reopens rather than rotating the
        new one."""
        try:
            base = self.env.get("XDG_STATE_HOME") or os.path.join(self.env["HOME"], ".local", "state")
            d = os.path.join(base, "languette")
            os.makedirs(d, mode=0o700, exist_ok=True)
            if os.stat(d).st_mode & 0o077:
                os.chmod(d, 0o700)             # made before, by hand or an older umask
            path = os.path.join(d, RECORDS)
            line = (json.dumps(rec, separators=(",", ":")) + "\n").encode("utf-8", "surrogatepass")
            deadline = time.monotonic() + RECORDS_WAIT
            while True:
                fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
                try:
                    while True:
                        try:
                            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                            break
                        except BlockingIOError:
                            if time.monotonic() > deadline:
                                return             # a stuck holder costs this record, not the call
                            time.sleep(0.002)
                    st = os.fstat(fd)
                    try:
                        moved = os.stat(path).st_ino != st.st_ino   # rotated while we waited
                    except FileNotFoundError:
                        moved = True               # rotated, and the new file not made yet
                    if moved:
                        if time.monotonic() > deadline:
                            return
                        continue
                    if st.st_mode & 0o077:
                        os.fchmod(fd, 0o600)
                    if st.st_size + len(line) > RECORDS_MAX and st.st_size:
                        os.replace(path, path + ".1")
                        continue               # to the new file, which this writer makes
                    done = 0
                    try:
                        while done < len(line):
                            done += os.write(fd, line[done:])
                    except OSError:
                        os.ftruncate(fd, st.st_size)   # no half line for the next writer to join
                    return
                finally:
                    os.close(fd)
        except Exception:  # noqa: BLE001
            pass

    # --- the transcript --------------------------------------------------

    def _transcript(self):
        tp = self.payload.get("transcript_path")
        if not isinstance(tp, str) or not tp:
            raise OSError("the payload has no transcript_path")
        return tp

    def _scan(self):
        if self._seen is None:
            self._seen = scan(self._transcript())
        return self._seen


def write_new(path, text):
    """Write `text` to `path` whole and private (0600), never over a file there: a temp file
    beside it, linked into place (atomic, and refusing a file another session wrote first), and
    removed whatever happens. Raises FileExistsError when a file is there first, OSError when
    it cannot be written."""
    d = os.path.dirname(path) or "."
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=os.path.basename(path) + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            os.fchmod(f.fileno(), 0o600)
            f.write(text)
        os.link(tmp, path)
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def _own(f):
    """Refuse a state file another user made, or one others may write: on a
    shared /tmp it could have been planted to say the door is closed."""
    st = os.fstat(f.fileno())
    if st.st_uid != os.geteuid() or st.st_mode & 0o022:
        raise PermissionError("guard-cross-session-send state is not this user's alone")


# --- reading a transcript ---------------------------------------------------

def _text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(_text(c.get("text") if isinstance(c, dict) else c) for c in content)
    return ""


def _questions(inp):
    qs = inp.get("questions") if isinstance(inp, dict) else None
    return [q["question"] for q in qs or () if isinstance(q, dict) and isinstance(q.get("question"), str)]


def _said(answer, label):
    """Did the user answer one of the ask's questions with exactly `label`? Only
    the answer side counts: the question is the agent's text and may quote the
    label. Claude Code records the answers structured beside the result; the
    result text, `"<question>"="<answer>"` pairs, is read only for a
    one-question ask, where no question can embed another's pair."""
    questions, structured, text = answer
    if structured is not None:
        return any(structured.get(q) == label for q in questions)
    if len(questions) != 1:
        return False
    return re.search(r'(?:^|: )' + re.escape(f'"{questions[0]}"="{label}"') + r'(?:\.|$)', text, re.M) is not None


# A call that never ran, by the result Claude Code records for it: the user
# declined the prompt, a hook or the classifier denied it, or a languette guard
# did. Any other error is a call that ran and failed, and keeps its click.
_REFUSED = re.compile(r"(?:The user doesn't want to proceed with this tool use|PreToolUse:|"
                      r"Permission for this action was denied|(?:languette|ask-first|guard-[a-z0-9-]+): )")


def _never_ran(rec, c):
    return rec.get("toolUseResult") == "User rejected tool use" or _REFUSED.match(_text(c.get("content"))) is not None


class History:
    """A session's transcripts, read once (scan): `events`, each (key, kind, ...) in
    transcript order, one of

        prompt                        a human's turn (origin.kind human), which opens
                                      guard-github-issues' door
        yes     ask id, answer        an AskUserQuestion the user answered: (questions,
                                      structured answers or None, result text)
        call    id, name, input, cwd  any other tool call

    and `never_ran`, the ids of calls whose result shows they never ran. A key is
    (time, file, line, block): the entry's timestamp, or the last one before it in its
    file, so the main transcript and each subagent's interleave as they were made."""

    __slots__ = ("events", "never_ran", "calls")

    def __init__(self, events, never_ran, calls):
        self.events, self.never_ran, self.calls = events, never_ran, calls

    def own(self, call):
        """Where `call` stands in the order: its tool_use's key, or now when the
        transcript does not show it yet, so every entry on disk comes before it."""
        return self.calls.get(call) or (time.time(), -1, -1, -1)


def transcripts(transcript):
    """The session's transcript files: the main one, then each subagent's
    (<transcript, less .jsonl>/subagents/*.jsonl), by name."""
    base = transcript[:-len(".jsonl")] if transcript.endswith(".jsonl") else transcript
    return [transcript] + sorted(glob.glob(os.path.join(glob.escape(base), "subagents", "*.jsonl")))


def _when(rec, last):
    ts = rec.get("timestamp")
    if isinstance(ts, str):
        try:
            return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
        except ValueError:
            pass
    return last


def _prompt(rec, content):
    """A human's own turn: not a tool result, not Claude Code's meta text. Claude Code
    2.1.319 and 2.1.321 mark an interactive turn `origin.kind` human and a notification
    with another kind; a headless or older transcript has no `origin`, and there the
    shape stands: a user record, not meta, with no tool result."""
    origin = rec.get("origin")
    return (rec.get("type") == "user" and (origin is None or isinstance(origin, dict) and origin.get("kind") == "human")
            and not rec.get("isMeta") and not any(isinstance(c, dict) and c.get("type") == "tool_result"
                                                  for c in (content if isinstance(content, list) else ())))


def scan(transcript):
    """The History of the session whose main transcript is `transcript`. Raises
    OSError when that file cannot be read; a subagent's file gone since it was
    listed is skipped."""
    asks, events, never_ran, calls = {}, [], set(), {}
    for rank, path in enumerate(transcripts(transcript)):
        try:
            f = open(path, encoding="utf-8")
        except FileNotFoundError:
            if not rank:
                raise
            continue
        t = float("-inf")
        with f:
            for n, line in enumerate(f):
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(rec, dict):
                    continue
                t = _when(rec, t)
                msg = rec.get("message")
                content = msg.get("content") if isinstance(msg, dict) else None
                if _prompt(rec, content) and content:
                    events.append(((t, rank, n, -1), "prompt"))
                if not isinstance(content, list):
                    continue
                for j, c in enumerate(content):
                    if not isinstance(c, dict):
                        continue
                    key = (t, rank, n, j)
                    if c.get("type") == "tool_use" and c.get("name") == "AskUserQuestion":
                        asks[c.get("id")] = _questions(c.get("input"))
                    elif c.get("type") == "tool_use" and isinstance(c.get("id"), str) and c["id"] not in calls:
                        calls[c["id"]] = key
                        events.append((key, "call", c["id"], c.get("name"), c.get("input"), rec.get("cwd")))
                    elif c.get("type") == "tool_result" and c.get("is_error"):
                        if _never_ran(rec, c):
                            never_ran.add(c.get("tool_use_id"))
                    elif c.get("type") == "tool_result" and c.get("tool_use_id") in asks:
                        tur = rec.get("toolUseResult")
                        structured = tur["answers"] if isinstance(tur, dict) and isinstance(tur.get("answers"), dict) else None
                        events.append((key, "yes", c["tool_use_id"],
                                       (asks[c["tool_use_id"]], structured, _text(c.get("content")))))
    events.sort(key=lambda e: e[0])
    return History(events, never_ran, calls)
