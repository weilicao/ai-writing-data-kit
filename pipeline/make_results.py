"""Build the folder a contributor shares: <data>/results/ (and results.zip), from the local analysis.

Only these files go in (an allowlist; nothing else from <data> is copied):
  the labeled final paper                  level_words.csv, level_ngrams.csv, level_sentences.csv
  per-label stats                          level_summary.csv, word_breakdown.csv
  section, paragraph and sentence report   label_report.html
  the paper as a PDF, colored by label     label_pdf.pdf (sentences), label_pdf_words.pdf (words), if LaTeX ran
  first drafts                             first_drafts.csv, first_draft_transitions.csv, first_draft_summary.md
  relevance check                          relevance_report.md, suspicious_matches.csv
  about.json                               from the bundle, plus the sources used and left out
  CHECK_REPORT.txt                         the bundle check (counts and names only)
  START_HERE.html, SUMMARY.md, MANIFEST.txt   written here: the page to open first (headline shares, links to the
                                           PDF and the report, what was given, what the folder holds), the same
                                           numbers as tables, and every file with its size and SHA-256
Next to results/ (local, not shared): REVIEW.txt, the few lines the collecting agent relays to the contributor,
and not_sent/, the result files the contributor chose not to send (settings.json "leave_out_files": file names, or
"text" for every file that holds sentences of the paper; about.json and MANIFEST.txt always go), so results/ holds
exactly what results.zip holds. results.zip is not written when the leak check fails, or when the contributor
said no to sharing the results (about.json, consent.share_results).
Chats, sessions and the Overleaf history never go in. Run the analysis with "redact": true (the kit does) so
conversation titles are replaced by neutral names and first drafts from chats are not quoted.

about.json is reduced to counts, names and choices (no email, file paths or list of left-out items).
Leak check: every 8-word run of a chat, session or commit message or of the Overleaf history that is not in the
final paper must be absent from every analysis file in results/. The final paper is read as the outputs list it
too (paper_as_listed: a footnote that is a unit of its own is cut out of its sentence). A hit in a file that is
sent fails the build and removes results.zip; a hit in a file the contributor leaves out does not. Both are
reported by file and count, never by text. about.json and the check report (written
during collection, often inside a session that is itself in the bundle) are reduced and their overlaps listed for
the contributor to review.
"""
import csv
import hashlib
import html
import json
import os
import re
import shutil
import sys
import zipfile
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import label_pdf  # noqa: E402 (label names, colors and meanings, shared with the colored PDF)
import match_provenance as mp  # noqa: E402
import readers  # noqa: E402
import settings  # noqa: E402

FILES = ["level_words.csv", "level_ngrams.csv", "level_sentences.csv", "level_summary.csv", "word_breakdown.csv",
         "label_report.html", "label_pdf.pdf", "label_pdf_words.pdf", "first_drafts.csv", "first_draft_transitions.csv", "first_draft_summary.md", "relevance_report.md", "suspicious_matches.csv"]
SOURCE_NAMES = {"overleaf": "Overleaf history", "claude.ai": "claude.ai chats", "chatgpt": "ChatGPT chats",
                "claude-code": "Claude Code sessions", "codex": "Codex sessions", "cursor": "Cursor chats",
                "copilot": "VS Code Copilot Chat", "gemini-cli": "Gemini CLI sessions",
                "other-agents": "Other assistants and agents", "git": "Git history of the paper's files"}
FILE_NOTES = [  # every file of results/, most useful first, in plain words (the start page)
    ("START_HERE.html", "this page"),
    ("label_pdf.pdf", "the paper itself, compiled, with every sentence highlighted by its label"),
    ("label_pdf_words.pdf", "the same, highlighted word by word"),
    ("label_report.html", "the paper section by section: every sentence with its label; hover a word to see where "
                          "it first appeared"),
    ("SUMMARY.md", "the numbers of this page as tables, with captions and tables counted separately"),
    ("level_sentences.csv", "one row per sentence of the final text: its label, who drafted it, what the prompt "
                            "gave the AI, how much was edited"),
    ("level_words.csv", "one row per word of the final text: its label and the event it first appeared in"),
    ("level_ngrams.csv", "the 6-word runs that decided the word labels"),
    ("level_summary.csv", "shares per label, for words and for sentences"),
    ("word_breakdown.csv", "word counts per label and category (who typed, which AI)"),
    ("first_drafts.csv", "for every sentence, where its first version appeared and who wrote it (earlier versions "
                         "are not quoted)"),
    ("first_draft_transitions.csv", "first draft against final label, in numbers"),
    ("first_draft_summary.md", "the first-draft numbers as tables"),
    ("relevance_report.md", "how many conversations and sessions counted as about the paper, and why"),
    ("suspicious_matches.csv", "AI matches that rest on one generic phrase (listed, not relabeled)"),
    ("about.json", "the paper, the people who edited it, what was given and how, and the gaps (no email, no file "
                   "paths, no list of left-out chats)"),
    ("CHECK_REPORT.txt", "the check of the collected files (counts and names only)"),
    ("MANIFEST.txt", "every file here with its size and SHA-256"),
]
REQUIRED = ("about.json", "MANIFEST.txt")  # always sent: the consent and the choices, and the list of what is sent
# the files that hold sentences or phrases of the paper; the others hold numbers, names, the title and section names
TEXT_FILES = ("label_pdf.pdf", "label_pdf_words.pdf", "label_report.html", "level_sentences.csv", "level_words.csv",
              "level_ngrams.csv", "first_drafts.csv", "suspicious_matches.csv", "relevance_report.md")
NOT_HERE = "the chats, the coding-agent sessions, the Overleaf edit history and the Git history"
RAW_CONSENT = "share_raw_data_for_future_research"
CONSENT_WORDS = [  # about.json consent keys in plain words: instructions-5 (one question each), then earlier kits
    ("analyse_on_this_computer", "Analyse, on the contributor's computer, what they chose to give"),
    ("share_results", "Share the results with the study"),
    ("ok_to_quote_short_excerpts_in_publications", "Quote short excerpts of the paper in publications"),
    (RAW_CONSENT, "Share the raw data (the collected chats, sessions and histories) for future research"),
    ("use_data_locally_and_share_results", "Analyse on the contributor's computer and share the results"),
    ("share_chats_sessions_and_histories_including_coauthors", "Share the chats, sessions and histories with the study"),
    ("share_chats_and_overleaf_history_including_coauthors", "Share the chats and the Overleaf history with the study"),
]
WORD = re.compile(r"[a-z0-9]+")
N = 8
CAVEAT = ("Text that came from a chat or session that was not given (a source left out, or a chat not selected) "
          "cannot be traced: it is labeled Human if it was typed in Overleaf and Unclear (unlabeled) if it was "
          "pasted, never AI. The AI shares are therefore lower bounds when sources were left out or selected.")


def runs(text, n=N):
    w = WORD.findall(text.lower())
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}


def pieces(path):
    """The text units of a results file: CSV cells, markdown table cells and lines, HTML text nodes (no tags or
    styles), so that 8-word runs never span two fields."""
    text = open(path, encoding="utf-8", errors="replace").read()
    if path.endswith(".csv"):
        return [c for row in csv.reader(text.splitlines()) for c in row]
    if path.endswith(".html"):
        text = re.sub(r"(?s)<style.*?</style>|<script.*?</script>", " ", text)
        return [html.unescape(x) for x in re.split(r"<[^>]+>", text)]
    if path.endswith(".json"):
        out = []

        def walk(x):
            if isinstance(x, dict):
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
            elif isinstance(x, str):
                out.append(x)
        walk(json.loads(text))
        return out
    return [c for line in text.splitlines() for c in line.split("|")]


def strings(x):
    if isinstance(x, dict):
        return [s for v in x.values() for s in strings(v)]
    if isinstance(x, list):
        return [s for v in x for s in strings(v)]
    return [x] if isinstance(x, str) else []


def paper_as_listed():
    """The final paper in the two forms the outputs list its sentences in: the main file with its \\input files put
    in place (mp.paper), and the same without the footnotes that are units of their own (settings: footnotes_apart).
    Such a footnote is cut out of the sentence around it (levels.py, sentence_text), which puts the words on its
    two sides next to each other. A version from before the footnote was written has those words side by side too,
    so without the second form the leak check takes a sentence of the final paper for text of the history."""
    text = mp.paper()[0]
    return [text, mp.without_footnotes(text, mp.footnote_mask(text, mp.regions(text)), 0, len(text))]


def leak_check(S, out):
    """8-word runs of private text found in the results. Private: chat, session and commit messages and every text
    ever inserted in Overleaf (the history); public: the final text of every project and its first version, and
    the paper as the outputs list it (paper_as_listed).
    Returns (hits per analysis file, overlaps of about.json and the check report, the paper's own texts)."""
    public, private, paper_texts = set(), set(), []
    for t in paper_as_listed():
        public |= runs(t)
        public |= runs(" ".join(w for w, _, _ in mp.tokenize(t)))
    for p in readers.overleaf_projects(S.inp):
        for u in p["updates"]:
            for segs in u["diffs"].values():
                if isinstance(segs, list):
                    private |= runs("".join(s.get("i", "") for s in segs if isinstance(s, dict)))
        paper_texts += list(readers.final_texts(p).values()) + list(readers.first_texts(p).values())
        for t in list(readers.final_texts(p).values()) + list(readers.first_texts(p).values()) + [p["project_name"]]:
            public |= runs(t)
            public |= runs(" ".join(w for w, _, _ in mp.tokenize(t)))  # the words as the outputs list them
    for l in open(os.path.join(S.parsed, "chat_messages.jsonl"), encoding="utf-8"):
        m = json.loads(l)
        for t in [m["text"]] + [a.get("content") or "" for a in m["attachments"]]:
            private |= runs(t)
    # the kit's own documents are public (a collecting agent reads them, often inside a session in the bundle)
    here = os.path.dirname(os.path.abspath(__file__))
    for d in (os.path.dirname(here), os.path.join(os.path.dirname(here), "collect")):
        for name in ("INSTRUCTIONS.md", "README.md"):
            if os.path.exists(os.path.join(d, name)):
                public |= runs(open(os.path.join(d, name), encoding="utf-8").read())
    private -= public
    titles = {r["title"].strip() for r in csv.DictReader(open(os.path.join(S.parsed, "chat_conversations.csv")))
              if len((r.get("title") or "").split()) >= 3} if S.get("redact") else set()
    hits, notes = Counter(), Counter()
    for f in sorted(os.listdir(out)):
        if f.endswith(".pdf"):  # compiled from the final .tex alone, comments and notes switched off (label_pdf.py)
            continue
        found = sum(len(runs(x) & private) for x in pieces(os.path.join(out, f)))
        found += sum(any(t == x.strip() for x in pieces(os.path.join(out, f))) for t in titles)
        # about.json and the check report are written during collection, often by an agent whose own session is in
        # the bundle (so its words are "in a session"): they are reduced to names, counts and choices, and an
        # overlap is listed for the contributor to review instead of blocking; every analysis file blocks
        if f in ("about.json", "CHECK_REPORT.txt"):
            notes[f] += found
            if f == "about.json" and found:
                about = json.load(open(os.path.join(out, f), encoding="utf-8"))
                fields = sorted({k for k, v in about.items() if any(runs(x) & private for x in strings(v))})
                notes[f + " fields " + ", ".join(fields)] = found
        else:
            hits[f] += found
    return {f: n for f, n in hits.items() if n}, {f: n for f, n in notes.items() if n}, paper_texts


# an address; not the user of a repository address (git@github.com:owner/repo, ssh://git@host/...)
# (the last part of the domain is letters: "v12@0.85", an event with its similarity, is not an address)
EMAIL = re.compile(r"(?<![A-Za-z0-9._%+-])(?!git@)[A-Za-z0-9][A-Za-z0-9._%+-]*@(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}"
                   r"(?![A-Za-z0-9-])(?!:[A-Za-z0-9_~/.-])")


def no_emails(x):
    """x without email addresses: fields named email are dropped and addresses inside text are replaced, wherever
    the collecting agent put them (e.g. the owner of a synced GitHub repo, copied from Overleaf's sync status)."""
    if isinstance(x, dict):
        return {k: no_emails(v) for k, v in x.items() if str(k).lower() not in ("email", "emails")}
    if isinstance(x, list):
        return [no_emails(v) for v in x]
    return EMAIL.sub("(email removed)", x) if isinstance(x, str) else x


def no_local_paths(x, S):
    """x with this machine's folders shortened: the bundle and work folders by name, the home folder as ~ (it holds
    the user name). For what the collecting agent or a step wrote in free text: gaps, notes, the check report."""
    if isinstance(x, dict):
        return {k: no_local_paths(v, S) for k, v in x.items()}
    if isinstance(x, list):
        return [no_local_paths(v, S) for v in x]
    if not isinstance(x, str):
        return x
    swaps = []
    for folder, short in ((os.path.realpath(S.inp), "mydata"), (os.path.abspath(S.inp), "mydata"),
                          (os.path.abspath(S.data), "aiw_work"), (os.path.expanduser("~"), "~")):
        for f in {folder, folder.replace("\\", "/")}:
            if len(f) > 3:  # never "/" or "C:\\"
                swaps.append((f, short))
    for f, short in sorted(swaps, key=lambda fs: -len(fs[0])):
        x = x.replace(f, short)
    return x


def stray_emails(out, paper_texts):
    """{file: n} email addresses in a results file that are not in the paper's own text (its final and first
    versions), e.g. a co-author recorded by address instead of by name. Counted, never printed."""
    own = {x.lower() for t in paper_texts for x in EMAIL.findall(t)}
    n = {}
    for f in sorted(os.listdir(out)):
        if not f.endswith(".pdf"):
            text = open(os.path.join(out, f), encoding="utf-8", errors="replace").read()
            found = {x.lower() for x in EMAIL.findall(html.unescape(text))} - own
            if found:
                n[f] = len(found)
    return n


def shared_about(a):
    """The part of about.json that is shared: counts, names and choices, no email, no file paths, no list of the
    left-out chats and sessions (only how many per reason)."""
    keep = {k: a[k] for k in ("kit_version", "paper", "consent", "people", "coding_agents_used", "sources",
                              "git_repos", "other_ai_tools", "gaps", "notes") if k in a}
    keep = no_emails(json.loads(json.dumps(keep)))
    for p in (keep.get("paper") or {}).get("overleaf_projects") or []:  # of the sync status, only what the kit asks for
        if isinstance(p, dict) and isinstance(p.get("github_sync"), dict):
            p["github_sync"] = {k: p["github_sync"][k] for k in ("enabled", "repo", "merge_status") if k in p["github_sync"]}
    keep["window"] = {k: v for k, v in (a.get("window") or {}).items() if k in ("since", "until")}
    c = a.get("contributor") or {}
    keep["contributor"] = {k: c[k] for k in ("name", "overleaf_id") if k in c}
    keep["machines"] = [{k: m.get(k) for k in ("name", "role", "fetched")} for m in a.get("machines") or []
                        if isinstance(m, dict)]
    keep["agent_sessions"] = {k: {kk: v.get(kk) for kk in ("files_in_window", "kept", "rows_kept") if kk in v}
                              for k, v in (a.get("agent_sessions") or {}).items() if isinstance(v, dict)}
    keep["excluded_counts"] = dict(Counter(str((e or {}).get("reason", ""))[:60] for e in a.get("excluded") or []))
    return keep


def consent_rows(consent):
    """[(what, answer)] for the consent questions that about.json records: yes, no or not decided yet."""
    return [(what, "yes" if consent[k] is True else "no" if consent[k] is False else "not decided yet")
            for k, what in CONSENT_WORDS if k in consent]


def files_not_to_send(S):
    """The result files the contributor chose not to send: settings.json "leave_out_files", a list of file names,
    or "text" for every file that holds sentences or phrases of the paper. about.json and MANIFEST.txt always go."""
    asked = S.get("leave_out_files") or []
    known = {f for f, _ in FILE_NOTES}
    left = set()
    for x in [asked] if isinstance(asked, str) else asked:
        if x == "text":
            left |= set(TEXT_FILES)
        elif x in REQUIRED:
            raise SystemExit(f"{x} is always sent: it holds "
                             + ("the consent and the choices." if x == "about.json" else "the list of the files sent."))
        elif x in known:
            left.add(x)
        else:
            raise SystemExit(f"No result file is called {x!r}. The files that can be left out: "
                             + ", ".join(f for f, _ in FILE_NOTES if f not in REQUIRED)
                             + '; or "text" for every file that holds sentences or phrases of the paper.')
    return left


def found_per_source(S, levels):
    """{source: what the data held for it}, in words: projects, repos, conversations or sessions (and how many of
    them were about the paper), or "nothing collected" for a source that was given but had nothing (or could
    not be fetched: the gaps say which)."""
    rows = list(csv.DictReader(open(os.path.join(S.parsed, "chat_conversations.csv"))))
    n, used = Counter(), Counter()
    for r in rows:
        src = settings.checklist_source(r["source"])
        n[src] += 1
        used[src] += r.get("paper_related") == "True"
    files = os.listdir(S.inp)
    out = {}
    for k, lv in levels.items():
        if lv == "none":
            out[k] = ""
        elif k == "overleaf":
            c = sum(f.startswith("overleaf_") and f.endswith(".json") for f in files)
            out[k] = f"{c} project{'s' * (c != 1)}"
        elif k == "git":
            c = sum(f.startswith("git_") and f.endswith(".json") for f in files)
            out[k] = f"{c} repositor{'ies' if c != 1 else 'y'}" if c else "nothing collected"
        elif n[k]:
            unit = "conversation" if k in ("claude.ai", "chatgpt") else "session"
            web = sum(r["source"] == "claude-code-web" for r in rows) if k == "claude-code" else 0
            out[k] = (f"{n[k]} {unit}{'s' * (n[k] != 1)}" + (f" ({web} on the web, from the claude.ai file)" if web else "")
                      + f", {used[k]} about the paper")
        else:
            out[k] = "nothing collected"
    return out


def left_out_text(counts):
    """One sentence on what the collecting agent left out of the bundle, from about.json's excluded list."""
    n = sum(counts.values())
    if not n:
        return ""
    top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return (f"Left out while collecting (section 9 of the instructions, or the contributor's choice), so not in the "
            f"collected data: {n:,} conversation{'s' * (n != 1)} and session{'s' * (n != 1)} ("
            + "; ".join(f"{k or 'no reason recorded'}: {v:,}" for k, v in top[:4]) + ("; ..." if len(top) > 4 else "") + ").")


def size_text(n):
    return f"{n / 1e6:.1f} MB" if n >= 1e5 else f"{max(1, round(n / 1e3))} kB"


def sentence_rows(out, block="Body"):
    """Per sentence label: (label, sentences, share of words), in the labels' own order. Body: the main text;
    Appendix: the appendix's prose, if it was analysed."""
    rows = {r["label"]: r for r in csv.DictReader(open(os.path.join(out, "level_summary.csv")))
            if r["level"] == "sentence" and r["block"] == block and r["label"] != "(group total)" and r["share"]}
    order = [x[0] for x in label_pdf.SENTENCE_STYLE] + ["Template"]
    return [(k, int(rows[k]["units"]), float(rows[k]["share"])) for k in order if k in rows]


RETYPED = "AI, retyped"  # the start of that word category (labels.word_label)


def word_rows(out):
    """Main text, per word group: (text, color class, share of words). AI words are two entries: generated (they
    reached the paper as the AI wrote them) and retyped (a person typed them after an AI sentence)."""
    every = [r for r in csv.DictReader(open(os.path.join(out, "word_breakdown.csv"))) if r["block"] == "Body"]
    rows = {r["group"]: r for r in every if r["category"] == "(group total)" and r["share"]}
    style = {name: (macro, text) for name, macro, _, text in label_pdf.WORD_STYLE}
    total = sum(int(r["words"]) for r in rows.values())
    res = []
    for k in [x[0] for x in label_pdf.WORD_STYLE] + ["Template"]:
        if k not in rows:
            continue
        share = float(rows[k]["share"])
        if k == "AI":
            retyped = sum(int(r["words"]) for r in every if r["group"] == "AI" and r["category"].startswith(RETYPED))
            generated = int(rows[k]["words"]) - retyped
            res += [x for x in (("AI-generated", "c-" + style[k][0], generated / total),
                                ("AI-generated, retyped by a person", "c-rt", retyped / total)) if x[2]]
        else:
            res.append((style[k][1], "c-" + style[k][0], share) if k in style else (k, "c-tp", share))
    return res


def pdf_note(S, shared=False):
    """What to tell about the highlighted PDF when it is missing or was compiled with errors, and how to see the
    paper on Overleaf instead; "" when the PDF is fine. shared: for a file in results/ (no path of this machine)."""
    try:
        st = json.load(open(os.path.join(S.analysis, "label_pdf_status.json"), encoding="utf-8")).get("sentence", {})
    except (OSError, ValueError):
        st = {}
    have = os.path.exists(os.path.join(S.analysis, "label_pdf.pdf"))
    if have and not (st.get("pdf") and st.get("latex_errors")):
        return ""  # compiled here without errors, or compiled on Overleaf and put here (INSTRUCTIONS.md section 11)
    z = os.path.join(S.analysis, "label_pdf_overleaf.zip")
    zip_ = ("label_pdf_overleaf.zip in the folder analysis/ of the work folder (it is not part of the results)"
            if shared else z)
    if os.path.exists(z):
        see = (f"To see the highlighted paper as Overleaf compiles it, upload {zip_} to Overleaf: New project > "
               "Upload project (label_pdf_words_overleaf.zip next to it: the same, word by word; if Overleaf "
               f"compiles another file, set Menu > Main document to {S.main_file}).")
    else:
        folder = "the folder analysis/label_pdf/ of the work folder" if shared else os.path.join(S.analysis, "label_pdf")
        see = f"To see it, upload {folder} to Overleaf as a new project and compile it there."
    if have:
        n = st["latex_errors"]
        return (f"label_pdf.pdf was compiled with {n} LaTeX error{'s' * (n != 1)} on the contributor's computer, so "
                f"parts of it may show wrongly (its LaTeX is not Overleaf's). {see}")
    why = {"not installed": "LaTeX is not installed on the contributor's computer",
           "timeout": "LaTeX did not finish on the contributor's computer and was stopped",
           "failed": "the paper did not compile with the LaTeX on the contributor's computer"}.get(
        st.get("latex"), "LaTeX is not installed on the contributor's computer"
        if not (shutil.which("latexmk") or shutil.which("pdflatex")) else
        "the paper did not compile with the LaTeX on the contributor's computer")
    return f"The highlighted PDF was not made: {why}. {see}"


def start_page(S, out, facts):
    """results/START_HERE.html: the page a contributor opens first. Numbers, names and choices only."""
    e = html.escape
    sstyle = {name: (macro, text) for name, macro, _, text in label_pdf.SENTENCE_STYLE}
    light = {macro: rgb for _, macro, rgb, _ in label_pdf.SENTENCE_STYLE}

    def bar(parts):
        return ('<div class="bar">' + "".join(
            f'<span class="{c}" style="width:{s * 100:.1f}%" title="{e(n)} {s:.1%}"></span>' for c, n, s in parts if s)
            + "</div>")

    def sw(macro):
        return f'<span class="sw c-{macro}"></span>'

    consent, not_sent = facts["consent"], facts["not_sent"]
    raw = (" The contributor chose to share those too, as raw data for future research; they are sent separately."
           if consent.get(RAW_CONSENT) is True else " They stay on the contributor's computer.")
    body = [f'<p class="kicker">Results folder</p><h1>How this paper was written</h1>',
            f'<p class="title">{e(S.title)}</p>',
            '<p class="note">' + ("This folder is the result that is shared with the study: it is what "
                                  "<code>results.zip</code> holds." if facts["share"] else
                                  "The contributor chose not to share the results: this folder stays on their computer.")
            + f" It was made on the contributor's computer. Not in it: {e(NOT_HERE)}.{raw}</p>",
            '<p class="sub">If this is your paper: look through this page and the highlighted PDF before you send '
            "anything. You choose which of these files to send, and how. To leave a file out, or to change something "
            "else (for example, to leave out a source), tell your coding agent.</p>"]

    sent = facts["sentences"]
    if sent:
        body.append("<h2>The main text, sentence by sentence</h2>")
        body.append(bar([("c-" + sstyle[k][0] if k in sstyle else "c-tp", sstyle[k][1] if k in sstyle else k, s)
                         for k, _, s in sent]))
        rows = []
        for k, n, s in sent:
            if k in sstyle:
                macro, text = sstyle[k]
                name = text.split(" (")[0]
                alias = "" if name == k else f'<div class="sub">in the data files: “{e(k)}”</div>'
                rows.append(f"<tr><td class=lab>{sw(macro)}<b>{e(name)}</b>{alias}</td><td>{e(label_pdf.SENTENCE_MEANING[k])}</td>"
                            f"<td class=num>{n}</td><td class=num>{s:.1%}</td></tr>")
            else:
                rows.append(f'<tr><td><span class="sw c-tp"></span>{e(k)}</td><td>Text of the first version or the '
                            f"venue's template; not labeled.</td><td class=num>{n}</td><td class=num>{s:.1%}</td></tr>")
        body.append('<table><tr><th>Label</th><th>What it means</th><th class=num>Sentences</th>'
                    '<th class=num>Share of words</th></tr>' + "".join(rows) + "</table>")
    if facts["prompt"]:
        body.append('<p class="sub">For the sentences the AI drafted, what the person gave it: '
                    + "; ".join(f"{e(k)} {s:.1%} of the main text ({n} sentences)" for k, n, s in facts["prompt"])
                    + ". Notes or content means bullet points, an outline, facts, data or comments typed in the "
                      "messages before the AI output.</p>")
    if facts.get("appendix"):
        body.append('<p class="sub">The appendix is labeled too and counted separately ('
                    + f'{sum(n for _, n, _ in facts["appendix"])} sentences): '
                    + "; ".join(f"{e(sstyle[k][1].split(' (')[0] if k in sstyle else k)} {s:.1%}"
                                for k, _, s in facts["appendix"])
                    + '. Its captions and tables, and the whole paper together: <a href="SUMMARY.md">SUMMARY.md</a>.</p>')
    words = facts["words"]
    if words:
        body.append("<h2>The main text, word by word</h2>")
        body.append(bar([(c, text, s) for text, c, s in words]))
        body.append('<p class="mix">' + " &nbsp;·&nbsp; ".join(
            f'<span class="sw {c}"></span>{e(text)} <b>{s:.1%}</b>' for text, c, s in words) + "</p>")
        retyped = (" Retyped: a person typed the words, but their sentence follows an earlier AI sentence."
                   if any(c == "c-rt" for _, c, _ in words) else "")
        body.append(f'<p class="sub">{e(label_pdf.WORD_MEANING)}{retyped} Captions and tables are counted separately: see '
                    '<a href="SUMMARY.md">SUMMARY.md</a>.</p>')

    body.append("<h2>See it on the paper</h2><ul class=\"open\">")
    for f, what in (("label_pdf.pdf", "the paper itself, every sentence highlighted by its label"),
                    ("label_pdf_words.pdf", "the same, word by word"),
                    ("label_report.html", "section by section, every sentence with its label; hover a word to see "
                                          "where it first appeared")):
        if f in not_sent:
            body.append(f"<li><span>{f}: not sent (the contributor's choice)</span></li>")
        elif os.path.exists(os.path.join(out, f)):
            body.append(f'<li><a href="{f}">{f}</a><span>{what}</span></li>')
    body.append("</ul>")
    if "label_pdf.pdf" not in not_sent and pdf_note(S):
        body.append(f'<p class="sub">{e(pdf_note(S, shared=True))}</p>')
    body.append('<p class="sub">If this is your paper and a label looks wrong to you: ask your coding agent why that '
                "sentence has it. It can look up the sentence's first draft, what the AI wrote or changed and when "
                "each part was written. If you still think the label is wrong, tell the study team.</p>")

    body.append("<h2>What the analysis could see</h2>")
    how, found = facts["how"], facts["found"]
    rows = "".join(f"<tr><td>{e(SOURCE_NAMES.get(k, k))}</td><td>{e(v)}</td>"
                   + (f"<td>{e(how.get(k, ''))}</td>" if how else "") + f"<td>{e(found.get(k, ''))}</td></tr>"
                   for k, v in facts["levels"].items())
    body.append('<table class="narrow"><tr><th>Source</th><th>Given</th>' + ("<th>How</th>" if how else "")
                + "<th>In the collected data</th></tr>" + rows + "</table>")
    body.append('<p class="sub">all: everything from the writing period that is about the paper; selected: only the '
                "chats or sessions the contributor chose; none: not given. Only conversations and sessions about the "
                "paper are used." + (" " + e(facts["left_out"]) if facts["left_out"] else "") + "</p>")
    if facts["caveat"]:
        body.append(f'<p class="note">{e(CAVEAT)}</p>')
    if facts["gaps"]:
        body.append("<h3>Gaps recorded during collection</h3><ul>"
                    + "".join(f"<li>{e(str(g))}</li>" for g in facts["gaps"]) + "</ul>")

    body.append("<h2>What is in this folder</h2>")
    present = (set(os.listdir(out)) | {"START_HERE.html", "MANIFEST.txt"}) - set(not_sent)
    notes = dict(FILE_NOTES)
    names = [f for f, _ in FILE_NOTES if f in present] + sorted(present - set(notes))
    rows = []
    for f in names:
        p = os.path.join(out, f)
        size = size_text(os.path.getsize(p)) if os.path.exists(p) and f != "START_HERE.html" else ""
        rows.append(f'<tr><td><a href="{e(f)}">{e(f)}</a></td><td>{e(notes.get(f, ""))}</td>'
                    f'<td>{"yes" if f in TEXT_FILES else "no"}</td><td class=num>{size}</td></tr>')
    body.append("<table><tr><th>File</th><th>What it is</th><th>Text of the paper</th><th class=num>Size</th></tr>"
                + "".join(rows) + "</table>")
    body.append('<p class="sub">Text of the paper: the file holds sentences or phrases of it. The other files hold '
                "numbers, the people's names, the title and the section names."
                + (" Not sent, by the contributor's choice: " + e(", ".join(not_sent)) + "." if not_sent else "") + "</p>")
    body.append(f'<p class="{"note" if not facts["leaks"] else "warn"}"><b>Leak check:</b> {e(facts["leak_text"])}</p>')
    if facts["review"]:
        body.append(f'<p class="warn"><b>To review before sending:</b> {e(facts["review"])}</p>')
    if consent_rows(consent):
        body.append("<h2>What the contributor agreed to</h2>")
        body.append('<table class="narrow"><tr><th>Question</th><th>Answer</th></tr>'
                    + "".join(f"<tr><td>{e(q)}</td><td>{e(a)}</td></tr>" for q, a in consent_rows(consent)) + "</table>")
        body.append('<p class="sub">What is sent is kept by the study team. It is not released publicly, and is shared '
                    "with other researchers only on request.</p>")

    colors = "".join(f"--{m}:#{light[m]};" for m in light)
    dark = "".join(f"--{m}:#{label_pdf.DARK[m]};" for m in light)
    css = f""":root{{--bg:#fff;--fg:#1d1d1f;--muted:#6e6e73;--line:#e5e5ea;--card:#f6f6f8;--link:#0b57d0;--tp:#ececec;{colors}}}
@media (prefers-color-scheme:dark){{:root{{--bg:#161618;--fg:#ececf0;--muted:#9a9aa2;--line:#2e2e33;--card:#1f1f23;--link:#8ab4f8;--tp:#333338;{dark}}}}}
body{{background:var(--bg);color:var(--fg);font:15px/1.55 -apple-system,system-ui,"Segoe UI",sans-serif;margin:0 auto;max-width:860px;padding:28px 16px 60px}}
h1{{font-size:26px;margin:0 0 2px}} h2{{font-size:19px;margin:34px 0 8px}} h3{{font-size:15px;margin:18px 0 4px}}
a{{color:var(--link)}} code{{font:13px ui-monospace,Menlo,Consolas,monospace}}
.kicker{{color:var(--muted);font-size:12px;letter-spacing:.06em;text-transform:uppercase;margin:0 0 4px}}
.title{{font-size:17px;margin:0 0 14px}} .sub,.mix{{color:var(--muted);font-size:13px}} .mix b{{color:var(--fg)}}
.note,.warn{{background:var(--card);border-radius:8px;padding:10px 12px;font-size:14px}}
.warn{{border-left:4px solid #d9822b}}
table{{border-collapse:collapse;width:100%;font-size:14px}} td,th{{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}}
th{{color:var(--muted);font-weight:600;font-size:12px}} td.num,th.num{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}}
td.lab{{white-space:nowrap}} table.narrow{{width:auto;min-width:420px}} table.narrow td{{padding:4px 28px 4px 8px}}
.bar{{display:flex;height:22px;border-radius:6px;overflow:hidden;background:var(--line);margin:8px 0 12px}}
.sw{{display:inline-block;width:13px;height:13px;border-radius:3px;vertical-align:-2px;margin-right:7px}}
{"".join(f".c-{m}{{background:var(--{m})}}" for m in light)} .c-tp{{background:var(--tp)}}
.c-rt{{background:repeating-linear-gradient(45deg,var(--aiwa),var(--aiwa) 4px,var(--tp) 4px,var(--tp) 8px)}}
ul.open{{list-style:none;padding:0;margin:0}} ul.open li{{border:1px solid var(--line);border-radius:8px;padding:10px 12px;margin:8px 0}}
ul.open a{{font-weight:600;margin-right:10px}} ul.open span{{color:var(--muted);font-size:14px}}
@media print{{h2,h3{{break-after:avoid}} tr,ul.open li,.note,.warn,.bar{{break-inside:avoid}} .bar{{break-after:avoid}}}}"""
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1"><title>How this paper was written</title>'
            f"<style>\n{css}\n</style></head><body>\n" + "\n".join(body) + "\n</body></html>\n")
    open(os.path.join(out, "START_HERE.html"), "w", encoding="utf-8").write(page)


def review_text(S, out, z, facts):
    """<data>/REVIEW.txt: the result in a few lines, for the collecting agent to relay (numbers and names only)."""
    sstyle = {name: text for name, _, _, text in label_pdf.SENTENCE_STYLE}
    L = ["RESULT (numbers and names only; relay it to the user. Nothing has been sent.)", "", f"Paper: {S.title}"]
    if facts["sentences"]:
        L.append("The main text, by sentence (share of words):")
        w = max(len(sstyle.get(k, k)) for k, _, _ in facts["sentences"])
        L += [f"  {sstyle.get(k, k):<{w}}  {s:6.1%}  {n:4d} sentences" for k, n, s in facts["sentences"]]
    if facts["words"]:
        L.append("The main text, by word: " + "; ".join(f"{text} {s:.1%}" for text, _, s in facts["words"]))
    if facts.get("appendix"):
        L.append("The appendix, by sentence (counted separately): "
                 + ", ".join(f"{sstyle.get(k, k).split(' (')[0]} {s:.1%}" for k, _, s in facts["appendix"]))
    L.append("What was given, and what the collected data held (the analysis uses only what is about the paper, by its "
             "own test):")
    given = {k: v + (f" ({facts['how'][k]})" if k in facts["how"] else "") for k, v in facts["levels"].items()}
    w1, w2 = max(map(len, given)), max(map(len, given.values()))
    L += [f"  {k:<{w1}}  {v:<{w2}}  {facts['found'].get(k, '')}".rstrip() for k, v in given.items()]
    if facts["left_out"]:
        L.append(facts["left_out"])
    if facts["caveat"]:
        L.append("Some sources were left out or selected, so the AI shares are lower bounds.")
    if facts["gaps"]:
        L.append(f"Gaps recorded in about.json ({len(facts['gaps'])}; tell the user the ones that matter):")
        L += ["  - " + " ".join(str(g).split()) for g in facts["gaps"]]
    else:
        L.append("Gaps recorded in about.json: none.")
    L.append("Leak check: " + facts["leak_text"])
    L.append("To review with the user before sending: " + (facts["review"] or "nothing."))
    L.append("If the user doubts a label or asks why a sentence has it: look it up for them (INSTRUCTIONS.md "
             "section 12 says where).")
    consent, not_sent = facts["consent"], facts["not_sent"]

    def where(f):  # a file the user chose not to send is kept next to results/
        return os.path.join(S.data, "not_sent", f) if f in not_sent else os.path.join(out, f)

    L += ["", "For the user to open:",
          f"  {where('START_HERE.html')}   the result on one page, with links to every file that would be sent"]
    if os.path.exists(where("label_pdf.pdf")):
        L.append(f"  {where('label_pdf.pdf')}   their paper with every sentence highlighted by its label")
    if pdf_note(S):
        L.append("  " + pdf_note(S) + " Tell the user this; do not install LaTeX or packages and do not change the "
                 "paper to make it compile here.")
    if facts["leaks"]:
        L += ["", "The leak check FAILED, so results.zip was not written. Do not send anything as it is; tell the user. "
                  "The check covers the files that are sent, so the user can leave out the files it names (python3 -I "
                  "pipeline/analyze.py mydata --leave-out FILE...) and send the others. Either way they report the "
                  "failure to the study contact, with the file names and counts only (INSTRUCTIONS.md section 11)."]
    elif not facts["share"]:
        L += ["", "The user did not agree to share the results (about.json, consent.share_results), so results.zip "
                  "was not written and nothing is to be sent. The results are theirs to keep."]
    else:
        n = len(os.listdir(out))
        L += ["", "What can be sent, after the user approves it and the way they choose (INSTRUCTIONS.md section 12):",
              f"  {z} ({size_text(os.path.getsize(z))}, {n} files)"]
        if not_sent:
            L.append(f"  Not in it, by the user's choice (kept in {os.path.join(S.data, 'not_sent')}): " + ", ".join(not_sent))
        L.append("  To leave files out: python3 -I pipeline/analyze.py mydata --leave-out FILE... (or --leave-out text "
                 "for every file that holds sentences of the paper; --leave-out alone sends all again).")
    raw = consent.get(RAW_CONSENT)  # its own question: it does not depend on whether the results are shared
    if not facts["leaks"]:
        L.append("Raw data (the collected folder mydata/): "
                 + ("the user agreed to share it. To pack it (INSTRUCTIONS.md section 12, step 3): "
                    "python3 -I pipeline/bundle.py pack mydata" if raw is True
                    else "not shared, the user's choice; it stays on this computer." if raw is False
                    else "not decided yet. It is a question of its own: ask it by itself, when the result files are "
                         "settled (INSTRUCTIONS.md section 12, step 3). After a yes or a no, record it in "
                         "about.json and run: python3 -I pipeline/analyze.py mydata --results-only"))
    open(os.path.join(S.data, "REVIEW.txt"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    return L


def main():
    S = settings.parse_args()
    if S.mode == "root":
        raise SystemExit("make_results.py is for a bundle (--data <folder>), not the repo root")
    not_sent = files_not_to_send(S)  # stops here on a name that is no result file
    out, kept_here = os.path.join(S.data, "results"), os.path.join(S.data, "not_sent")
    for d in (out, kept_here):
        if os.path.isdir(d):
            shutil.rmtree(d)
    os.makedirs(out)
    for f in FILES:
        src = os.path.join(S.analysis, f)
        if os.path.exists(src):
            shutil.copy(src, os.path.join(out, f))

    about = no_local_paths(shared_about(json.load(open(os.path.join(S.inp, "about.json"), encoding="utf-8"))), S)
    levels, how = settings.source_levels(), settings.source_how()
    about["analysis"] = {
        "sources": {k: (f"{v} ({how[k]})" if k in how else v) for k, v in levels.items()},
        "sources_used": [k for k, v in levels.items() if v != "none"],
        "sources_left_out": [k for k, v in levels.items() if v == "none"],
        "sources_selected": [k for k, v in levels.items() if v == "selected"],
        "redacted": bool(S.get("redact")),
        "method": {k: bool(S.get(k)) for k in sorted(settings.METHOD)},
        "note": CAVEAT,
    }
    version = os.path.join(os.path.dirname(os.path.abspath(__file__)), "VERSION")
    if os.path.exists(version):  # the published kit says which version of the analysis made these results
        about["analysis"]["pipeline"] = open(version, encoding="utf-8").read().strip()
    notes = os.path.join(S.parsed, "parse_notes.txt")
    if os.path.exists(notes):
        about["analysis"]["parse_notes"] = no_local_paths(open(notes).read().splitlines(), S)
    consent = about.get("consent") if isinstance(about.get("consent"), dict) else {}
    share = consent.get("share_results") is not False  # earlier kits asked one question for analysing and sharing
    not_sent = sorted(f for f in not_sent if f == "START_HERE.html" or os.path.exists(os.path.join(S.analysis, f))
                      or f in ("SUMMARY.md", "CHECK_REPORT.txt"))
    if not_sent:
        about["analysis"]["files_not_sent"] = not_sent
    json.dump(about, open(os.path.join(out, "about.json"), "w"), indent=1, ensure_ascii=False)
    for name in ("CHECK_REPORT.txt",):
        for src in (os.path.join(S.data, name), os.path.join(S.inp, name)):
            if os.path.exists(src):
                text = open(src, encoding="utf-8", errors="replace").read()
                open(os.path.join(out, name), "w", encoding="utf-8").write(no_local_paths(no_emails(text), S))
                break

    # summary: headline shares and sources
    rows = list(csv.DictReader(open(os.path.join(out, "word_breakdown.csv"))))
    lines = [f"# Results: {S.title}", "", "Open START_HERE.html first: it shows these numbers and links to every file.", "",
             "What this folder holds: the final paper text with a label for every word and sentence, the "
             "per-label shares, the first-draft analysis, the relevance check, about.json and the bundle "
             "check, and (if LaTeX is installed) the paper compiled as a PDF with every sentence or word highlighted "
             "by its label (label_pdf.pdf, label_pdf_words.pdf; LaTeX comments and notes are not printed). It holds "
             "no chat, session or Overleaf-history text (see the leak check below).", "",
             "## Word labels", "", "| block | group | share |", "|---|---|---|"]
    lines += [f"| {r['block']} | {r['group']} | {float(r['share']):.1%} |" for r in rows
              if r["category"] == "(group total)" and r["share"]]
    lines += ["", "## Sentence labels", "", "| block | label | sentences | share of words |", "|---|---|---|---|"]
    lines += [f"| {r['block']} | {r['label']} | {r['units']} | {float(r['share']):.1%} |"
              for r in csv.DictReader(open(os.path.join(out, "level_summary.csv")))
              if r["level"] == "sentence" and r["label"] != "(group total)" and r["share"]]
    sents = list(csv.DictReader(open(os.path.join(out, "level_sentences.csv"))))
    body = [r for r in sents if r["block"] == "Body" and r["group"] not in ("Template", "Excluded")]
    n = sum(int(r["counted"]) for r in body) or 1
    lines += ["", "## AI-drafted sentences: what the person gave the AI (main text)", "",
              "notes or content: bullet points, an outline, facts, data or comments the person typed in their last "
              "messages before the AI output; instruction only: otherwise; no prompt found: the AI output is not in "
              "the data.", "", "| prompt input | sentences | share of words |", "|---|---|---|"]
    prompt = []
    for kind in ("notes or content", "instruction only", "no prompt found"):
        sel = [r for r in body if r.get("prompt_input") == kind]
        if sel:
            prompt.append((kind, len(sel), sum(int(r["counted"]) for r in sel) / n))
            lines.append(f"| {kind} | {len(sel)} | {prompt[-1][2]:.1%} |")
    left, picked = about["analysis"]["sources_left_out"], about["analysis"]["sources_selected"]
    found = found_per_source(S, levels)
    lines += ["", "## Sources", "", "| source | given | in the collected data |", "|---|---|---|"]
    lines += [f"| {k} | {v} | {found.get(k, '')} |" for k, v in about["analysis"]["sources"].items()]
    lines += ["", "all: everything from the writing period that is about the paper; selected: only the chats or sessions "
              "the contributor chose; none: not given."]
    left_out = left_out_text(about.get("excluded_counts") or {})
    if left_out:
        lines.append(left_out)
    if left or picked:
        lines.append(CAVEAT)
    if about.get("gaps"):
        lines += ["", "Gaps recorded during collection:"] + [f"- {g}" for g in about["gaps"]]
    if S.get("redact"):  # the key from neutral names back to conversations: local only, never in results/
        with open(os.path.join(S.analysis, "conversation_key.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["name", "source", "conversation_id", "title"])
            for r in csv.DictReader(open(os.path.join(S.parsed, "chat_conversations.csv"))):
                w.writerow([settings.conv_name(f"{r['source']}:{r['id']}:x", ""), r["source"], r["id"], r["title"]])
    hits, warn, paper_texts = leak_check(S, out)
    # only what is sent can leak: a hit in a file the contributor leaves out is reported and does not stop the rest
    leaks = {f: n for f, n in hits.items() if f not in not_sent}
    kept_hits = {f: n for f, n in hits.items() if f in not_sent}
    counts = lambda d: ", ".join(f"{f}: {n}" for f, n in sorted(d.items()))  # noqa: E731
    leak_text = ("Passed: no 8-word run from a chat, a session, a commit or the Overleaf history that is not also in the "
                 "final paper appears in the analysis files" + (", and no conversation title does." if S.get("redact") else ".")
                 if not hits else
                 "FAILED: " + counts(leaks) + ". Do not upload; report this." if leaks else
                 "Passed for the files that are sent. The check found runs in files that are not sent (" + counts(kept_hits)
                 + "); they stay on this computer. Report this to the study contact, with these names and counts only.")
    lines += ["", "## Leak check", "", leak_text]
    review = []
    if warn:  # about.json and the check report: listed for the contributor to look at, not blocking
        review.append("; ".join(f"{f}: {n} run(s)" for f, n in sorted(warn.items())
                                if "fields" in f or f == "CHECK_REPORT.txt")
                      + ". These were written during collection; the runs are 8-word runs they share with a chat or "
                        "a session, usually the collecting agent's own words.")
    stray = stray_emails(out, paper_texts)
    if stray:
        review.append("email addresses that are not in the paper's own text: "
                      + ", ".join(f"{f}: {n}" for f, n in sorted(stray.items()))
                      + ". A person may be recorded by address instead of by name (about.json, people); correct it "
                        "and run the analysis again.")
    review = " ".join(review)
    if review:
        lines += ["", "To review before sending: " + review]
    if not_sent:
        lines += ["", "Not sent, by the contributor's choice: " + ", ".join(not_sent) + "."]
    open(os.path.join(out, "SUMMARY.md"), "w").write("\n".join(lines) + "\n")

    facts = {"sentences": sentence_rows(out), "appendix": sentence_rows(out, "Appendix"),
             "words": word_rows(out), "prompt": prompt, "levels": levels, "how": how,
             "found": found, "left_out": left_out, "caveat": bool(left or picked), "gaps": about.get("gaps") or [],
             "leaks": leaks, "leak_text": leak_text, "review": review, "consent": consent, "share": share,
             "not_sent": not_sent}
    start_page(S, out, facts)
    if not_sent:  # results/ holds exactly what is sent; the files left out stay next to it, for the contributor
        os.makedirs(kept_here)
        for f in not_sent:
            if os.path.exists(os.path.join(out, f)):
                shutil.move(os.path.join(out, f), os.path.join(kept_here, f))

    man = []
    for f in sorted(os.listdir(out)):
        b = open(os.path.join(out, f), "rb").read()
        man.append(f"{hashlib.sha256(b).hexdigest()}  {len(b):>9}  {f}")
    open(os.path.join(out, "MANIFEST.txt"), "w").write("\n".join(man) + "\n")
    z = os.path.join(S.data, "results.zip")
    if os.path.exists(z):
        os.remove(z)
    if not leaks and share:  # nothing to send when the check fails, or when the contributor keeps the results
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in sorted(os.listdir(out)):
                zi = zipfile.ZipInfo(os.path.join("results", f), date_time=(2026, 1, 1, 0, 0, 0))
                zi.compress_type = zipfile.ZIP_DEFLATED
                zf.writestr(zi, open(os.path.join(out, f), "rb").read())
    print("\n".join(lines))
    print("\n" + "\n".join(review_text(S, out, z, facts)))
    if leaks:
        sys.exit(1)


if __name__ == "__main__":
    main()
