#!/usr/bin/env python3
"""ドキュメントの点検。リポジトリのどこからでも実行できる。

  python3 tools/check_docs.py
      リンク、見出しへのリンク、画像、コードの囲み、太字の崩れ、使われていない画像を調べる。

  python3 tools/check_docs.py --run
      さらに、ページに載せた実験 (labs.py) と問題 (quiz.py) の結果が、
      今のプログラムの出力と一致するかを調べる。数秒かかる。

  python3 tools/check_docs.py --soem DIR --igh DIR --icube DIR
      さらに「出典:」の付いたコードが、手元のソースの同じ行と一致するかを調べる。
      DIR は SOEM / IgH EtherCAT Master / ethercat_driver_ros2 を取得したフォルダー。
"""
import argparse
import concurrent.futures
import os
import re
import subprocess
import sys
import textwrap
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FENCE = re.compile(r"^( *)```.*?^\1``` *$", re.S | re.M)
SOURCES = {
    "github.com/OpenEtherCATsociety/SOEM": "soem",
    "gitlab.com/etherlab.org/ethercat/-": "igh",
    "github.com/ICube-Robotics/ethercat_driver_ros2": "icube",
}
QUOTE = re.compile(
    r"出典: \[`([^`]+)` L(\d+)–L(\d+)\]\(https://(" + "|".join(map(re.escape, SOURCES)) + r")"
    r"/blob/[^/]+/([^#)]+)#L(\d+)-L?(\d+)\)\n\n```\w*\n(.*?)\n```",
    re.S,
)
OUTPUT = re.compile(r"<!-- (labs|quiz) (\d+) -->\n\n```text\n(.*?)\n```", re.S)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def blank_code(text):
    """コードの部分を、行数を変えずに消す。"""
    return FENCE.sub(lambda m: "\n" * m.group(0).count("\n"), text)


def slug(heading):
    heading = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
    heading = re.sub(r"[`*]", "", heading).strip().lower()
    return re.sub(r"[^\w\- ]", "", heading).replace(" ", "-")


def bold_errors(line):
    """GitHub で太字にならない ** を探す(日本語の括弧の隣で起きやすい)。"""
    punct = lambda c: unicodedata.category(c)[0] in "PS"
    line = " " + re.sub(r"`[^`]*`", lambda m: "`" + "x" * (len(m.group(0)) - 2) + "`", line) + " "
    for i, m in enumerate(re.finditer(r"\*\*", line)):
        before, after = line[m.start() - 1], line[m.end()]
        opens = not after.isspace() and (not punct(after) or before.isspace() or punct(before))
        closes = not before.isspace() and (not punct(before) or after.isspace() or punct(after))
        if not (opens if i % 2 == 0 else closes):
            yield line[max(0, m.start() - 20) : m.end() + 10].strip()


def run_example(kind, number):
    """実験か問題を実行して、出力を返す。"""
    cmd = [sys.executable, f"{kind}.py", number] + (["--report"] if kind == "quiz" else [])
    r = subprocess.run(cmd, cwd=os.path.join(ROOT, "examples", "python"), capture_output=True, text=True, timeout=60)
    return normalize(r.stdout + r.stderr)


def normalize(text):
    return "\n".join(line.rstrip() for line in text.strip("\n").split("\n"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true")
    for s in SOURCES.values():
        ap.add_argument("--" + s, metavar="DIR")
    args = ap.parse_args()

    pages = {}
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in (".git", "build", "install", "log")]
        for f in files:
            if f.endswith(".md"):
                pages[os.path.join(d, f)] = read(os.path.join(d, f))
    anchors = {p: {slug(h) for h in re.findall(r"^#+ (.*)$", blank_code(t), re.M)} for p, t in pages.items()}

    problems, used, links, quotes, outputs = [], set(), 0, 0, []
    for path, text in sorted(pages.items()):
        name = os.path.relpath(path, ROOT)
        if len(re.findall(r"^ *(?:> *)?```", text, re.M)) % 2:
            problems.append(f"{name}: ``` の数が合わない")
        if re.search(r"\{\{(QUOTE|LAB|QUIZ)", text):
            problems.append(f"{name}: 展開していない印が残っている")
        for n, line in enumerate(blank_code(text).split("\n"), 1):
            problems += [f"{name}:{n}: 太字が崩れる: {x}" for x in bold_errors(line)]
            for link in re.findall(r"\]\(([^)\s]+)\)", re.sub(r"`[^`]*`", "", line)):
                if re.match(r"[a-z]+:", link):
                    continue
                links += 1
                target, _, anchor = link.partition("#")
                full = os.path.normpath(os.path.join(os.path.dirname(path), target)) if target else path
                used.add(full)
                if not os.path.exists(full):
                    problems.append(f"{name}:{n}: リンク先がない: {link}")
                elif anchor and anchor not in anchors.get(full, ()):
                    problems.append(f"{name}:{n}: 見出しがない: {link}")
        found = QUOTE.findall(text)
        if len(found) != len(re.findall(r"^ *出典: \[`[^`]+` L\d", blank_code(text), re.M)):
            problems.append(f"{name}: 「出典:」の形が決まりと違う")
        for label, la, lb, repo, file, a, b, body in found:
            if (label, la, lb) != (file, a, b):
                problems.append(f"{name}: 出典の表示と URL が違う: {label} L{la}–L{lb}")
            base = getattr(args, SOURCES[repo])
            if not base:
                continue
            quotes += 1
            src = os.path.join(base, file)
            want = read(src).expandtabs().split("\n")[int(a) - 1 : int(b)] if os.path.exists(src) else []
            if textwrap.dedent("\n".join(want)).strip() != textwrap.dedent(body).strip():
                problems.append(f"{name}: 引用がソースと違う: {file} L{a}-L{b}")
        outputs += [(name, kind, number, normalize(body)) for kind, number, body in OUTPUT.findall(text)]

    if args.run:
        with concurrent.futures.ThreadPoolExecutor() as pool:
            keys = sorted({(kind, number) for _, kind, number, _ in outputs})
            actual = dict(zip(keys, pool.map(lambda k: run_example(*k), keys)))
        for name, kind, number, body in outputs:
            if body != actual[kind, number]:
                problems.append(f"{name}: {kind}.py {number} の出力と違う")

    for d, _, files in os.walk(os.path.join(ROOT, "docs", "images")):
        problems += [f"使われていない画像: {os.path.relpath(os.path.join(d, f), ROOT)}" for f in files if os.path.join(d, f) not in used]

    print("\n".join(problems))
    ran = len(outputs) if args.run else 0
    print(f"ページ {len(pages)}、リンク {links}、照合した引用 {quotes}、照合した出力 {ran}、問題 {len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
