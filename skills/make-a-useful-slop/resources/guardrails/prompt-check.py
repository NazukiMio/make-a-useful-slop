#!/usr/bin/env python3
"""Check text files written for AI (skills, prompts, instruction files) against .maus/prompt-budget (or .guardrails/prompt-budget).

Rules, one per line ('#' starts a note line; a glob never contains spaces):
  aim   <glob> <max_lines|-> <max_chars|-> [<max_tokens|->]  soft: going over prints a note and still passes
  limit <glob> <max_lines|-> <max_chars|-> [<max_tokens|->]  hard: going over fails
                                                             (the last matching aim or limit line wins for a file)
  deny  <glob> <python regex>                                every matching file must not match
  need  <glob> <python regex>                                every matching file must match
  refs  <glob> <folder>                                      every `path/file.ext` in backticks whose first part is a
                                                             folder inside <folder> must exist there, and so must the
                                                             heading "N." for every "x.md section N" or "x.md §N"
Globs are repo-relative: '*' stays inside one folder, '**/' spans folders.
Symlinks are skipped in both modes (the file they point to is checked under its own path);
a covered file that is not UTF-8 text is reported, never skipped.
Exit 0 = clean, 1 = findings (printed to stderr), 2 = unreadable or invalid rules.
"""
import argparse
import math
import os
import re
import subprocess
import sys

DEFAULT_CONFIGS = (".maus/prompt-budget", ".guardrails/prompt-budget")


def resolve_default_config(root):
    for rel in DEFAULT_CONFIGS:
        path = os.path.join(root, rel)
        if os.path.isfile(path):
            return rel
    return DEFAULT_CONFIGS[0]


REF = re.compile(r"`([A-Za-z0-9_.-]+)/([A-Za-z0-9_./-]+\.[a-z]{1,5})(?:`|\s|#)")
SECTION = re.compile(r"([A-Za-z0-9_./-]+\.md)`?,? (?:[Ss]ection |§ ?)([0-9]+)")


def is_cjk(code):
    return (
        0x3000 <= code <= 0x303F
        or 0x3040 <= code <= 0x30FF
        or 0x3400 <= code <= 0x4DBF
        or 0x4E00 <= code <= 0x9FFF
        or 0xAC00 <= code <= 0xD7AF
        or 0xFF00 <= code <= 0xFFEF
    )


def estimate_tokens(text):
    """Offline deterministic CJK+ASCII token estimator (zero third-party deps)."""
    if not text:
        return 0
    total = 0.0
    for ch in text:
        code = ord(ch)
        if code < 128:
            if ch.isalnum():
                total += 0.25
            elif ch.isspace():
                total += 0.25 if ch == "\n" else 0.1
            else:
                total += 0.5
        elif is_cjk(code):
            total += 1.3
        else:
            total += 1.0
    return math.ceil(total)


def glob_to_re(pat):
    i, n, out = 0, len(pat), ["^"]
    while i < n:
        if pat[i:i + 3] == "**/":
            out.append("(?:.*/)?")
            i += 3
        elif pat[i:i + 2] == "**":
            out.append(".*")
            i += 2
        elif pat[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pat[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pat[i]))
            i += 1
    out.append("$")
    return re.compile("".join(out))


def git(root, *args):
    return subprocess.run(["git", "-C", root, "-c", "core.quotePath=false", *args],
                          check=True, capture_output=True).stdout


def parse_rules(text):
    rules, errors = [], []
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 2)
        kind = parts[0]
        if kind not in ("aim", "limit", "deny", "need", "refs") or len(parts) < 3:
            errors.append(f"line {number}: expected 'aim|limit <glob> <lines> <chars> [<tokens>]', 'deny|need <glob> <regex>' or 'refs <glob> <folder>'")
            continue
        glob = parts[1]
        if glob.startswith(("/", "./")) or ".." in glob.split("/"):
            errors.append(f"line {number}: glob must be repo-relative without ./ or ..")
            continue
        if kind in ("aim", "limit"):
            caps = parts[2].split()
            if len(caps) not in (2, 3) or not all(c == "-" or c.isdigit() for c in caps):
                errors.append(f"line {number}: {kind} needs 2 or 3 numbers (or '-') for lines, characters, and optional tokens")
                continue
            if len(caps) == 2:
                caps.append("-")
            value = tuple(None if c == "-" else int(c) for c in caps)
        elif kind == "refs":
            value = parts[2].strip().rstrip("/")
            if value.startswith("/") or ".." in value.split("/"):
                errors.append(f"line {number}: refs folder must be repo-relative without ..")
                continue
        else:
            try:
                value = re.compile(parts[2])
            except re.error as exc:
                errors.append(f"line {number}: bad regex ({exc})")
                continue
        rules.append((number, kind, glob, glob_to_re(glob), value))
    return rules, errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=None)
    ap.add_argument("--root", default=".")
    ap.add_argument("--staged", action="store_true", help="check staged files only, reading the index")
    ap.add_argument("--stats", action="store_true", help="print lines, chars, and estimated tokens for limited files")
    opts = ap.parse_args()
    root = opts.root
    if opts.config is None:
        opts.config = resolve_default_config(root)

    try:
        if opts.staged:
            try:
                config_text = git(root, "show", f":{opts.config}").decode("utf-8")
            except subprocess.CalledProcessError:
                with open(f"{root}/{opts.config}", encoding="utf-8") as fh:
                    config_text = fh.read()
            paths = git(root, "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z").decode("utf-8").split("\0")
        else:
            with open(f"{root}/{opts.config}", encoding="utf-8") as fh:
                config_text = fh.read()
            paths = git(root, "ls-files", "-co", "--exclude-standard", "-z").decode("utf-8").split("\0")
    except (OSError, UnicodeDecodeError, subprocess.CalledProcessError) as exc:
        print(f"[prompt-check] cannot read rules or file list: {exc}", file=sys.stderr)
        return 2

    rules, errors = parse_rules(config_text)
    if errors:
        for e in errors:
            print(f"[prompt-check] {opts.config} {e}", file=sys.stderr)
        return 2

    paths = sorted(p for p in paths if p)
    try:
        index = git(root, "ls-files", "-s", "-z").decode("utf-8").split("\0")
    except (UnicodeDecodeError, subprocess.CalledProcessError) as exc:
        print(f"[prompt-check] cannot read the git index: {exc}", file=sys.stderr)
        return 2
    links = {e.split("\t", 1)[1] for e in index if e.startswith("120000 ") and "\t" in e}
    try:
        known = set(git(root, "ls-files", "-z").decode("utf-8").split("\0")) if opts.staged else set(paths)
    except (UnicodeDecodeError, subprocess.CalledProcessError) as exc:
        print(f"[prompt-check] cannot read the file list: {exc}", file=sys.stderr)
        return 2

    def has_section(target, number):
        try:
            if opts.staged:
                body = git(root, "show", f":{target}").decode("utf-8", "replace")
            else:
                with open(f"{root}/{target}", encoding="utf-8", errors="replace") as fh:
                    body = fh.read()
        except (OSError, subprocess.CalledProcessError):
            return True
        return re.search(rf"(?m)^#{{1,6}} (?:§ ?)?{number}(?:[.):\s]|$)", body) is not None

    hits = []
    notes = []
    used = set()
    for path in paths:
        matched = [r for r in rules if r[3].match(path)]
        if not matched:
            continue
        used.update(r[0] for r in matched)
        if path in links or (not opts.staged and os.path.islink(f"{root}/{path}")):
            continue
        try:
            if opts.staged:
                raw = git(root, "show", f":{path}")
            else:
                with open(f"{root}/{path}", "rb") as fh:
                    raw = fh.read()
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            hits.append(f"{path}: not UTF-8 text, so its length and wording cannot be checked; save it as UTF-8")
            continue
        except (OSError, subprocess.CalledProcessError) as exc:
            hits.append(f"{path}: cannot be read ({exc})")
            continue
        limits = [r for r in matched if r[1] in ("aim", "limit")]
        if limits:
            number, size_kind, glob, _, (max_lines, max_chars, max_tokens) = limits[-1]
            lines, chars = text.count("\n"), len(text)
            tokens = estimate_tokens(text) if (max_tokens is not None or opts.stats) else None
            if opts.stats:
                print(f"{path}: {lines} lines, {chars} chars, ~{tokens} tokens")
            over = hits if size_kind == "limit" else notes
            if max_lines is not None and lines > max_lines:
                over.append(f"{path}: {lines} lines, {size_kind} {max_lines} (rule line {number}: {glob})")
            if max_chars is not None and chars > max_chars:
                over.append(f"{path}: {chars} characters, {size_kind} {max_chars} (rule line {number}: {glob})")
            if max_tokens is not None and tokens > max_tokens:
                over.append(f"{path}: ~{tokens} tokens, {size_kind} {max_tokens} (rule line {number}: {glob})")
        for number, kind, glob, _, rx in matched:
            if kind == "deny":
                for lineno, line in enumerate(text.splitlines(), 1):
                    m = rx.search(line)
                    if m:
                        hits.append(f"{path}:{lineno}: contains '{m.group(0)}', not allowed here (rule line {number})")
                        break
            elif kind == "need" and not rx.search(text):
                hits.append(f"{path}: must mention /{rx.pattern}/ (rule line {number})")
            elif kind == "refs":
                for lineno, line in enumerate(text.splitlines(), 1):
                    for top, rest in REF.findall(line):
                        base = f"{rx}/{top}/"
                        if base + rest not in known and any(k.startswith(base) for k in known):
                            hits.append(f"{path}:{lineno}: points to {top}/{rest}, which does not exist in {rx} (rule line {number})")
                    for name, section in SECTION.findall(line):
                        same = [k for k in known if k == f"{rx}/{name}"] or [
                            k for k in known if k.startswith(f"{rx}/") and k.endswith("/" + name)]
                        if len(same) == 1 and not has_section(same[0], section):
                            hits.append(f"{path}:{lineno}: points to {name} section {section}, which has no such heading (rule line {number})")

    if not opts.staged:
        for number, kind, glob, _, _ in rules:
            if number not in used:
                hits.append(f"rule line {number} ({kind} {glob}) matches no file: fix the path or delete the rule")

    for n in notes:
        print(f"[prompt-check] note: {n}", file=sys.stderr)
    if notes:
        print("[prompt-check] Longer than aimed for; this does not block. Shorten only if the text stays clear, "
              "or move rare details into a file read on demand.", file=sys.stderr)
    for h in hits:
        print(f"[prompt-check] {h}", file=sys.stderr)
    if hits:
        print("[prompt-check] Fix the wording or the pointer. For a hard limit, trim or move text into a file read only when needed; to raise it, ask the user first, "
              f"then edit {opts.config} (skill 'make-a-useful-slop', procedure: prompt-check).", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
