"""The paper itself, compiled with LaTeX, with every labeled sentence (or word) highlighted in its label's color.

    python3 -I scripts/label_pdf.py [--data <folder>] [--by sentence|word|both] [--style highlight|text]
                                    [--no-compile] [--project <full source folder>]

Copies the paper's full source (--project, or else mydata/paper_source_<project id>.zip: Overleaf's "Download
Source" of the analysed project, with its figures and style files) and the paper's final files (parsed/final/) on top of it to
analysis/label_pdf/, rewrites the paper's .tex files (the main file and the files it includes) and writes:
  analysis/label_pdf_overleaf.zip   that folder as a zip: upload it to Overleaf (New project > Upload project) to
                                    see the highlighted paper there, whatever LaTeX this machine has
  analysis/label_pdf.pdf            the folder compiled here (latexmk, or pdflatex + bibtex), if LaTeX is installed
                                    and the paper compiles with it
  analysis/label_pdf_status.json    what happened: zip, PDF, LaTeX errors
(--by word: label_pdf_words...). Only the text changes: a run of words with the same label
is wrapped in a color macro; layout, math, citations and figures are the paper's own.

What is colored: the words of the paper that carry a label (scripts/levels.py), outside math, and only where
every enclosing command is an ordinary text command (\\textbf, \\emph, \\caption, \\section, \\footnote, ...), so a
color never lands in a citation key, a label, a URL or a length. Everything else stays black, as do Template and
Excluded text (and the appendix, when it is not analysed). A run is a stretch of words with the same label separated
only by spaces and punctuation; it never spans a paragraph break, a table cell, a command or two files.

Added to the paper: a color legend at the top of every page, and a last page with the label shares and what each
label means. A figure file that is missing is drawn as a grey box, so the PDF still compiles from the text alone.
LaTeX comments, co-author comment macros and \\todo notes print nothing, so the PDF shows only the paper's text.
Without LaTeX on the machine, or if it fails, the PDF is skipped and the analysis goes on (default --by both).
LaTeX gets TIMEOUT seconds per run and is then stopped with everything it started: a paper that needs packages this
machine lacks is not worth repairing here, the zip compiles on Overleaf.
"""
import argparse
import bisect
import csv
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import labels as lb  # noqa: E402
import levels  # noqa: E402
import match_provenance as mp  # noqa: E402
import settings  # noqa: E402

TIMEOUT = 240  # seconds for one LaTeX run

# label -> (macro, color, legend text); colors chosen to be told apart as light highlights and in grey print
SENTENCE_STYLE = [
    ("AI", "aiwa", "F4A3A3", "AI"),
    ("AI, human-edited", "aiwb", "F9CF8F", "AI, edited by a person"),
    ("Human, AI-edited", "aiwc", "B9DCF5", "Person's draft, edited by AI"),
    ("Human", "aiwd", "BFE6B8", "Human"),
    ("Unclear", "aiwe", "D9D9D9", "Unclear (pasted, source not given)"),
]
WORD_STYLE = [
    ("AI", "aiwa", "F4A3A3", "AI-generated (incl. retyped)"),
    ("Human", "aiwd", "BFE6B8", "Typed by a person"),
    ("Unclear", "aiwe", "D9D9D9", "Unclear (pasted, source not given)"),
]
# what each label means, in plain words (the PDF's last page and the start page of the shared results)
SENTENCE_MEANING = {
    "AI": "The AI drafted the sentence and no one replaced or added words (it may have been cut).",
    "AI, human-edited": "The AI drafted it; a person then replaced or added words.",
    "Human, AI-edited": "A person wrote it first (in Overleaf, or in a prompt they asked the AI to rewrite); at least "
                        "15% of its words are now the AI's.",
    "Human": "Fewer than 15% AI words; mostly typed by a person.",
    "Unclear": "Fewer than 15% AI words; mostly pasted from a source that was not given.",
}
WORD_MEANING = ("A word is AI if it first appeared in an AI output (chat reply, agent session) and reached the paper "
                "from there, typed by a person if it was first typed in Overleaf or in a prompt, and unclear if it "
                "was pasted from a source that was not given.")
# the same colors on a dark background (HTML pages)
DARK = {"aiwa": "8A3B3B", "aiwb": "8F5A1C", "aiwc": "2F5D93", "aiwd": "2F6B4C", "aiwe": "5A5A60"}
TEXT_CMDS = {"textbf", "textit", "textsl", "textsc", "textup", "textmd", "textrm", "textsf", "emph", "underline",
             "caption", "caption*", "subcaption", "footnote", "footnotetext", "section", "section*", "subsection",
             "subsection*", "subsubsection", "subsubsection*", "paragraph", "paragraph*", "title", "mbox", "text",
             "textnormal", "textsuperscript", "item", "{}"}
MATH_ENVS = ("equation", "equation*", "align", "align*", "gather", "gather*", "multline", "multline*", "eqnarray",
             "eqnarray*", "math", "displaymath", "verbatim", "lstlisting", "minted", "tikzpicture", "algorithmic")
SAFE_GAP = re.compile(r"[ \t\n,.;:!?'\"()/*+=<>`\-–—]*\Z")
TRAIL = re.compile(r"[.,;:!?)'\"]*")


def enclosing(text):
    """For every character, the tuple of commands whose brace argument contains it ('{}' for a bare group)."""
    # the brace may follow optional arguments in brackets or parentheses: \cmidrule(lr){2-3}
    opener = {m.end() - 1: m.group(1)
              for m in re.finditer(r"\\([A-Za-z@]+\*?)(?:\s*\[[^\]]*\]|\([^()\n]*\))*\s*\{", text)}
    stack, enc, cur = [], [], ()
    closed = (-2, None)  # (position, command) of the last closed group: a group right after it is its next argument
    for i, ch in enumerate(text):
        esc = i and text[i - 1] == "\\"
        if ch == "{" and not esc:
            name = opener.get(i)
            if name is None:
                name = "{}"
                if closed[1] and re.fullmatch(r"\s*(\[[^\]]*\])?\s*", text[closed[0] + 1:i]):
                    name = closed[1]
            stack.append(name)
            cur = tuple(stack)
        elif ch == "}" and not esc and stack:
            name = stack.pop()
            closed = (i, name if name != "{}" else None)
            cur = tuple(stack)
        enc.append(cur)
    return enc


def math_mask(text):
    """True for characters in math (inline $...$, \\(...\\), \\[...\\], $$...$$, math environments) or comments."""
    mask = bytearray(len(text))
    spans = [m.span() for m in re.finditer(r"(?<!\\)%.*", text)]
    spans += [m.span() for m in re.finditer(r"(?<!\\)\$\$.+?(?<!\\)\$\$|(?<!\\)\$.+?(?<!\\)\$|\\\(.+?\\\)|\\\[.+?\\\]",
                                            text, re.S)]
    for env in MATH_ENVS:
        e = re.escape(env)
        spans += [m.span() for m in re.finditer(r"\\begin\{%s\}.*?\\end\{%s\}" % (e, e), text, re.S)]
    # optional arguments of commands (\\[2pt], \\begin{figure}[t], \\includegraphics[width=...]) are not text
    spans += [m.span() for m in re.finditer(r"\\(?:[A-Za-z@]+\*?|\\)\s*\[[^\]]*\]", text)]
    # nor are arguments in parentheses (\cmidrule(lr){2-3}, \put(0,0)) and a number or length right after a command
    # (\hskip 2pt, \vskip-1em, \tabcolsep=4pt, \penalty 100)
    spans += [m.span() for m in re.finditer(r"\\[A-Za-z@]+\*?(?:\[[^\]]*\])?\([^()\n]*\)", text)]
    spans += [m.span() for m in re.finditer(
        r"\\[A-Za-z@]+\*?[ \t]*=?[ \t]*[-+]?(?:\d+\.?\d*|\.\d+)[ \t]*(?:pt|em|ex|cm|mm|in|bp|pc|sp|dd|cc|mu|fil+)?(?![A-Za-z])",
        text)]
    for a, b in spans:
        mask[a:b] = b"\x01" * (b - a)
    return mask


def color_runs(text, toks, key_of, breaks=()):
    """(start, end, macro) runs of same-macro tokens that can be safely wrapped. No run crosses a position in
    `breaks` (where the text of another file starts)."""
    enc, mask = enclosing(text), math_mask(text)
    cuts = sorted(breaks)
    ok = [t for t in toks if key_of(t) and not mask[t["s"]] and all(c in TEXT_CMDS for c in enc[t["s"]])]
    runs = []
    for t in ok:
        k = key_of(t)
        if runs:
            a, b, k0, e0 = runs[-1]
            gap = text[b:t["s"]]
            if k == k0 and enc[t["s"]] == e0 and SAFE_GAP.match(gap) and "\n\n" not in gap.replace(" ", "") \
                    and not mask[b:t["s"]].count(1) and bisect.bisect_right(cuts, a) == bisect.bisect_right(cuts, t["s"]):
                runs[-1] = (a, t["e"], k, e0)
                continue
        runs.append((t["s"], t["e"], k, enc[t["s"]]))
    out = []
    for i, (a, b, k, e) in enumerate(runs):
        end = b + TRAIL.match(text, b).end() - b
        nxt = runs[i + 1][0] if i + 1 < len(runs) else len(text)
        cut = bisect.bisect_right(cuts, a)
        end = min(end, nxt, cuts[cut] if cut < len(cuts) else len(text))
        if enc[end - 1] != e:  # trailing punctuation left the run's group
            end = b
        out.append((a, end, k))
    return out


def preamble(style, kind, legend_items, title, comment_macros=()):
    defs = ["% ---- added by label_pdf.py: label colors ----", r"\usepackage{xcolor}", r"\usepackage{soul}",
            r"\usepackage{etoolbox}"]
    # co-author comment macros and todo notes print nothing (they are notes, not the paper; an \\ifthenelse
    # comment macro inside a caption also stops the compile)
    defs += [r"\ifdefined\%s\renewcommand{\%s}[1]{}\fi" % (m, m) for m in sorted(comment_macros) if m.isalpha()]
    defs += [r"\ifdefined\todo\renewcommand{\todo}[2][]{}\fi", r"\ifdefined\missingfigure\renewcommand{\missingfigure}[2][]{}\fi"]
    for _, macro, rgb, _ in legend_items:
        defs.append(r"\definecolor{%s}{HTML}{%s}" % (macro, rgb))
    if style == "highlight":
        defs.append(r"\DeclareRobustCommand{\aiwmark}[2]{{\sethlcolor{#1}\hl{#2}}}")
    else:
        dark = {"aiwa": "B22222", "aiwb": "C26A00", "aiwc": "1F5FA8", "aiwd": "2E7D32", "aiwe": "666666"}
        for _, macro, _, _ in legend_items:
            defs.append(r"\definecolor{%sdark}{HTML}{%s}" % (macro, dark[macro]))
        defs.append(r"\DeclareRobustCommand{\aiwmark}[2]{\textcolor{#1dark}{#2}}")
    for _, macro, _, _ in legend_items:
        defs.append(r"\DeclareRobustCommand{\%s}[1]{\aiwmark{%s}{#1}}" % (macro, macro))
    # in PDF bookmarks (hyperref) the macros are plain text
    defs.append(r"\AtBeginDocument{\ifdefined\pdfstringdefDisableCommands\pdfstringdefDisableCommands{%s}\fi}"
                % "".join(r"\def\%s#1{#1}" % m for _, m, _, _ in legend_items))
    sw = (r"\fcolorbox{black!40}{%s}{\rule{0pt}{4pt}\hspace{6pt}}" if style == "highlight"
          else r"\textcolor{%sdark}{\rule{8pt}{5pt}}")
    legend = r"\hspace{0.9em}".join((sw % m) + r"\,%s" % t for _, m, _, t in legend_items)
    defs += [
        r"\newcommand{\aiwlegend}{\normalcolor\fontsize{6.5}{7}\selectfont\sffamily %s labels:\hspace{0.6em}%s"
        r"\hspace{0.9em}black: not labeled}" % (kind, legend),
        r"\AddToHook{shipout/foreground}{\put(\dimexpr 0.6in\relax,-\dimexpr 0.32in\relax){\aiwlegend}}",
        # a missing figure file becomes a grey box instead of an error (only if the paper loads graphicx)
        r"\makeatletter\ifdefined\includegraphics\let\aiw@ig\includegraphics",
        r"\renewcommand{\includegraphics}[2][]{\IfFileExists{#2}{\aiw@ig[#1]{#2}}{\IfFileExists{#2.pdf}"
        r"{\aiw@ig[#1]{#2}}{\IfFileExists{#2.png}{\aiw@ig[#1]{#2}}{\fcolorbox{black!30}{black!5}"
        r"{\parbox[c][3cm][c]{0.9\linewidth}{\centering\sffamily\footnotesize figure not available}}}}}}\fi\makeatother",
        "% ---- end of label_pdf.py additions ----", ""]
    return "\n".join(defs)


def summary_page(S, kind, legend_items):
    rows = [r for r in csv.DictReader(open(os.path.join(S.analysis, "level_summary.csv")))
            if r["level"] == kind and r["label"] != "(group total)" and r["share"]]
    if kind == "word":
        rows = [r for r in csv.DictReader(open(os.path.join(S.analysis, "level_summary.csv")))
                if r["level"] == "word" and r["label"] == "(group total)" and r["share"]]
    names = [x[0] for x in legend_items]
    share = {(r["block"], r["group"] if kind == "word" else r["label"]): float(r["share"]) for r in rows}
    # the appendix has columns of its own when it was analysed (short names: the table must fit the page)
    blocks = [b for b in levels.report_blocks(b for b, _ in share) if b != levels.WHOLE]
    short = {"Appendix Captions and Tables": "App. Capt. and Tables"}
    appendix = len(blocks) > 3
    esc = lambda s: s.replace("&", r"\&").replace("%", r"\%").replace("_", r"\_")  # noqa: E731
    lines = [r"\clearpage\onecolumn", r"\section*{How this paper was written: %s labels}" % kind,
             r"\noindent Every labeled %s of the %s is highlighted by how it was written, traced through the "
             r"Overleaf history, the AI chats and the coding-agent sessions the authors gave. Shares are of words "
             r"(template and excluded text left out)." % (kind, "paper" if appendix else "main text"), r"\par\medskip",
             r"\begin{center}\begin{tabular}{l" + "r" * len(blocks) + "}", r"\hline",
             "label & " + " & ".join(short.get(b, b) for b in blocks) + r" \\ \hline"]
    for name, macro, _, text in legend_items:
        if any((b, name) in share for b in blocks):
            lines.append(r"\%s{%s} & " % (macro, esc(text)) + " & ".join(
                (r"%.1f\%%" % (100 * share[(b, name)])) if (b, name) in share else "" for b in blocks) + r" \\")
    lines += [r"\hline\end{tabular}\end{center}", r"\medskip"]
    if kind == "sentence":
        lines += ([r"\begin{description}"]
                  + [r"\item[%s] %s" % (esc(text.split(" (")[0]), esc(SENTENCE_MEANING[name]))
                     for name, _, _, text in legend_items] + [r"\end{description}"])
    else:
        lines += [r"\noindent " + esc(WORD_MEANING)]
    excluded = any(r["level"] == "word" and r["group"] == "Excluded"
                   for r in csv.DictReader(open(os.path.join(S.analysis, "level_summary.csv"))))
    lines += [r"\par\medskip\noindent\textit{Not labeled (black):} math, citations, labels, commands, "
              + ("" if appendix else "the appendix, ")
              + ("text that reached Overleaf through a Git sync with no earlier source, " if excluded else "")
              + r"and the template.\par"]
    return "\n".join(lines) + "\n"


def source_zip(S):
    """The analysed project's source as Overleaf downloads it (mydata/paper_source_<project id>.zip, or
    paper_source.zip), unzipped to analysis/label_pdf_source/; or None."""
    z = next((x for x in (os.path.join(S.inp, f"paper_source_{S.get('main_project')}.zip"),
                          os.path.join(S.inp, "paper_source.zip")) if os.path.exists(x)), None)
    if z is None:
        return None
    dest = os.path.join(S.analysis, "label_pdf_source")
    if os.path.isdir(dest):
        shutil.rmtree(dest)
    with zipfile.ZipFile(z) as f:
        for name in f.namelist():
            parts = [x for x in name.replace("\\", "/").split("/") if x not in ("", ".")]
            if not parts or ".." in parts or name.endswith("/") or ":" in parts[0]:
                continue
            path = os.path.join(dest, *parts)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with f.open(name) as r, open(path, "wb") as w:
                shutil.copyfileobj(r, w)
    return dest


def overleaf_zip(folder, dest):
    """The folder as a zip that Overleaf takes as a new project (New project > Upload project). The same files
    give the same zip."""
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for root, dirs, names in os.walk(folder):
            dirs.sort()
            for name in sorted(names):
                full = os.path.join(root, name)
                info = zipfile.ZipInfo(os.path.relpath(full, folder).replace(os.sep, "/"), (2026, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                with open(full, "rb") as f:
                    z.writestr(info, f.read())


def run_latex(cmd, cwd):
    """Run one LaTeX command. False if it did not finish in TIMEOUT seconds: it is then stopped together with every
    program it started (latexmk leaves a looping pdflatex behind otherwise)."""
    own_group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    p = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, **own_group)
    try:
        p.wait(timeout=TIMEOUT)
        return True
    except subprocess.TimeoutExpired:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
        else:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except OSError:
                pass
        p.wait()
        return False


def build(S, by, style, compile_, project=None):
    """Write the highlighted source, its zip for Overleaf and, if LaTeX runs here, the PDF. Returns what happened:
    {"zip": bool, "pdf": bool, "latex": "ok" | "not installed" | "failed" | "timeout" | "not run",
    "latex_errors": number of errors LaTeX reported}."""
    src = os.path.join(S.parsed, "final")
    name = "label_pdf" + ("" if by == "sentence" else "_words")
    out = os.path.join(S.analysis, name)
    dest, zdest = os.path.join(S.analysis, name + ".pdf"), os.path.join(S.analysis, name + "_overleaf.zip")
    status = {"zip": False, "pdf": False, "latex": "not run", "latex_errors": 0}
    for old in (dest, zdest):
        if os.path.exists(old):
            os.remove(old)  # never ship a PDF or a zip left from an earlier run
    if os.path.isdir(out):
        shutil.rmtree(out)
    # the full project (figures, style files) if given, then the paper's final files on top
    shutil.copytree(project or src, out)
    if project:
        shutil.copytree(src, out, dirs_exist_ok=True)
    text, pieces = mp.paper()
    units = [json.loads(l) for l in open(os.path.join(S.analysis, "paper_units.jsonl"))]
    items = SENTENCE_STYLE if by == "sentence" else WORD_STYLE
    macro = {name: m for name, m, _, _ in items}
    if by == "sentence":
        label = {r["id"]: r["label"] for r in csv.DictReader(open(os.path.join(S.analysis, "level_sentences.csv")))}
        key = {}
        for sid, _, _, _, toks, _ in levels.sentence_tokens(units):
            for t in toks:
                key[t["s"]] = macro.get(label.get(sid, ""))
    else:
        key = {int(w["start"]): macro.get(w["group"])
               for w in csv.DictReader(open(os.path.join(S.analysis, "level_words.csv")))}
    toks = sorted((t for u in units for t in u["tokens"]), key=lambda t: t["s"])
    runs = color_runs(text, toks, lambda t: key.get(t["s"]), [p[0] for p in pieces])
    # the runs are positions in the whole paper's text: put each into the file it comes from
    where, in_file = mp.locator(pieces), {}
    for a, b, k in runs:
        i, path, at = where(a)
        in_file.setdefault(path, []).append((at, at + b - a, k))
    for path in sorted(set(in_file) | {S.main_file}):
        old = open(os.path.join(src, path)).read()
        parts, pos = [], 0
        for a, b, k in sorted(in_file.get(path, [])):
            parts += [old[pos:a], "\\%s{" % k, old[a:b], "}"]
            pos = b
        new = "".join(parts) + old[pos:]
        if path == S.main_file:
            i = new.find("\\begin{document}")
            j = new.rfind("\\end{document}")
            if i < 0 or j < 0:
                raise SystemExit(f"{S.main_file}: no \\begin{{document}} / \\end{{document}}")
            new = (new[:i] + preamble(style, by, items, S.title, S.comment_macros or ()) + new[i:j]
                   + summary_page(S, by, items) + new[j:])
        open(os.path.join(out, path), "w", encoding="utf-8").write(new)
    colored = sum(1 for t in toks if any(a <= t["s"] < b for a, b, _ in runs))
    print(f"{by}: {len(runs)} colored runs, {colored} of {len(toks)} labeled words colored; source in {out}")
    base = os.path.splitext(S.main_file)[0]
    pdf = os.path.join(out, base + ".pdf")
    if os.path.exists(pdf):
        os.remove(pdf)  # a PDF that came with the paper's source is not the highlighted paper
    overleaf_zip(out, zdest)
    status["zip"] = True
    print(f"wrote {zdest} (to see the highlighted paper on Overleaf: New project > Upload project; if it has "
          f"several main files, set Menu > Main document to {S.main_file})")
    if not compile_:
        return status
    if not shutil.which("latexmk") and not shutil.which("pdflatex"):
        status["latex"] = "not installed"
        print("no LaTeX on this machine (latexmk / pdflatex): the PDF was not made here; the zip compiles on Overleaf")
        return status
    if shutil.which("latexmk"):
        cmd = [["latexmk", "-pdf", "-f", "-interaction=nonstopmode", "-quiet", S.main_file]]
    else:
        cmd = [["pdflatex", "-interaction=nonstopmode", S.main_file], ["bibtex", base],
               ["pdflatex", "-interaction=nonstopmode", S.main_file],
               ["pdflatex", "-interaction=nonstopmode", S.main_file]]
    for c in cmd:
        if not run_latex(c, out):
            status["latex"] = "timeout"
            print(f"LaTeX did not finish in {TIMEOUT} s and was stopped; the PDF was not made here. Do not repair "
                  "the paper or install packages for it: the zip compiles on Overleaf")
            return status
    log = os.path.join(out, base + ".log")
    if os.path.exists(log):
        status["latex_errors"] = sum(l.startswith("! ") for l in open(log, encoding="utf-8", errors="replace"))
    if os.path.exists(pdf):
        shutil.copy(pdf, dest)
        status.update(pdf=True, latex="ok")
        print("wrote", dest + (f" (LaTeX reported {status['latex_errors']} errors: parts of it may show wrongly; "
                                "the zip compiles on Overleaf)" if status["latex_errors"] else ""))
    else:
        status["latex"] = "failed"
        print(f"LaTeX did not produce a PDF here (see {log}); the zip compiles on Overleaf")
    return status


def main():
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("--by", choices=["sentence", "word", "both"], default="both")
    ap.add_argument("--style", choices=["highlight", "text"], default="highlight")
    ap.add_argument("--no-compile", action="store_true")
    ap.add_argument("--project", help="folder with the paper's full source (e.g. Overleaf's Download Source, unzipped)")
    a, rest = ap.parse_known_args()
    sys.argv = [sys.argv[0]] + rest
    S = settings.parse_args()
    done, compile_ = {}, not a.no_compile
    for by in (["sentence", "word"] if a.by == "both" else [a.by]):
        try:
            project = os.path.abspath(a.project) if a.project else source_zip(S)
            done[by] = build(S, by, a.style, compile_, project)
            done[by]["figures"] = bool(project)
            if done[by]["latex"] == "timeout":
                compile_ = False  # the second one would only wait as long again
        except Exception as e:  # the PDF is a view of the results, never a reason to stop the analysis
            print(f"label_pdf ({by}) failed: {type(e).__name__}: {e}")
            done[by] = {"zip": False, "pdf": False, "latex": "not run", "latex_errors": 0, "error": type(e).__name__}
    with open(os.path.join(S.analysis, "label_pdf_status.json"), "w", encoding="utf-8") as f:
        json.dump(done, f, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
