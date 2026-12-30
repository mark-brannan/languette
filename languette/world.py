"""The one module that touches the disk, subprocesses, the clock or the network.

The runner (run.py) holds one World per payload and asks it for each Need a
guard yields (languette.verdict.Need lists the kinds), then, after the verdict,
does each Act (languette.verdict.Act) and spends what the findings ask for
(languette.verdict.spend). World owns the budget: one timeout per kind of
fact, one deadline for all of a run's facts together (RUN_DEADLINE), the wait
before an approval is spent. What a guard decides from is the call,
git, the forge, the filesystem and Claude Code's own transcripts: nothing languette
wrote on an earlier call is read back for a verdict.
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
from collections import namedtuple
from datetime import datetime
from urllib.parse import urlsplit

from languette import paths
from languette import scan as sw, terms
from languette.verdict import short, unbound

GIT_TIMEOUT = 5
FORGE_TIMEOUT = 10
PR_LIST_TIMEOUT = 20                # sb_unreadable (messages.py) names it
# Seconds, from the World's making, that all the program-backed facts of one run may take
# together: each fact's own timeout is cut to what is left, and one asked after it fails as a
# timed-out fact does. A pencil default, under the shortest hook limit known (Kiro's 60 s,
# unconfirmed: languette#60 item 7), so a run of several slow reads still answers its host.
RUN_DEADLINE = 50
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
KINDS = frozenset("git forge-api pr-list which read path physical clock approvals history gitfile scratchpad run "
                  "door hostname".split())
ACTS = {"terms-init": "_terms_init"}
# What the runner spends after the verdict (languette.verdict.spend), kind -> method.
SPENDS = {"approvals": "_claim", "door": "_door_claim"}
# guard-github-issues' claims: + the session id and the turn's slot, under $TMPDIR. Made, never read.
DOOR = "languette-guard-github-issues."
# One past tool call, as the transcript shows it (the `history` fact): its id, tool name, input and
# cwd; `at`, its tool_use entry's time; `ran`, False when its result shows it never ran; `done`, its
# result's time, or None with no result yet; `after`, the cwd its result entry carries, or None.
Past = namedtuple("Past", "id name input cwd at ran done after")
SHA = re.compile(r"[0-9a-f]{7,40}")        # a version that is a commit


def tree_version(root):
    """The version in the pyproject.toml of the languette tree at `root`, a checkout or a plugin
    install; None where there is none."""
    try:
        with open(os.path.join(root, "pyproject.toml"), encoding="utf-8") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError):
        return None
    name, v = (re.search(rf'^{key} = "([^"]+)"', text, re.M) for key in ("name", "version"))
    return v[1] if name and v and name[1] == "languette" else None


class World:
    def __init__(self, env, payload):
        self.env, self.payload = env, payload
        self._deadline = time.monotonic() + RUN_DEADLINE   # when the run's program-backed facts must be done
        self.timeouts = 0                      # program-backed facts that timed out, or were asked too late to start
        self._seen = None                      # the transcripts' History (scan), read once
        self._logins = None                    # tea's logins, read once (None: not yet)
        # (payload, door open) -> ({label: runs}, door taken): what the runner would have spent
        # for a past call (run.py sets it); the approvals replay asks it of each.
        self.wants_of = None
        # past call's payload -> whether it took guard-github-issues' open door (run.py sets it): the
        # door's replay asks only that guard, where the approvals replay asks every guard.
        self.door_of = None
        self.door_tools = None                 # the tool-name pattern of a call that can take the door (run.py)
        self._wants = {}                       # (past call, door open) -> wants_of's answer

    def answer(self, need):
        if need.kind not in KINDS:
            raise ValueError(f"no such fact: {need!r}")
        return getattr(self, "_" + need.kind.replace("-", "_"))(*need.args)

    # --- facts -----------------------------------------------------------

    def _program(self, argv, timeout, **kw):
        """subprocess.run on `argv`, `timeout` cut to the seconds the run's deadline leaves. With
        none left it raises subprocess.TimeoutExpired unstarted, which each fact below fails on as
        it fails on its own timeout. Either way the timeout is counted, for the runner's warning."""
        left = self._deadline - time.monotonic()
        try:
            if left <= 0:
                raise subprocess.TimeoutExpired(argv, 0)
            return subprocess.run(argv, env=self.env, capture_output=True, stdin=subprocess.DEVNULL,
                                  timeout=min(timeout, left), **kw)
        except subprocess.TimeoutExpired:
            self.timeouts += 1
            raise

    def _stdout(self, argv, cwd, timeout):
        """The stripped stdout of `argv` when it exits 0 with some, else None."""
        try:
            r = self._program(argv, timeout, cwd=cwd, text=True)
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
            r = self._program(argv, FORGE_TIMEOUT, text=True)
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
        argv = [cli, "api", "--include", "--login", login, path]
        try:
            r = self._program(argv, FORGE_TIMEOUT, text=True)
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
        got = ("" if r == "/" else r) + rest
        if ".." in rest.split("/"):            # it steps back out of a missing part, maybe onto a link
            return self._physical(paths.lexical(got))
        return got

    def _run(self, cwd, timeout, *argv):
        r = self._program(list(argv), timeout, cwd=cwd)
        dec = lambda b: b.decode("utf-8", "surrogateescape")
        return r.returncode, dec(r.stdout), dec(r.stderr)

    def _session_file(self, prefix, *ids):
        return paths.session_file(self.env, prefix, *ids)

    def _door(self):
        """guard-github-issues' door, replayed from the transcripts (_replay): (open, slot).
        Open when a human turn began and no issue write that may have run has taken the door
        since; slot names the claim this turn's next write makes (_door_claim): the turn's
        prompt and how many writes in it never ran, so a refused write leaves the next a fresh
        claim. Raises OSError as _approvals does."""
        return self._replay({})[2]

    def _door_claim(self, session, slot):
        """The door spend: make this turn's claim, a file named for `session` and `slot`; True
        when this call made it, False when another call made it first. O_EXCL, so of two writes
        in flight at once (the main thread and a subagent) one wins. The claim is never read:
        the transcript is the record of what ran."""
        try:
            os.close(os.open(self._session_file(DOOR, session, slot),
                             os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600))
        except FileExistsError:
            return False
        return True

    def _clock(self):
        return time.time()

    # --- where the session worked: guard-worktrees and guard-git-work-loss -----

    @staticmethod
    def _gitfile(top):
        """(ctime ns, inode) of top/.git when it is a regular gitfile (a linked worktree's), else None."""
        try:
            st = os.lstat(os.path.join(top, ".git"))
            if not stat.S_ISREG(st.st_mode):
                return None
            with open(os.path.join(top, ".git"), "rb") as f:
                return (st.st_ctime_ns, st.st_ino) if f.read(8) == b"gitdir: " else None
        except OSError:
            return None

    def _scratchpad(self, sid):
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
        """({label: the yeses this call may still spend}, {yes id: the call that spent it},
        (whether the human turn's door stands open, the slot its next claim takes)), from the
        transcripts alone, by the credit rule: the user's yeses to each of `labels`,
        less those spent by the calls after them and before this one, in transcript order
        (scan), whose result does not show they never ran. A call with no
        result yet counts as spent. What a past call spent is what the runner would have
        spent for it (self.wants_of): every guard's labels at once, one yes per run, the
        from the ask that showed
        the fewest code spans, then the oldest, and a yes that answered two labels spent for both. A label bound to a
        command (verdict.bound) takes only a yes whose ask showed that command. A past issue write
        that took the human turn's door spent no yes, and shuts the door until the next human
        turn; one that never ran shuts nothing, and moves the turn's slot on. Raises OSError
        when the payload names no transcript or it cannot be read."""
        if self.wants_of is None:
            raise ValueError("no runner to replay the past calls with")
        hist = self._scan()
        own = hist.own(self._call())
        # The yeses no call has spent yet, in the order they are spent, each with its answer: a past call
        # may want a label, or a command, this call does not, and spends from them all.
        pool, used, door, turn, refused = [], {}, False, None, 0
        said = {}

        def answers(entry, label):
            if (entry[0], label) not in said:
                said[entry[0], label] = _said(entry[1], label)
            return said[entry[0], label]

        def mine():
            return {label: [e[0] for e in pool if answers(e, label)] for label in labels}

        for key, kind, *rest in hist.events:
            if key >= own:
                break
            if kind == "prompt":
                door, turn, refused = True, rest[0], 0
            elif kind == "yes":
                pool.append(tuple(rest))
                # The ask that showed the least is spent first, so a yes that could pay for
                # other commands is left for them; equals stay oldest first (stable sort).
                pool.sort(key=_breadth)
            elif kind == "call":
                ran = rest[0] not in hist.never_ran
                # Only a yes this call could spend makes a past call worth judging again.
                spends = ran and any(answers(e, label) for e in pool for label in labels)
                if not (spends or (door and self._may_take_door(rest[1]))):
                    continue
                if spends:
                    if (rest[0], door) not in self._wants:     # the spend's second read judges none again
                        self._wants[rest[0], door] = self.wants_of(self._past(*rest), door)
                    wants, took = self._wants[rest[0], door]
                else:                          # only the door to judge, and it stands open
                    wants, took = {}, self._took(rest)
                if not ran:
                    refused += bool(door and took)
                    continue
                door = door and not took
                picks = {i for label, n in wants.items() for i in [e[0] for e in pool if answers(e, label)][:n]}
                for i in picks:
                    used[i] = rest[0]
                pool = [e for e in pool if e[0] not in picks]
        return mine(), used, (door, f"{turn}.{refused}" if turn else None)

    def _took(self, rest):
        """Whether the past call `rest` (a call event's fields) took the open door, judged once."""
        if (rest[0], "door") not in self._wants:
            self._wants[rest[0], "door"] = (self.door_of(self._past(*rest)) if self.door_of
                                            else self.wants_of(self._past(*rest), True)[1])
        return self._wants[rest[0], "door"]

    def _may_take_door(self, tool):
        """Whether a past call of this tool could have taken the door; without the
        runner's pattern (door_tools), any call could."""
        return self.door_tools is None or self.door_tools.match(tool or "") is not None

    def _past(self, call, name, inp, cwd):
        """The PreToolUse payload a past call was judged on, as near as the transcript gives it."""
        p = {k: self.payload[k] for k in ("session_id", "transcript_path", "permission_mode") if k in self.payload}
        return {**p, "hook_event_name": "PreToolUse", "tool_name": name, "tool_input": inp, "tool_use_id": call,
                "cwd": cwd if isinstance(cwd, str) and cwd else self.payload.get("cwd")}

    def _history(self, op, scope="session"):
        """What the transcripts show of the session before this call, Claude Code's own record,
        never languette's. op `calls`: every tool call but AskUserQuestion, a Past each, in
        transcript order, from every file (scope "session": the main transcript and each
        subagent's) or from the one this call's agent writes (scope "self"). `first`: (cwd, time)
        of the first entry of that one file that carries a cwd, or None. `subagents`: the ids of the session's
        subagents, by their transcript files and the ids its Agent calls' results gave. `brief`: (cwd, text)
        of what this call's subagent was started with (_brief), or None. Raises OSError when the payload
        names no transcript or it cannot be read."""
        if op == "brief":
            return self._brief()
        hist = self._scan()
        if op == "subagents":
            return [os.path.basename(f)[len("agent-"):-len(".jsonl")] for f in hist.files[1:]
                    if os.path.basename(f).startswith("agent-")] + list(hist.spawned)
        mine = self._rank(hist)
        if op == "first":
            return hist.firsts.get(mine)
        if op != "calls" or scope not in ("session", "self"):
            raise ValueError(f"no history fact {op!r} {scope!r}")
        own = hist.own(self._call())
        out = []
        for key, kind, *rest in hist.events:
            if key >= own:
                break
            if kind != "call" or (scope == "self" and key[1] != mine):
                continue
            done, after = hist.results.get(rest[0], (None, None))
            out.append(Past(rest[0], rest[1], rest[2], rest[3], key[0], rest[0] not in hist.never_ran, done, after))
        return out

    def _brief(self):
        """(cwd, text) of the user entries that open this call's subagent's own transcript, up to
        its first answer; None for the main thread, or with no such file. A workflow's subagent has
        its file in a directory below the others (observed in Claude Code 2.1.358)."""
        aid = self.payload.get("agent_id")
        if not (isinstance(aid, str) and aid) or "/" in aid:
            return None
        base = self._transcript().removesuffix(".jsonl")
        name = glob.escape(f"agent-{aid}.jsonl")
        path = next(iter(glob.glob(os.path.join(glob.escape(base), "subagents", "**", name), recursive=True)), None)
        if path is None:
            return None
        cwd, said = "", []
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(rec, dict):
                    continue
                if rec.get("type") == "assistant":
                    break
                msg = rec.get("message")
                if rec.get("type") == "user" and isinstance(msg, dict):
                    cwd = cwd or (rec["cwd"] if isinstance(rec.get("cwd"), str) else "")
                    said.append(_text(msg.get("content")))
        return cwd, "\n".join(said)

    def _rank(self, hist):
        """The index in hist.files of the transcript this call's agent writes: the main one,
        or a subagent's own (agent_id), None when that one is not on disk."""
        aid = self.payload.get("agent_id")
        if not (isinstance(aid, str) and aid):
            return 0
        name = f"agent-{aid}.jsonl"
        return next((r for r, f in enumerate(hist.files) if r and os.path.basename(f) == name), None)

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
        lines = "".join(json.dumps({"t": now, "label": unbound(key)[0], "approval": i, "call": call}) + "\n"
                        for key, n in wants.items() for i in approved[key][:n])
        fd = os.open(self._transcript() + SPENT, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.write(lines)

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

    @staticmethod
    def version():
        """The languette judging, for the record: its release, and after a `+` the commit where
        its tree is a plugin install named for one, since one release covers many commits. None
        when neither its tree nor its package says."""
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        v = tree_version(root)
        if v is None:
            from languette import host         # slow to import, and only a wheel gets here
            return host.command_version()
        commit = os.path.basename(root)
        return f"{v}+{commit}" if SHA.fullmatch(commit) else v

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


# A code span, as markdown writes one: a run of backticks, the code, the same run again.
_SPAN = re.compile(r"(`+)(.+?)(?<!`)\1(?!`)", re.S)


def _code(text):
    """`text` as it is compared: \\r\\n as \\n, the blanks and line ends around it dropped.
    Nothing inside it is normalised: two blanks in quotes or a heredoc are not one, and a
    newline ends a command."""
    return text.replace("\r\n", "\n").strip(" \t\n")


def _spans(question):
    """The text of each code span of `question`, a fence's language word dropped."""
    for ticks, code in _SPAN.findall(question):
        if len(ticks) >= 3 and "\n" in code:
            first, _, rest = code.partition("\n")
            if re.fullmatch(r"[\w+-]*", first.strip()):
                code = rest
        yield _code(code)


def _breadth(entry):
    """How many different code spans the ask of a pool entry (id, answer) showed."""
    return len({code for q in entry[1][0] for code in _spans(q)})


def _shows(question, cmd):
    """Whether `question` shows the command `cmd` as code: a code span (`...`, or a fenced
    block with its language word) whose text is exactly the command (_code). A part of the
    command, or the command with more around it, is not it: a yes to
    `terraform destroy -target=x` is no yes to `terraform destroy`."""
    want = _code(cmd)
    return bool(want) and want in _spans(question)


def _said(answer, label):
    """Did the user answer one of the ask's questions with exactly `label`? Only
    the answer side counts: the question is the agent's text and may quote the
    label. Claude Code records the answers structured beside the result; the
    result text, `"<question>"="<answer>"` pairs, is read only for a
    one-question ask, where no question can embed another's pair.

    A label bound to a command (verdict.bound) also needs the question it answered
    to show that command (_shows): the question proves no yes, but a yes to a
    question that never showed the command is not a yes to it."""
    label, cmd = unbound(label)
    questions, structured, text = answer
    if structured is not None:
        return any(structured.get(q) == label and (cmd is None or _shows(q, cmd)) for q in questions)
    if len(questions) != 1 or not (cmd is None or _shows(questions[0], cmd)):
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

        prompt  uuid                  a human's turn (origin.kind human) in the main
                                      transcript, which opens guard-github-issues' door
        yes     ask id, answer        an AskUserQuestion the user answered: (questions,
                                      structured answers or None, result text)
        call    id, name, input, cwd  any other tool call

    and `never_ran`, the ids of calls whose result shows they never ran; `results`, each
    call's result as (time, cwd); `files`, the transcripts read, the main one first; `firsts`,
    (cwd, time) of each file's first entry that carries a cwd, by its index in files; `spawned`,
    the subagent ids results gave (an Agent call's agentId). A key is
    (time, file, line, block): the entry's timestamp, or the last one before it in its
    file, so the main transcript and each subagent's interleave as they were made."""

    __slots__ = ("events", "never_ran", "calls", "results", "files", "firsts", "spawned")

    def __init__(self, events, never_ran, calls, results=None, files=(), firsts=None, spawned=()):
        self.events, self.never_ran, self.calls = events, never_ran, calls
        self.results, self.files, self.firsts = results or {}, list(files), firsts or {}
        self.spawned = list(spawned)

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
    asks, events, never_ran, calls, results, files, firsts, spawned = {}, [], set(), {}, {}, [], {}, []
    for path in transcripts(transcript):
        try:
            f = open(path, encoding="utf-8")
        except FileNotFoundError:
            if not files:
                raise
            continue
        rank = len(files)
        files.append(path)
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
                cwd = rec.get("cwd") if isinstance(rec.get("cwd"), str) and rec.get("cwd") else None
                if cwd and rank not in firsts:
                    firsts[rank] = (cwd, t)
                msg = rec.get("message")
                content = msg.get("content") if isinstance(msg, dict) else None
                # A subagent's prompt is its parent's text, never a human's turn.
                if not rank and _prompt(rec, content) and content:
                    events.append(((t, rank, n, -1), "prompt", rec.get("uuid") or f"line-{n}"))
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
                        continue
                    if c.get("type") == "tool_result" and isinstance(c.get("tool_use_id"), str):
                        results.setdefault(c["tool_use_id"], (t, cwd))
                        tur = rec.get("toolUseResult")
                        aid = (tur.get("agentId") or tur.get("agent_id")) if isinstance(tur, dict) else None
                        if isinstance(aid, str) and aid:
                            spawned.append(aid)
                    if c.get("type") == "tool_result" and c.get("is_error"):
                        if _never_ran(rec, c):
                            never_ran.add(c.get("tool_use_id"))
                    elif c.get("type") == "tool_result" and c.get("tool_use_id") in asks:
                        tur = rec.get("toolUseResult")
                        structured = tur["answers"] if isinstance(tur, dict) and isinstance(tur.get("answers"), dict) else None
                        events.append((key, "yes", c["tool_use_id"],
                                       (asks[c["tool_use_id"]], structured, _text(c.get("content")))))
    events.sort(key=lambda e: e[0])
    return History(events, never_ran, calls, results, files, firsts, spawned)
