"""Fail when public text uses a banned word, an emoji or an em dash.

    python scripts/check_words.py              every tracked file
    python scripts/check_words.py --message F  one commit message file
"""
import io
import re
import subprocess
import sys
import tokenize
from pathlib import Path

HERE = Path(__file__).parent
SKIP = {"scripts/banned_words.txt", "AGENTS.md"}
SKIP_DIRS = ("evidence/", "samples/")
TEXT = {".md", ".html", ".txt", ".svg", ".json"}
CODE_COMMENTS = {".js": r"//[^\n]*|/\*.*?\*/|`[^`]*`|\"[^\"\n]*\"|'[^'\n]*'", ".css": r"/\*.*?\*/|\"[^\"\n]*\""}
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2728]")
URL = re.compile(r"https?://\S+")


def rules():
    for line in (HERE / "banned_words.txt").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            body = re.escape(line.rstrip("*")).replace("'", "['’]").replace(r"\ ", r"\s+")
            yield line, re.compile(r"(?<![\w-])" + body + (r"\w*" if line.endswith("*") else r"(?![\w-])"), re.I)


RULES = list(rules())


def spoken_text(path):
    """(line number, text) pairs that a person could read: prose, comments and strings."""
    raw = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix == ".py":
        for t in tokenize.generate_tokens(io.StringIO(raw).readline):
            if t.type in (tokenize.COMMENT, tokenize.STRING, getattr(tokenize, "FSTRING_MIDDLE", -1)):
                for n, line in enumerate(t.string.splitlines()):
                    yield t.start[0] + n, line
    elif path.suffix in CODE_COMMENTS:
        for m in re.finditer(CODE_COMMENTS[path.suffix], raw, re.S):
            yield raw[:m.start()].count("\n") + 1, m.group()
    elif path.suffix in TEXT:
        yield from enumerate(raw.splitlines(), 1)


def problems(pairs):
    for number, line in pairs:
        line = URL.sub("", line)
        for name, pattern in RULES:
            if pattern.search(line):
                yield number, f"banned: {name}"
        if EMOJI.search(line):
            yield number, "emoji"
        if "\u2014" in line:
            yield number, "em dash"


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--message":
        lines = [x for x in Path(sys.argv[2]).read_text(encoding="utf-8").splitlines() if not x.startswith("#")]
        found = [("commit message", n, why) for n, why in problems(enumerate(lines, 1))]
        if lines and not re.match(r"[a-z][a-z0-9-]*: \S", lines[0]):
            found.append(("commit message", 1, "start the title with the part that changed, such as 'desk: ' or 'engine: '"))
        if lines and len(lines[0]) >= 70:
            found.append(("commit message", 1, f"title is {len(lines[0])} characters, keep it under 70 and put detail in the body"))
        if len(lines) > 1 and lines[1].strip():
            found.append(("commit message", 2, "leave a blank line between the title and the body"))
    else:
        listed = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], capture_output=True, text=True, check=True).stdout.split("\n")
        files = [f for f in listed if f and f not in SKIP and not f.startswith(SKIP_DIRS) and Path(f).is_file()]
        found = [(f, n, why) for f in files for n, why in problems(spoken_text(Path(f)))]
    for where, number, why in found:
        print(f"{where}:{number}: {why}")
    print("clean" if not found else f"{len(found)} problem(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
