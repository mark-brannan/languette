"""guard-infra's walk and its handler (languette/rules/guard_infra.py is the rule
set): a command that destroys real infrastructure runs only after the user said
yes to it, once, through AskUserQuestion. The spec is features/guard-infra.feature.

The approval is ask-first's: an AskUserQuestion whose answer (not the
question, which is the agent's text) is exactly the rule's label, and one of
whose questions shows the command whole, as code; spent by the first later
call that runs that command, as the transcript shows it, one click for one run. A command that runs
a rule twice needs two approvals; one inside a loop or xargs is denied
outright. Unlike ask-first, the list is built in, not the repo's.

Rules, judged on the words after the tool's name, global options skipped:

  rule                      command
  terraform-destroy         terraform|tofu|terragrunt destroy, or apply -destroy
  terraform-apply           terraform|tofu|terragrunt apply -auto-approve
  pulumi-destroy            pulumi destroy|down, unless --preview-only
  pulumi-up                 pulumi up|update --yes|-y, unless --preview-only
  cdk-destroy               cdk destroy
  cdk-deploy                cdk deploy --require-approval never
  aws-terminate-instances   aws ec2 terminate-instances, unless --dry-run
  aws-delete                aws <service> delete-*, unless --dry-run; so
                            rds delete-db-instance too
  aws-s3-rm                 aws s3 rm --recursive, unless --dryrun
  aws-s3-rb                 aws s3 rb --force
  gcloud-delete             gcloud ... delete
  az-delete                 az ... delete
  kubectl-delete            kubectl delete, unless --dry-run (bare, =client
                            or =server)
  helm-uninstall            helm uninstall|delete|del|un, unless --dry-run
  eksctl-delete             eksctl delete, any resource; one that only plans
                            without --approve is asked about too

Terragrunt is terraform with its own options skipped; `run-all`/`run --all`
fans out over modules and is one run here. The approval is the command's, not
the rule's: a click on "Run kubectl delete" under a question showing
`kubectl delete pod web-1` pays for that command only, never for `kubectl
delete namespace prod`, which is why the deny tells the agent to put the
exact command in the question. Plans, previews, reads and
--help pass, since no rule names them. The tool is
found through wrappers, chains, `sh -c "..."`, `echo ... | sh` and the
launchers npx, bunx, `pnpm|yarn dlx` (`npx aws-cdk@2 destroy`); prose (grep,
git commit -m, cat) and process tools (pkill -f) that merely name a command
are not running it. Not seen: a run inside a script (`make destroy`), behind a
variable (`terraform $ACTION`), in a config file (cdk.json's requireApproval),
or applying a saved plan (`terraform apply plan.tfplan`); nor oc, helmfile,
docker, ansible or a database's DROP.

Two controls, each skipped only when its own setting is exactly `false`:
guard_infra_apply for the rules of an unreviewed apply (terraform-apply,
pulumi-up, cdk-deploy), guard_infra_destroy for every other rule.

In dontAsk, where AskUserQuestion is denied unseen, the deny leaves the run to
the user instead of sending the agent to ask.
"""

import re

from languette import scan as sw
from languette.messages import say
from languette.secrets import quote
from languette.verdict import approve, bound, deny, no_approver, option_key

# Each control's own switch, off only when exactly "false".
APPLY = "CLAUDE_PLUGIN_OPTION_GUARD_INFRA_APPLY"
DESTROY = "CLAUDE_PLUGIN_OPTION_GUARD_INFRA_DESTROY"
APPLIES = frozenset(("terraform-apply", "pulumi-up", "cdk-deploy"))

# id -> (approve_label, what it does, cost, what to run instead). {tool} is the
# command word as written (terraform or tofu).
RULES = {
    "terraform-destroy": (
        "Run terraform destroy", "destroys the infrastructure",
        "deletes every resource the state manages, and the data on them",
        "`{tool} plan -destroy` lists what would go"),
    "terraform-apply": (
        "Run terraform apply unreviewed", "applies with -auto-approve",
        "applies a plan nobody read, which can create, change or delete real resources",
        "`{tool} plan` shows the change"),
    "pulumi-destroy": (
        "Run pulumi destroy", "destroys the stack",
        "deletes every resource in the stack, and the data on them",
        "`pulumi destroy --preview-only` lists what would go"),
    "pulumi-up": (
        "Run pulumi up unreviewed", "updates with --yes",
        "applies a change nobody read, which can create, change or delete real resources",
        "`pulumi preview --diff` shows the change"),
    "cdk-destroy": (
        "Run cdk destroy", "destroys stacks",
        "deletes the stacks and every resource in them",
        "`cdk ls` lists the stacks, `cdk diff` shows what a deploy would change"),
    "cdk-deploy": (
        "Run cdk deploy unreviewed", "deploys with --require-approval never",
        "skips the review of IAM and security-group changes",
        "`cdk diff` shows the change, with the security-sensitive parts called out"),
    "aws-terminate-instances": (
        "Run aws ec2 terminate-instances", "terminates EC2 instances",
        "terminates the instances, and the data on their instance-store volumes with them",
        "`aws ec2 describe-instances` shows what would go, and `--dry-run` checks the call"),
    "aws-delete": (
        "Run aws delete", "deletes cloud resources",
        "deletes the resource, and usually the data in it, with no recycle bin",
        "the matching `describe-*`, `get-*` or `list-*` call shows what would go (`--dry-run` where the service has it)"),
    "aws-s3-rm": (
        "Run aws s3 rm --recursive", "deletes every object under a prefix",
        "deletes every object under the prefix; only a versioned bucket keeps older versions",
        "`--dryrun` lists what would go, and `aws s3 ls --recursive` shows what is there"),
    "aws-s3-rb": (
        "Run aws s3 rb --force", "empties a bucket and deletes it",
        "deletes every object in the bucket, then the bucket",
        "`aws s3 ls s3://<bucket> --recursive` shows what it holds"),
    "gcloud-delete": (
        "Run gcloud delete", "deletes cloud resources",
        "deletes the resource, and usually the data in it",
        "`gcloud ... describe` or `gcloud ... list` shows what would go"),
    "az-delete": (
        "Run az delete", "deletes cloud resources",
        "deletes the resource, and usually the data in it; a resource group takes everything in it",
        "`az ... show` or `az ... list` shows what would go"),
    "kubectl-delete": (
        "Run kubectl delete", "deletes cluster objects",
        "deletes the objects; a namespace takes everything in it, and a volume claim its data",
        "`--dry-run=server` shows what would go, and `kubectl get` shows what is there"),
    "helm-uninstall": (
        "Run helm uninstall", "uninstalls a release",
        "removes the release and the resources it created from the cluster",
        "`helm uninstall <release> --dry-run` shows what would go, and `helm status` what is there"),
    "eksctl-delete": (
        "Run eksctl delete", "deletes EKS resources",
        "deletes the cluster, node group or other resource and the AWS resources behind it; a cluster takes its workloads",
        "`eksctl get` shows what is there"),
}

TOOLS = frozenset("terraform tofu terragrunt pulumi cdk aws-cdk aws gcloud az kubectl helm eksctl".split())
_TOOL = re.compile(r"(?:^|/)(?:" + "|".join(sorted(TOOLS)) + r")(?:@[^/]*)?\Z")
_ANY = re.compile(r"(?:^|/)(?:" + "|".join(sorted(TOOLS | sw.LAUNCH)) + r")(?:@[^/]*)?\Z")
_LAUNCHER = re.compile(r"(?:^|/)(?:" + "|".join(sorted(sw.LAUNCH)) + r")\Z")
HELP = frozenset("-h -help --help".split())
# Each program's options that take the next word as their value, so the value is no subcommand
# (docs/design/guard-rules.md, "A program description"); an option outside it is a flag.
VALUED = {
    "terragrunt": frozenset(
        "--terragrunt-config --config --terragrunt-working-dir --working-dir --terragrunt-download-dir "
        "--download-dir --terragrunt-iam-role --iam-assume-role --terragrunt-parallelism --parallelism "
        "--terragrunt-include-dir --queue-include-dir --terragrunt-exclude-dir --queue-exclude-dir "
        "--terragrunt-log-level --log-level --terragrunt-source --source".split()),
    "pulumi": frozenset("--color --cwd -C --profiling --tracing --memprofilerate --verbose -v".split()),
    "cdk": frozenset("-a --app -c --context -p --plugin --profile -r --role-arn -o --output --proxy "
                     "--ca-bundle-path --toolkit-stack-name --build --lookups --notices".split()),
    "aws": frozenset("--profile --region --endpoint-url --output --query --ca-bundle --cli-read-timeout "
                     "--cli-connect-timeout --color --cli-binary-format".split()),
    "kubectl": frozenset(
        "-n --namespace --context --kubeconfig --cluster --user -s --server --token --as --as-group "
        "--as-uid --certificate-authority --client-certificate --client-key --cache-dir "
        "--request-timeout --tls-server-name --username --password --profile --profile-output "
        "--log-flush-frequency -v --v --vmodule".split()),
    "helm": frozenset("-n --namespace --kube-context --kubeconfig --kube-apiserver --kube-token "
                      "--kube-as-user --kube-as-group --kube-ca-file --kube-tls-server-name "
                      "--registry-config --repository-cache --repository-config --burst-limit "
                      "--qps".split()),
}


def _name(word):
    """The tool a command word names: its basename, without an @version."""
    b = sw.basename(word)
    b = b.split("@", 1)[0] if "@" in b[1:] else b
    return "cdk" if b == "aws-cdk" else b


def _flag(rest, *names):
    """The last `-name`, `--name` or `--name=value` among `rest`: None when
    absent, "" when bare, else the value. Names carry no dashes."""
    v = None
    for w in rest:
        m = re.fullmatch(r"--?([^=]+)(?:=(.*))?", w)
        if m and m.group(1) in names:
            v = m.group(2) or ""
    return v


def _on(v):
    """A boolean flag's value, as Go's and Python's flag parsers read it."""
    return v is not None and v.lower() not in ("false", "f", "0")


def _after(rest, name):
    """The value of --name, as `--name=v` or `--name v`."""
    for i, w in enumerate(rest):
        if w.startswith(f"--{name}="):
            return w.split("=", 1)[1]
        if w == f"--{name}" and i + 1 < len(rest):
            return rest[i + 1]
    return None


def _terraform(rest):
    sub = (sw.operands(rest) or [None])[0]
    if sub == "destroy" or (sub == "apply" and _on(_flag(rest, "destroy"))):
        return "terraform-destroy"
    if sub == "apply" and _on(_flag(rest, "auto-approve")):
        return "terraform-apply"


def _terragrunt(rest):
    """Terraform, after terragrunt's own options and the run-all forms."""
    words = sw.operands(rest, VALUED["terragrunt"], options=True)
    pos = sw.operands(words)
    if pos and pos[0] in ("run-all", "run"):
        words = words[words.index(pos[0]) + 1:]
    elif pos and pos[0] in ("destroy-all", "apply-all"):
        words = [pos[0][:-4]] + words[words.index(pos[0]) + 1:]
    return _terraform(words)


def _pulumi(rest):
    sub = (sw.operands(rest, VALUED["pulumi"]) or [None])[0]
    if _on(_flag(rest, "preview-only")):
        return None
    if sub in ("destroy", "down"):
        return "pulumi-destroy"
    yes = _on(_flag(rest, "yes")) or any(re.fullmatch(r"-[yfrdeE]*y[yfrdeE]*", w) for w in rest)
    if sub in ("up", "update") and yes:
        return "pulumi-up"


def _cdk(rest):
    sub = (sw.operands(rest, VALUED["cdk"]) or [None])[0]
    if sub == "destroy":
        return "cdk-destroy"
    if sub == "deploy" and _after(rest, "require-approval") == "never":
        return "cdk-deploy"


def _aws(rest):
    pos = sw.operands(rest, VALUED["aws"])
    service, op = (pos + [None, None])[:2]
    dry = _on(_flag(rest, "dry-run"))
    if op == "terminate-instances" and not dry:
        return "aws-terminate-instances"
    if op and op.startswith("delete-") and not dry:
        return "aws-delete"
    if service == "s3" and op == "rm" and _on(_flag(rest, "recursive")) and not _on(_flag(rest, "dryrun")):
        return "aws-s3-rm"
    if service == "s3" and op == "rb" and _on(_flag(rest, "force")):
        return "aws-s3-rb"


def _kubectl(rest):
    if (sw.operands(rest, VALUED["kubectl"]) or [None])[0] != "delete":
        return None
    dry = _flag(rest, "dry-run")
    if dry is None or dry not in ("", "client", "server", "true"):
        return "kubectl-delete"


def _helm(rest):
    if (sw.operands(rest, VALUED["helm"]) or [None])[0] in ("uninstall", "delete", "del", "un") \
            and not _on(_flag(rest, "dry-run")):
        return "helm-uninstall"


def _delete(rule):
    return lambda rest: rule if "delete" in sw.operands(rest) else None


JUDGE = {"terraform": _terraform, "tofu": _terraform, "terragrunt": _terragrunt, "pulumi": _pulumi, "cdk": _cdk, "aws": _aws,
         "gcloud": _delete("gcloud-delete"), "az": _delete("az-delete"), "kubectl": _kubectl, "helm": _helm,
         "eksctl": _delete("eksctl-delete")}


def _judge(word, rest):
    """The rule the command `word rest...` breaks, or None."""
    if HELP & set(rest):
        return None
    return JUDGE[_name(word)](rest)


def _candidates(s, g, b, nested):
    """Indices of tool words to judge in a segment whose first tool-or-launcher
    word is g. A launcher (npx, pnpm dlx) hands over to the first tool after it."""
    if _LAUNCHER.search(s.w[g]) and not _TOOL.search(s.w[g]):
        return [i for i in range(g + 1, b + 1) if s.k[i] == "w" and _TOOL.search(s.w[i])][:1]
    if nested:
        return [g]
    return [i for i in range(g, b + 1) if s.k[i] == "w" and _TOOL.search(s.w[i])]


def _switch(rule):
    """The environment variable of the control `rule` belongs to."""
    return APPLY if rule in APPLIES else DESTROY


def _runs(doc):
    """({rule: [tool name per run]}, whether the command has a loop word). A
    segment is one run of at most one rule; a rule whose control is off is left out."""
    env = doc.env or {}
    found, (segs, loop) = {}, sw.segments(doc, sw.PROSE_PROCESS)
    for s, a, b, nested in segs:
        g = sw.cmd_index(s, a, b, _ANY, nested, prose=sw.PROSE_PROCESS)
        if g is None:
            continue
        for i in _candidates(s, g, b, nested):
            rule = _judge(s.w[i], s.w[i + 1:b + 1])
            if rule:
                if env.get(_switch(rule)) != "false":
                    found.setdefault(rule, []).append(_name(s.w[i]))
                break
    return found, loop


def runs(doc):
    """The `infra-runs` test: {"runs": {rule: [tool name per run]}, "looped": whether the
    command has a loop word}, or None when it breaks no rule."""
    cmd = doc.text
    if not cmd or not cmd.strip():
        return None
    found, loop = _runs(doc)
    return {"runs": found, "looped": loop} if found else None


def approval(doc, guard, found):
    """The `infra-approval` handler: each run of a rule spends one of the user's approvals
    of that rule; short of one per run, or in a loop, the call is denied."""
    found, loop = found["runs"], found["looped"]
    if loop:
        return deny(say("loop", guard=guard, what=", ".join(f"`{r}`" for r in found),
                        then="Run it once, on its own, after looking at what it would remove."))
    shown = quote(doc)
    if shown is None:          # no ask can show it without its secret
        return deny(say("approval_unshowable", guard=guard))
    # Bound to this command: a yes pays only for a command its ask showed.
    key = {r: bound(RULES[r][0], shown) for r in found}
    approved, done = yield from approve(
        {key[r]: len(found[r]) for r in found},
        lambda e: say("transcript_unreadable", guard=guard, err=e, cmd=shown,
                      then="Ask the user to run it themselves."))
    if done:
        return done[0]
    parts, alone = [], no_approver(doc)
    for r in found:
        label, what, cost, instead = RULES[r]
        n, have = len(found[r]), len(approved[key[r]])
        if have >= n:
            continue
        if alone:
            why = say("infra_unattended", cmd=shown, what=what, rule=r, cost=cost,
                      instead=instead.format(tool=found[r][0]), nobody=alone[0])
        else:
            why = say("infra_need", cmd=shown, what=what, rule=r,
                      times=(say("infra_times", n=n, have=have) if n > 1 else ""),
                      cost=cost, instead=instead.format(tool=found[r][0]), label=label)
        parts.append(say("switched", why=why, switch=option_key(_switch(r))))
    parts.append(alone[1] if alone else say("ask_way"))
    return deny(say("judged", guard=guard, why="\n\n".join(parts)))
