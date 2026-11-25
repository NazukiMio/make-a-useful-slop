#!/usr/bin/env python3
"""Reject escape-hatch and conversational comments in source files (stdlib only)."""
import io
import os
import re
import sys
import tokenize
from collections.abc import Iterator

Comment = tuple[int, str]

SLASH_EXTS = {
    ".go", ".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs",
    ".c", ".cpp", ".cc", ".h", ".hpp", ".rs", ".java", ".kt", ".swift",
}
PY_EXTS = {".py", ".pyi"}
SH_EXTS = {".sh", ".bash"}
RB_EXTS = {".rb"}
SQL_EXTS = {".sql"}

TAGS = re.compile(r"\b(TODO|FIXME|HACK|XXX)\b", re.IGNORECASE)
NARRATION_CJK = re.compile("修复了|更新了|解决了|新增了|修改了|改好了|临时方案|按要求|根据反馈|暂时先这样|临时先这样")
NARRATION_EN = re.compile(
    r"\b(here we|fixed the|updated to|workaround for|as requested|temporary fix|quick hack)\b",
    re.IGNORECASE,
)
RUST_CHAR = re.compile(r"'(?:\\[^'\n]*|[^\\'\n])'")
SQL_DOLLAR = re.compile(r"\$(?:[A-Za-z_][A-Za-z0-9_]*)?\$")
MESSAGE = (
    "[COMMENT-SLOP] Conversational or escape-hatch comment detected ({}). "
    "Delete narration; encode intent in types, function names, or tests."
)


def python_comments(src: str) -> Iterator[Comment]:
    reader = io.StringIO(src).readline
    try:
        for tok in tokenize.generate_tokens(reader):
            if tok.type == tokenize.COMMENT:
                yield tok.start[0], tok.string[1:]
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return


def skip_quoted(src: str, i: int, backslash: bool) -> int:
    quote = src[i]
    j = i + 1
    n = len(src)
    while j < n:
        ch = src[j]
        if backslash and ch == "\\":
            j += 2
        elif ch == quote:
            return j + 1
        elif ch == "\n" and quote == "'":
            return i + 1
        else:
            j += 1
    return n


def slash_comments(src: str, ext: str) -> Iterator[Comment]:
    i, n, line = 0, len(src), 1
    while i < n:
        c = src[i]
        pair = src[i:i + 2]
        if c == "\n":
            line += 1
            i += 1
        elif pair == "//":
            end = src.find("\n", i)
            end = n if end < 0 else end
            yield line, src[i + 2:end]
            i = end
        elif pair == "/*":
            close = src.find("*/", i + 2)
            end = n if close < 0 else close + 2
            body = src[i + 2:n if close < 0 else close]
            for offset, part in enumerate(body.split("\n")):
                yield line + offset, part
            line += src.count("\n", i, end)
            i = end
        elif c == "'" and ext == ".rs":
            hit = RUST_CHAR.match(src, i)
            i = hit.end() if hit else i + 1
        elif c in "\"'`":
            end = skip_quoted(src, i, backslash=not (c == "`" and ext == ".go"))
            line += src.count("\n", i, end)
            i = end
        else:
            i += 1


HEREDOC_OP = re.compile(r"<<(-)?[ \t]*(?:'([^'\n]+)'|\"([^\"\n]+)\"|\\?([A-Za-z_][A-Za-z0-9_-]*))")


def consume_heredocs(src: str, i: int, line: int, pending: list[tuple[str, bool]]) -> tuple[int, int]:
    n = len(src)
    for delim, strip_tabs in pending:
        while i < n:
            end = src.find("\n", i)
            body_end = n if end < 0 else end
            candidate = src[i:body_end]
            if strip_tabs:
                candidate = candidate.lstrip("\t")
            i = n if end < 0 else end + 1
            if end >= 0:
                line += 1
            if candidate == delim:
                break
    pending.clear()
    return i, line


def shell_comments(src: str) -> Iterator[Comment]:
    i, n, line = 0, len(src), 1
    pending: list[tuple[str, bool]] = []
    while i < n:
        c = src[i]
        if c == "\n":
            line += 1
            i += 1
            if pending:
                i, line = consume_heredocs(src, i, line, pending)
        elif c == "\\":
            line += src.count("\n", i, i + 2)
            i += 2
        elif c == "'":
            close = src.find("'", i + 1)
            end = n if close < 0 else close + 1
            line += src.count("\n", i, end)
            i = end
        elif c == '"':
            end = skip_quoted(src, i, backslash=True)
            line += src.count("\n", i, end)
            i = end
        elif c == "<" and src[i:i + 2] == "<<" and src[i:i + 3] != "<<<":
            hit = HEREDOC_OP.match(src, i)
            if hit:
                delim = hit.group(2) or hit.group(3) or hit.group(4) or ""
                pending.append((delim, hit.group(1) == "-"))
                i = hit.end()
            else:
                i += 2
        elif c == "#" and (i == 0 or src[i - 1] in " \t\n;&|()"):
            end = src.find("\n", i)
            end = n if end < 0 else end
            if not (line == 1 and i == 0 and src[1:2] == "!"):
                yield line, src[i + 1:end]
            i = end
        else:
            i += 1


def sql_comments(src: str) -> Iterator[Comment]:
    i, n, line = 0, len(src), 1
    while i < n:
        c = src[i]
        pair = src[i:i + 2]
        if c == "\n":
            line += 1
            i += 1
        elif pair == "--":
            end = src.find("\n", i)
            end = n if end < 0 else end
            yield line, src[i + 2:end]
            i = end
        elif pair == "/*":
            close = src.find("*/", i + 2)
            end = n if close < 0 else close + 2
            body = src[i + 2:n if close < 0 else close]
            for offset, part in enumerate(body.split("\n")):
                yield line + offset, part
            line += src.count("\n", i, end)
            i = end
        elif c == "$":
            hit = SQL_DOLLAR.match(src, i)
            if hit:
                tag = hit.group(0)
                close = src.find(tag, hit.end())
                end = n if close < 0 else close + len(tag)
                line += src.count("\n", i, end)
                i = end
            else:
                i += 1
        elif c in "'\"":
            i += 1
            while i < n:
                if src[i] == c:
                    if i + 1 < n and src[i + 1] == c:
                        i += 2
                        continue
                    i += 1
                    break
                if src[i] == "\n":
                    line += 1
                i += 1
        else:
            i += 1


def _is_rb_marker(src: str, pos: int, marker: str) -> bool:
    if pos > 0 and src[pos - 1] != "\n":
        return False
    if not src.startswith(marker, pos):
        return False
    after = pos + len(marker)
    return after == len(src) or src[after] in " \t\n"


def ruby_comments(src: str) -> Iterator[Comment]:
    i, n, line = 0, len(src), 1
    while i < n:
        c = src[i]
        if c == "\n":
            line += 1
            i += 1
        elif c == "\\":
            line += src.count("\n", i, i + 2)
            i += 2
        elif c in "'\"":
            end = skip_quoted(src, i, backslash=True)
            line += src.count("\n", i, end)
            i = end
        elif c == "=" and _is_rb_marker(src, i, "=begin"):
            start_nl = src.find("\n", i)
            if start_nl < 0:
                yield line, src[i + 6:]
                i = n
            else:
                first_body = src[i + 6:start_nl]
                if first_body.strip():
                    yield line, first_body
                line += 1
                pos = start_nl + 1
                while pos < n:
                    end_nl = src.find("\n", pos)
                    line_end = n if end_nl < 0 else end_nl
                    if _is_rb_marker(src, pos, "=end"):
                        pos = line_end
                        break
                    yield line, src[pos:line_end]
                    if end_nl < 0:
                        pos = n
                        break
                    line += 1
                    pos = end_nl + 1
                i = pos
        elif c == "#" and (i == 0 or src[i - 1] in " \t\n;()[]{},="):
            end = src.find("\n", i)
            end = n if end < 0 else end
            yield line, src[i + 1:end]
            i = end
        else:
            i += 1


def comments_of(path: str, src: str) -> Iterator[Comment]:
    ext = os.path.splitext(path)[1].lower()
    if ext in PY_EXTS:
        return python_comments(src)
    if ext in SLASH_EXTS:
        return slash_comments(src, ext)
    if ext in SH_EXTS:
        return shell_comments(src)
    if ext in RB_EXTS:
        return ruby_comments(src)
    if ext in SQL_EXTS:
        return sql_comments(src)
    return iter(())


def violation(text: str) -> str:
    for pattern in (TAGS, NARRATION_CJK, NARRATION_EN):
        hit = pattern.search(text)
        if hit:
            return hit.group(0)
    return ""


def main(paths: list[str]) -> int:
    found = 0
    for path in paths:
        try:
            with open(path, encoding="utf-8", errors="replace", newline="") as handle:
                src = handle.read().replace("\r\n", "\n")
        except OSError:
            continue
        for line, text in comments_of(path, src):
            matched = violation(text)
            if matched:
                print(f"{path}:{line}: {MESSAGE.format(matched)}")
                found += 1
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
