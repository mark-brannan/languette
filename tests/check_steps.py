"""Steps for features/check.feature: `python3 -m languette check` and the GitHub Action's script,
run by subprocess against the doctor's fake HOME (doctor_steps.py). conftest.py imports these,
so pytest-bdd finds them."""

import json
import os
import subprocess
import sys

from hamcrest import assert_that, contains_string, equal_to, has_entries, is_not
from pytest_bdd import given, parsers, then, when

from paths import ROOT


@when(parsers.re(r"languette check(?P<args>(?: --\w+)*) judges `(?P<command>[^`]*)`(?P<stdin> on stdin)?"))
def _judges(doctor, args, command, stdin):
    given_as = () if stdin else (command,)
    doctor.run(doctor.home / "project", *args.split(), *given_as, stdin=command if stdin else None, command="check")


@then(parsers.re(r'the verdict is "(?P<line>[^"]+)"(?:, naming "(?P<text>[^"]+)")?'))
def _verdict(doctor, line, text):
    assert_that(doctor.out.splitlines()[:1], equal_to([line]), doctor.out + doctor.err)
    assert_that(doctor.out, contains_string(text or ""))


@then(parsers.re(r"the JSON has `(?P<fields>.*)`"))
def _json(doctor, fields):
    assert_that(json.loads(doctor.out), has_entries(json.loads(fields)))


@given(parsers.re(r'the repo tracks "(?P<name>[^"]+)" holding `(?P<text>[^`]*)`'))
def _tracks(doctor, name, text):
    repo = doctor.home / "project"
    (repo / name).parent.mkdir(parents=True, exist_ok=True)
    (repo / name).write_text(text.replace("\\n", "\n") + "\n")
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "add", "--", name], check=True)


@given(parsers.re(r'the repo tracks "(?P<name>[^"]+)", more nested than the guards read'))
def _tracks_unread(doctor, name):
    _tracks(doctor, name, "rm -rf build\n" + 'echo "$(date)"\n' * 100)


@given(parsers.re(r"languette check crashes on (?P<which>the first|every file)"))
def _crashes(doctor, which):
    """A python3 first on PATH that exits 2, as a check with no verdict does, once or every time."""
    ran = doctor.aside / "python3-ran"
    once = f'[ ! -e "{ran}" ] || exec "{sys.executable}" "$@"\n: >"{ran}"\n' if which == "the first" else ""
    doctor.stub("python3", f"{once}echo boom >&2\nexit 2")


@when(parsers.re(r"the action checks `(?P<files>[^`]*)`"))
def _action(doctor, files):
    doctor.write_installs()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE_", "LANGUETTE_"))}
    env.update(HOME=str(doctor.home), FILES=files.replace("\\n", "\n"),
               PATH=f"{doctor.bin}{os.pathsep}{os.environ['PATH']}")
    r = subprocess.run(["bash", str(ROOT / "action/check-files.sh")], cwd=doctor.home / "project", env=env,
                       capture_output=True, text=True, timeout=60)
    doctor.out, doctor.err, doctor.code = r.stdout, r.stderr, r.returncode


@then(parsers.re(r'it annotates "(?P<name>[^"]+)" with an? (?P<level>error|warning) naming "(?P<text>[^"]+)"'))
def _annotates(doctor, name, level, text):
    found = [ln for ln in doctor.out.splitlines() if ln.startswith(f"::{level} file={name},")]
    assert_that(len(found), equal_to(1), doctor.out + doctor.err)
    assert_that(found[0], contains_string(text))


@then(parsers.re(r'it says nothing of "(?P<name>[^"]+)"'))
def _says_nothing(doctor, name):
    assert_that(doctor.out, is_not(contains_string(name)))
