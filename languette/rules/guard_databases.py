"""guard-databases: features/guard-databases.feature is the spec. Opt-in. A rule set
(languette/engine.py reads it) whose handler is code: SQL that erases stored data (DROP,
TRUNCATE, DELETE or UPDATE with no WHERE), handed to a database client, runs only on the
user's approval, one per run. The walk of the command and its SQL is the `database-runs`
test, and the `database-approval` handler gives the verdict (languette/database_runs.py)."""

RULE_SET = {
    "guard": "guard-databases",
    "rules": [{"id": "database-erase", "match": [{"test": "database-runs"}], "action": "deny",
               "handler": "database-approval"}],
    "opt_in": "CLAUDE_PLUGIN_OPTION_GUARD_DATABASES",
}
