"""First drafts: follow each final sentence back to the earliest version that is recognizably the same text.

Versions are the distinct sentences ever seen, each at its earliest time:
  - Overleaf: every sentence of every .tex file after every update of every project (and at v0), so text that
    was moved, rewritten in steps or carried into a later project is followed through every state;
  - every chat or session message: prompts and attached documents (the contributor's), AI outputs, commits.
From the final sentence, step to the most similar earlier version that is "recognizably the same" (ties: the
earlier one), and repeat until no earlier version qualifies (WikiWho-style chaining; docs/prior_work.md). The last
version reached is the first draft.

"Recognizably the same" (x = the later version, y = an earlier candidate; containment of x in y, METER's direction):
  T1 strict   word 3-gram containment C3(x<-y) >= 0.8
  T2 medium   C3(x<-y) >= 0.5
  T3 loose    T2, or the retyped rule (retyped.py): >= 5 shared content words, >= 50% of x's content words in y,
              content-word order ratio >= 0.35
Sentences with fewer than 4 words are not traced (their first draft is themselves).

The rewrite step (T3 only; approved 2026-12-04): when the chain stops at an AI output (a chat reply or agent-session
message), the person's own text that the AI was asked to rewrite is the first draft. The AI sentence's 3-grams are
compared with every sentence, and every pair of consecutive sentences, that the person sent earlier in that
conversation (prompts and attached documents; the reply's branch when the chat has branches). If one holds
>= REWRITE (30%) of them and >= 30% of its own 3-grams are in the AI sentence (so a long reference entry or a page of
notes that happens to share a phrase is not a draft), the chain steps to it (to the better sentence of a pair) and goes on from there as usual,
so text the person had pasted from an earlier AI output still ends at that output. A few keywords or a half sentence
do not reach 30%: they stay prompt input (below), and the sentence stays AI-drafted.

What the person gave the AI (prompt_input; for AI-drafted sentences): the AI output that drafted the sentence (the
last AI output in the chain, or, for an AI first draft first seen in Overleaf, the reply most of its AI words came
from), and the person's typed words in their last PROMPT_TURNS (3) messages before it (messages under 5 words, such
as "yes", are included but not counted; a long agent session would otherwise make every fact "given"): prompt text, minus text that first appeared in an
AI output (pasted back) and minus paper drafts (attachments, or pastes of >= 8,000 characters or with
\\documentclass). Against the AI first draft:
  notes or content   >= 3 shared facts (numbers, or distinctive words in < 5% of the main text's final sentences) or >= 10% of its
                     3-grams: bullet points, an outline, facts, data, a table, comments passed on
  instruction only   otherwise (the content came from the paper draft or files the AI saw, or from the AI)
  no prompt found    the AI output is not in the data (e.g. an AI Git commit)

The first draft is labeled from its words, like a final unit (scripts/labels.py), but with three outcomes:
  AI if its AI words >= 50%, else Human if Human >= Unclear, else Unclear (Template / Excluded when it has only those).
Words of an Overleaf or commit version take the 6-gram origin of match_provenance.py (earliest event); a message
version takes the message's own label (AI output -> AI, prompt -> Human, attached document -> Unclear, commit ->
its Git label).

Writes analysis/first_drafts.csv (one row per final sentence and threshold, with the chain). The transitions
(first-draft group x final sentence label) are written by sentence_labels.py, which also uses the first draft at
labels.DIRECTION_THRESHOLD to tell "AI, human-edited" from "Human, AI-edited".
"""
import csv
import difflib
import os
import re
import sys
from collections import Counter, OrderedDict, defaultdict
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import labels as lb  # noqa: E402
import levels  # noqa: E402
import match_provenance as mp  # noqa: E402
import readers  # noqa: E402
import retyped as rt  # noqa: E402
import settings  # noqa: E402

THRESHOLDS = OrderedDict([("T1", 0.8), ("T2", 0.5), ("T3", 0.5)])
MIN_WORDS = 4
SENT_SPLIT = re.compile(r"(?<!\be\.g)(?<!\bi\.e)(?<!\bvs)(?<!\bet al)(?<!\bFig)(?<!\bSec)(?<!\bEq)(?<=[.!?])\s+(?=[A-Z\\])"
                        r"|\n\s*\n|\\\\")
COMMENT = re.compile(r"(?m)(?<!\\)%.*$")
TEX = re.compile(r"\.tex$", re.I)
FD_GROUPS = ["AI", "Human", "Unclear", "Template", "Excluded"]
REWRITE = 0.3        # rewrite step: share of the AI sentence's 3-grams found in the person's earlier text
NOTES_REUSE = 0.1    # prompt_input: share of the AI first draft's 3-grams found in the person's typed words
NOTES_FACTS = 3      # ... or this many shared facts
RARE = 0.05          # a distinctive word is in fewer than this share of final sentences
DRAFT_CHARS = 8000   # a paste this long is a paper draft, not typed input
PROMPT_TURNS = 3     # prompt_input looks at the person's last this many messages before the AI output
PROMPT_MIN_WORDS = 5 # ... counting only messages of at least this many words
STOP = set("""a an the and or but if of to in on for with by from as at into onto over under than then that this these
those it its is are was were be been being has have had do does did not no can could may might will would should
we our us they their them he she his her you your i my me which who whom whose what when where how why also such
both each all any some more most other only same so very just via per while whereas there here e g i e et al""".split())


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if ts else ""


def grams3(w):
    return {tuple(w[i:i + 3]) for i in range(len(w) - 2)} or ({tuple(w)} if w else set())


def strip_comments(text):
    """Drop LaTeX comments and co-author comment macros (\\sz{...}, with balanced braces)."""
    text = COMMENT.sub("", text)
    if not settings.current().comment_macros:
        return text
    out, pos = [], 0
    for m in mp.comment_macro().finditer(text):
        if m.start() < pos:
            continue
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        out.append(text[pos:m.start()])
        pos = i
    return "".join(out) + text[pos:]


def split(text, tex=True):
    """Sentences of a text as word lists (LaTeX masked; in .tex text, comments and comment macros dropped: in a chat
    message a % is usually a percent sign, so nothing is dropped)."""
    out = []
    for part in SENT_SPLIT.split(strip_comments(text) if tex else text):
        w = [x for x, _, _ in mp.tokenize(part)]
        if len(w) >= 3:
            out.append(w)
    return out


class Versions:
    """Distinct sentences, each at its earliest time, with an inverted index on 3-grams and content words."""

    def __init__(self):
        self.key = {}        # tuple(words) -> id
        self.rows = []       # [words, time, source, kind, label, event]
        self.g3 = defaultdict(list)
        self.cw = defaultdict(list)

    def add(self, words, t, kind, label, event):
        k = tuple(words)
        i = self.key.get(k)
        if i is not None:
            if t < self.rows[i]["t"]:
                self.rows[i].update(t=t, kind=kind, label=label, event=event)
            return
        i = self.key[k] = len(self.rows)
        self.rows.append({"w": list(words), "t": t, "kind": kind, "label": label, "event": event,
                          "g3": grams3(words), "c": rt.content(words)})
        for g in self.rows[i]["g3"]:
            self.g3[g].append(i)
        for c in set(self.rows[i]["c"]):
            self.cw[c].append(i)


def build_versions(S):
    V = Versions()
    for p in readers.overleaf_projects(S.inp):
        after, base, added = readers.replay(p)
        tag = "" if S.mode == "root" else p["project_id"] + ":"
        t0 = 0.0 if S.v0_at_zero else p["first_ts"] / 1000
        for path, text in base.items():
            if TEX.search(path):
                for w in split(text):
                    V.add(w, t0, "overleaf", "template", f"template:{tag}{path}")
        seen_par = set()
        for up, files in zip(p["updates"], after):
            m = up["meta"]
            label = mp.overleaf_label(m.get("origin"), m.get("users"), 0, 1, p["user_names"])
            for path in up["diffs"]:
                if not TEX.search(path):
                    continue
                if path in files:
                    paras = files[path].split("\n\n")
                else:  # a file deleted before the export: only its inserted text is known
                    paras = ["".join(s.get("i", "") for s in up["diffs"][path])]
                for para in paras:
                    if para in seen_par:
                        continue
                    seen_par.add(para)
                    for w in split(para):
                        V.add(w, m["end_ts"] / 1000, "overleaf", label, f"overleaf:{tag}v{up['toV']}")
        for i, path, content in added:
            m = p["updates"][i]["meta"]
            label = mp.overleaf_label(m.get("origin"), m.get("users"), len(content), (m["end_ts"] - m["start_ts"]) / 1000,
                                      p["user_names"])
            for w in split(content):
                V.add(w, m["end_ts"] / 1000, "overleaf", label, f"overleaf:{tag}v{p['updates'][i]['toV']}")
    me = S.me_key
    for m in mp.load_jsonl("chat_messages.jsonl"):
        if not m["created_at"] or (not m.get("paper_related", True) and S.get("relevance_filter", True)):
            continue
        t = mp.to_ts(m["created_at"])
        ev = f"{m['source']}:{m['conversation_id']}:{m['message_id']}"
        if m["role"] == "user":
            for w in split(m["text"], tex=False):
                V.add(w, t, "prompt", f"human:{me}:chat-prompt", ev)
            for a in m["attachments"]:
                for w in split(a["content"] or "", tex=False):
                    V.add(w, t, "attachment", f"human:{me}:chat-attachment", ev)
        else:
            label = m.get("label") or ("ai:claude" if m["source"] == "claude.ai" else "ai:chatgpt")
            for w in split(m["text"], tex=False):
                V.add(w, t, "message", label, ev)
    return V


def similar(x, y, level):
    """Containment of x in y (3-grams), or the retyped rule for T3; returns a score or 0."""
    c3 = len(x["g3"] & y["g3"]) / len(x["g3"])
    if c3 >= THRESHOLDS[level]:
        return c3
    if level == "T3":
        xs, ys = set(x["c"]), set(y["c"])
        shared = len(xs & ys)
        if shared >= rt.MIN_SHARED and xs and shared / len(xs) >= rt.MIN_CONTAINMENT:
            order = difflib.SequenceMatcher(None, x["c"], y["c"], autojunk=False).ratio()
            if order >= rt.MIN_ORDER:
                return shared / len(xs) * 0.999  # ranks below an equal 3-gram containment
    return 0


def trace(V, start, level, rewrite=None):
    """Chain of (version id, score[, "rewrite"]) from the final sentence back to its first draft; rewrite(version id)
    gives the rewrite step from an AI output, or None."""
    x = {"w": start, "g3": grams3(start), "c": rt.content(start), "t": float("inf")}
    chain = []
    while True:
        cand = Counter()
        for g in x["g3"]:
            for i in V.g3.get(g, ()):
                cand[i] += 1
        if level == "T3":
            for c in set(x["c"]):
                for i in V.cw.get(c, ()):
                    cand[i] += 0
        best = None
        for i in cand:
            y = V.rows[i]
            if y["t"] >= x["t"] or any(i == c[0] for c in chain):
                continue
            if level != "T3" and cand[i] / len(x["g3"]) < THRESHOLDS[level]:
                continue
            s = similar(x, y, level)
            # equal score and time (two sentences of one message): the earlier sentence, so that the choice does
            # not depend on the order in which the candidates happen to be visited (a set's, random per run)
            if s and (best is None or (s, -y["t"], -i) > (best[1], -V.rows[best[0]]["t"], -best[0])):
                best = (i, s)
        if best is None:
            r = rewrite(chain[-1][0]) if rewrite and chain else None
            if r is None or any(i == r[0] for i, *_ in chain):
                return chain
            best = r
        chain.append(best)
        x = V.rows[best[0]]


def earlier_versions(V, words, before):
    """Ids of the versions older than `before` that are recognizably the same sentence as `words` (T3, each compared
    with the sentence itself, not step by step), oldest first."""
    x = {"w": words, "g3": grams3(words), "c": rt.content(words)}
    cand = set()
    for g in x["g3"]:
        cand.update(V.g3.get(g, ()))
    for c in set(x["c"]):
        cand.update(V.cw.get(c, ()))
    return sorted((i for i in cand if V.rows[i]["t"] < before and similar(x, V.rows[i], "T3")),
                  key=lambda i: (V.rows[i]["t"], i))


def kept_words(V, sentences, origin_cache, S):
    """Words that the 6-gram rule gives to an AI output although the sentence already had them (settings.METHOD
    "kept_words", approved 2026-12-16).

    The 6-gram rule (match_provenance.py) looks at the six-word sequences around a word in the final text only. When an
    AI output changes two words of a person's sentence that lie fewer than six words apart, every six-word sequence
    around the words in between is new with that output, so they go to the AI although the person wrote them and the
    AI left them alone. Here the six-word sequences that surrounded the word in earlier versions of its sentence
    count too, and, as in the 6-gram rule, the earliest origin wins:
      - an earlier version is a sentence of the data (Overleaf history, prompts, AI outputs: build_versions) that is
        recognizably the same as the final sentence (T3, compared with the final sentence itself) and older than the
        AI output the word is credited to;
      - it must hold the word in a run of labels.KEPT_RUN or more words that the final sentence still has, in the
        same order (difflib matching blocks);
      - the word's origin in that version is the earliest origin of the version's 6-grams that cover it (an origin
        later than the version itself is not one: a 6-gram that a deletion made is first "seen" when someone
        repeats it).
    The word takes the earliest of these origins if that is not an AI output: it is again the person's who typed it or
    put it in a prompt, a paste with no source, template or excluded text. If the earliest origin is an AI output
    too, nothing changes.

    sentences: [(words of the final sentence, {position: time of the AI output that word is credited to})].
    Returns, per sentence, {position: (time, label, meta, 6-gram, event of the version, the words of that 6-gram
    that lie in the run the final sentence still has)}. The 6-gram itself is text of the history or of a prompt and
    can hold words that are not in the paper, so shared results show only the latter (explain_edits.py)."""
    k, plans, wanted = mp_k(), [], set()
    for words, ai in sentences:
        plan = []
        if ai and len(words) >= MIN_WORDS:
            for i in earlier_versions(V, words, max(ai.values())):
                r, at = V.rows[i], {}
                for a, b, size in difflib.SequenceMatcher(None, r["w"], words, autojunk=False).get_matching_blocks():
                    if size >= lb.KEPT_RUN:  # position in the final sentence -> (position, run) in the version
                        at.update((b + d, (a + d, a, a + size)) for d in range(size))
                at = {p: q for p, q in at.items() if p in ai and r["t"] < ai[p]}
                if at:
                    plan.append((i, at))
                    for q, _, _ in at.values():
                        wanted.update(tuple(r["w"][a:a + k]) for a in range(max(0, q - k + 1), min(q, len(r["w"]) - k) + 1))
        plans.append(plan)
    origin = origin_cache(wanted)
    out = []
    for plan in plans:
        best = {}
        for i, at in plan:  # oldest version first; on equal times the first origin found stays
            r = V.rows[i]
            for p, (q, lo, hi) in sorted(at.items()):
                for a in range(max(0, q - k + 1), min(q, len(r["w"]) - k) + 1):
                    gram = tuple(r["w"][a:a + k])
                    o = origin.get(gram)
                    if o and o[0] <= r["t"] and (p not in best or o[0] < best[p][0]):
                        best[p] = (o[0], o[1], o[2], gram, r["event"], tuple(r["w"][max(a, lo):min(a + k, hi)]))
        out.append({p: o for p, o in best.items()
                    if lb.word_label({"cat": "ai" if o[1].startswith("ai:") else "human", "label": o[1]}, S)[0] != "AI"})
    return out


def word_origins(r, origin):
    """For each word of version r, the earliest (time, label, meta) among the 6-grams of r that cover it (origin:
    6-gram -> its first event), or None when none of them is known."""
    w, k = r["w"], mp_k()
    out = []
    for j in range(len(w)):
        c = [origin[tuple(w[a:a + k])] for a in range(max(0, j - k + 1), min(j, len(w) - k) + 1)
             if tuple(w[a:a + k]) in origin]
        out.append(min(c, key=lambda o: o[0]) if c else None)
    return out


class Prompts:
    """The person's messages before each AI output, in the same conversation (on the output's branch)."""

    def __init__(self, S):
        self.M, by_conv = {}, defaultdict(list)
        for m in mp.load_jsonl("chat_messages.jsonl"):
            if not m["created_at"] or (not m.get("paper_related", True) and S.get("relevance_filter", True)):
                continue
            ev = f"{m['source']}:{m['conversation_id']}:{m['message_id']}"
            self.M[ev] = m
            by_conv[(m["source"], m["conversation_id"])].append(ev)
        self.by_conv = {k: sorted(v, key=lambda e: (mp.to_ts(self.M[e]["created_at"]), self.M[e].get("index") or 0))
                        for k, v in by_conv.items()}
        self._ctx = {}

    def is_ai_output(self, ev):
        m = self.M.get(ev)
        return bool(m) and m["role"] == "assistant"

    def context(self, ev, last=None):
        """[(part text, is a paper draft)] the person sent before AI output ev, oldest first; with last=n only their
        last n messages that have PROMPT_MIN_WORDS words or more (shorter ones, such as "yes" or "continue", are
        kept but not counted)."""
        if (ev, last) in self._ctx:
            return self._ctx[(ev, last)]
        m = self.M[ev]
        key = (m["source"], m["conversation_id"])
        if m.get("parent_id"):
            prefix = f"{m['source']}:{m['conversation_id']}:"
            chain, c = [], self.M.get(prefix + m["parent_id"])
            while c:
                chain.append(c)
                c = self.M.get(prefix + c["parent_id"]) if c.get("parent_id") else None
            before = list(reversed(chain))
        else:
            evs = self.by_conv[key]
            before = [self.M[e] for e in evs[:evs.index(ev)]]
        before = [u for u in before if u["role"] == "user"]
        if last:
            n, k = 0, len(before)
            while k and n < last:
                k -= 1
                n += len(mp.tokenize(before[k]["text"] or "")) >= PROMPT_MIN_WORDS or bool(before[k]["attachments"])
            before = before[k:]
        out = []
        for u in before:
            if u["role"] != "user":
                continue
            t = u["text"] or ""
            out.append((t, len(t) >= DRAFT_CHARS or "\\documentclass" in t))
            out += [(a.get("content") or "", True) for a in u["attachments"]]
        self._ctx[(ev, last)] = out
        return out


def rewrite_step(V, P):
    """The rewrite step from AI output version i: (version id, score, "rewrite") or None."""
    def step(i):
        y = V.rows[i]
        if y["kind"] != "message" or not P.is_ai_output(y["event"]):
            return None
        best = None
        for text, _ in P.context(y["event"]):
            sents = split(text, tex=False)
            for j, z in enumerate(sents):
                for zz in (z, z + sents[j + 1]) if j + 1 < len(sents) else (z,):
                    gz = grams3(zz)
                    shared = len(y["g3"] & gz)
                    sc = shared / len(y["g3"])
                    if sc < REWRITE or shared / len(gz) < REWRITE:
                        continue
                    # a pair steps to its better sentence
                    w = z if len(zz) == len(z) else max((z, sents[j + 1]), key=lambda q: len(y["g3"] & grams3(q)))
                    vid = V.key.get(tuple(w))
                    if vid is None or V.rows[vid]["t"] >= y["t"]:
                        continue
                    if best is None or (sc, -V.rows[vid]["t"]) > (best[1], -V.rows[best[0]]["t"]):
                        best = (vid, round(sc, 4), "rewrite")
        return best
    return step


def prompt_input(draft, ev, P, origin, rare, S):
    """What the person gave the AI for an AI first draft (words) written by AI output ev: (kind, reuse, facts)."""
    if not ev or ev not in P.M:
        return "no prompt found", "", ""
    k = mp_k()
    typed = []
    for text, is_draft in P.context(ev, PROMPT_TURNS):
        if is_draft:
            continue
        ws = [w for w, _, _ in mp.tokenize(text)]
        pasted = [False] * len(ws)
        for a in range(len(ws) - k + 1):
            o = origin.get(tuple(ws[a:a + k]))
            if o and lb.word_label({"cat": "ai" if o[1].startswith("ai:") else "human", "label": o[1]}, S)[0] == "AI":
                pasted[a:a + k] = [True] * k
        typed += [w for w, p in zip(ws, pasted) if not p]
    g3 = grams3(draft)
    reuse = len(g3 & grams3(typed)) / len(g3) if g3 and typed else 0.0
    facts = {w for w in draft if (w.isdigit() or w in rare) and w not in STOP} & set(typed)
    kind = "notes or content" if len(facts) >= NOTES_FACTS or reuse >= NOTES_REUSE else "instruction only"
    return kind, round(reuse, 3), len(facts)


def fd_group(labels_, S):
    g = Counter(lb.word_label({"cat": "ai" if l.startswith("ai:") else "human", "label": l}, S)[0] for l in labels_)
    n = g["AI"] + g["Human"] + g["Unclear"]
    if not n:
        return "Template" if g["Template"] else "Excluded"
    if g["AI"] / n >= 0.5:
        return "AI"
    return "Human" if g["Human"] >= g["Unclear"] else "Unclear"


def main():
    S = settings.parse_args()
    A = S.analysis
    sents = list(csv.DictReader(open(os.path.join(A, "level_sentences.csv"))))
    words = defaultdict(list)
    for w in csv.DictReader(open(os.path.join(A, "level_words.csv"))):
        words[w["sentence"]].append(w)
    V = build_versions(S)
    P = Prompts(S)
    step = rewrite_step(V, P)

    traced = {}
    for level in THRESHOLDS:
        for s in sents:
            ws = [x for x, _, _ in mp.tokenize(" ".join(w["word"] for w in words[s["id"]]))]
            traced[(s["id"], level)] = (trace(V, ws, level, step if level == "T3" else None)
                                        if len(ws) >= MIN_WORDS else None)

    # label each first draft from its words: 6-gram origins for Overleaf / commit versions
    events = mp.build_events()
    cache = mp.make_origin_cache(events, mp_k())
    ends = {c[-1][0] for c in traced.values() if c}
    wanted = set()
    for i in ends:
        w = V.rows[i]["w"]
        wanted |= {tuple(w[j:j + mp_k()]) for j in range(len(w) - mp_k() + 1)}
    origin = cache(wanted)

    # the AI output that drafted each AI first draft, and the person's typed words before it
    raw_of = {settings.event_name(e): e for e in P.M}
    ai_ev = defaultdict(Counter)
    for s in sents:
        for w in words[s["id"]]:
            if w["ai_event"]:
                ai_ev[s["id"]][raw_of.get(w["ai_event"], w["ai_event"])] += 1

    def drafting_output(sid, chain):
        for i, *_ in reversed(chain or []):
            if V.rows[i]["kind"] == "message" and P.is_ai_output(V.rows[i]["event"]):
                return V.rows[i]["event"]
        return ai_ev[sid].most_common(1)[0][0] if ai_ev[sid] else ""

    drafter = {key: drafting_output(key[0], c) for key, c in traced.items()}
    need = set()
    for ev in set(drafter.values()):
        if ev in P.M:
            for text, is_draft in P.context(ev, PROMPT_TURNS):
                if not is_draft:
                    w = [x for x, _, _ in mp.tokenize(text)]
                    need |= {tuple(w[j:j + mp_k()]) for j in range(len(w) - mp_k() + 1)}
    origin_p = cache(need)
    finals = [[x for x, _, _ in mp.tokenize(s["text"])] for s in sents]
    # distinctive words are counted over the main text's sentences only, so a main-text sentence gets the same
    # answer whether or not the appendix is analysed; for an appendix sentence, a word the main text never uses is
    # distinctive too
    main = [f for f, s in zip(finals, sents) if s["block"] in levels.MAIN]
    df = Counter(w for f in main for w in set(f))
    rare = {w for w, c in df.items() if c < RARE * len(main)}
    rare_appendix = rare | {w for f in finals for w in f if w not in df}

    def version_group(i):
        r = V.rows[i]
        if r["kind"] != "overleaf" and not r["label"].startswith("git"):
            return fd_group([r["label"]], S), r["label"]
        labs = [o[1] if o else r["label"] for o in word_origins(r, origin)]
        return fd_group(labs, S), Counter(labs).most_common(1)[0][0]

    rows = []
    for s in sents:
        for level in THRESHOLDS:
            chain = traced[(s["id"], level)]
            if chain:
                first, steps = V.rows[chain[-1][0]], chain
                fg, flabel = version_group(chain[-1][0])
            else:
                # too short to trace, or nothing earlier qualifies: the sentence's own word labels
                first, steps, flabel = None, [], "untraced"
                fg = fd_group([w_label_to_prov(w, S) for w in words[s["id"]]], S)
            ev = drafter[(s["id"], level)]
            if fg == "AI":
                draft = first["w"] if first else finals[sents.index(s)]
                kind, reuse, facts = prompt_input(draft, ev, P, origin_p,
                                                  rare if s["block"] in levels.MAIN else rare_appendix, S)
            else:
                kind, reuse, facts = "", "", ""
            rows.append(OrderedDict(
                sentence=s["id"], block=s["block"], section=s["section"], words=s["words"], counted=s["counted"],
                threshold=level, first_draft_group=fg,
                first_draft_label=flabel, first_draft_event=settings.event_name(first["event"]) if first else "",
                first_draft_time=iso(first["t"]) if first else "", first_draft_kind=first["kind"] if first else "",
                steps=len(steps),
                chain=" <- ".join(f"{settings.event_name(V.rows[c[0]]['event'])}@{c[1]:.2f}"
                                  + (" (rewrite)" if len(c) > 2 else "") for c in steps),
                rewrite=int(any(len(c) > 2 for c in steps)),
                ai_output=settings.event_name(ev) if ev else "",
                prompt_input=kind, prompt_reuse=reuse, prompt_facts=facts,
                # with "redact" (shared results) the first draft is not quoted: it is chat or Overleaf-history text
                first_draft_text=(" ".join(first["w"]) if first and not S.get("redact")
                                  else f"[{first['kind']} text, not shared]" if first else ""),
                final_text=s["text"]))
    with open(os.path.join(A, "first_drafts.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    for level in THRESHOLDS:
        sel = [r for r in rows if r["threshold"] == level and r["block"] == "Body"]
        n = sum(int(r["counted"]) for r in sel) or 1
        fd = Counter()
        for r in sel:
            fd[r["first_draft_group"]] += int(r["counted"])
        print(level, "Body first drafts:", {g: round(v / n, 3) for g, v in fd.most_common()})
        pi = Counter()
        for r in sel:
            if r["prompt_input"]:
                pi[r["prompt_input"]] += int(r["counted"])
        print(level, "  AI-drafted, prompt input:", {k: round(v / n, 3) for k, v in pi.most_common()},
              " rewrite steps:", sum(int(r["rewrite"]) for r in sel))


def mp_k():
    return 6


def w_label_to_prov(w, S):
    """A level_words.csv row back to a provenance-like label for fd_group (AI / human / unclear / template)."""
    g = w["group"]
    return {"AI": "ai:x", "Human": f"human:{S.me_key}:typed", "Unclear": f"human:{S.me_key}:pasted",
            "Template": "template"}.get(g, (S.excluded or ["github-sync"])[0])


if __name__ == "__main__":
    main()
