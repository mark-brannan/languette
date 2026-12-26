"""guard-cross-session-send: features/guard-cross-session-send.feature is the spec. Opt-in. A rule
set (languette/engine.py reads it) whose handlers are code: under bypassPermissions, a
session that has read untrusted content does not relay it to another of the user's sessions.
In every other mode a message passes. Its calls
carry no command, so every match entry is a test. On SendMessage, the `send-elsewhere`
test finds a target other than "main" and the `send-door` handler judges it by what the
session's transcripts show it read, and the permission mode. Both are in
languette/untrusted_reads.py."""

RULE_SET = {
    "guard": "guard-cross-session-send",
    "calls": "any",
    "opt_in": "CLAUDE_PLUGIN_OPTION_GUARD_CROSS_SESSION_SEND",
    "rules": [{"id": "send", "match": [{"test": "send-elsewhere"}], "action": "deny", "handler": "send-door"}],
}
