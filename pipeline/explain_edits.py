"""Main paper only: say what every sentence is, and show how AI text was changed on its way in.

For each paragraph (and figure/table caption) of the paper (the main file with its \\input files put in place,
mp.paper), words are labeled with match_provenance. Each sentence with Claude text is aligned word by word against the Claude reply
most of its AI words came from:
  kept     Claude's word survives
  removed  Claude's word is gone: changed when pasting (never in Overleaf in that context) or later in Overleaf
  added    word not in that reply, credited to whoever first wrote it (Weili / advisor / another reply)
  echoed   a word someone wrote before the reply (Weili's typing or prompt, an advisor, a paste) that Claude
           repeated unchanged; not an edit, and it keeps its original author
  retyped  a word Weili put in herself, in a sentence that closely follows an earlier Claude sentence
           (see retyped.py), so it was read in a Claude reply and retyped rather than written fresh
Before that, a word the 6-gram rule gives to an AI output although an earlier version of the sentence already had it
goes back to the label it had there (first_draft.kept_words; settings.METHOD "kept_words"): a person's words that
the AI left alone between two nearby changes are the person's, and "echoed" (the AI output repeated them).

Outputs in ../analysis:
  paper_sentences.csv   every sentence: section, class, AI share, writer, source chat
  paper_edits.csv       every change to Claude text: removed/added/replaced words, who, when, tags
  paper_units.jsonl     per paragraph: tokens with categories and removals, for rendering
"""
import csv
import difflib
import json
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import first_draft as fd  # noqa: E402
import match_provenance as mp  # noqa: E402
import labels as lb  # noqa: E402
import retyped as rt  # noqa: E402
import settings  # noqa: E402

K = 6
UNUSED_CHUNK = 30  # a removed run this long is a part of the reply that was never used, not an edit
UNUSED = "unused part of reply"
UNCLEAR = "Unclear: pasted by "
PAPER_COPY = "Unclear: from a paper copy"  # first seen in a paper version pasted into a chat, edited outside Overleaf
AI_NAMES = {"ai:claude": "Claude", "ai:chatgpt": "ChatGPT", "ai:claude-code": "Claude Code", "ai:codex": "Codex",
            "ai:cursor": "Cursor", "ai:agent-commit": "AI agent (Git commit)"}
EXCLUDED_NAMES = {"github-sync": "GitHub sync", "git-bridge": "Git bridge"}


def me():
    return settings.current().me_key


def own_labels():
    """Labels that are provably the contributor's own writing (Weili's, for her paper)."""
    return (f"human:{me()}:typed", f"human:{me()}:chat-prompt")
INTENSIFIERS = {"significantly", "substantially", "dramatically", "remarkably", "notably", "crucially", "fundamentally",
                "consistently", "highly", "particularly", "strongly", "clearly", "effectively", "comprehensive",
                "novel", "robust", "key", "critical", "crucial", "powerful", "superior", "striking", "unprecedented"}
SENT_SPLIT = re.compile(r"(?<!\be\.g)(?<!\bi\.e)(?<!\bvs)(?<!\bet al)(?<!\bFig)(?<!\bSec)(?<!\bEq)(?<=[.!?])\s+(?=[A-Z\\])")


def who(label):
    short = settings.current().me_short
    if label.startswith("ai:"):
        return AI_NAMES.get(label, label[3:])
    if label == f"human:{me()}:pasted":
        return UNCLEAR + short  # a paste into Overleaf matching no chat
    if label == f"human:{me()}:chat-attachment":
        return PAPER_COPY
    if label.startswith(f"human:{me()}"):
        return short
    if label.startswith("advisor:"):
        # an advisor's paste matches no chat we have: could be AI or their own notes
        name = label.split(":")[1]
        return UNCLEAR + name if label.endswith(":pasted") else name
    if label.startswith("git:"):
        return "Unclear: Git commit by " + label[4:]  # committed without an AI trailer, matches no session
    if label == "git-ai":
        return "Unclear: AI-trailer commit"  # committed with an AI trailer, in no collected session
    return dict(EXCLUDED_NAMES, template="Template").get(label, label)


def event_id(meta):
    """Where a word's deciding 6-gram first appeared: a chat message or session event, an Overleaf version, a
    commit, or the template."""
    if "message_id" in meta:
        return f"{meta.get('source', 'chat')}:{meta.get('conversation_id', '')}:{meta['message_id']}"
    if "toV" in meta:
        project = meta.get("project", settings.current().get("main_project"))
        return f"overleaf:{project + ':' if project else ''}v{meta['toV']}"
    if "file" in meta:
        return f"template:{meta['project'] + ':' if meta.get('project') else ''}{meta['file']}"
    return ""


def token(label, meta, ngram):
    """A word's record from its label and the event that decided it (meta: the event, with its time as "ts")."""
    return {"cat": "ai" if label.startswith("ai:") else "human", "who": who(label), "label": label,
            "conversation": meta.get("conversation", ""), "ts": meta.get("ts"),
            "first_seen": meta.get("conversation") or (f"Overleaf v{meta['toV']}" if "toV" in meta else ""),
            "event": event_id(meta), "ngram": ngram}


def sentence_spans(text, foot, toks, idx, u_kind, u_start, u_end):
    """(start, end, positions in idx) of each sentence of a unit whose tokens are toks[i] for i in idx. A float's
    other text (kind "table") is one sentence; a footnote that is a unit of its own is not part of the sentence
    that holds it."""
    # the unit's own text at the same length, so that a position in it is a position in the paper
    own = text[u_start:u_end] if u_kind == "footnote" else mp.without_footnotes(text, foot, u_start, u_end, " ")
    bounds = [u_start] + ([u_start + m.end() for m in SENT_SPLIT.finditer(own)] if u_kind != "table" else []) + [u_end]
    for s_start, s_end in zip(bounds, bounds[1:]):
        js = [j for j, i in enumerate(idx) if s_start <= toks[i][1] < s_end]
        if js:
            yield s_start, s_end, js


def norm(words):
    return " " + " ".join(words) + " "


def overleaf_index(files):
    """Insertions and deletions made in Overleaf in `files` (the files that hold the analysed text)."""
    S = settings.current()
    ins, dels = [], []
    for e in mp.load_jsonl("overleaf_edits.jsonl"):
        if e["file"] not in files or e.get("project", S.get("main_project")) != S.get("main_project"):
            continue
        row = (e["span_end_ts"], who((f"human:{me()}" if e["author"] == S.me else
                                      "github-sync" if e["origin"] == "github" else
                                      "git-bridge" if e["origin"] == "git-bridge" else
                                      "advisor:" + S.author_names.get(e["author"], e["author"]))),
               norm([w for w, _, _ in mp.tokenize(e["text"])]), e["start"])
        (ins if e["op"] == "insert" else dels).append(row)
    return ins, dels


def find_event(events, words, after):
    """Earliest Overleaf event after `after` whose text contains `words` as a run."""
    needle = norm(words)
    hits = [e for e in events if e[0] >= after - 60 and needle in e[2]]
    return min(hits, key=lambda e: e[0]) if hits else None


def align_sentence(js, words, cat, labs, msgs, ins_events, del_events, removals, surface):
    """Align one sentence with the Claude reply most of its AI words came from.

    Marks kept tokens in `cat`, records removed reply text in `removals`, returns the edit rows.
    `surface(j1, j2)` gives the final LaTeX text spanning unit tokens j1..j2.
    """
    ai_msgs = Counter(labs[j][1].get("message_id") for j in js if labs[j][0].startswith("ai:"))
    if not ai_msgs:
        return {"reply": None, "paste": None, "edits": []}
    reply = msgs[ai_msgs.most_common(1)[0][0]]
    reply_ts = mp.to_ts(reply["created_at"])
    rtoks = mp.tokenize(reply["text"])
    rwords = [w for w, _, _ in rtoks]
    swords = [words[j] for j in js]
    blocks = [b for b in difflib.SequenceMatcher(None, rwords, swords, autojunk=False).get_matching_blocks()
              if b.size >= 3]
    if not blocks:
        return {"reply": reply, "paste": None, "edits": []}
    lo, hi = blocks[0].a, blocks[-1].a + blocks[-1].size
    ops = difflib.SequenceMatcher(None, rwords[lo:hi], swords, autojunk=False).get_opcodes()
    kept = [b for op, a1, a2, b1, b2 in ops if op == "equal" for b in range(b1, b2)]
    for b in kept:
        # Claude's own words that survive, or earlier words (anyone's) that Claude repeated
        if cat[js[b]]["cat"] in ("ai", "human"):
            cat[js[b]]["cat"] = "kept" if cat[js[b]]["cat"] == "ai" else "echoed"
    run = [swords[b] for b in kept[:8]]
    hit = find_event(ins_events, run, reply_ts) if len(run) >= 4 else None
    paste = {"by": hit[1], "at": hit[3], "ts": hit[0]} if hit else None

    edits = []
    for op, a1, a2, b1, b2 in ops:
        if op == "equal":
            continue
        gone = rwords[lo + a1:lo + a2]
        human = [b for b in range(b1, b2) if cat[js[b]]["cat"] == "human"]
        # words another AI output brought: its own, or words of an earlier version that it kept ("kept_from")
        other_ai = [b for b in range(b1, b2) if cat[js[b]]["cat"] == "ai" or cat[js[b]].get("kept_from")]
        human_by = Counter(cat[js[b]]["who"] for b in human)
        status = ""
        if gone:
            if len(gone) >= UNUSED_CHUNK and not human:
                status = UNUSED
            else:
                ctx = rwords[max(lo + a1 - 2, 0):lo + a1] + gone + rwords[lo + a2:lo + a2 + 2]
                in_overleaf = find_event(ins_events, ctx, reply_ts)
                if not in_overleaf:
                    status = "changed when pasting"
                elif human:
                    top = human_by.most_common(1)[0][0]
                    if top.startswith(UNCLEAR):
                        top = top[len(UNCLEAR):] + " (pasted, source unknown)"
                    status = f"replaced in Overleaf by {top}"
                else:
                    d = find_event(del_events, gone, in_overleaf[0])
                    status = f"deleted in Overleaf by {d[1]}" if d else "deleted in Overleaf (who unknown)"
            s0, e0 = rtoks[lo + a1][1], rtoks[lo + a2 - 1][2]
            removals.setdefault(js[b1] if b1 < len(js) else js[-1] + 1, []).append(
                {"text": reply["text"][s0:e0], "status": status, "words": len(gone)})
        if status == UNUSED or (not gone and not human):
            continue
        if gone and human:
            kind = "replaced"
        elif gone:
            kind = "swapped for other Claude text" if other_ai else "removed"
        else:
            kind = "added"
        added = [swords[b] for b in human]
        gone_text = reply["text"][rtoks[lo + a1][1]:rtoks[lo + a2 - 1][2]] if gone else ""
        added_text = surface(js[human[0]], js[human[-1]]) if human else ""
        tags = []
        if any(re.search(r"\d", w) for w in gone + added):
            tags.append("numbers")
        if (set(gone) - set(added)) & INTENSIFIERS:
            tags.append("dropped intensifier")
        if (set(added) - set(gone)) & INTENSIFIERS:
            tags.append("added intensifier")
        edits.append({"type": kind, "ai_text": gone_text, "human_text": added_text,
                      "other_claude_text": " ".join(swords[b] for b in other_ai),
                      "ai_words": len(gone), "human_words": len(added),
                      "edited_by": ", ".join(f"{k} {v}" for k, v in human_by.items()),
                      "removal": status, "tags": "; ".join(tags)})
    return {"reply": reply, "paste": paste, "edits": edits}


def units(text, kind, foot=None):
    """Paragraphs of prose in the analysed part of the paper (mp.body_span: \\begin{abstract} to the appendix), plus
    each caption and each float's other text (table cells, figure and algorithm text: kind "table"), and each
    footnote that `kind` marks as one (`foot`: mp.footnote_mask, which tells two footnotes apart)."""
    start, end, appendix = mp.body_span(text)
    out = []
    for m in re.finditer(r"(?s)(?:[^\n]|\n(?!\s*\n))+", text):
        # a paragraph match can start at the newline before \begin{abstract}, so compare its end
        if m.end() <= start or m.start() >= end:
            continue
        spans = [(max(m.start(), start), min(m.end(), end))]
        if appendix is not None and spans[0][0] < appendix < spans[0][1]:
            # the appendix is analysed too and starts inside this paragraph: its part is a unit of the appendix
            spans = [(spans[0][0], appendix), (appendix, spans[0][1])]
        for a, b in spans:
            for k in ("prose", "footnote", "caption", "table"):
                chars = [i for i in range(a, b) if kind[i] == ("float" if k == "table" else k)]
                if not chars:
                    continue
                # prose: one unit per paragraph. A paragraph that holds several captions: one unit per caption.
                # Footnotes: one unit per footnote (a comment inside a footnote does not end it).
                run = [chars[0]]
                for i in chars[1:]:
                    if k == "footnote":
                        new = any(foot[j] != foot[i] for j in range(run[-1], i))
                    else:
                        new = i != run[-1] + 1 and k != "prose"
                    if new:
                        out.append((k, run[0], run[-1] + 1))
                        run = []
                    run.append(i)
                out.append((k, run[0], run[-1] + 1))
    return out


def main():
    S = settings.parse_args()
    events = mp.build_events()
    origin_cache = mp.make_origin_cache(events, K)
    text, pieces, toks, labels = mp.label_paper(origin_cache, K)
    kind = mp.regions(text)
    foot = mp.footnote_mask(text, kind)
    for i in range(len(text)):
        if foot[i] and kind[i] == "prose":
            kind[i] = "footnote"
    secs = mp.section_index(text)
    msgs = {m["message_id"]: m for m in mp.load_jsonl("chat_messages.jsonl")}
    start, end, appendix = mp.body_span(text)
    ins_events, del_events = overleaf_index({f for at, f, _, n in pieces if at < end and at + n > start})
    replies = rt.reply_sentences(mp.load_jsonl("chat_messages.jsonl"))
    reply_times = [r[0] for r in replies]

    def section_at(pos):
        prior = [name for p, name in secs if p <= pos]
        return prior[-1] if prior else ""

    all_units = []
    for u_kind, u_start, u_end in units(text, kind, foot):
        idx = [i for i, (_, s, _) in enumerate(toks) if u_start <= s < u_end and kind[s] == ("float" if u_kind == "table" else u_kind)]
        if idx:
            all_units.append((u_kind, u_start, u_end, idx))

    # words the 6-gram rule gives to an AI output although an earlier version of the sentence already had them
    kept = {}
    if S.get("kept_words"):
        sents = [[idx[j] for j in js] for u_kind, u_start, u_end, idx in all_units
                 for _, _, js in sentence_spans(text, foot, toks, idx, u_kind, u_start, u_end)]
        found = fd.kept_words(fd.build_versions(S), [
            ([toks[i][0] for i in sent], {p: labels[i][1]["ts"] for p, i in enumerate(sent) if labels[i][0].startswith("ai:")})
            for sent in sents], origin_cache, S)
        for sent, f in zip(sents, found):
            for p, (t, label, meta, gram, version, shared) in f.items():
                # "echoed": an AI output repeated the word, namely the one the 6-gram rule gave it to (ai_event);
                # kept_from: the event of the earlier version that shows where the word comes from. The deciding
                # 6-gram is that version's and can hold words that are not in the paper: with "redact" (shared
                # results) only its words in the run that the final sentence still has are kept
                kept[sent[p]] = dict(token(label, dict(meta, ts=t), " ".join(shared if S.get("redact") else gram)),
                                     cat="echoed", ai_event=event_id(labels[sent[p]][1]), kept_from=version)

    sent_rows, edit_rows, unit_rows = [], [], []
    for u_kind, u_start, u_end, idx in all_units:
        words = [toks[i][0] for i in idx]
        labs = [labels[i] for i in idx]
        # per-token category; removals keyed by the unit token index they precede
        cat = [kept.get(i) or token(l[0], l[1], " ".join(w for w, _, _ in toks[l[1]["ngram_start"]:l[1]["ngram_start"] + K])
                                    if "ngram_start" in l[1] else "")
               for i, l in zip(idx, labs)]
        removals, unit_sources = {}, Counter()

        def own(a, b, fill=""):
            """The unit's text from a to b, without a footnote that is a unit of its own."""
            return text[a:b] if u_kind == "footnote" else mp.without_footnotes(text, foot, a, b, fill)

        for s_start, s_end, js in sentence_spans(text, foot, toks, idx, u_kind, u_start, u_end):
            # words Weili put in herself that follow an earlier Claude sentence count as retyped Claude text (not the
            # words an AI output kept from an earlier version, which are "echoed": the retyped rule sees the same
            # words with and without "kept_words")
            mine = [j for j in js if cat[j]["cat"] == "human" and cat[j]["label"].startswith(f"human:{me()}")]
            match = None
            if len(mine) >= 4:
                # the reply must predate most of her words (median time), so a Claude polish of her
                # own earlier draft is never taken as its source
                times = sorted(cat[j]["ts"] or 0 for j in mine)
                match = rt.best_match([words[j] for j in js], times[len(times) // 2], replies, reply_times)
            if match:
                # content words found in the Claude sentence, plus function words, which carry no authorship;
                # Weili's other content words stay hers (her changes to the Claude sentence)
                reply_ts = mp.to_ts(match["message"]["created_at"])
                for j in mine:
                    if (cat[j]["ts"] or 0) > reply_ts and (words[j] in rt.STOP or rt.stem(words[j]) in match["reply_set"]):
                        cat[j].update(cat="retyped", conversation=match["message"]["title"],
                                      ai_event=event_id(dict(match["message"], conversation_id=match["message"]["conversation_id"])))

            sent_edits = align_sentence(js, words, cat, labs, msgs, ins_events, del_events, removals,
                                        lambda j1, j2: text[toks[idx[j1]][1]:toks[idx[j2]][2]])
            reply = sent_edits["reply"]
            if reply:
                unit_sources[reply["title"]] += len(js)
            for row in sent_edits["edits"]:
                edit_rows.append({"section": section_at(s_start), "sentence_start": s_start, **row,
                                  "conversation": reply["title"], "reply_at": reply["created_at"],
                                  "pasted_at": sent_edits["paste"]["at"] if sent_edits["paste"] else ""})

            ai = sum(cat[j]["cat"] in ("kept", "ai") for j in js)
            retyped = sum(cat[j]["cat"] == "retyped" for j in js)
            prompt = sum(lb.own(cat[j], S) for j in js)
            humans = Counter(cat[j]["who"] for j in js if cat[j]["cat"] == "human")
            removed = sum(r["words"] for j in js for r in removals.get(j, []) if r["status"] != UNUSED)
            share = ai / len(js)
            group, cls, _ = lb.classify([cat[j] for j in js], removed, S)
            sent_rows.append({
                "section": section_at(s_start), "unit": u_kind, "start": s_start, "group": group, "class": cls,
                "words": len(js), "ai_share": round(share, 3), "retyped_share": round(retyped / len(js), 3),
                "your_prompt_share": round(prompt / len(js), 3),
                "ai_words_removed": removed,
                "human_writers": ", ".join(f"{k} {v}" for k, v in humans.most_common()),
                "source_chat": reply["title"] if reply else "",
                "reply_at": reply["created_at"] if reply else "",
                "pasted": f"{sent_edits['paste']['by']} {sent_edits['paste']['at'][:16]}" if sent_edits["paste"] else "",
                "text": re.sub(r"\s+", " ", own(s_start, s_end)).strip(),
                "retyped_from_chat": match["message"]["title"] if match else "",
                "retyped_from_sentence": match["reply_text"] if match else "",
                "retyped_overlap": f"{match['containment']} words, {match['order']} order" if match else "",
            })

        unit_rows.append({"section": section_at(u_start), "kind": u_kind,
                          **({"part": "appendix"} if appendix is not None and u_start >= appendix else {}),
                          "start": u_start, "end": u_end,
                          "sources": [t for t, _ in unit_sources.most_common()],
                          "classes": [r["class"] for r in sent_rows if u_start <= r["start"] < u_end],
                          "sentence_starts": [r["start"] for r in sent_rows if u_start <= r["start"] < u_end],
                          "tokens": [{"s": toks[i][1], "e": toks[i][2], **cat[j], "removed_before": removals.get(j, [])}
                                     for j, i in enumerate(idx)],
                          "removed_after_end": removals.get(len(idx), [])})

    if not sent_rows:
        raise SystemExit(f"No sentence of the paper was found in {S.main_file} and the files it includes "
                         f"({', '.join(sorted({f for _, f, _, _ in pieces}))}): is this the paper's main file? "
                         "The analysed text runs from \\begin{abstract} to the appendix.")
    out = S.analysis
    with open(os.path.join(out, "paper_sentences.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(sent_rows[0].keys()))
        w.writeheader()
        w.writerows(sent_rows)
    with open(os.path.join(out, "paper_edits.csv"), "w", newline="") as f:
        # no AI text at all (e.g. no chats or sessions given): a header-only file
        w = csv.DictWriter(f, fieldnames=list(edit_rows[0].keys()) if edit_rows else
                           ["section", "sentence_start", "conversation", "reply_at", "pasted_at"])
        w.writeheader()
        w.writerows(edit_rows)
    with open(os.path.join(out, "paper_units.jsonl"), "w") as f:
        for r in unit_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    words_by = Counter()
    for r in sent_rows:
        words_by[r["class"]] += r["words"]
    n = sum(words_by.values())
    print(f"units={len(unit_rows)} sentences={len(sent_rows)} edits={len(edit_rows)} words={n}")
    for c, v in words_by.most_common():
        print(f"  {c:32} {v:5} words {v / n:.1%}  ({sum(r['class'] == c for r in sent_rows)} sentences)")
    print("edit types:", Counter(e["type"] for e in edit_rows))
    print("removal:", Counter(e["removal"] for e in edit_rows if e["ai_words"]))

if __name__ == "__main__":
    main()
