"""Why does a sentence have its label? The evidence behind one label, for its author to check.

    python3 -I pipeline/why.py mydata "a few words of the sentence"
    python3 -I pipeline/why.py mydata P012.S03                    a sentence id, as label_report.html shows it
    python3 -I pipeline/why.py mydata --label "Human, AI-edited"  list the sentences that have one label
    [--show] [--work aiw_work]

Reads the analysis in aiw_work/ (analyze.py must have run) and gives, for one sentence:
  - its label, the rule that gave it, and the numbers the rule used;
  - its words in order, with where each run of words first appeared and when (and which of them an AI output only
    kept from an earlier version of the sentence);
  - every earlier version of the sentence, from its first draft to the final text, traced again the way
    first_draft.py does it (this reads the whole history, so it can take a minute);
  - the AI output closest to it, and what the person wrote to the AI just before.
It prints this in numbers, times and neutral names only ("claude.ai conversation 12"), and writes the same with
the text of every version to aiw_work/why/<sentence id>.txt, for the author to open: that file holds text of the
paper, the chats and the sessions, and stays on their computer. --show prints the file's content too. It changes
nothing in the analysis and sends nothing. Standard library only; Python >= 3.9.
"""
import argparse
import csv
import os
import subprocess
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import first_draft as fd  # noqa: E402
import label_pdf  # noqa: E402 (the label names a contributor sees)
import labels as lb  # noqa: E402
import match_provenance as mp  # noqa: E402
import sentence_labels  # noqa: E402
import settings  # noqa: E402

SHOWN = {name: text.split(" (")[0] for name, _, _, text in label_pdf.SENTENCE_STYLE}
WIDTH = 100
KEPT = "in_earlier_version"  # flag of a word an AI output kept from an earlier version (first_draft.kept_words)


def rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def clip(text, n=420):
    text = " ".join(text.split())
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + " [...]"


def wrap(text, indent="    "):
    out, line = [], indent
    for w in text.split():
        if len(line) + len(w) > WIDTH and line.strip():
            out.append(line.rstrip())
            line = indent
        line += w + " "
    return "\n".join(out + [line.rstrip()])


def when(t):
    """'2026-01-23 04:30 UTC' from an ISO time; '' without one."""
    return t[:16].replace("T", " ") + " UTC" if t else ""


def shown(label):
    return SHOWN.get(label, label)


def find(sents, words, query):
    """The sentences a query names: an id, or words that stand in the sentence in this order."""
    if query in {s["id"] for s in sents}:
        return [s for s in sents if s["id"] == query]
    q = [w for w, _, _ in mp.tokenize(query)]
    if not q:
        return []
    low = {s["id"]: [w for x in words[s["id"]] for w, _, _ in mp.tokenize(x["word"])] for s in sents}
    hits = [s for s in sents
            if any(low[s["id"]][i:i + len(q)] == q for i in range(len(low[s["id"]]) - len(q) + 1))]
    if hits:
        return hits
    # no run of these words: the sentences that hold most of them
    scored = sorted(((len(set(q) & set(low[s["id"]])) / len(set(q)), s["id"], s) for s in sents),
                    key=lambda x: (-x[0], x[1]))
    return [s for score, _, s in scored[:3] if score >= 0.6]


def closest(text, target):
    """The sentence (or two neighbouring ones) of `text` closest to the word list `target`: (text, edit ops)."""
    parts = [p for p in sentence_labels.SPLIT.split(text) if sentence_labels.words_of(p)]
    cands = [(p, sentence_labels.words_of(p)) for p in parts]
    cands += [(a + " " + b, sentence_labels.words_of(a) + sentence_labels.words_of(b))
              for a, b in zip(parts, parts[1:])]
    best = None
    for raw, w in cands:
        if len(set(target) & set(w)) < sentence_labels.MIN_OVERLAP * len(set(target)):
            continue
        e = lb.edit_ops(w, target)
        if best is None or e["distance"] < best[1]["distance"]:
            best = (raw, e)
    return best


class Out:
    """What is printed (numbers, times and neutral names) and what goes to the author's file (the same, with the
    text of the paper, the chats and the sessions)."""

    def __init__(self):
        self.shown, self.file = [], []

    def add(self, line="", in_file=None):
        """A line for both; with in_file, that line goes to the file in its place."""
        self.shown.append(line)
        self.file.append(line if in_file is None else in_file)

    def text(self, line):
        """A line that holds text: the file only."""
        self.file.append(line)


def place(m, ev, S, titles):
    """The conversation or session of message m: by its title (for the author's file) or by its neutral name."""
    if titles:
        return f'{m["source"]} "{clip(m["title"] or "untitled", 60)}"'
    return settings.conv_name(ev, "") if S.get("redact") else f"a {m['source']} conversation"


def version_words(r, P, S, titles):
    """A version of the sentence (a row of first_draft.Versions) in words: where it stands and who put it there."""
    ev = r["event"]
    if ev.startswith("template:"):
        return "the project's first version (the template, or what was first uploaded)"
    if r["kind"] == "overleaf":
        who = lb.word_label({"cat": "human", "label": r["label"]}, S)[1]
        return f"Overleaf, version {ev.rsplit(':', 1)[-1]} ({who})"
    m = P.M.get(ev)
    where = place(m, ev, S, titles) if m else ev.split(":", 1)[0]
    if r["kind"] == "prompt":
        return f"the person's own message to the AI, in {where}"
    if r["kind"] == "attachment":
        return f"a document the person attached, in {where}"
    if m and m["source"] == "git":
        return f"a Git commit, {where}"
    return f"an output of {lb.tool(r['label'])}, in {where}"


def first_draft_words(f, chain, V, P, S, titles):
    """Whose the first draft is, as first_draft.py decided it."""
    if not f:
        return "it was not traced"
    if not chain:
        return "no earlier version of it was found, or it is too short to trace: its own words decide"
    mostly = f["first_draft_label"]
    mostly = lb.word_label({"cat": "ai" if mostly.startswith("ai:") else "human", "label": mostly}, S)[1]
    return (f"{version_words(V.rows[chain[-1][0]], P, S, titles)}, {when(f['first_draft_time'])}; its words are "
            f"mostly \"{mostly}\"")


def rule(s, draft):
    """The label's rule in words, with this sentence's numbers (labels.sentence_label)."""
    n = int(s["counted"] or 0)
    if not n:
        return ("Every word of it is template text or text that is left out of the analysis, so it has no label of "
                "its own and counts in no share.")
    ai = int(s["ai_as_written"] or 0) + int(s["retyped"] or 0)
    floor = f"{lb.MIXED_SHARE:.0%}"
    share = (f"{ai} of its {n} counted words ({ai / n:.0%}) are AI words ({s['ai_as_written']} came in as the AI "
             f"wrote them, {s['retyped']} were typed in by a person from the AI's text)")
    if ai / n < lb.MIXED_SHARE:
        human, unclear = round(float(s["share_human"]) * n), round(float(s["share_unclear"]) * n)
        near = " (with one more AI word it would be there)" if (ai + 1) / n >= lb.MIXED_SHARE else ""
        return (f"{share}. That is below {floor}, the share from which a sentence counts as written with AI{near}. Of its "
                f"words, {human} were typed by a person and {unclear} are unclear (pasted, with no source given), "
                f"and the larger of the two names it: {shown(s['label'])}.")
    near = " (with one AI word fewer it would be below)" if (ai - 1) / n < lb.MIXED_SHARE else ""
    head = f"{share}. That is at or above {floor}, the share from which a sentence counts as written with AI{near}. "
    if s["first_draft_group"] == "Human":
        return (head + f"Its first draft is a person's ({draft}). A sentence a person drafted that now holds this "
                f"many AI words is \"{shown(s['label'])}\".")
    head += f"Its first draft is not a person's ({draft}; it counts as {s['first_draft_group'] or 'untraced'}). "
    by_person = int(s["changed_human"] or 0) + int(s["changed_unclear"] or 0)
    held = (f"the sentence holds {by_person} words that a person put in on top of the AI's text (typed or pasted) "
            f"and {s['retyped']} AI words that a person typed in from the AI's text")
    if n - ai > by_person:
        held += (f" ({n - ai - by_person} more words are a person's own that an AI output repeated unchanged: they "
                 "stay that person's words, but are no edit of the AI's text)")
    if s.get("distance") in ("", None):
        return (head + "No AI output text was found to compare it with, so its words decide: " + held
                + f". With any such word it is \"{shown('AI, human-edited')}\", with none \"AI\": {shown(s['label'])}.")
    return (head + f"Against the AI text closest to it, {s['replaced']} words were replaced, {s['added']} added and "
            f"{s['deleted']} deleted, and {held}. An AI draft is \"{shown('AI, human-edited')}\" when words were "
            f"replaced or added and the sentence holds a person's words; otherwise (kept as written, or only cut) "
            f"it is \"AI\": {shown(s['label'])}.")


def explain(s, words, fds, V, P, step, S):
    """An Out with the evidence behind the label of sentence s (a row of level_sentences.csv)."""
    sid, o = s["id"], Out()
    f = fds.get(sid, {}).get(lb.DIRECTION_THRESHOLD, {})
    final = [x for x, _, _ in mp.tokenize(" ".join(w["word"] for w in words[sid]))]
    chain = fd.trace(V, final, lb.DIRECTION_THRESHOLD, step) if len(final) >= fd.MIN_WORDS else []
    name = shown(s["label"])
    o.add(f"Sentence {sid}  ({s['block']}, section \"{s['section']}\", {s['words']} words)")
    o.add()
    o.text(wrap(clip(s["text"], 900)))
    o.text("")
    o.add(f"Label: {name}" + (f"   (in the data files: \"{s['label']}\")" if name != s["label"] else "")
          + (f"   Person with the most words in it: {s['writer']}" if s["writer"] else ""))
    o.add()
    o.add("Why this label")
    o.add(wrap(rule(s, first_draft_words(f, chain, V, P, S, False))),
          wrap(rule(s, first_draft_words(f, chain, V, P, S, True))))
    o.add()

    # the words, in order, by where they first appeared
    raw_of = {settings.event_name(e): e for e in P.M}
    o.add("Its words, in order, by where each run of words first appeared")
    runs = []
    for w in words[sid]:
        key = (w["label"], w["event"], w["event_time"], KEPT in w["flags"].split(";"))
        if runs and runs[-1][0] == key:
            runs[-1][1].append(w["word"])
        else:
            runs.append((key, [w["word"]]))
    for (label, event, t, back), ws in runs:
        ev = raw_of.get(event, "")
        m = P.M.get(ev)

        def src(titles):
            if event.startswith("overleaf:"):
                return "Overleaf, version " + event.rsplit(":", 1)[-1]
            if event.startswith("template:"):
                return "the project's first version"
            if m:
                return (("a Git commit," if m["source"] == "git" else "the AI's output in" if m["role"] == "assistant"
                         else "the person's own message in") + " " + place(m, ev, S, titles))
            return event or "no six-word sequence of it was found anywhere: Overleaf's own record of who typed it"

        head = f"  {len(ws):3d} words  {label:<30} "
        tail = (", " + when(t) if t else "") + (" (*)" if back else "")
        o.add(head + src(False) + tail, head + src(True) + tail)
        o.text(wrap('"' + (" ".join(ws) if len(ws) <= 16 else " ".join(ws[:9]) + " [...] " + " ".join(ws[-5:])) + '"',
                    "             "))
    back = Counter(w["label"] for w in words[sid] if KEPT in w["flags"].split(";"))
    if back:
        o.add(wrap(f"(*) {sum(back.values())} of its words were already in the sentence before the AI output that "
                   "changed the text next to them, and that output left them as they were. So they count as what "
                   "they were before: " + ", ".join(f'{n} as "{label}"' for label, n in back.most_common())
                   + ". (Going by the final text alone they would have counted as the AI's: words are matched in "
                   "six-word sequences, and a change right next to them makes every such sequence around them new. A "
                   "version of the sentence from before that output has them, in a run of "
                   f"{lb.KEPT_RUN} or more words that the final sentence still has.)", "  "))
    o.add()

    # every version, from the first draft to the final sentence
    if chain:
        stored = [x.rsplit("@", 1)[0] for x in f.get("chain", "").split(" <- ")] if f.get("chain") else []
        if stored and stored != [settings.event_name(V.rows[c[0]]["event"]) for c in chain]:
            o.add("(The versions below were traced again just now and differ from the ones the analysis recorded: the "
                  "collected data changed since. Run pipeline/analyze.py again.)")
            o.add()
        o.add("Its versions, from the first draft to the final sentence",
              "Its versions, from the first draft to the final sentence (words only: no punctuation, no LaTeX)")
        o.add("  (Under each version: how much of the next one was already there. One changed word breaks up to three")
        o.add("  three-word sequences, so this share falls faster than the share of words.)")
        order = list(reversed(chain))
        for n, c in enumerate(order, 1):
            r = V.rows[c[0]]
            # what the score of this step measured (first_draft.similar): three-word sequences, or content words
            later = V.rows[order[n][0]]["g3"] if n < len(order) else fd.grams3(final)
            by3 = len(c) > 2 or (later and len(later & r["g3"]) / len(later) >= fd.THRESHOLDS[lb.DIRECTION_THRESHOLD])
            unit = "three-word sequences" if by3 else "content words (not counting words like \"the\" or \"of\")"
            head = f"  {n}. {when(fd.iso(r['t'])) or 'before everything else'}  "
            tail = "   <- the first draft" if n == 1 else ""
            o.add(head + version_words(r, P, S, False) + f", {len(r['w'])} words" + tail,
                  head + version_words(r, P, S, True) + tail)
            o.text(wrap('"' + clip(" ".join(r["w"]), 700) + '"', "       "))
            nxt = "the final sentence" if n == len(chain) else f"version {n + 1}"
            o.add(f"       {c[1]:.0%} of the {unit} of {nxt} are already in this version"
                  + (" (the AI rewrote this text of the person's)" if len(c) > 2 else ""))
        o.add()
        if f.get("prompt_input"):
            o.add(wrap(f"What the person gave the AI before this draft: {f['prompt_input']}"
                       + (f" (the draft repeats {float(f['prompt_reuse']):.0%} of its three-word sequences and "
                          f"{f['prompt_facts']} of its numbers or rare words from what the person typed)"
                          if f.get("prompt_reuse") not in ("", None) else "") + ".", "  "))
            o.add()

    # the closest AI output, and what the person wrote before it
    ev = raw_of.get(s.get("ai_source", ""), "")
    m = P.M.get(ev)
    if m:
        hit = closest(m["text"], sentence_labels.words_of(s["text"]))
        tail = (f", {when(m['created_at'])}"
                + (f" (of that AI text's words, the final sentence keeps {hit[1]['kept']}, replaces "
                   f"{hit[1]['replaced']} and drops {hit[1]['deleted']}; it adds {hit[1]['added']})" if hit else ""))
        o.add(wrap("The AI text closest to it: " + place(m, ev, S, False) + tail, ""),
              wrap("The AI text closest to it: " + place(m, ev, S, True) + tail, ""))
        if hit:
            o.text(wrap('"' + clip(hit[0], 900) + '"', "       "))
            n = int(s["counted"] or 0)
            ai = int(s["ai_as_written"] or 0) + int(s["retyped"] or 0)
            if hit[1]["kept"] > ai and n > ai:
                o.add(wrap("That it holds words of the sentence does not make them AI words: a word counts for where "
                           f"it first appeared, and {n - ai} of the sentence's {n} counted words first appeared "
                           "somewhere else (the list of its words above). An AI output repeats a person's words when "
                           "it works on their text.", "  "))
        for text, is_draft in P.context(ev, 1)[-2:]:
            n = len(mp.tokenize(text))
            near = closest(text, sentence_labels.words_of(s["text"]))
            sent = f"Before it the person sent {'a long text or a file' if is_draft else 'a message'} of {n} words"
            o.add(wrap(sent + (f", with a passage close to this sentence in it ({near[1]['kept']} of the passage's "
                               "words are in the final sentence)." if near
                               else "; no passage of it is close to this sentence."), "  "),
                  "  " + sent + (". The part of it closest to the sentence:" if near else ", which starts:"))
            o.text(wrap('"' + clip(near[0] if near else text, 600 if near else 200) + '"', "       "))
        o.add()
    elif s["label"] in ("AI", "AI, human-edited", "Human, AI-edited"):
        o.add("No AI output text was found to set next to it: its AI words are known from another record (such as a "
              "commit), or from a conversation that the relevance check left out.")
        o.add()

    for line in (
            "What this cannot tell",
            "  - Only what was collected counts. Text from a tool, an account or a computer that was not given shows as",
            "    typed (if it was typed in Overleaf) or as unclear (if it was pasted).",
            f"  - The label is for the whole sentence. From {lb.MIXED_SHARE:.0%} AI words on, a sentence the person "
            "drafted is",
            f"    \"{SHOWN['Human, AI-edited']}\"; below that it is \"{SHOWN['Human']}\", also when the AI changed "
            "a word or two of it.",
            "  - Words are matched in six-word sequences, which can run on into the neighbouring sentences. Three or more",
            "    words in a row that an AI output kept from an earlier version of the sentence go back to what they were;",
            "    one or two words between two AI changes still go to the AI, and so do kept words whose earlier version",
            "    was not collected.",
            f"  - The {lb.MIXED_SHARE:.0%} is a line the study set by hand, the same for every sentence and every paper. "
            "Most sentences are",
            "    far from it: they hold no AI words, or mostly AI words."):
        o.add(line)
    return o


AFTER = """
If the author says the label is wrong, do not change the label or the data. Add to the list "label_feedback" in
mydata/about.json:
  {{"sentence": "{sid}", "label": "{label}", "author_says": "<the label they think is right>", "note": "<why, in a few of their words; no text of the paper or the chats>"}}
then run: python3 -I pipeline/analyze.py mydata --results-only"""


def main():
    if not sys.flags.utf8_mode:  # the analysis files are UTF-8 on every platform (Windows defaults to cp1252)
        sys.exit(subprocess.run([sys.executable, "-X", "utf8", "-I", os.path.abspath(__file__)] + sys.argv[1:]).returncode)
    ap = argparse.ArgumentParser(description="Why does a sentence have its label?")
    ap.add_argument("mydata")
    ap.add_argument("sentence", nargs="?", help="a sentence id (P012.S03) or a few words of the sentence, in quotes")
    ap.add_argument("--label", help="list the sentences with this label")
    ap.add_argument("--show", action="store_true",
                    help="also print the text of every version (only when the author asks for the text in the chat)")
    ap.add_argument("--work", help="the work folder (default: aiw_work next to mydata)")
    a = ap.parse_args()
    work = os.path.abspath(a.work or os.path.join(os.path.dirname(os.path.abspath(a.mydata)), "aiw_work"))
    if not os.path.exists(os.path.join(work, "analysis", "first_drafts.csv")):
        raise SystemExit(f"{work}: no analysis yet. Run python3 -I pipeline/analyze.py mydata first.")
    S = settings.setup(work)
    sents = rows(os.path.join(S.analysis, "level_sentences.csv"))
    words = defaultdict(list)
    for w in rows(os.path.join(S.analysis, "level_words.csv")):
        words[w["sentence"]].append(w)

    def line(s):
        n = int(s["counted"] or 0) or 1
        ai = (int(s["ai_as_written"] or 0) + int(s["retyped"] or 0)) / n
        return (f"{s['id']}  {shown(s['label']):<29} AI words {ai:4.0%}  {s['words']:>3} words  "
                + (clip(s["text"], 60) if a.show else f"{s['block']}, {clip(s['section'], 40)}"))

    if a.label or not a.sentence:
        want = {k for k, v in SHOWN.items() if a.label and a.label.lower() in (k.lower(), v.lower())}
        sel = [s for s in sents if not a.label or s["label"] in want]
        if a.label and not sel:
            raise SystemExit(f"No sentence has the label \"{a.label}\". The labels here: "
                             + "; ".join(sorted({s['label'] for s in sents})))
        print("\n".join(line(s) for s in sel))
        print(f"\n{len(sel)} sentences. For the evidence behind one: python3 -I pipeline/why.py mydata <id>")
        return

    hits = find(sents, words, a.sentence)
    if not hits:
        raise SystemExit("No sentence of the analysed text holds these words. Try fewer words, or the id that "
                         "label_report.html shows. Math, citations, comments and text outside the analysed part have "
                         "no label.")
    if len(hits) > 1:
        print(f"{len(hits)} sentences fit. Run it again with the id of the one you mean:")
        print("\n".join("  " + line(s) for s in hits))
        return

    fds = defaultdict(dict)
    for r in rows(os.path.join(S.analysis, "first_drafts.csv")):
        fds[r["sentence"]][r["threshold"]] = r
    V, P = fd.build_versions(S), fd.Prompts(S)
    o = explain(hits[0], words, fds, V, P, fd.rewrite_step(V, P), S)
    dest = os.path.join(work, "why", hits[0]["id"] + ".txt")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "w", encoding="utf-8") as f:
        f.write("\n".join(o.file) + "\n")
    print("\n".join(o.file if a.show else o.shown))
    print(f"\nFor the author to read, the same with the text of every version and of the AI output, and with the "
          f"titles of the conversations (it stays on this computer):\n  {dest}")
    if not a.show:
        print("  (Open that file for them or give them its path; don't open or search it yourself. --show prints "
              "its text here: only if the author asks for the text in the chat.)")
    print(AFTER.format(sid=hits[0]["id"], label=hits[0]["label"]))


if __name__ == "__main__":
    main()
