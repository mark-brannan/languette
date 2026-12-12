"""A `<<` inside arithmetic is a shift: it opens no heredoc, so the lines below stay commands."""

import pytest

from languette.quoting import _heredocs


@pytest.mark.parametrize("arith", ["echo $((1 <<EOF))", "((x = 1 <<EOF))", "x=$(( 2 <<EOF + (1) ))"])
def test_a_shift_inside_arithmetic_opens_no_heredoc(arith):
    text = arith + "\ngit push --force origin main\nEOF\n"
    assert _heredocs(text) == (text, [])          # the lines below stay commands for every guard


def test_a_real_opener_beside_arithmetic_still_takes_its_body():
    stripped, docs = _heredocs("echo $((1 <<EOF)) <<X\nbody\nX\nls\n")
    assert docs == [("body", False)]
    assert stripped == "echo $((1 <<EOF))  HEREDOC \nls\n"


def test_an_arithmetic_that_never_closes_reads_as_before():
    stripped, docs = _heredocs("echo $((1 <<EOF\nrm x\nEOF\n")
    assert docs == [("rm x", False)]              # no `))`: the opener is a heredoc


def test_a_quoted_arithmetic_opener_hides_nothing():
    text = "echo '$(('\ncat <<A '))'\nx <<B\nA\necho RAN\nB\n"
    assert "echo RAN" in _heredocs(text)[0]


def test_a_here_string_after_an_opener_is_no_opener():
    stripped, docs = _heredocs("cat <<A <<<x\nbody\nA\necho RAN\nx\n")
    assert docs == [("body", False)]
    assert "echo RAN" in stripped



@pytest.mark.parametrize("opener", ["((cat) <<A )", "x=$((cat) <<A )"])
def test_nested_subshells_are_not_arithmetic(opener):
    stripped, docs = _heredocs(opener + "\ncat <<B\nA\nrm -rf examples\nB\n")
    assert docs[0] == ("cat <<B", False)          # <<A is a heredoc: bash reads ( (cat) <<A )
    assert "rm -rf examples" in stripped
