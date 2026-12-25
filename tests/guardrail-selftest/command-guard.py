"""Everyday commands that only mention a guarded file or flag must pass; the same words as a real action must not."""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'scripts/lib'))
import policy

PASS = [
    'git commit -m "chore: ignore .env"',
    'git commit -am "chore: ignore .env"',
    'git commit --message="chore: ignore .env"',
    'git commit -m "docs: a -> tsconfig.json"',
    'git commit -m "x; cat .env"',
    'git commit -m "move to docs/spec/deferred.md"',
    'git add docs/spec/deferred.md',
    'git restore --staged tsconfig.json',
    'git restore --staged docs/spec/deferred.md',
    'cat src/guardrails/maus-gate src/guardrails/reseal.sh',
    'grep -n maus-gate reseal.sh',
    "# don't run git commit --no-verify\ngit status\n# it's fine",
    'git log --grep="#12" && echo a#b',
    'sed -n 1,20p src/guardrails/uninstall.sh',
    'gh pr create --title "x" --body "stop reading .env"',
    'grep ">" tsconfig.json',
    'find . -name "*.py" -exec wc -l {} \\;',
    'git commit -m "$(cat <<\'EOF\'\nfix: ignore .env\n\nno more git commit --no-verify\ncat .env\nEOF\n)"',
    "cat > notes.md <<'EOF'\nnever run git commit --no-verify\nor maus-gate reseal\necho x > tsconfig.json\nEOF",
    "python3 - <<'E'\nprint('git commit --no-verify')\nE",
]
STOP = [
    'cat .env',
    'git commit -m x && cat .env',
    'git commit -F .env',
    'git commit -m x; echo y > tsconfig.json',
    'echo "a" > "tsconfig.json"',
    'echo "$(cat .env)"',
    'git commit -m "$(cat .env)"',
    'cat docs/spec/deferred.md',
    'cat < docs/spec/deferred.md',
    'git diff docs/spec/deferred.md',
    'git restore tsconfig.json',
    'git restore --staged --worktree tsconfig.json',
    'git commit --no-verify -m x',
    'git commit -m "x" -n',
    'maus-gate reseal',
    'bash src/guardrails/reseal.sh',
    'sudo ./uninstall.sh',
    'cd a && maus-gate grant secret',
    'FOO=1 maus-gate uninstall',
    'timeout 60 maus-gate reseal',
    'sudo -u me maus-gate reseal',
    '>log.txt maus-gate reseal',
    'caffeinate maus-gate reseal',
    'npx maus-gate uninstall',
    "# don't keep the old config\nrm tsconfig.json\n# it's regenerated below",
    "# don't wait\ngit commit --no-verify -m x\n# it's urgent",
    "ls # what's here\ncat .env\n# that's all",
    'echo $(maus-gate reseal)',
    "sed -i '' s/a/b/ tsconfig.json",
    "echo it's > tsconfig.json",
    "bash <<'EOF'\ngit commit --no-verify -m x\nEOF",
    'cat <<EOF | sh\ncat .env\nEOF',
    "cat > a.sh <<'EOF'\ngit commit --no-verify\nEOF\nbash a.sh",
    'cat <<EOF\n$(cat .env)\nEOF',
    "cat > tsconfig.json <<'EOF'\n{}\nEOF",
    'git commit -m x <<EOF\nEOF\ncat .env',
]

wrong = [('stopped', c, policy.shell_decision(c, set())[1]) for c in PASS if policy.shell_decision(c, set())]
wrong += [('let through', c) for c in STOP if not policy.shell_decision(c, set())]
assert not wrong, '\n'.join(map(str, wrong))
print(f'ok: {len(PASS)} everyday commands pass, {len(STOP)} real actions stop')
