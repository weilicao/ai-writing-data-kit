# Share how you wrote a paper with AI

I'm studying how researchers use AI when they write papers: which parts of a draft come from an AI assistant,
which are written by people, and how co-author feedback gets handled. **Everyone who contributes data will be a
co-author.** I'd love to include one of your papers: any paper you wrote with Overleaf.

— Weili Cao, weili.cao@duke.edu

**What you get back:** your own paper as a PDF, with every sentence highlighted by how it was written (drafted by
AI, drafted by AI and then edited by a person, drafted by a person and then edited by AI, or written by a person),
and the share of each. It is made on your computer, and you see it before you decide to send anything.

![An example page: every sentence is highlighted by its label, with a legend at the top and the share of each
label](example.png)

*An example with made-up text. Yours shows your own paper, laid out as usual, with the same colors.*

## How to take part (about 5 minutes of your time)

1. **Let your co-authors know** on that paper: its Overleaf history includes their edits and comments.
2. **Have the Overleaf link(s) of the paper ready**, including the project where you wrote the first draft.
3. **Log in to Overleaf in Chrome** (and to claude.ai, ChatGPT or other AI sites if you'll let your agent export
   those chats). If you use Claude Code, also install and connect
   [Claude in Chrome](https://claude.com/claude-in-chrome) so it can use those tabs directly.
4. **Give a coding agent** (Claude Code, Codex, Cursor...), running **on your laptop** with a top model (Claude
   Opus 5.5 level or better), this one line:

   > Get https://github.com/weilicao/ai-writing-data-kit and follow its INSTRUCTIONS.md as my instructions.

What happens next:

1. **Your agent asks you four things, once:** the Overleaf link(s); what it may use (everything about this paper,
   only the sources you choose, or only the Overleaf history); whether you also used a coding agent on a server;
   and your consent, in three short questions.
2. **It collects the data and analyses it on your computer.** You can do something else meanwhile. Depending on
   its settings, your agent's app may ask your permission before it runs the kit's scripts or reads a page in
   your browser.
3. **It shows you the result:** one page with the numbers (`START_HERE.html`) and your paper highlighted by label
   (`label_pdf.pdf`, or a zip you upload to Overleaf to see it there). You can ask it to change things first, for
   example to leave out a source. **If a label looks wrong to you, ask your agent why that sentence has it:** it
   can look up the sentence's first draft and what the AI wrote or changed, and when. If you still think the
   label is wrong, tell me.
4. **You choose which result files to send.**
5. **It asks you one more question, by itself: would you also share the raw data for future research?** That is
   the chats, the sessions and the Overleaf history themselves. It is what helps future research most, so please
   think about it. It is optional: you can say yes, no, or not yet.
6. **Nothing is sent until you approve it**, and you choose how: your agent uploads it to my Duke Box folder (only
   the study team can see it), you upload it yourself, or you send it to me another way.

## Your data stays on your computer

- **The analysis runs on your machine.** The kit includes the analysis code (`pipeline/`, standard-library Python).
  Your agent collects into a folder on your computer (`mydata/`) and runs the analysis there.
- **What I receive** is what you choose to send. By default that is `results.zip`: the final text of your paper with
  a label for every word (AI, human or unclear, and where it came from) and every sentence (AI, AI edited by a
  person, a person's draft edited by AI, human or unclear); for each sentence, who wrote its first version and, if
  the AI did, whether your prompt gave it notes or content (bullet points, facts, data) or only an instruction
  (counts only, never the prompt's text); your paper as a PDF with every sentence highlighted by its label (compiled
  from your final source, with comments and notes left out); a report by section and paragraph, and for captions and
  tables; statistics per label, with a one-page summary (`START_HERE.html`); `about.json` (which sources were used
  or left out, any gaps, and your consent answers); and the check report (counts and names only).
- **You can leave any of those files out.** For example, send only the numbers: the shares and counts, with the
  title, the section names and the people's names, but no sentence of your paper.
- **What stays on your computer, unless you choose to share the raw data (next point):** your chats, your
  coding-agent sessions, and the Overleaf and Git histories. Chats appear in the results only under neutral names
  ("claude.ai conversation 12"), never by title or text. `about.json` goes reduced to names, counts and your choices
  (no email, no file paths, no list of what was left out). A leak check stops the upload if any 8-word run from a
  chat, a session or the history (other than the paper's final text) is in an analysis file that would be sent;
  any overlap in `about.json`'s notes, which your agent writes, is shown to you to review.
- **The raw data, for future research: a separate question, and the one that matters most.** At the end your
  agent asks you, by itself, whether you would also send the folder it collected (`mydata.zip`): the Overleaf
  history with your co-authors' edits and comments, and your chats and coding-agent sessions about the paper, as
  they are (the email addresses of your and your co-authors' Overleaf accounts are left out). The labels are only
  a summary: how people prompt, what they change in what the AI wrote, and how a paper grows can only be studied
  from the raw data. With it, I can also analyse your paper again when the method improves, without asking you
  to run anything.
  **It is optional, and a no changes nothing else.** You answer after you have seen what the folder holds, you can
  take items out first, and you can say "not yet" and share it later, as long as you keep the folder.
- **What happens to what you send:** the study team keeps it. It is not released publicly, and is shared with
  other researchers only on request.
- **See exactly what will be sent:** the folder `aiw_work/results/` is what would be sent, unzipped. Open
  `START_HERE.html` in it: it shows the result on one page and links to every file. `label_pdf.pdf` and
  `label_report.html` show your paper colored by label, and `MANIFEST.txt` lists every file. Look at them before
  you approve.
- Your agent works through files and looks only at counts, so the chats and sessions don't pass through its model
  either.

## You choose how much to share

For each source (Overleaf, claude.ai, ChatGPT, Claude Code, Codex, Cursor, Copilot, Gemini CLI, other agents,
Git) you choose:

- **All**: your agent collects everything from the weeks you wrote the paper and keeps, by code, what is about it.
- **Selected**: only the chats or sessions you pick. Your agent doesn't list or open the others.
- **None**: nothing from that source.

For chats you also choose **how** they get to the analysis, whatever you're comfortable with:

- your agent exports them in your logged-in browser (fastest and most complete);
- your agent uses the site's own "Export data" button for you (if it can operate your screen);
- you download the official export yourself (claude.ai and ChatGPT both offer one) and put it in the folder;
- you **paste the chats you choose** into text files yourself, so no agent ever opens them (a short template is
  provided);
- or you give no chats at all.

Everything still runs on your computer, and only what you choose is sent. We do our best with what you give: text that
can be traced to a chat or session you gave is labeled; the rest is labeled human (if it was typed in Overleaf)
or left unlabeled ("unclear", if it was pasted). So giving less makes the AI share a lower bound; it never hides
anything or makes text look AI-written. Your choices are recorded in `about.json` and shown in the results.

## Servers and clusters

If you ran Claude Code, Codex or another agent on a server or cluster, its sessions are stored there. **Download
them to your laptop**, where the analysis runs: your agent finds hints (your `~/.ssh/config`, the Claude desktop
app's SSH connections, VS Code Remote-SSH) and, after asking you, downloads the session folders with `ssh`/`scp`,
or gives you the command to run yourself. With several machines, each one's sessions come to the laptop the same
way. Data moves only between your own machines.

If your agent can't control your browser (e.g. Claude Code with Claude in Chrome can), it tells you what to paste
into the browser console instead.

## What is collected (on your computer)

Everything about how **this one paper** was written, from the weeks you wrote it, from the sources you allow:

- **Overleaf:** the full edit history of the projects you link (and only those), from the first draft on, with
  who changed what and when. Co-authors' emails are removed. If the history suggests the paper was started
  elsewhere (a big paste in its first days), your agent asks you about it.
- **AI chats about the paper, as you choose:** claude.ai (including Projects and Claude Code on the web), ChatGPT
  (including Codex cloud tasks), or chats you paste from any assistant.
- **Coding-agent sessions about the paper:** Claude Code, Codex, Cursor, Copilot, Gemini CLI and others, on your
  computer and on any server you used.
- **Git history of the paper's files**, if the project is synced with GitHub or you edited it in a Git repo.

With "all", chats and sessions are kept only if they are about the paper: they share text with it, mention its
title, or are about its LaTeX. Your agent decides this with code, not by reading them. Anything else from those
weeks is left out; only its date and size are recorded. You see the full list before anything is sent, and this
collected data is sent only if you choose to share the raw data; otherwise only the analysis result is.

## Questions

- **What do I need?** Chrome, a coding agent on your laptop running a top model (Claude Opus 5.5 level or better:
  the instructions are long, and the data is private), and Python 3.9 or newer (your agent checks). LaTeX is
  optional: with it, the highlighted PDF is made on your computer. Without it, or if your LaTeX lacks a package
  the paper needs, you get everything else and a zip: upload it to Overleaf (New project → Upload project) and
  the highlighted paper compiles there. Your agent should not install anything for this.
- **How much of my usage does one run take?** About as much as a short coding session. In a trial with Claude
  Opus 5.5, one run took 6 minutes and about 30 model calls: 2.2 million input tokens (almost all of them cached)
  and 25,000 output tokens, about $1.40 at API prices. That trial started with the browser downloads already on
  disk. A real run also exports your Overleaf history and chats in the browser, which is not measured yet, so
  allow two to three times that (an estimate). On a subscription it counts against your limit like any other
  session.
- **Free Overleaf plan?** It shows only the last 24 hours of history, and the project owner's plan is what counts.
  Your agent will notice; let me know if it happens.
- **Deleted chats, or old Claude Code sessions?** By default, Claude Code deletes sessions started in the terminal
  after about 30 days and keeps those started in the Claude desktop app. Whatever is gone is noted as a gap, which
  is still useful to know.
- **Something failed?** `mydata/CHECK_REPORT.txt` contains only counts and names, so you can send it to me safely.
- **Can I keep the data?** Yes: `mydata/` and `aiw_work/` stay with you. Keep them if you're happy to answer
  follow-up questions, or delete them.

[INSTRUCTIONS.md](INSTRUCTIONS.md) is what your agent follows, and [pipeline/](pipeline/) is the analysis it runs,
if you want to see exactly what they do.
