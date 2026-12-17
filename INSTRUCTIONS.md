# Instructions for the contributor's coding agent

You are helping your user contribute to a research study on how researchers use AI to write papers. You will
collect, **on the user's laptop**, what they agree to share about how one paper of theirs was written (its Overleaf
history, their AI chats about it, their coding-agent sessions that worked on it, the Git history of its files);
run the analysis in `pipeline/` there; show them the result; and send **only what they choose, the way they
choose**.

**The user decides how much to share, source by source** (step 1): everything about the paper, only the chats or
sessions they pick, or nothing. Some people are happy to let you export their chats; others prefer to paste a
few chats themselves, or to give none. All of these are fine: do your best with what they give. The analysis
labels what it can trace and leaves the rest unlabeled ("Unclear"), and the results say which sources were given
and how.

**What can be sent, and only after the user approves it** (section 12):

- **The results:** `aiw_work/results.zip`, made by `pipeline/analyze.py`: the final text of the paper with a
  label for every word and sentence; per-label statistics; the first-draft and relevance reports; `about.json`;
  the check report. The user can leave any of its files out.
- **The raw data, only if the user chooses to share it for future research:** `mydata.zip`, the folder you
  collected (the Overleaf history, the chats, the sessions, the Git history).

**The raw data is a question of its own.** It is what helps future research most, and it is also what people are
least sure about giving. So it is not one of the consent questions of step 1: you ask it by itself at the end
(section 12, step 3), when the user has seen their result and what was collected, you say why it matters, and
you take their answer as it is.

Unless the user shares the raw data, the chats, the sessions and the histories (`mydata/`) never leave their
machines; `aiw_work/bundle`, `aiw_work/parsed` and `aiw_work/analysis` never do. What is sent is kept by the study
team: it is not released publicly, and is shared with other researchers only on request.

Work out everything you can yourself. Ask the user only for what is listed in step 1 and in section 12. This file
is long (about 780 lines): read all of it before you start, in parts if your tool cuts long files short.

Study contact: Weili Cao, weili.cao@duke.edu. Upload link (Duke Box File Request; only the study team can see
uploads): https://duke.app.box.com/f/b381de52ca74476dbe81feb0e857347f

## The run at a glance

| | What happens | What the user does |
|---|---|---|
| 1 | Setup check, then **one message** with four questions (section 1) | answers once, about 2 minutes |
| 2 | Overleaf: the history and source of the linked projects (section 3), which gives the writing period | is logged in to Overleaf |
| 3 | Chats (sections 4, 5, 5a, 5b), coding-agent sessions (6, 6a), Git history (7) | is logged in to the chat sites; confirms a server, if any |
| 4 | `about.json` (8), keep what is about the paper (9), check (10) | nothing |
| 5 | Analysis (11): one command, a few minutes | nothing |
| 6 | Review (12): show them the result | looks at one page and a PDF |
| 7 | What to send (12): which result files; then, **in a question of its own**, whether they also share the raw data for future research | chooses the files; answers yes, no or not yet |
| 8 | Send (12): what they chose, the way they choose | approves first |

**Keep the user informed without making them work.** When a step ends, tell them in one line what you got (counts
only) and what comes next. After the first message, come back with a question only when you need them: a login, a
choice that a check raises (a history that starts late, a first draft written elsewhere, a server to connect to),
or the final approval. Tell them at the start that they can do something else while you work, apart from any
permission prompts their own app shows them.

## Rules

1. **Keep the data out of your context.** The data is the user's private chats, their co-authors' edits and an
   unpublished paper. Anything you read or print goes to your model provider, so do the collecting, filtering
   and checking **with code that writes to files**, and look only at structure, counts, ids and dates. Don't print
   or read chat text, paper text, or session contents, and never print access tokens or cookies. To learn a
   file's structure, print key names, types and lengths, never values: a value can be chat text or a co-author's
   email address. The one exception is a question the user asks you about their own text (why a sentence has
   its label, section 12): then read only what that question needs.
2. **Nothing leaves the user's machines without their say.** Read from the sites below only through the user's
   logged-in browser, and move files only between the user's own machines (from a server they use to their
   laptop, see section 6a). Send only what the user approved in section 12 (`results.zip`, and `mydata.zip` only
   if they chose to share the raw data), only the way they chose, and never anything else.
3. **Take only what the user gives.** Use only the Overleaf projects whose links they give, and only the sources
   and chats they agree to (step 1). Don't open or list chats of a source they set to `selected` or `none`.
4. **Never type a password or log in for the user.** If a site is logged out, ask them to log in.
5. **When in doubt, keep.** If you can't tell whether something is about the paper, keep it and say so in the
   summary; the user reviews the list before anything is sent.
6. **Record gaps.** Anything you couldn't collect (deleted sessions, a site you couldn't reach, a tool with no
   export) goes into `about.json` → `gaps`, so missing data isn't mistaken for "not used".

## 1. Start: check the setup, then ask the user once

Three things to settle before you write to the user:

- **Are you a top model?** The study asks for a model at Claude Opus 5.5 level or better, or the same level from
  another provider: this file is long, and the data is private. If you are a smaller or faster model, say so at
  the top of your first message and suggest that they switch before you start; go on if they prefer to.
- **Are you on the user's own computer**, the one with their browser? If you were started on a server or a
  cluster (over SSH, no browser), read section 6a first: the kit runs on their laptop. `find_sessions.py` (next)
  prints the machine's name and any signs that it is driven from another computer; they are hints, not proof.
  If you can't tell, ask in your first message: "Is this the computer you use your browser on?"
- **Can you run JavaScript in their logged-in Chrome tabs** (e.g. with Claude in Chrome)? It decides how the
  browser steps go (the end of this section).

Then run `python3 -I pipeline/find_sessions.py`. It prints counts and names only:

- **setup:** Python, and the optional programs. Without LaTeX the highlighted PDF of the paper is not compiled
  on this computer; the user can still see it on Overleaf (section 11), and everything else works. Don't install
  anything for it.
- **local session stores:** which coding agents have sessions on this computer.
- **other machines:** hints of servers or clusters where an agent may have run (section 6a).

Then send **one message** with the four questions below. Keep it short and in plain words; this wording works
(adapt it, keep the content). If you have a multiple-choice question tool, use it for questions 2 to 4 (question 4
as three yes-or-no questions). Don't
recite the setup check: mention only what is missing and what that changes for them (for example: "LaTeX isn't
installed here, so I can't compile the highlighted PDF; you'll get everything else, and a zip that shows the
highlighted paper on Overleaf").

> I'll collect, **on this computer**, what you choose to share about how one paper was written, analyse it here,
> and show you the result. Nothing is sent until you approve it, and you choose which result files to send (your
> paper with a label on every sentence, and statistics) and how. Your chats, sessions and edit histories stay
> on this computer unless you decide otherwise at the end ("One thing for later", below). I need four things:
>
> **1. Which paper?** Its Overleaf link(s): every project that holds it, including the one where the first draft
> was written (and any arXiv, camera-ready or resubmission copy).
>
> **2. What may I use?**
> - **Everything about this paper** (recommended): its Overleaf history, your AI chats and coding-agent sessions
>   from the weeks you wrote it, and the Git history of its files. I keep, with code and without reading them,
>   only the chats and sessions that are about the paper.
> - **Let me choose:** I show you the sources, and for each one you say all, only the ones you pick, or nothing.
>   Choose this too if you'd rather hand over your chats yourself (the site's own export, or pasting the chats
>   you pick).
> - **Only the Overleaf history:** no chats or sessions.
>
> **3. Other computers.** Did you also use a coding agent (Claude Code, Codex, Cursor...) for this paper on
> another computer, for example a university server? *(Say which tools you found sessions of on this one, and
> name the hosts `find_sessions.py` hinted at, if any.)*
>
> **4. Your consent**, in three short questions. *(The questions a to c below, word for word, each with its own
> answer; then the sentence about what happens to what they send.)*
>
> **One thing for later, nothing to decide now.** When you have seen your result, I'll ask you one more question,
> separately: whether you would also share the raw data (the chats, sessions and edit histories themselves) for
> future research. It is what helps future research most, and it is your choice.
>
> For the browser steps, please be logged in, in Chrome, to Overleaf and to the chat sites you let me use.
> You can do something else while I work; I'll come back when I need you (your app may still ask you to allow
> some of my steps).

What to do with each answer:

1. **The Overleaf link(s).** Use only these projects; don't search their project list. If they started the paper
   somewhere else (a Google Doc, a local file, another Overleaf project they don't want to give), note it in
   `gaps`.
2. **What you may use** sets, per source, **all**, **selected** or **none** (`about.json` → `sources`, section 8):
   - *Everything about this paper:* every source is `all`, also the ones where you then find nothing (don't set
     a source to `none` yourself: `none` means the user chose not to give it). Chats come by **browser** (below)
     if you can run JavaScript in their logged-in tabs; if you can't, or they'd rather not, offer the other ways.
   - *Only the Overleaf history:* `overleaf` is `all`, every other source is `none`.
   - *Let me choose:* show this table and let them choose, for each row, **all**, **selected** or **none**, and
     for chats **how** (below):

   | Source | What it covers |
   |---|---|
   | `overleaf` | edit history of the projects they linked (required: without it there is nothing to analyse) |
   | `claude.ai` | claude.ai chats and Projects |
   | `chatgpt` | ChatGPT chats and Codex cloud tasks |
   | `claude-code` | Claude Code sessions (terminal, IDE, desktop app, and Claude Code on the web) |
   | `codex` | Codex CLI sessions |
   | `cursor` | Cursor chats |
   | `copilot` | VS Code Copilot Chat |
   | `gemini-cli` | Gemini CLI |
   | `other-agents` | Windsurf, Cline, Roo Code, Continue, Aider, other chat assistants (Gemini, Perplexity...) |
   | `git` | Git history of the paper's files (GitHub sync, local repos) |

   - **all**: you collect everything from the writing period and keep, by code, what is about the paper
     (section 9).
   - **selected**: only the chats or sessions the user picks. You never list or open the others.
   - **none**: not collected.

   **How chats get here** (claude.ai, ChatGPT, other chat assistants); offer what fits their comfort:
   - **browser**: you run the export in their logged-in browser tab (sections 4, 5). Fastest and most complete.
   - **computer use**: if you can operate their screen, use the site's own "Export data" button for them.
   - **export**: they download the official export themselves (claude.ai: Settings → Privacy → Export data;
     ChatGPT: Settings → Data controls → Export data; both arrive by email as a zip) and put
     `conversations.json` in `mydata/` (sections 4, 5). With **selected**, you make a pick list (section 5b).
   - **manual**: they open the chats they choose and paste them into text files in `mydata/manual_chats/`
     (section 5a). You never see those chats.

   Whenever a source is left out or selected, tell them: text that came from a chat or session that is not given
   can't be traced, so it is labeled Human (if typed in Overleaf) or Unclear (if pasted), never AI; giving less
   lowers the AI share, it doesn't hide anything.
3. **Other machines.** On this computer you look in every session store anyway (section 6), so the user only
   has to tell you about other machines; for each one they name, follow section 6a. Record the coding agents
   they mention, and the ones you find, in `coding_agents_used`.
4. **Consent:** three short questions, word for word, each with its own yes or no (never one "yes to all" that
   you assume):
   - **a.** *"May I collect and analyse, on this computer, what you chose in question 2?"* If no, stop: nothing
     has been collected, and nothing is sent.
   - **b.** *"May the results be shared with the study team? They are your paper's final text with a label for
     every part, statistics, and the names of the co-authors who edited it. You see them first, and you choose
     which files to send and how."* If no, go on: the results are theirs to keep, and nothing is sent.
   - **c.** *"May short excerpts of the paper be quoted in publications?"*

   End question 4 with this sentence, in these words: *"What you send is kept by the study team. It is not
   released publicly, and is shared with other researchers only on request."*

   **The raw data is not one of these questions.** In this message, only tell them that the question will come
   at the end (the paragraph "One thing for later" above): don't ask for an answer now, and don't count a yes to
   a, b or c as a yes to it. You ask it by itself in section 12, step 3. If they answer it now anyway, record
   their answer in `about.json` right away; step 3 says what to do with it at the end.

Record the choices in `about.json` → `sources` and the three answers in `consent` (section 8). Ask them to log in,
in Chrome, to Overleaf and to
every chat site they chose to share by **browser**. You need a way to run JavaScript in their logged-in Chrome tabs
(e.g. Claude in Chrome); if you don't have one, write each browser step as a script they paste into the console
(Cmd+Option+J / Ctrl+Shift+J), and tell them exactly where. Two things Chrome does that stop people, so warn them
first: the first time they paste into the console it asks them to type `allow pasting`; and when a site saves a
second file it asks whether to allow multiple downloads (they click Allow, once per site).

## 2. The local bundle

Create the folder `mydata/` **inside the kit folder** (the clone of this repository), on the user's laptop (the
machine with their browser); it stays there. `pipeline/analyze.py` later writes `aiw_work/` beside it. Use exactly this
layout. Formats are fixed because `pipeline/` reads them. Leave out the files of sources the user set to
`none`.

```
mydata/
  about.json                      what you worked out, the answers, consent, gaps (section 8)
  overleaf_<project id>.json      one per Overleaf project (section 3)
  paper_source_<project id>.zip   each project's source as Overleaf downloads it (section 3.10)
  claude_ai_<org uuid>.json       one per claude.ai account with chats (section 4), or
  claude_ai_export.json           the official export's conversations.json, as is (renamed)
  chatgpt.json                    ChatGPT chats and Codex cloud tasks (section 5), or
  chatgpt_export.json             the official export's conversations.json, as is (renamed)
  manual_chats/*.txt              chats the user pasted by hand (section 5a)
  agent_logs/<tool>/<machine>/... coding-agent session files, copied unchanged (section 6); <tool> is one of
                                  claude-code, codex, codex-archived, cursor, copilot, gemini-cli, windsurf,
                                  cline, roo-code, continue, aider
  git_<owner>__<repo>.json        history of the paper's files in a Git repo (section 7)
  other/                          anything else that helps (other AI tools' exports, notes)
  CHECK_REPORT.txt                counts and names only, no content (section 10)

pipeline/                         (part of this kit) the analysis code; standard library Python >= 3.9
```

Large data must never pass through your tool output. In the browser, build the JSON in the page and save it as
a download (`new Blob([JSON.stringify(x)])` plus a temporary `<a download>` click), one file per site, then move
it from the Downloads folder into `mydata/`. Use `fetch(url, {credentials: "include"})` from a tab on the same
site. Retry on HTTP 429/5xx with exponential backoff; for long runs, keep the progress in a page variable and
poll it, so your tool call doesn't time out.

## 3. Overleaf (in a logged-in overleaf.com tab)

1. **The projects** are the ones whose links the user gave (`https://www.overleaf.com/project/<id>`). Don't
   list or open their other projects.
2. **History.** For each project: `GET /project/<id>/updates?min_count=50` returns `{updates, nextBeforeTimestamp}`,
   newest first; repeat with `&before=<nextBeforeTimestamp>` until it is absent. Store the updates **oldest
   first**. Each update has `fromV, toV, meta {users, start_ts, end_ts, origin}, pathnames, project_ops`
   (`origin` is missing on ordinary edits made in the editor).
3. **Diffs.** For every update and every path in its `pathnames`:
   `GET /project/<id>/diff?pathname=<path>&from=<fromV>&to=<toV>` returns `{diff: [...]}`, a list of segments
   `{u: text}` (unchanged), `{i: text, meta}` (inserted), `{d: text, meta}` (deleted), or an object such as
   `{binary: true}`. Store the list in `updates[k].diffs[path]`, **replacing each `u` text by its length**
   (`{u: 1234}`). Use up to 4 requests in parallel.
4. **Final text with authors.** `GET /project/<id>/filetree/diff?from=0&to=<last toV>` lists the files. For each
   file that isn't removed or binary, `GET /project/<id>/diff?pathname=<path>&from=0&to=<last toV>`; store the
   segments **with full `u` text** in `full_attributed_diff[path]`. For binary files (images, PDFs), store
   `{binary: true}` instead of a segment list.
5. **Also:** `GET /project/<id>/threads` (review comments), `/project/<id>/labels` (named versions), and
   `/project/<id>/github-sync/status` (`{enabled, repo, merge_status}`: the GitHub repo the project syncs with;
   see section 7).
6. **Remove emails:** every `users` entry becomes `{id, first_name, last_name}`: in each update's `meta`, in the
   `meta` of every diff segment (in `updates[k].diffs` and in `full_attributed_diff`), in threads and in `users`;
   and `github_sync` keeps only `{enabled, repo, merge_status}` (the status also returns the owner's email). Record the user's own Overleaf id
   (the page's `<meta name="ol-user_id">`) as `about.json` → `contributor.overleaf_id`; if you can't read it, ask
   the user which name in the history is theirs.
7. Save each project as `overleaf_<id>.json`:
   `{source: "overleaf", project_id, project_name, exported_at, last_version, updates, full_attributed_diff,
   threads, labels, filetree, users, github_sync, warnings}`.
8. **Check** (section 10): the history must start at v0 (`updates[0].fromV == 0`) with no gaps. If it starts
   later, the project's history is hidden (Overleaf's free plan shows only the last 24 hours, and the owner's
   plan is what counts). Tell the user and record it in `gaps`.
9. **The initial draft.** The check also looks at the earliest project: whether it already held much more than a
   template at v0, or got a large block of text in one go in its first days (a paste or an upload). Either means
   the first draft may have been written elsewhere. Ask the user; if it was another Overleaf project, ask for its
   link and add it; otherwise record where it was written in `gaps`. If they say it started from a template, or
   was written in these projects, say so in `notes` and go on: the check repeats its note, which is only a
   reminder.

10. **The paper's source, for the highlighted paper.** The user sees their paper with every sentence highlighted
   by its label, as a PDF and as a zip for Overleaf; for its figures and style files the analysis needs the
   project's source.
   For each project, in the Overleaf tab, `fetch("/project/<id>/download/zip", {credentials: "include"})` (the
   project menu's Download → Source; a zip of a few MB) and save it as a download named
   `paper_source_<id>.zip`, as in section 2; move it into `mydata/`, unopened. The analysis uses the one of the
   project it analyses (the one with the most edits). If the user would rather not, or a download fails, leave
   them out and go on: the highlighted paper is then made from the .tex files alone, with grey boxes for
   figures. Nothing else is lost, so this is no gap.

**The writing period ("window"):** from 7 days before the first text edit to 7 days after the last, over all
the projects. A text edit is an update with at least one `i` or `d` segment, ignoring updates whose
`meta.origin.kind` is `history-resync`. Use this window for everything below.

## 4. claude.ai (only if `claude.ai` is shared by **browser**)

Do section 3 first: it gives the window.

For **export**, put the official export's `conversations.json` in `mydata/` as `claude_ai_export.json` (unchanged;
it has no edited branches); with **selected**, filter it first (section 5b). For **manual**, see section 5a.
In a logged-in claude.ai tab:

Claude Code on the web sessions are collected only if `claude-code` is shared.

- `GET /api/organizations` lists the accounts. Use each one whose `capabilities` include `"chat"`; the others are
  API accounts without chats (record them in `gaps`).
- Conversations: `GET /api/organizations/<org>/chat_conversations?limit=100&offset=<n>`, paging until a page is
  short or repeats. Take those **active in the window**: `created_at <= until` and `updated_at >= since`.
- Each conversation in full, with edited and retried branches:
  `GET /api/organizations/<org>/chat_conversations/<uuid>?tree=True&rendering_mode=messages&render_all_tools=true`.
  Keep the listing's `project_uuid` on it.
- For each claude.ai Project those conversations belong to: `GET /api/organizations/<org>/projects/<uuid>` and
  `.../projects/<uuid>/docs` (knowledge files; drafts are often uploaded there).
- **Claude Code on the web** (once per user, not per account): `GET /v1/code/sessions?limit=50` (then
  `&resume_token=<resume_token>` until it is absent, or until a page adds no new session ids), **with the header `anthropic-version: 2023-06-01`**. For each
  session active in the window (`created_at`, `last_event_at`), get all events: `GET /v1/code/sessions/<id>/events`,
  then `?cursor=<next_cursor>` until it is absent, with the same header.
- Save `claude_ai_<org uuid>.json`: `{source: "claude.ai", org, exported_at, window, conversations: [full
  conversations], projects: {uuid: {name, description, prompt_template, docs}}, code_sessions: [session with
  events]}`.
- If this fails, the fallback is claude.ai → Settings → Privacy → Export data (emailed; no branches): put the
  conversations from the window into the same structure and note it in `gaps`.

## 5. ChatGPT (only if `chatgpt` is shared by **browser**)

Do section 3 first: it gives the window.

For **export**, put the official export's `conversations.json` in `mydata/` as `chatgpt_export.json` (unchanged);
with **selected**, filter it first (section 5b). For **manual**, see section 5a. In a logged-in chatgpt.com tab:

- `GET /api/auth/session` returns `accessToken`; send it as `Authorization: Bearer <token>` on the calls below. Keep
  it inside the page; never print it.
- List: `GET /backend-api/conversations?offset=<n>&limit=100&order=updated`, and again with `&is_archived=true`.
  Chats inside ChatGPT Projects: `GET /backend-api/gizmos/snorlax/sidebar?conversations_per_gizmo=0` lists projects
  (`items[].gizmo.gizmo.id`); for each, `GET /backend-api/gizmos/<id>/conversations?cursor=0`, then `?cursor=<cursor>`.
- For each conversation active in the window (`create_time`, `update_time`): `GET /backend-api/conversation/<id>`
  (the full message tree). Wait about 250 ms between requests.
- **Codex cloud:** `GET /backend-api/wham/tasks/list?limit=20&task_filter=current` (and `task_filter=archived`),
  paging with `&cursor=<cursor>`; for each task active in the window, `GET /backend-api/wham/tasks/<id>`.
- Save `chatgpt.json`: `{source: "chatgpt.com", exported_at, window, conversations, codex_tasks}`.
- Fallback: ChatGPT → Settings → Data controls → Export data (emailed zip with `conversations.json`, same
  conversation format); keep the conversations from the window.

## 5a. Chats pasted by hand (`manual`)

The user opens each chat they choose (in any assistant: Claude, ChatGPT, Gemini...), copies it, and pastes it into
a text file in `mydata/manual_chats/` (any name, `.txt` or `.md`), in this form:

```
ai: Claude
date: 2026-01-23 14:05
title: optional, only for the user

--- user
(what they wrote, as sent; include pasted drafts)
--- assistant
(the reply, in full)
--- user
...
```

- `ai:` which assistant (Claude, ChatGPT, Gemini, ...). `date:` when the chat took place, as exactly as they can
  (the day is enough; with the time it is better): the analysis orders text by time, so text in an undated chat
  is placed at the start of the writing period.
- Copy whole chats, their own messages included: a reply without the prompt that fed it can credit to the AI
  words the user wrote first.
- Copy the kit's `manual_chat_template.txt` into `mydata/manual_chats/` for them to fill (one file per chat);
  don't open the files they fill. `bundle.py check` counts turns and flags files
  without `--- user` / `--- assistant` lines or a date.
- All pasted chats count as about the paper (the user chose them).

## 5b. Picking chats from an export or a browser listing (`selected`)

Make the choice without reading the chats: with code, write a pick list **next to** `mydata/`
(`chats_to_pick.txt`, one line per conversation in the window: `[ ] <id>  <date>  <title>`), ask the user to open
it and put an `x` in the brackets of the chats to share, then keep exactly the conversations marked `x` (by id,
with code). Delete the pick list afterwards. All picked chats count as about the paper.

## 6. Coding-agent sessions (on every machine where an agent ran)

For each tool the user shares as **all**, look in all of these, not only the agents they named, on this computer
(macOS, Linux or Windows; `~` is the home folder). For **selected**, ask which sessions (e.g. the project folders
under `~/.claude/projects/`) and copy only those, unchanged:

| Tool | Where its sessions are |
|---|---|
| Claude Code (terminal, IDE, desktop app) | `~/.claude/projects/**/*.jsonl` |
| Codex CLI | `~/.codex/sessions/**`, `~/.codex/archived_sessions/**` |
| Gemini CLI | `~/.gemini/tmp/**` |
| Cursor | `<config>/Cursor/User/workspaceStorage/*/state.vscdb` and `globalStorage/state.vscdb` (SQLite; chats are JSON values in tables `ItemTable` and `cursorDiskKV`) |
| VS Code (Copilot Chat) | `<config>/Code/User/workspaceStorage/*/chatSessions/*.json`, and `state.vscdb` files there; also `Code - Insiders` |
| Windsurf | `<config>/Windsurf/User/...`, as for VS Code |
| Cline / Roo Code | `<config>/Code/User/globalStorage/saoudrizwan.claude-dev/tasks/*/` and `rooveterinaryinc.roo-cline/tasks/*/` |
| Continue | `~/.continue/sessions/` |
| Aider | `.aider.chat.history.md` in project folders (e.g. the paper's Git repos) |
| Others the user names | find where they keep history |

`<config>` is `~/Library/Application Support` (macOS), `~/.config` (Linux) or `%APPDATA%` (Windows).

- **Which files to keep:** files or database rows with activity in the window that are **about the paper**,
  using the test in section 9. A file last modified before the window started can't hold any; a file modified
  after the window ended still can (a session that was resumed later), so decide by the timestamps inside the
  file, read with code. Codex may store a session compressed (`.jsonl.zst`): read it through the `zstd` program
  (`zstd -dc <file>`), and copy it as it is. `find_sessions.py --since <window since>` counts the candidates.
  Copy kept files **unchanged** to
  `agent_logs/<tool>/<machine>/<path relative to the tool's folder>`. From SQLite databases, copy the matching rows
  as JSON lines to `<database path>.related_rows.jsonl` (copy the database first; the editor may lock it). For
  `<machine>`, use `this-computer` for the local one, and a short name for each other machine.
- **Not your own session:** leave out the session that is doing this collection (and its subagents). It holds
  these instructions and the user's answers, not how the paper was written.
- **Other machines:** see section 6a.
- **Deleted sessions:** Claude Code deletes session files about 30 days after their last activity by default
  (setting `cleanupPeriodDays`), except those of sessions started or last continued in the Claude desktop app,
  which it keeps (from v2.1.248; earlier versions deleted them too). If the window ended more than 30 days ago
  and few or no Claude Code sessions are left, record that in `gaps`.
- In `about.json` → `agent_sessions`, record per tool and machine: folders searched, files from the window, files
  kept.

## 6a. Servers, clusters and several machines

**Everything comes to the laptop** (the machine with the user's browser), and the analysis runs there. Sessions
of agents that ran on a server stay on that server until the user downloads them.

- `python3 -I pipeline/find_sessions.py --since <window since>` lists, with counts only: the session stores on
  this machine; hints of other machines (`Host` entries in `~/.ssh/config`, the Claude desktop app's `ssh-*`
  folders, one per SSH connection it ran Claude Code over, and VS Code / Cursor Remote-SSH hosts); and, on a
  server, traces that a laptop drove agents there (`~/.claude/remote`, `~/.vscode-server`, `~/.cursor-server`).
  For each host it prints the download command.
- **Download each server's sessions to the laptop.** For each host the user confirms, ask before connecting, then
  run the printed command from the laptop, e.g.
  `ssh HOST 'cd ~ && find .claude/projects .codex/sessions .codex/archived_sessions .gemini/tmp -type f -newermt <since> 2>/dev/null | tar czf agent_sessions.tgz -T -' && scp HOST:agent_sessions.tgz agent_sessions_HOST.tgz && ssh HOST rm agent_sessions.tgz`.
  If `ssh` needs a password or a second factor, give the user the command to run in their own terminal. Extract
  the archive to a temporary folder, filter it like local files into `agent_logs/<tool>/<HOST>/`, and delete the
  archive and the folder. With **selected**, ask the user which session folders (projects) to download instead
  of the whole store.
- **If you are running on a server:** you can't reach the user's browser, and the analysis should run on their
  laptop. Tell the user to start the kit from a coding agent on their laptop (README, "How to take part"); give
  them the download command above for this server's sessions. If they can't, give them the commands to copy this
  server's session folders to their laptop (`scp -r HOST:~/.claude/projects ...`) and stop.
- **`ssh` from Windows PowerShell:** don't redirect binary output (`> file.tgz` corrupts it); use the `scp` form
  above.
- **Several machines:** download each one's sessions into `agent_logs/<tool>/<machine>/` on the laptop. Run the
  analysis there once.
- Record every machine in `about.json` → `machines` (name, how its data was fetched, or why not) and anything
  unreachable in `gaps`.

## 7. Git history of the paper's files (only if `git` is shared)

- **GitHub sync:** for each Overleaf project whose `github_sync.enabled` is true, clone `github_sync.repo` with
  the user's own GitHub access (`gh repo clone` or `git clone`; set `GIT_TERMINAL_PROMPT=0` so it can't hang on
  a password prompt). Try it before you ask anything. If cloning fails, ask the user to log in to GitHub
  (`gh auth login`) or for a local copy, together with any other question you have for them at that point.
- **Other repos holding the paper:** local Git repos whose remote is that GitHub repo, or the Overleaf Git
  bridge (`git.overleaf.com/<project id>`), or that contain the paper's `.tex` files. Look in the folders the
  agent sessions ran in (each session records its working folder) and in folders the user names; don't search
  the whole home folder. A folder with the paper's files that is not a Git repo is not a source.
- **If a repo can't be collected** and the user prefers to go on, record it in `gaps` and continue.
- For each repo: `git log --all -p --no-color` limited to the paper's files: the Overleaf project's file paths
  plus `*.tex *.bib *.sty *.cls *.bst`. For every commit, keep sha, parents, author name, author date,
  committer name, commit date, full message, and patch. **Remove email addresses** in messages, keeping only the
  domain (e.g. `<...@anthropic.com>`): `Co-Authored-By` trailers show which commits an AI agent made. Also keep
  the list of refs. Don't copy anything else from the repo.
- Save `git_<owner>__<repo>.json`: `{source: "git", repo, collected_at, paths, refs, commits}`.

## 8. `about.json`

```json
{
  "kit_version": "instructions-9",
  "collected_by": "<your name and model>",
  "paper": {"title": "", "overleaf_projects": [{"project_id": "", "name": "", "first_edit": "", "last_edit": "",
            "text_edits": 0, "tex_files": [], "github_sync": null}], "text_files": [], "comment_macros": []},
  "consent": {"analyse_on_this_computer": true,
              "share_results": true,
              "ok_to_quote_short_excerpts_in_publications": false,
              "share_raw_data_for_future_research": null},
  "contributor": {"name": "", "email": "", "overleaf_id": ""},
  "sources": {"overleaf": {"share": "all", "how": "browser"},
              "claude.ai": {"share": "selected", "how": "manual"},
              "chatgpt": {"share": "none"},
              "claude-code": {"share": "all", "how": "files"}, "codex": {"share": "all", "how": "files"},
              "cursor": {"share": "none"}, "copilot": {"share": "none"}, "gemini-cli": {"share": "none"},
              "other-agents": {"share": "none"}, "git": {"share": "all", "how": "files"}},
  "machines": [{"name": "this-computer", "role": "analysis runs here", "fetched": "local"}],
  "window": {"since": "YYYY-MM-DD", "until": "YYYY-MM-DD", "rule": "7 days before the first text edit to 7 days after the last"},
  "people": [{"overleaf_name": "", "inserted_chars": 0}],
  "coding_agents_used": ["as the user said"],
  "agent_sessions": {"claude-code / this-computer": {"searched": [], "files_in_window": 0, "kept": 0}},
  "git_repos": [{"repo": "", "commits": 0, "ai_marked_commits": 0}],
  "other_ai_tools": [{"tool": "", "what": "exported to other/ | could not export"}],
  "excluded": [{"file": "", "id": "", "created_at": "", "messages": 0, "reason": ""}],
  "gaps": [],
  "notes": ""
}
```

- `paper.title`: the title as the paper's main file gives it (`\title{...}`, or the venue's own command such as
  `\icmltitle{...}`), without LaTeX commands; if you can't find one, the name of the Overleaf project.
- `consent`: the three answers from step 1 (questions a to c, in this order), each `true` or `false`, and
  `share_raw_data_for_future_research`: `null` until the user answers the raw-data question (section 12, step 3;
  earlier only if they answer before you ask), then `true` or `false`. It stays `null` if they want to decide
  later. The check stops unless
  `analyse_on_this_computer` is true. With `share_results` false the analysis still runs, for the user's own use,
  and writes no `results.zip`.
- `sources`: the user's choices from step 1: `share` is `all`, `selected` or `none`; `how` is `browser`,
  `computer-use`, `export`, `manual` (chats) or `files` (sessions, Git). Keep their choice even when a source
  turned out to hold nothing or could not be collected (say why in `gaps`): the results show this table with what
  each source actually held.
- `contributor`: **which Overleaf user the contributor is.** `overleaf_id` is their id in the history (section
  3.6) and `name` their name exactly as the history has it ("First Last"). The analysis needs this: it treats the
  contributor's own typing differently from a co-author's, and the check (section 10) stops without it. If you
  can't read the id from the page, the check lists the names in the history: ask the user which one is theirs.
  If they made no edit in these projects themselves, set `"not_in_overleaf_history": true` instead. `email`: if
  they gave it or the page shows it (`<meta name="ol-usersEmail">`); it is not shared.
- `people`: everyone in the Overleaf histories, with the characters they inserted.
- `comment_macros`: macros defined in the paper that look like inline comments, e.g.
  `\newcommand{\jd}[1]{\textcolor{red}{...}}`. Co-authors often comment this way, e.g. `\jd{fix this}`.

## 9. Keep only what is about the paper (chats, web sessions, Codex tasks, agent sessions)

This applies to sources shared as **all**. Chats and sessions the user picked (**selected**, **manual**) are kept
as they are. Decide **with code**, not by reading:

- Paper text = all text inserted in any Overleaf update, plus the final text of every `.tex` file. Leave out
  `.bib`, `.sty`, `.cls` and `.bst` files: their boilerplate (venue names, URLs) also appears in unrelated chats.
  Split it into lowercase words (`[a-z0-9]+`) and take every run of 6 consecutive words.
- An item's text = what the user and the AI wrote: message text, attachments, and tool inputs and outputs. Not
  metadata, system prompts or tool and skill lists: those mention `latex` in nearly every chat.
- Keep an item if **at least 3 distinct 6-word runs** of its text also occur in the paper text, **or** it contains the paper's title (ignoring case and spacing), **or** the name
  of a synced repo, **or** it is about LaTeX or Overleaf (`latex`, `overleaf`, `.tex`, `.bib`, `\section`, `\cite`...).
- The analysis runs this test again, with its own code, on what you keep: an item kept by mistake is not used,
  but an item left out is lost. So when unsure, keep. Its counts can therefore be lower than yours: at the
  review, give the user the numbers of the `RESULT` block.
- Everything else from the window is left out of the bundle. Record each left-out item in `about.json` →
  `excluded` with **only** its file, id, date, message count and the reason.
- Write a review list **next to** `mydata/`, not inside it: `mydata_REVIEW.txt`, one line for every kept and
  left-out item with date, title (line breaks replaced by spaces) and reason. It is for the user only.

(On the study's first paper, this rule kept 67 of the 68 chats about the paper and 5 of 15 unrelated ones.)

## 10. Checks (write `CHECK_REPORT.txt`: counts and names only)

Run `python3 -I pipeline/bundle.py check mydata`: it does all of the checks below and writes
`mydata/CHECK_REPORT.txt` (the kit uses two commands of that script: `check`, and `pack` in section 12; the
others are the study team's tools). It needs `about.json` with the title, the consent and the window. Run it
**once right after the Overleaf step**, while a question to the user is still cheap: a history that starts late (section 3.8) or a
first draft that may have been written elsewhere (3.9). At the end you don't need to run it again: `analyze.py`
(section 11) runs it first, stops if it finds problems, and prints the notes you have not seen yet. Fix what it
reports as problems, and read its notes: some ask for a question to the user. In short:

- **Overleaf completeness:** for each project, start from the final text (join `u` and `i` segments of
  `full_attributed_diff`) and undo the updates newest to oldest. For each segment list: unchanged `u` (a length)
  copies that many characters, `i` must match the text at that position and is skipped, `d` is put back. The
  result must equal v0 (join `u` and `d` segments). Report per file: OK or not. Also check that every path in
  every update's `pathnames` has a diff.
- **Counts:** updates, versions, dates, inserted characters per author and per origin (`editor`, `github`,
  `upload`); conversations, messages and attachments per chat file; web sessions; Codex tasks; agent session files
  per tool and machine; Git commits and how many mention an AI agent.
- **Window:** every kept chat or session is active in the window.
- **Secrets:** scan every file in `mydata/` for API keys and tokens (`sk-ant-...`, `sk-...`, `ghp_...`,
  `github_pat_...`, `AKIA...`, `xox...-`, `hf_...`, `-----BEGIN ... PRIVATE KEY-----`). Report which file and
  what kind, never the value, and ask the user whether to remove them.
- **Emails:** none left in any Overleaf `users` entry (update and segment `meta` included), threads,
  `github_sync` or Git authors (emails inside the paper's own files, e.g. in `.sty` headers, stay). Chat and
  session files are kept unchanged, whatever they contain: they stay on this computer, unless the user shares
  the raw data, and then they go as they are (section 12). `pack` leaves any email address still in an Overleaf
  file's user entries, and any `email` entry of `about.json`, out of the zip.
- **The contributor:** `about.json` → `contributor` names one of the history's users (section 8).

## 11. Analyse on this machine

```
python3 -I pipeline/analyze.py mydata          # writes aiw_work/ next to mydata/
```

(On Windows use `py -X utf8 -I` instead of `python3 -I`, here and in sections 1 and 10.) The analysis reads the
sessions of Claude Code (local and on the web), Codex and Cursor; sessions of the other tools are collected and
counted, but not yet analysed (`about.json` → `analysis` → `parse_notes` says so). Codex `.jsonl.zst` files need
the `zstd` program (`brew install zstd`, `apt install zstd`, or `winget install zstd`); without it they are skipped
and listed in the parse notes, so record that in `gaps`.

It runs the bundle check (if that reports problems, it stops; fix them first), then the analysis, and builds
`aiw_work/results/` and `aiw_work/results.zip`, with conversation titles replaced by neutral names ("claude.ai
conversation 12") and no first-draft quotes. It prints one line per step and ends with a `RESULT` block (also
saved as `aiw_work/REVIEW.txt`): the shares, what each source held, the gaps you recorded, the leak check, what
to review, what to open and what can be sent, in numbers and names only, written for you to relay to the user
(section 12). What the steps themselves print goes to `aiw_work/analyze.log`; if a step fails, the end of its output is shown (`--verbose` shows everything).

Its last step is a **leak check**: no 8-word run from a chat, a session, a commit or the Overleaf history that is
not also in the final paper may appear in any analysis file that is sent.

- **If it fails,** `results.zip` is not written: don't send anything as it is; tell the user, and draft for them
  an email to the study contact with the file names and counts from `SUMMARY.md` (no text), which they send
  themselves. The check covers the files that are sent. So the user can also leave out the files it names
  (`--leave-out`, section 12) and send the others now; the check then passes for what is sent and still lists
  the files left out, and the email to the study contact is sent all the same.
- **"To review"** (in the `RESULT` block, `START_HERE.html` and `SUMMARY.md`) lists what the user should look at
  before they approve; it does not block. `about.json` and the check report are shared reduced (names, counts and
  choices; no email addresses, file paths or list of left-out items, only their number per reason). Since you
  write them during collection, often inside a session that is itself collected, their overlaps with chats and
  sessions are listed there: show the user those fields. An email address found in a results file that is not in
  the paper's own text is listed there too (usually a person recorded by address instead of by name: correct
  `people` in `about.json` and run again).

**The highlighted paper** comes in two forms:

- `aiw_work/analysis/label_pdf_overleaf.zip` is always written: the paper's source with every sentence wrapped in
  its label's color (`label_pdf_words_overleaf.zip`: every word). On overleaf.com, **New project → Upload
  project** takes the zip, and the highlighted paper compiles there as the paper itself does. The zips stay on
  this computer; they are not part of the results.
- `label_pdf.pdf` and `label_pdf_words.pdf` are that source compiled on this computer, if it has LaTeX (`latexmk`
  or `pdflatex`) and the paper compiles with it.

A laptop's LaTeX often lacks packages that Overleaf has. **Don't install LaTeX or packages, and don't change the
paper or `pipeline/` to make the PDF compile here:** the step gives LaTeX four minutes per run, then stops it,
and everything else goes on. If the `RESULT` block says the PDF was not made, or that it has LaTeX errors, tell
the user and give them the zip to upload. If they want the study team to get the PDF too, they download it from
Overleaf, you save it as `aiw_work/analysis/label_pdf.pdf`, and you run
`python3 -I pipeline/analyze.py mydata --results-only`.

A paper split over several files (`\input{sections/intro}`, an appendix in its own file) is analysed as one text:
the main file with its `\input`, `\include` and `\subfile` files put in place.

If a step fails on a format difference in a file you wrote, fix that file's format to match this document and run
again. Don't change `pipeline/`; if it fails anyway, record the error message (not data) in `notes`.

## 12. Review and send

1. **Show the result.** Open `aiw_work/results/START_HERE.html` for the user (macOS `open`, Windows `start ""`,
   Linux `xdg-open`, or give them the path): one page with the shares, what each label means, what each source
   held, the gaps, and a link to every file that would be sent. Open `aiw_work/results/label_pdf.pdf` too, if it
   was made: their paper itself, with every sentence highlighted by its label (`label_pdf_words.pdf`: by word).
   If it was not made, or the `RESULT` block says it has LaTeX errors, give them the zip for Overleaf instead
   (section 11).
   Then tell them, **in a few lines** (the page has the details, so don't repeat them all):
   - the shares by sentence, from the `RESULT` block that `analyze.py` printed;
   - what was used, in a line or two: the Overleaf projects, the writing period (`about.json` → `window`), and
     how much each source held (the `RESULT` block lists it), plus what they should know from the gaps (a
     source that could not be collected, sessions that were already deleted);
   - that **`aiw_work/results/` is what would be sent**, that they choose which of its files go and how, and
     that `mydata_REVIEW.txt` lists the chats and sessions kept and left out (it stays on their computer);
   - that **they can ask you why any sentence has its label**;
   - anything listed under "To review".

   Then ask: *"Does this look right? You can ask me to change something first."* Change what they ask (for
   example leave out a source: set its `share` to `none` in `about.json` → `sources`, remove its files, and run
   `analyze.py` again).

   **When they ask why a sentence has its label, or doubt one,** find out and tell them in plain words: who
   wrote the sentence first and when, what the AI wrote or changed in it, and how many of its words count as
   the AI's. The evidence is in `aiw_work/analysis/` (times are UTC, to the second):
   - `level_sentences.csv`, a row per sentence (find it by a phrase of it in `text`): the label, who drafted
     it first (`first_draft_group`), how many of its `counted` words are the AI's (`ai_as_written`: word for
     word from an AI output, pasted or typed in; plus `retyped`, below), the AI output closest to it
     (`ai_source`) and, for a sentence the AI drafted, what the person had given the AI (`prompt_input`). Two
     labels have other names here than on the page: "AI, human-edited" is "AI, edited by a person", and
     "Human, AI-edited" is "Person's draft, edited by AI";
   - `level_words.csv`, a row per word (`sentence` is the sentence's `id`): where and when the word first
     appeared (`label`, `event`, `event_time`) and, for a retyped word or one an AI output only kept, that AI
     output (`ai_event`). `word_breakdown.csv` says what each word label means;
   - `first_drafts.csv` (`sentence` again; the label uses the row with `threshold` `T3`, and `T1` and `T2` are
     stricter tests kept for comparison): the earliest version that still counts as the same sentence
     (`first_draft_event`, `first_draft_time`) and the versions between it and the final one (`chain`, latest
     first; after `@`, how much of the later version this one already had). That version can be only loosely
     like the final sentence, an outline for example, and an older sentence that was rewritten further than
     that is not in the chain. The file holds no text of the draft, only a placeholder.

   The texts themselves are in `aiw_work/parsed/`: `overleaf_edits.jsonl` (what was typed or pasted in
   Overleaf: the event `overleaf:<project>:v191` is the rows of that `project` with `toV` 191) and
   `chat_messages.jsonl` (the messages of the chats and sessions). An event such as
   `claude.ai conversation 12#f7b47388` names a conversation and one message in it:
   `analysis/conversation_key.csv` gives the conversation's id, and the message is the one at the event's
   time or, where no time is given, the AI message of that conversation that holds the sentence's words (the
   part after `#` is not the message's id). Since they ask, you may read the text this needs: that sentence in
   its earlier versions, the AI output, and the user's message that the output answered. Find them with code
   and print only those passages; read nothing else of the chats or sessions.

   The rules behind a label (say which of them applies):
   - A sentence is labeled as a whole. One the person drafted counts as edited by AI when 15% or more of its
     words are the AI's; below that it is "Human" or "Unclear". The 15% is a line the study set by hand, the
     same for every sentence and every paper; most sentences are far from it (no AI words, or mostly AI
     words). One the AI drafted is "AI, edited by a person" when a person replaced or added words in it, and
     "AI" when it was kept as written or only cut.
   - A word counts for where it first appeared, whether it was then pasted or typed into the paper. So when
     the AI was given their sentence and changed a word or two, the AI's output holds the whole sentence, but
     only the changed words are the AI's; the words it left as they were stay theirs.
   - Words are matched in six-word sequences. So one or two of their own words right next to an AI change can
     still count as the AI's (between two changes, or at the start or end of the sentence), and more of them
     can when the AI rewrote their sentence so far that the old one no longer counts as a version of it.
   - A sentence they typed in themself that closely follows a sentence an AI had sent them before counts as
     retyped from the AI: the words it shares with the AI's sentence, and small words such as "and" or "for",
     are the AI's (`retyped`), and their other words stay theirs.
   - The label is about who wrote the words, not whose ideas they are: a sentence the AI wrote from their
     notes is "AI", and `prompt_input` records that they gave it notes or content.

   **Don't change a label, the data or `pipeline/` to make a label come out differently.** If they still think
   a label is wrong, they can tell the study contact when they send their results.
2. **Ask which result files to send** (with a multiple-choice tool if you have one; skip this step if they
   answered no to consent question b). Ask only this here: the raw data is step 3, and how to send is step 4.
   - *all the files* (recommended);
   - *only the numbers:* the shares and counts, with the title, the section names and the people's names, but
     no sentence of the paper;
   - *let me pick:* show them the table "What is in this folder" of `START_HERE.html` (it says which files
     hold text of the paper), and they name the files to leave out;
   - *nothing:* record it as a no to consent question b (`share_results`: false); `--results-only` (below)
     then writes no `results.zip`.

   Then build what they chose:
   - if they leave files out: `python3 -I pipeline/analyze.py mydata --leave-out FILE...` (`--leave-out text`
     for "only the numbers"). The choice holds for later runs; `--leave-out` with no name undoes it, and all
     files are sent again.
   - if only a consent answer changed: `python3 -I pipeline/analyze.py mydata --results-only`. It changes
     nothing about which files are sent.

   Either takes seconds: the analysis is not run again, `results.zip` is built without the left-out files
   (they are kept in `aiw_work/not_sent/`; tell the user, since a file you opened for them may have moved
   there), and the results record what they chose. `about.json` and `MANIFEST.txt` always go: they hold the
   consent, the choices and the list of what is sent.
3. **Ask about the raw data, by itself.** Whether they also share the raw data for future research is what the
   study hopes for most, and what people most often hesitate over. So it gets a message of its own: send it when
   step 2 is settled, and never in the same message, or the same multiple-choice form, as the result files or
   the way of sending. Ask every user, also one who shares no result file: the two answers don't depend on each
   other. Keep it to a few lines, with these five things:
   - **the question:** *"One more question, separate from your results: would you also share the raw data for
     future research?"*
   - **why it matters:** *"The labels are only a summary. How people prompt, what they change in what the AI
     wrote, and how a paper grows can only be studied from the raw data. With it, the study can also analyse
     your paper again when the method improves, without asking you to run anything. So this is what helps
     future research most."*
   - **what it holds:** everything you collected, as it is: the Overleaf history with their co-authors' edits and
     comments, their chats and coding-agent sessions about the paper, and the Git history. Give the counts
     (projects, edits, conversations, sessions, commits: the `RESULT` block and the `CONTENTS` part of
     `mydata/CHECK_REPORT.txt` have them; counts and names only). Say that the account email addresses, theirs
     and their co-authors', are left out, and that an address written in the paper or in a chat stays.
     `mydata_REVIEW.txt` lists the chats and sessions by title, and they can take items out first (remove them
     from `mydata/`, add them to `excluded`, and run `analyze.py` again: the results are then worked out without
     those items).
   - **what happens to it:** *"It is kept by the study team. It is not released publicly, and is shared with
     other researchers only on request."*
   - **that it is their choice:** *"It is optional, and a no changes nothing else. You can say yes, no, or not
     yet, for example to ask your co-authors first."* If their co-authors don't know that their edits and
     comments are in the Overleaf history, they should ask them first.

   Record the answer in `about.json` → `consent` → `share_raw_data_for_future_research`. After a yes or a no,
   run `python3 -I pipeline/analyze.py mydata --results-only`, so that the results show it (not needed if the
   answer was already recorded when the analysis last ran). Then:
   - **yes** (`true`): run `python3 -I pipeline/bundle.py pack mydata`. It runs the check, refuses without that
     consent, and writes `mydata.zip` next to `mydata/`: every file as it is, except that `about.json` goes
     without their email address (or any other `email` entry) and the Overleaf files without any email address
     left in their user entries. If they had already sent the results, they need not send them again:
     `mydata.zip` carries the answer in its own `about.json`.
   - **no** (`false`): go on. A no is a complete answer: don't ask again, and don't argue.
   - **not yet**, or no clear answer (it stays `null`, and there is nothing to run): go on with the results.
     Tell them the question stays open, and that they can share the raw data later as long as they keep
     `mydata/` (step 5). If they hesitate over one part of it (some chats, co-authors who don't know yet), say
     once what they can do (take those items out first; ask their co-authors and answer later), and leave it
     there.

   A yes can also come later, after a "not yet", even days later and with another agent: handle it the same
   way, and first tell them what the raw data holds if this conversation has not done so.

   If they already answered in step 1, before you asked: after a yes, tell them what it holds (as above) and ask
   them to confirm. After a no, don't ask the question again. They refused before hearing why it matters, so
   remind them once, in one line at the top of your step 4 message (it needs no message of its own, since there
   is nothing to answer): *"You chose not to share the raw data, and that stands. It is what helps future
   research most, so if you change your mind, tell me."*
4. **Ask how they want to send it**, and do only that:
   - *you upload it* at the Box link above, if you can attach files in their browser (the page may ask for
     their email);
   - *they upload it themselves:* show them the file (macOS `open -R aiw_work/results.zip`, Windows
     `explorer /select,aiw_work\results.zip`, Linux `xdg-open aiw_work`, or its full path) and give them the
     Box link;
   - *they send it another way they prefer* (an email to the study contact, a shared folder, in person): show
     them the file and give them the contact's address. Don't send email, and don't upload anywhere else,
     yourself.

   If they share the raw data, `mydata.zip` is a second file, next to `mydata/`: upload it or show it the same
   way, and give them both paths.

   Send only what they approved: `aiw_work/results.zip`, and `mydata.zip` only if they chose to share the raw
   data. Then tell them what was sent, how and when, or that nothing was.
5. `mydata/` and `aiw_work/` stay on their machine. Suggest they keep both for now: if the analysis improves,
   running it again needs them, and `mydata/` is what lets them share the raw data later. For that they open
   a coding agent in this folder and tell it they now want to share the raw data; it follows step 3, and they
   send `mydata.zip` the way they choose. They may also delete both folders.
