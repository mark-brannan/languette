"""guard-databases' walk and its handler (languette/rules/guard_databases.py is the rule
set): SQL that erases stored data runs only after the user said yes to it, once, through
AskUserQuestion (languette/run_approvals.py). The spec is features/guard-databases.feature.

Two readers. The first finds SQL typed to a client the command runs:

  client            SQL read from
  psql              -c, --command
  mysql, mariadb    -e, --execute
  sqlite3           the words after the database, -cmd
  bq                the words after `query`, unless --dry_run
  snow              -q, --query, after `sql`
  each              stdin when the call gives it no SQL and no file: a heredoc, a here-string,
                    a pipe from echo, printf or `cat <<EOF` (snow only with -i)

The second masks the strings, quoted names and comments in that SQL and reads the first words
of each statement:

  rule          statement
  sql-drop      DROP TABLE, DATABASE, SCHEMA or OWNED; ALTER TABLE ... DROP of a
                column, the word COLUMN or not, or of a partition
  sql-truncate  TRUNCATE
  sql-delete    DELETE FROM with no WHERE, LIMIT or JOIN outside a subquery
  sql-update    UPDATE ... SET with none of them either

What it cannot know erases data passes: a drop of what holds no rows (an index, a view), a
statement in a transaction the same SQL does not commit, a `$` that may hold the WHERE, a
trigger's or procedure's body, a sqlite3 database in memory, under /tmp or opened -readonly,
a DELETE or UPDATE that `mysql --safe-updates` refuses (unless the call also turns safe updates
off, or names sql_safe_updates in a word or in the SQL read). Not seen: a file
(`psql -f`, `< wipe.sql`), SQL in a variable or a program, EXPLAIN ANALYZE, a DELETE inside
WITH, a WHERE that is always true, a client's own verbs (`dropdb`, `bq rm`), NoSQL.
"""

import re
from collections import namedtuple

from languette import scan as sw
from languette.run_approvals import run_approval

_ONLY_BACKUP = "the rows are gone for good unless there is a backup"
_COUNT = "a `SELECT count(*)` with {tool} shows what is there"
# id -> (approve_label, what it does, cost, what to run instead), as run_approval reads them.
RULES = {
    "sql-drop": ("Run SQL DROP", "drops stored data", _ONLY_BACKUP, _COUNT),
    "sql-truncate": ("Run SQL TRUNCATE", "empties a table", _ONLY_BACKUP, _COUNT),
    "sql-delete": ("Run DELETE with no WHERE", "deletes every row of a table", _ONLY_BACKUP,
                   _COUNT + ", and a WHERE keeps the rest"),
    "sql-update": ("Run UPDATE with no WHERE", "overwrites every row of a table",
                   "the old values are gone for good unless there is a backup",
                   _COUNT + ", and a WHERE keeps the rest"),
}

# How a client reads SQL. backslash: `\'` stays in the string; backtick: `name` is a name; hash:
# `#` comments; ddl_commits: DROP and TRUNCATE end a transaction, so no ROLLBACK undoes them;
# needs_where: it refuses a DELETE or UPDATE with none.
Dialect = namedtuple("Dialect", "backslash backtick hash ddl_commits needs_where")
_MYSQL = Dialect(True, True, True, True, False)
_MYSQL_SAFE = _MYSQL._replace(needs_where=True)       # under --safe-updates
DIALECTS = {"psql": Dialect(False, False, False, False, False), "mysql": _MYSQL, "mariadb": _MYSQL,
            "sqlite3": Dialect(False, True, False, False, False), "bq": Dialect(True, True, True, False, True),
            "snow": Dialect(True, False, False, True, False)}
_CLIENT = re.compile(r"(?:^|/)(?:" + "|".join(DIALECTS) + r")\Z")
_NAMED = re.compile(r"\b(?:" + "|".join(DIALECTS) + r")\b")

# Each client's options that take a value, and those whose value is SQL or a file of it.
_PSQL = {**dict.fromkeys("-c -d -f -F -h -L -o -p -P -R -T -U -v".split(), 1), "--command": 1, "--file": 1}
_MYSQL_OPTS = {**dict.fromkeys("-e -u -h -P -D -S".split(), 1), "--execute": 1}
_SAFE_UPDATES = frozenset("-U --safe-updates --i-am-a-dummy".split())
# The flag turned off: skip-, disable- or =value, after loose- or not, the name whole or shortened.
_SAFE_OFF = re.compile(r"--(?:loose-)?(?:(?:skip|disable)-(?:sa|i-)|(?:sa|i-)[a-z-]*=)")
_SNOW = {**dict.fromkeys("-q -f -c -D".split(), 1), "--query": 1, "--filename": 1}
_SQLITE = {"cmd": 1, "separator": 1, "newline": 1, "nullvalue": 1, "init": 1, "mmap": 1, "vfs": 1,
           "maxsize": 1, "heap": 1, "lookaside": 2, "pagecache": 2}
_DRY_RUN = re.compile(r"--?dry_run(?:=(?:true|t|1|yes|y))?\Z", re.I)


def _psql(words):
    """([index, SQL] the options give, whether the client then reads stdin), as every reader here."""
    files = [v for _, v in sw.option_values(words, _PSQL, ("-f", "--file"))]
    given = list(sw.option_values(words, _PSQL, ("-c", "--command")))
    return given, not given and all(f == "-" for f in files)


def _no_password(words):
    return ["-p" if re.match(r"-p.", w) else w for w in words]    # a glued password is no cluster


def _mysql(words):
    given = list(sw.option_values(_no_password(words), _MYSQL_OPTS, ("-e", "--execute")))
    return given, not given


def _dialect(name, words, sqls):
    """How client `name` reads the (text, live) `sqls` when called with `words`."""
    d = DIALECTS[name]
    if d is not _MYSQL or any("sql_safe_updates" in t.lower() for t in [*words, *(t for t, _ in sqls)]) \
            or any(_SAFE_OFF.match(w.lower().replace("_", "-")) for w in words):
        return d
    if any(o in _SAFE_UPDATES and "=" not in w for o, w in sw.getopt(_no_password(words), _MYSQL_OPTS)):
        return _MYSQL_SAFE
    return d


def _sqlite3(words):
    given, database, typed, i = [], None, False, 0
    while i < len(words):
        w = words[i]
        if w.startswith("-") and len(w) > 1:
            name = w.lstrip("-")
            if name == "readonly":
                return [], False               # sqlite3 refuses every write, wherever the flag is
            if name == "cmd" and i + 1 < len(words):
                given.append((i + 1, words[i + 1]))
            i += _SQLITE.get(name, 0)
        elif database is None:
            database = w
        else:
            given.append((i, w))
            typed = True
        i += 1
    if not database or database == ":memory:" or (database.startswith("/tmp/") and ".." not in database):
        return [], False                       # nothing stored, or the agent's own scratch file
    return given, not typed                    # -cmd runs first, and stdin is still read


def _bq(words):
    at = next((i for i, w in enumerate(words) if w == "query"), None)
    if at is None or any(_DRY_RUN.match(w) for w in words):
        return [], False
    given = [(i, w) for i, w in enumerate(words) if i > at and not w.startswith("-")]
    return given, not given


def _snow(words):
    if "sql" not in words:
        return [], False
    given = list(sw.option_values(words, _SNOW, ("-q", "--query")))
    return given, not given and bool({"-i", "--stdin"} & set(words))


READERS = {"psql": _psql, "mysql": _mysql, "mariadb": _mysql, "sqlite3": _sqlite3, "bq": _bq, "snow": _snow}


def _piped(s, a):
    """(text, live) the echo or printf before the pipe that feeds segment a writes, or None."""
    if a - 1 not in s.pipes:
        return None
    seg = next(((x, y) for x, y in s.segments() if y == a - 2), None)
    if seg is None:
        return None
    lo, hi = seg
    c = sw.seg_cmd(s, lo, hi)
    name = None if c is None else sw.basename(s.w[c])
    if name not in ("echo", "printf"):
        return None
    words = [sw.word(s, i) for i in range(c + 1, hi + 1)]
    while name == "echo" and words and re.fullmatch(r"-[neE]+", words[0]):
        words.pop(0)
    if name == "printf" and words:
        if "%" not in words[0]:
            words = words[:1]
        elif re.fullmatch(r"(?:%s|\\n|[\s;])+", words[0]):
            words = words[1:]
        else:
            return None
    return " ".join(words).replace("\\n", "\n"), any(s.live[c + 1:hi + 1])


def _stdin(bodies, s, a, b):
    """(text, live) segment a..b reads from stdin, where the command holds it; or None."""
    fed = next(((t, live) for p, t, live in s.herestrings if a <= p <= b + 1), None) or _piped(s, a)
    if fed:
        return fed
    src = bodies.stdin(s, a, b)
    return bodies.docs[src[1]] if src[0] == "doc" else None


def _run_comments(sql):
    """`sql` with each comment MySQL runs, `/*! ... */`, opened to its text."""
    out, at = [], 0
    for m in re.finditer(r"/\*M?!\d*", sql):
        end = sql.find("*/", m.end())
        if end < 0:
            break
        if m.start() >= at:
            out += [sql[at:m.start()], " ", sql[m.end():end], " "]
            at = end + 2
    return "".join(out) + sql[at:]


def _masked(sql, live, d):
    """`sql` with each comment a space, each string `''` and each quoted name `x`, so what is
    left is keywords, bare names and `;`. A quote left open takes the rest with it. In a live
    text a backtick is the shell's."""
    mysql = d in (_MYSQL, _MYSQL_SAFE)
    if mysql:
        sql = _run_comments(sql)
    parts = [("comment", r"--(?=\s|\Z)[^\n]*" if mysql else r"--[^\n]*"),
             ("block", r"/\*.*?(?:\*/|\Z)"),
             ("escaped", r"\b[eE]'(?:[^'\\]|\\.|'')*(?:'|\Z)"),
             ("string", r"'(?:[^'\\]|\\.|'')*(?:'|\Z)" if d.backslash else r"'(?:[^']|'')*(?:'|\Z)"),
             ("dollar", r"\$(?P<tag>(?:[A-Za-z_]\w*)?)\$.*?(?:\$(?P=tag)\$|\Z)"),
             ("name", r'"(?:[^"\\]|\\.|"")*(?:"|\Z)' if d.backslash else r'"(?:[^"]|"")*(?:"|\Z)')]
    parts += [("hash", r"#[^\n]*")] if d.hash else []
    parts += [("tick", r"`[^`]*(?:`|\Z)")] if d.backtick and not live else []
    mask = {"comment": " ", "block": " ", "hash": " ", "name": " x ", "tick": " x "}
    rx = re.compile("|".join(f"(?P<{n}>{p})" for n, p in parts), re.S)

    def one(m):
        kind = next(n for n, _ in parts if m.group(n) is not None)
        return mask.get(kind, " '' ")
    return rx.sub(one, sql)


# A line that is the client's own command, not SQL: psql's \x, sqlite3's .x, mysql's USE, and its
# DELIMITER, which ends the statement before it.
_META = re.compile(r"^[ \t]*(?:[\\.][^\n]*|USE\b[^;\n]*|(DELIMITER)\b[^\n]*)$", re.M | re.I)
_HEAD = re.compile(r"[\s(/]*(?=[A-Za-z])")
_ROUTINE = frozenset("TRIGGER PROCEDURE FUNCTION EVENT PACKAGE".split())
_ROWS = frozenset("TABLE DATABASE SCHEMA OWNED".split())     # what a DROP takes stored rows with
# What an ALTER TABLE drops that holds no rows; any other word after its DROP is a column or a partition.
_NO_ROWS = frozenset("CONSTRAINT INDEX KEY PRIMARY FOREIGN UNIQUE CHECK DEFAULT NOT IDENTITY EXPRESSION SYSTEM "
                     "CLUSTERING ROW TAG MASKING PROJECTION SEARCH AGGREGATION ALL".split())
# The same, where the first word alone may name a column.
_NO_ROWS_PAIRS = frozenset({("PERIOD", "FOR"), ("DATA", "METRIC")})
_BOUNDED = frozenset("WHERE LIMIT JOIN".split())


def _words(stmt):
    return [w.upper() for w in re.findall(r"[A-Za-z_][\w$]*", stmt)]


def _outer(stmt):
    """`stmt` less what its parentheses hold; one with no partner stays, with what follows it."""
    out, opened = [], []
    for part in re.split(r"([()])", stmt):
        if part == ")" and opened:
            del out[opened.pop():]
            out.append(" ")
            continue
        if part == "(":
            opened.append(len(out))
        out.append(part)
    return "".join(out)


def _erases(stmt, words, live, d):
    """The rule one statement breaks, or None."""
    head, rest = words[0], words[1:]
    if head == "DROP" and rest[:1] and rest[0] in _ROWS:
        return "sql-drop"
    if head == "ALTER" and rest[:1] == ["TABLE"] and any(
            w == "DROP" and n not in _NO_ROWS and (n, m) not in _NO_ROWS_PAIRS
            for w, n, m in zip(rest, rest[1:], rest[2:] + [""])):
        return "sql-drop"
    if head == "TRUNCATE" and rest:
        return "sql-truncate"
    if d.needs_where or _BOUNDED & set(_words(_outer(stmt))) or (live and re.search(r"[$`]", stmt)):
        return None
    if head == "DELETE" and "FROM" in rest:
        return "sql-delete"
    if head == "UPDATE" and "SET" in rest:
        return "sql-update"
    return None


def erased(sql, live, d):
    """The rule the first statement of `sql` that erases stored data breaks, or None. `live`
    says the shell still expands something in it."""
    in_transaction, pending, in_body, marks = False, None, False, {}
    for stmt in _META.sub(lambda m: ";" if m[1] else "", _masked(sql, live, d)).split(";"):
        m = _HEAD.match(stmt)
        if not m:
            continue
        words = _words(stmt[m.end():])
        if in_body:
            in_body = words != ["END"]
            continue
        if words[0] == "CREATE" and _ROUTINE & set(words[:7]) and "BEGIN" in words:
            in_body = True
        elif words[0] == "BEGIN" or words[:2] == ["START", "TRANSACTION"]:
            in_transaction = True
        elif words[0] == "SAVEPOINT":
            marks[words[-1]] = pending
        elif words[0] == "ROLLBACK" and "TO" in words:
            pending = marks.get(words[-1], pending)     # what came before the savepoint stands
        elif words[0] in ("ROLLBACK", "ABORT"):
            pending, in_transaction = None, False
        elif words[0] in ("COMMIT", "END"):
            if pending:
                return pending
            in_transaction = False
        else:
            rule = _erases(stmt, words, live, d)
            if rule and (not in_transaction or (d.ddl_commits and rule in ("sql-drop", "sql-truncate"))):
                return rule
            pending = pending or rule
    return None


def _judge(bodies, s, i, a, b):
    """The rule the client at word i of segment a..b breaks with the SQL it is given, or None."""
    name = sw.basename(s.w[i])
    at = [j for j in range(i + 1, b + 1) if not sw.HEREDOC.fullmatch(s.w[j])]
    words = [sw.word(s, j) for j in at]
    given, reads_stdin = READERS[name](words)
    sqls = []
    for j, sql in given:
        live = s.live[at[j]]
        src = bodies.value(sql, live)          # "$(cat <<EOF ...)" is that heredoc's text
        sqls.append(bodies.docs[src[1]] if src[0] == "doc" else (sql, live))
    if reads_stdin:
        sqls += filter(None, [_stdin(bodies, s, a, b)])
    d = _dialect(name, words, sqls)
    if name == "bq":                           # each word alone: a flag's value may be among them
        return next(filter(None, (erased(t, live, d) for t, live in sqls)), None)
    # One session runs them all, so a BEGIN in one holds for the next.
    return erased(";\n".join(t for t, _ in sqls), any(live for _, live in sqls), d)


def runs(doc):
    """The `database-runs` test: {"runs": {rule: [client per run]}, "looped": whether the
    command has a loop word}, or None when it breaks no rule. A segment is one run."""
    if not doc.text or not _NAMED.search(doc.text):
        return None
    bodies = sw.Bodies(doc, doc.text, expanded=True)
    segs, loop = sw.segments(doc, sw.PROSE_PROCESS, bodies.texts(sw.PROSE_PROCESS))
    found = {}
    for s, a, b, nested in segs:
        g = sw.cmd_index(s, a, b, _CLIENT, nested, prose=sw.PROSE_PROCESS)
        if g is None:
            continue
        # A container may share its client's name: `docker exec mysql mysql -e ...`.
        at = [g] if nested else [i for i in range(g, b + 1) if s.k[i] == "w" and _CLIENT.search(s.w[i])]
        hit = next(((r, s.w[i]) for i in at for r in [_judge(bodies, s, i, a, b)] if r), None)
        if hit:
            found.setdefault(hit[0], []).append(sw.basename(hit[1]))
    return {"runs": found, "looped": loop} if found else None


def approval(doc, guard, found):
    """The `database-approval` handler: each run of a rule spends one of the user's approvals of that rule."""
    return (yield from run_approval(doc, guard, found, RULES))
