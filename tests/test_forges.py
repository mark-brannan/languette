"""Forges as rows (docs/design/forges.md): which forge a remote's URL names,
and the world asking that forge's client."""

import json
import os

import pytest
from hamcrest import assert_that, equal_to

from languette import scan
from languette.verdict import Need
from languette.world import World


@pytest.mark.parametrize("url, want", [
    ("https://github.com/o/r.git", ("github", "github.com", "o/r")),
    ("git@github.com:o/r.git", ("github", "github.com", "o/r")),
    ("ssh://git@ssh.github.com:443/o/r/", ("github", "github.com", "o/r")),
    ("https://user:tok@GitHub.com/o/r", ("github", "github.com", "o/r")),
    ("git@gitlab.com:g/sub/p.git", ("gitlab", "gitlab.com", "g/sub/p")),
    ("https://gitlab.example.com/g/p", ("gitlab", "gitlab.example.com", "g/p")),
    ("ssh://git@altssh.gitlab.com:443/g/p.git", ("gitlab", "gitlab.com", "g/p")),
    ("https://github.com/o/r/x", None),          # not a GitHub repo's path
    ("https://github.com/o/..", None),
    ("https://codeberg.org/o/r", ("forgejo", "codeberg.org", "o/r")),
    ("git@codeberg.org:o/r.git", ("forgejo", "codeberg.org", "o/r")),
    ("https://gitea.com/o/r", ("forgejo", "gitea.com", "o/r")),
    ("ssh://git@forgejo.example.org:2222/o/r.git", ("forgejo", "forgejo.example.org", "o/r")),
    ("https://codeberg.org/o/r/x", None),        # Forgejo's repo is owner/name
    ("https://git.example.org/o/r", None),       # a self-hosted install no label tells
    ("https://bitbucket.org/o/r", None),         # no row
    ("https://example.com/github.com/o/r", None),
    ("/srv/git/r.git", None),
    ("", None),
])
def test_a_remote_names_its_forge_by_host(url, want):
    assert_that(scan.remote(url), equal_to(want if want is None else scan.Remote(*want)))


@pytest.mark.parametrize("tool, tool_input, want", [
    ("mcp__github__create_issue", {}, True),
    ("mcp__claude_ai_GitHub__create_issue", None, True),
    ("mcp__codeberg__create_issue", {}, True),
    ("mcp__work__create_issue", {"owner": "o", "repo": "r"}, True),
    ("mcp__work__create_issue", {"owner": "o"}, False),
    ("mcp__work__create_issue", {"owner": "", "repo": "r"}, False),
    ("mcp__work__create_issue", {"project_id": "g/p"}, True),
    ("mcp__work__create_issue", {"project_id": "g%2Fp"}, True),
    ("mcp__work__delete_issue", {"project_id": 42, "issue_iid": 7}, True),
    ("mcp__work__create_issue", {"project_id": 42}, False),
    ("mcp__linear__create_issue", {"team": "ENG"}, False),
    ("mcp__linear__create_github_issue", {}, False),    # the tool's name is not the server's
    ("Bash", {"owner": "o", "repo": "r"}, False),
    (None, {}, False),
])
def test_an_mcp_call_is_a_forges_by_its_server_or_its_repo(tool, tool_input, want):
    assert_that(scan.mcp_forge(tool, tool_input), equal_to(want))


@pytest.fixture
def client(tmp_path):
    """A forge client on PATH that logs its argv and answers $ANSWER, exiting $CODE."""
    def make(name):
        f = tmp_path / name
        f.write_text('#!/bin/sh\nprintf \'%s\\n\' "${0##*/} $*" > "$LOG"\nprintf \'%s\\n\' "$ANSWER"\nexit "$CODE"\n')
        f.chmod(0o755)
    return make


@pytest.mark.parametrize("forge, host, code, answer, argv, status", [
    ("github", "github.com", 0, {"a": 1}, "gh api p", 200),
    ("github", "github.com", 1, {"message": "Not Found", "status": "404"}, "gh api p", 404),
    ("gitlab", "gitlab.com", 0, [], "glab api p", 200),
    ("gitlab", "gitlab.example.com", 1, {"message": "404 Project Not Found"},
     "glab api --hostname gitlab.example.com p", 404),
    ("gitlab", "gitlab.com", 1, {"error": "invalid_token"}, "glab api p", None),
])
def test_the_world_asks_the_forges_own_client(client, tmp_path, forge, host, code, answer, argv, status):
    client(scan.FORGES[forge]["cli"])
    env = {"PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}", "LOG": str(tmp_path / "log"),
           "ANSWER": json.dumps(answer), "CODE": str(code)}
    got = World(env, {}).answer(Need("forge-api", forge, host, "p"))
    assert_that(got, equal_to((status, answer if status else None)))
    assert_that((tmp_path / "log").read_text().strip(), equal_to(argv))


@pytest.fixture
def tea(tmp_path):
    """A tea on PATH: `logins list` answers $LOGINS, `api` logs its argv, writes $STATUS to
    stderr and answers $ANSWER, exiting $CODE, as tea does whatever the HTTP status."""
    f = tmp_path / "tea"
    f.write_text('#!/bin/sh\nif [ "$1" = logins ]; then printf \'%s\\n\' "$LOGINS"; exit 0; fi\n'
                 'printf \'%s\\n\' "tea $*" > "$LOG"\nprintf \'%s\\n\' "$STATUS" >&2\n'
                 'printf \'%s\\n\' "$ANSWER"\nexit "$CODE"\n')
    f.chmod(0o755)
    return lambda **kw: {"PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}", "LOG": str(tmp_path / "log"),
                         "CODE": "0", "STATUS": "HTTP/1.1 200 OK", "ANSWER": "[]", **kw}


LOGINS = json.dumps([{"name": "work", "url": "https://forgejo.example.org", "ssh_host": "", "user": "u"},
                     {"name": "cb", "url": "https://codeberg.org", "ssh_host": "", "user": "u"},
                     {"name": "port", "url": "https://Gitea.example.com:3000/", "ssh_host": "", "user": "u"},
                     {"name": "bad", "url": "https://[forgejo", "ssh_host": "", "user": "u"}])


@pytest.mark.parametrize("host, logins, code, status, answer, argv, want", [
    ("codeberg.org", LOGINS, 0, "HTTP/1.1 200 OK", [{"a": 1}],
     "tea api --include --login cb p", 200),
    ("forgejo.example.org", LOGINS, 0, "HTTP/2.0 404 Not Found", {"message": "not found"},
     "tea api --include --login work p", 404),
    ("gitea.com", LOGINS, 0, "HTTP/1.1 200 OK", [], None, None),          # no login on that host
    ("gitea.example.com", LOGINS, 0, "HTTP/1.1 200 OK", [], "tea api --include --login port p", 200),
    ("codeberg.org", LOGINS, 0, "Warning: old config\nHTTP/1.1 200 OK", [], "tea api --include --login cb p", 200),
    ("codeberg.org", "not json", 0, "HTTP/1.1 200 OK", [], None, None),
    ("codeberg.org", LOGINS, 1, "Error: request failed", {}, "tea api --include --login cb p", None),
])
def test_the_world_asks_tea_through_the_hosts_login(tea, tmp_path, host, logins, code, status, answer, argv, want):
    env = tea(LOGINS=logins, CODE=str(code), STATUS=status, ANSWER=json.dumps(answer))
    got = World(env, {}).answer(Need("forge-api", "forgejo", host, "p"))
    assert_that(got, equal_to((want, answer if want else None)))
    log = tmp_path / "log"
    assert_that(log.read_text().strip() if log.exists() else None, equal_to(argv))


def _api(command):
    """The GhApi of a `gh api` command."""
    s = scan.Scan(command)
    return scan.gh_api(s, 2, len(s.w) - 1)


@pytest.mark.parametrize("command, graphql, writes", [
    ("gh api graphql -f query='{viewer{login}}'", True, False),
    ("gh api https://ghe.example.com/api/graphql -f query='{viewer{login}}'", True, False),
    ("gh api --hostname ghe.example.com graphql -f query='mutation{x}'", True, True),
    ("gh api https://ghe.example.com/api/graphql -f query='mutation{x}'", True, True),
    ("gh api -X POST graphql -f query='query{viewer{login}}'", True, False),
    ('gh api graphql -f query="{repository(name:\\"$R\\"){id}}"', True, False),   # a read, filled at run time
    ('gh api graphql -f query="$Q"', True, None),
    ("gh api graphql --input q.json", True, None),
    ("gh api graphql", True, False),                          # no query sent: nothing can run
    ("gh api graphql -f variables='{}'", True, False),
    ("gh api graphql -F query=@q.graphql", True, None),
    ("gh api repos/o/r/issues", False, False),
    ("gh api repos/o/r/issues -f title=t", False, True),
    ("gh api -X GET repos/o/r/issues -f state=open", False, False),
    ("gh api -X DELETE repos/o/r/issues/1/labels", False, True),
])
def test_one_reading_of_a_gh_api_call(command, graphql, writes):
    api = _api(command)
    assert_that((api.graphql, api.writes), equal_to((graphql, writes)))


@pytest.mark.parametrize("command, repo", [
    ("gh issue delete 7", None),
    ("GH_REPO=a/one gh issue delete 7", "a/one"),
    ("GH_REPO=a/one GH_REPO=b/two gh issue delete 7", "b/two"),      # the shell keeps the last
    ("GH_REPO=a/one gh issue delete 7 -R c/three", "c/three"),
    ("gh -R c/three issue delete 7 --repo=d/four", "d/four"),
])
def test_the_target_repo_reads_as_the_shell_and_gh_do(command, repo):
    s = scan.Scan(command)
    g = s.w.index("gh")
    assert_that(scan.gh_repo(s, 0, g, len(s.w) - 1), equal_to(repo))
