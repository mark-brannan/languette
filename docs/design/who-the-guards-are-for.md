# Who the guards are for

Homer Simpson.

Not Montgomery Burns. Burns means harm, and he'll find a way around anything
that reads shell text. For him you want a sandbox, and credentials he can't
reach.

Not Ned Flanders either. Ned never slips, and Ned is a cartoon.

Your agent is Homer: good-natured, often right, and now and then asleep at the
console of a nuclear plant. He writes this, meaning well:

```
git commit -m "fix: the `|| echo 99` fallback hid the exit code"
```

The shell takes the backticks for a command, can't run it, and commits anyway:
`fix: the  fallback hid the exit code`. No malice, no alarm, just a D'oh in
your git history. A guard stops it, says what's wrong, and Homer tries again.

So we trust him, *cautiously*:

| Homer writes | The guard |
|---|---|
| a command that is broken | stops it: it's a slip, and cheap to fix |
| a command that does harm the guard knows | stops it, and says why |
| `rm -rf "$DIR"`, an ordinary command whose value the guard can't see | lets him get on with his day |

Something built to get past a guard may well get past. A guard doesn't wave it
through on purpose: malice is hard and costly to detect, so the guards assume
good intent and don't go looking for it. Zero trust is the tool for Burns.
