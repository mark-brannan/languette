"""guard-worktrees where features/guard-worktrees.feature cannot reach: a
transcript written by hand around worktrees made and made again, a tool taken
off PATH, and a warning whose output must stay valid JSON. Each test runs the hook as hooks.json does, by an
absolute python3 with the payload on stdin, against a throwaway repo with real
linked worktrees: the guard asks git what a path is, so only paths git really
answers about mean anything."""

import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

import pytest
from paths import ROOT

HOOK = [sys.executable, "-I", str(ROOT / "languette" / "run.py"), "--guard", "guard-worktrees"]
GIT = ["git", "-c", "user.email=t@e", "-c", "user.name=t"]


@pytest.fixture
def fx(tmp_path):
    """A repo with linked worktrees `mine` and `theirs`, an unrelated clone, and
    TMPDIR inside tmp_path."""
    t = tmp_path.resolve()
    repo = t / "repo"
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    subprocess.run([*GIT, "-C", str(repo), "commit", "-q", "--allow-empty", "-m", "init"], check=True)
    for name in ("mine", "theirs"):
        subprocess.run(["git", "-C", str(repo), "worktree", "add", "-q", "-b", name,
                        str(repo / ".claude" / "worktrees" / name)], check=True)
    subprocess.run(["git", "clone", "-q", str(repo), str(t / "other-clone")], check=True)
    (t / "records").mkdir()
    wts = repo / ".claude" / "worktrees"
    return {"tmp": t, "repo": repo, "wts": wts, "mine": wts / "mine", "theirs": wts / "theirs",
            "clone": t / "other-clone", "records": t / "records"}


def _env(fx, **over):
    env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_")}
    env["TMPDIR"] = str(fx["records"])
    return {**env, **over}


def _bash(command, cwd, session=None):
    p = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)}
    if session:
        p["session_id"] = session
    return json.dumps(p)


def _hook(payload, env):
    out = subprocess.run(HOOK, input=payload, env=env, capture_output=True, text=True).stdout
    if not out.strip():
        return "allow"
    said = json.loads(out)["hookSpecificOutput"]
    return said.get("permissionDecision") or ("warn" if said.get("additionalContext") else "allow")


def _stamp(t=None):
    t = time.time() if t is None else t
    return datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class _Transcript:
    """A session's transcript as Claude Code writes it, by hand: each hook run below is handed its path."""

    def __init__(self, fx, start):
        self.path, self.n = fx["tmp"] / "t.jsonl", 0
        self._add({"type": "user", "cwd": str(start), "message": {"role": "user", "content": "go"}})

    def _add(self, rec, t=None):
        with self.path.open("a") as f:
            f.write(json.dumps({**rec, "timestamp": _stamp(t)}) + "\n")

    def call(self, command, cwd, name="Bash", inp=None):
        """A call that is about to run: its tool_use, and the payload its hook gets."""
        self.n += 1
        call, inp = f"toolu_{self.n}", inp if inp is not None else {"command": command}
        self._add({"type": "assistant", "cwd": str(cwd), "message": {"role": "assistant", "content": [
            {"type": "tool_use", "id": call, "name": name, "input": inp}]}})
        return json.dumps({"tool_name": name, "tool_input": inp, "cwd": str(cwd), "session_id": "s",
                           "tool_use_id": call, "transcript_path": str(self.path)})

    def ran(self, cwd):
        """The last call ran: its result, carrying the cwd it left."""
        self._add({"type": "user", "cwd": str(cwd), "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": f"toolu_{self.n}", "content": "ok"}]}})


def _add_worktree(fx, path):
    subprocess.run(["git", "-C", str(fx["repo"]), "worktree", "add", "-q", "-b", path.name, str(path)], check=True)


def test_a_worktree_made_while_the_call_that_named_it_ran_is_own(fx):
    new4, env, t = fx["wts"] / "new4", _env(fx), _Transcript(fx, fx["mine"])
    assert _hook(t.call("git worktree add ../new4 -b new4", fx["mine"]), env) == "allow"
    _add_worktree(fx, new4)
    t.ran(fx["mine"])
    assert _hook(t.call(f"git -C {new4} status", fx["clone"]), env) == "allow"


def test_a_worktree_made_after_the_call_that_named_it_is_not_own(fx):
    """Its result was in before the .git file was written: some other hand made it."""
    new5, env, t = fx["wts"] / "new5", _env(fx), _Transcript(fx, fx["mine"])
    assert _hook(t.call("git worktree add ../new5 -b new5", fx["mine"]), env) == "allow"
    t.ran(fx["mine"])
    time.sleep(0.01)
    _add_worktree(fx, new5)
    assert _hook(t.call(f"git -C {new5} status", fx["clone"]), env) == "warn"


def test_a_worktree_made_again_since_the_session_stood_in_it_is_not_own(fx):
    """The session started in it; removed and made again at that path, its .git is newer than
    the session's first entry, so it is someone else's: what the record's inode once said."""
    new6, env = fx["wts"] / "new6", _env(fx)
    _add_worktree(fx, new6)
    t = _Transcript(fx, new6)
    assert _hook(t.call(f"git -C {new6} status", fx["clone"]), env) == "allow"
    subprocess.run(["git", "-C", str(fx["repo"]), "worktree", "remove", "--force", str(new6)], check=True)
    subprocess.run(["git", "-C", str(fx["repo"]), "branch", "-D", "new6"], check=True, capture_output=True)
    time.sleep(0.01)
    _add_worktree(fx, new6)
    assert _hook(t.call(f"git -C {new6} status", fx["clone"]), env) == "warn"


def test_a_session_that_only_stood_in_a_worktree_by_an_unseen_move_does_not_own_it(fx):
    """A cwd alone vouches for nothing: a later entry's cwd in theirs is not a route."""
    env, t = _env(fx), _Transcript(fx, fx["mine"])
    assert _hook(t.call("git status", fx["theirs"]), env) == "allow"
    t.ran(fx["theirs"])
    assert _hook(t.call(f"git -C {fx['theirs']} status", fx["clone"]), env) == "warn"


def test_nothing_on_path_passes(fx):
    env = {"PATH": "/nonexistent", "HOME": os.environ["HOME"], "TMPDIR": str(fx["records"])}
    assert _hook(_bash(f"git -C {fx['theirs']} status", fx["mine"]), env) == "allow"


def test_no_git_on_path_passes(fx, tmp_path):
    """git is what every foreignness answer is asked of: without it no path is
    known to be foreign."""
    bin_ = tmp_path / "no-git-bin"
    bin_.mkdir()
    for tool in ("jq", "awk", "sed"):
        if p := shutil.which(tool):
            (bin_ / tool).symlink_to(p)
    env = {"PATH": str(bin_), "HOME": os.environ["HOME"], "TMPDIR": str(fx["records"])}
    assert _hook(_bash(f"git -C {fx['theirs']} status", fx["mine"]), env) == "allow"


def test_a_control_character_in_the_path_still_gives_valid_json(fx):
    tab_dir = fx["theirs"] / "tab\tdir"
    tab_dir.mkdir()
    assert _hook(_bash(f"ls '{tab_dir}'", fx["mine"]), _env(fx)) == "warn"
