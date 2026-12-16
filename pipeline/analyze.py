"""Run the whole analysis on a contributor's own machine and build the folder they share.

    python3 -I pipeline/analyze.py mydata [--work aiw_work] [--verbose]
    python3 -I pipeline/analyze.py mydata --leave-out FILE...    build the results again without these files
                                                                 ("text": every file with sentences of the paper;
                                                                 no name: all files again)
    python3 -I pipeline/analyze.py mydata --results-only         build the results again as they are chosen now
                                                                 (after a consent answer changed in about.json)

Reads mydata/ (the collected bundle; it leaves the machine only if the contributor chooses to share the raw
data), works in aiw_work/ (default: next to mydata), and writes aiw_work/results/ and aiw_work/results.zip: the
result the contributor may send. Runs, in order: the bundle
check, parse, provenance, sentences, word breakdown, levels, first drafts, relevance, the colored PDF of the paper
(label_pdf.py: a zip for Overleaf, and the PDF if LaTeX runs here), and make_results (with
conversation titles redacted and a leak check). Standard library only; Python >= 3.9.

--leave-out records the contributor's choice of files in aiw_work/settings.json (it holds for later runs too, until
another --leave-out changes it). With --leave-out or --results-only, when the analysis is already there and mydata/
has not changed since, only the last step runs (seconds); otherwise the whole analysis runs.

Prints one line per step and, at the end, the result in a few lines (aiw_work/REVIEW.txt: numbers and names only,
for the collecting agent to relay). What the steps print goes to aiw_work/analyze.log (--verbose: to the screen
as well); if a step fails, the end of its output is shown.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STEPS = [("parse_raw.py", "Reading the Overleaf history, the chats and the sessions"),
         ("match_provenance.py", "Tracing every word of the paper to where it first appeared"),
         ("explain_edits.py", "Comparing each sentence with the AI text it came from"),
         ("word_breakdown.py", "Counting words by who wrote them"),
         ("levels.py", "Labeling every word"),
         ("first_draft.py", "Finding the first draft of every sentence"),
         ("sentence_labels.py", "Labeling every sentence"),
         ("check_relevance.py", "Checking which conversations are about the paper"),
         ("label_pdf.py", "Compiling the paper with its labels highlighted"),
         ("make_results.py", "Building the results folder and checking it for leaks")]


def about_key(mydata):
    """A fingerprint of about.json without the consent answers and the author's feedback on labels: what the
    analysis depends on. Those two can change at the end (the raw data question, a label the author disagrees
    with) without the analysis having to run again."""
    try:
        about = json.load(open(os.path.join(mydata, "about.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    if isinstance(about, dict):
        about.pop("consent", None)
        about.pop("label_feedback", None)
    return hashlib.sha256(json.dumps(about, sort_keys=True).encode("utf-8")).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mydata")
    ap.add_argument("--work")
    ap.add_argument("--verbose", action="store_true", help="also print what each step prints")
    ap.add_argument("--leave-out", nargs="*", metavar="FILE",
                    help="result files the contributor chose not to send (`text`: every file that holds sentences "
                         "of the paper; no name: send all files again)")
    ap.add_argument("--results-only", action="store_true",
                    help="build only the results folder again, keeping the files chosen (after a consent answer "
                         "or the feedback on labels changed in about.json); runs everything if the data changed")
    a = ap.parse_args()
    if a.leave_out is not None:  # a wrong file name stops here, before anything is recorded or run
        sys.path.insert(0, HERE)
        import make_results
        make_results.files_not_to_send({"leave_out_files": a.leave_out})
    mydata = os.path.abspath(a.mydata)
    if not os.path.exists(os.path.join(mydata, "about.json")):
        raise SystemExit(f"{mydata}: no about.json")
    work = os.path.abspath(a.work or os.path.join(os.path.dirname(mydata), "aiw_work"))
    bundle = os.path.join(work, "bundle")
    os.makedirs(bundle, exist_ok=True)
    link = os.path.join(bundle, "mydata")
    if os.path.islink(link):
        os.remove(link)
    elif os.path.isdir(link):
        shutil.rmtree(link)  # a copy from an earlier run: copy again, mydata/ may have changed
    try:
        os.symlink(mydata, link, target_is_directory=True)
    except OSError:  # e.g. Windows without symlink rights
        shutil.copytree(mydata, link)
    for d in ("parsed", "analysis"):
        os.makedirs(os.path.join(work, d), exist_ok=True)
    settings_path = os.path.join(work, "settings.json")
    s = json.load(open(settings_path)) if os.path.exists(settings_path) else {}
    s["redact"] = True  # shared results never hold conversation titles
    if a.leave_out is not None:
        s["leave_out_files"] = a.leave_out  # the contributor's choice of files; it holds until it is changed
    json.dump(s, open(settings_path, "w"), indent=1)
    review = os.path.join(work, "REVIEW.txt")
    if os.path.exists(review):
        os.remove(review)  # never relay the result of an earlier run

    py = [sys.executable, "-X", "utf8", "-I"]  # UTF-8 files on every platform (Windows defaults to cp1252)
    log_path = os.path.join(work, "analyze.log")
    # Only the choice of what to send changed (files, or a consent answer given at the end): when the last run
    # finished and the data is as it was, the analysis stands and only the results folder is built again.
    done, analysed = os.path.join(work, "results", "MANIFEST.txt"), os.path.join(work, "analysed.json")
    key = about_key(mydata)
    same_about = os.path.exists(analysed) and key and json.load(open(analysed)).get("about") == key
    quick = a.leave_out is not None or a.results_only
    if quick and same_about and os.path.exists(done) and os.path.getmtime(done) >= max(
            (os.path.getmtime(os.path.join(r, f)) for r, _, fs in os.walk(mydata) for f in fs
             if not (r == mydata and f in ("about.json", "CHECK_REPORT.txt"))), default=0):
        with open(log_path, "a", encoding="utf-8") as log:
            print("Building the results folder again, with the files the user chose (the analysis is unchanged) ...",
                  end=" ", flush=True)
            r = subprocess.run(py + [os.path.join(HERE, "make_results.py"), "--data", work], stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
            log.write(f"== make_results.py, files chosen again (exit {r.returncode})\n{r.stdout}\n")
        if r.returncode and not os.path.exists(review):
            print("FAILED")
            raise SystemExit("\n".join(r.stdout.splitlines()[-6:]))
        print("ok" if not r.returncode else "the leak check FAILED")
        print()
        print(open(review, encoding="utf-8").read())
        sys.exit(1 if r.returncode else 0)
    log = open(log_path, "w", encoding="utf-8")
    total = len(STEPS) + 1
    print(f"Analysing {mydata} on this computer; nothing is sent. Details: {log_path}")

    def run(i, what, cmd):
        """One step: a progress line, its output to the log; returns (exit code, output)."""
        print(f"[{i:2d}/{total}] {what} ...", end=" ", flush=True)
        t = time.time()
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                           errors="replace")
        log.write(f"== {os.path.basename(cmd[len(py)])} ({time.time() - t:.0f} s, exit {r.returncode})\n{r.stdout}\n")
        log.flush()
        if a.verbose:
            print("\n" + r.stdout, end="")
        return r.returncode, r.stdout, time.time() - t

    checker = next(p for p in (os.path.join(HERE, "bundle.py"), os.path.join(HERE, "kit_reference", "bundle.py"))
                   if os.path.exists(p))
    def part(text, title):
        """The entries of one part of a check report (counts and names only), without "none"."""
        lines = text.splitlines()
        start = next((i for i, l in enumerate(lines) if l.startswith(title)), None)
        if start is None:
            return []
        end = next((i for i in range(start + 1, len(lines)) if not lines[i].strip()), len(lines))
        return [l.strip() for l in lines[start + 1:end] if l.strip() and l.strip() != "- none"]

    last = os.path.join(mydata, "CHECK_REPORT.txt")  # the report of an earlier `bundle.py check`, if any
    seen = set(part(open(last, encoding="utf-8", errors="replace").read(), "NOTES")) if os.path.exists(last) else set()
    code, out, secs = run(1, "Checking the collected files", py + [checker, "check", mydata])
    report = os.path.join(work, "CHECK_REPORT.txt")
    open(report, "w", encoding="utf-8").write(out)
    if code:
        print("problems found")
        found = part(out, "PROBLEMS") or out.splitlines()[-15:]  # no report: the check itself stopped; show why
        raise SystemExit("\n".join(found) + f"\n\nThe check of mydata/ found the problems above (full report: "
                         f"{report}). Fix them (INSTRUCTIONS.md section 10), then run again.")
    notes = part(out, "NOTES")
    new = [l for l in notes if l not in seen]  # notes of the last check are not repeated
    old = len(notes) - len(new)
    print(f"ok ({secs:.0f} s)" + (
        f"; {len(new)} note{'s' * (len(new) != 1)} to read (INSTRUCTIONS.md section 10)"
        + (f", and {old} you saw in the last check" if old else "") + ":" if new else
        f"; its {old} note{'s' * (old != 1)} are the ones of your last check ({report})" if old else ""))
    for l in new:
        print("      " + l)
    for i, (step, what) in enumerate(STEPS, 2):
        code, out, secs = run(i, what, py + [os.path.join(HERE, step), "--data", work])
        if code and step == "make_results.py" and os.path.exists(review):
            print("the leak check FAILED")  # results.zip was not written; REVIEW.txt says what to do
            break
        if code:
            print("FAILED")
            tail = "\n".join(out.splitlines()[-25:])
            raise SystemExit(f"{tail}\n\n{step} failed (exit {code}); nothing to upload yet. Full output: {log_path}")
        note = ""
        if step == "label_pdf.py":
            try:
                st = json.load(open(os.path.join(work, "analysis", "label_pdf_status.json"),
                                    encoding="utf-8")).get("sentence", {})
            except (OSError, ValueError):
                st = {}
            n = st.get("latex_errors", 0)
            if not st.get("pdf"):
                note = "; no PDF here (" + {"not installed": "no LaTeX on this computer",
                                            "timeout": "LaTeX did not finish and was stopped"}.get(
                    st.get("latex"), "the paper did not compile with this computer's LaTeX") + ")"
            elif n:
                note = f"; the PDF has {n} LaTeX error{'s' * (n != 1)} and may show wrongly"
            if note and st.get("zip"):
                note += (": the zip next to it compiles on Overleaf, so don't install or repair anything "
                         "(the result below says where it is)")
        print(f"ok ({secs:.0f} s){note}")
    log.close()
    json.dump({"about": key}, open(analysed, "w"))  # what this analysis was made from (see --leave-out)
    print()
    print(open(review, encoding="utf-8").read() if os.path.exists(review) else "No result was written.")
    if code:
        sys.exit(1)


if __name__ == "__main__":
    main()
