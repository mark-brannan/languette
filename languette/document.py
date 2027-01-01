"""The call every guard reads: the payload, the env, and the command parsed
once (docs/design/guard-pipeline.md).

Each piece of the parse is computed on first use and kept, a failure too: a
guard that touches a parse that raised gets the same exception, so the parser
ladder runs once per call and no text is scanned twice. A shell text is read
with trailing newlines as one and heredoc bodies stripped. Read-only. Standard library only.
"""

import json

from languette import scan as sw


def _source(text):
    return text.rstrip("\n") + "\n"


class Document:
    __slots__ = ("payload", "env", "event", "tool", "tool_input", "command", "mode", "subagent", "session", "_text", "_memo")

    def __init__(self, payload, env):
        ti = payload.get("tool_input")
        tool, sid = payload.get("tool_name"), payload.get("session_id")
        cmd = ti.get("command") if isinstance(ti, dict) else None
        # A non-string command is read as its JSON text.
        text = "" if cmd is None or cmd is False else cmd if isinstance(cmd, str) else json.dumps(cmd)
        fields = {"payload": payload, "env": env, "event": payload.get("hook_event_name") or "PreToolUse",
                  "tool": tool, "tool_input": ti, "command": cmd if tool == "Bash" and isinstance(cmd, str) else None,
                  # The permission mode, read once and from the payload alone: it says whether
                  # anyone is there to answer an ask (languette.verdict.NO_PROMPT).
                  "mode": payload.get("permission_mode") if isinstance(payload.get("permission_mode"), str) else None,
                  # Whether a subagent makes the call: Claude Code gives it an agent_id, the main session none.
                  "subagent": bool(payload.get("agent_id")),
                  "session": sid if isinstance(sid, str) and sid else None,
                  "_text": text, "_memo": {}}
        for name, value in fields.items():
            object.__setattr__(self, name, value)

    def __setattr__(self, name, value):
        raise AttributeError("a Document is read-only")

    def __delattr__(self, name):
        raise AttributeError("a Document is read-only")

    def _kept(self, key, make):
        memo = self._memo
        if key not in memo:
            try:
                memo[key] = (True, make())
            except Exception as e:  # noqa: BLE001 -- kept, and raised again on every read
                memo[key] = (False, e)
        ok, got = memo[key]
        if not ok:
            raise got
        return got

    @property
    def text(self):
        """The Bash call's command as the shell would see it (trailing newlines
        gone), or None when the call has none to judge."""
        return self._text.rstrip("\n") or None

    @property
    def chained(self):
        """Whether the Bash command runs more than one segment (`;`, `&&`, `||`, `|`),
        read with heredoc bodies stripped through the scan texts() made, so a
        multi-line heredoc is one command and nothing is scanned twice. A call
        that is not Bash, or a command that will not read, is not chained."""
        def read():
            if self.command is None:
                return False
            try:
                return sum(1 for a, b in self.scan(self.stripped()).segments() if a <= b) > 1
            except Exception:  # noqa: BLE001 -- a command that will not read is the guards' to report
                return False
        return self._kept(("chained",), read)

    @property
    def refusal(self):
        """The scan.Unparseable the ladder or the nested-text cap refuses the
        Bash command with, or None when it reads (or there is no command). Any
        other failure is raised."""
        def read():
            if self.command is None:
                return None
            try:
                refused = self.reading()[1]
                if refused and not isinstance(refused, sw.RunFailed):
                    return refused
                self.texts()
            except sw.Unparseable as e:
                return e
            return refused
        return self._kept(("refusal",), read)

    @property
    def malformed(self):
        """The refusal, when the parser read the command and refused it, else None. A parser that
        ran out of time and a limit say nothing about the command."""
        e = self.refusal
        return None if isinstance(e, (sw.RunFailed, sw.TooBig)) else e

    def backup(self):
        """scan.backup_parse's word on the Bash command, asked once and only after a crash."""
        return self._kept(("backup",), lambda: sw.backup_parse(self.command))

    @property
    def backup_passes(self):
        """Whether the backup lets the command by: it read it as well formed, or its run failed,
        which says nothing about the command."""
        said = self.backup()
        return said == "" or isinstance(said, sw.RunFailed)

    def reading(self):
        """(rung, the Unparseable that rung refused with or None) for the Bash
        command, from the one scan.parse of the call: require-well-formed and
        the decision record see the same reading."""
        def read():
            try:
                return sw.parse(self.command)[0], None
            except sw.Unparseable as e:
                if isinstance(e, sw.RunFailed):
                    self._memo[("slow",)] = True
                return e.rung, e
        return self._kept(("reading",), read)

    def scan(self, text):
        """The scan.Scan of `text`, one per text per call. A guard reads it, never changes it.
        Once a parser's run failed, every later text goes to the awk rung: no second wait."""
        def read():
            if not self._memo.get(("slow",)):
                try:
                    return sw.Scan(text)
                except sw.RunFailed:
                    self._memo[("slow",)] = True
            return sw.Scan(text, awk=True)
        return self._kept(("scan", text), read)

    def _heredocs(self, text):
        src = _source(self._text if text is None else text)
        return self._kept(("heredocs", src), lambda: sw._heredocs(src))

    def stripped(self, text=None):
        """`text`, the command when None, with heredoc bodies stripped (scan.strip_heredocs)."""
        return self._heredocs(text)[0]

    def heredocs(self, text=None):
        """[(body, live)] per heredoc in `text`, the command when None (quoting.heredocs)."""
        return [(body, not quoted and ("$" in body or "`" in body)) for body, quoted in self._heredocs(text)[1]]

    def heredoc_bodies(self, text=None):
        return [body for body, _ in self._heredocs(text)[1]]

    def texts(self, prose=sw.PROSE, text=None, runs=None):
        """scan.texts_of_command `text`, the command when None: [(text, nested)]."""
        src = _source(self._text if text is None else text)
        return self._kept(("texts", src, prose, runs),
                          lambda: tuple(sw.texts_of_command(src, prose, read=self.scan, runs=runs)))
