# Job Search Pipeline

A free, open-source job search pipeline for people who were recently laid off. It runs on your own Mac with your own Claude subscription.

It does three things:

1. **Builds your resume.** Claude interviews you one question at a time, saves only the facts you confirm, drafts the wording in plain human language for you to approve, and builds two ATS-friendly resumes (a general one and a specialist one) as Word and PDF files.
2. **Finds jobs that fit.** A job search opens every posting to check it's real, still open, recent and open to where you live, scores how well it fits you (0 to 14), and prepares each application: why you fit, honest gaps, how to apply, a short note and which resume to use. It never applies for you.
3. **Keeps track.** A board on your Mac shows each job from new lead to offer, with follow-up reminders and interview alerts.

## This pipeline uses AI

The pipeline is a set of plain scripts, but the parts that think run on **Claude**, Anthropic's AI, through the Claude Code command line, using your own paid Claude plan:

- **The resume interview:** Claude asks the questions, keeps track of your answers, and drafts the wording for you to approve.
- **The job search:** Claude searches job sites, opens each posting to check it's real and open, scores the fit and drafts the prep. It is only as good as the pages it can read: always open a posting yourself before you apply.

What does **not** use AI: building the Word and PDF files, every check on your resume (invented numbers, never-mention list, page count, readable text), and the privacy checks. Those are ordinary code that behaves the same every time.

AI can still get things wrong. Read every line of your resume before you send it.

## What you need

- A Mac with Terminal
- A paid Claude plan and [Claude Code](https://claude.com/claude-code), signed in
- [Homebrew](https://brew.sh), then: `brew install python node poppler && brew install --cask libreoffice`
- Not using Homebrew? You need Python 3.12 or newer, Node.js 24 or newer, poppler and LibreOffice. These are the versions the automatic tests check.

## Start

```sh
git clone https://github.com/kerkquin/Job-search-Pipeline.git
cd Job-search-Pipeline
./setup                              # installs the Word library and checks everything
./jobs resume                        # interview, then build your resumes
./jobs resume --from ~/Downloads/old-resume.pdf   # start from your current resume
./jobs resume --render-only          # rebuild the files after editing profile/
```

Your resumes appear in `resume/`. Run `./jobs resume` again any time: Claude reads your saved facts and asks what changed.

Then find jobs and track them:

```sh
./jobs sweep        # search now (5 to 25 minutes); the first time it asks which Claude account to use
./jobs board        # open your board at http://localhost:8765
./jobs auto on      # optional: search every morning at 7:00, keep the board running, send reminders
./jobs auto off     # stop all of that for good
./jobs status       # what's set up and running
```

`./jobs auto on` walks you through making a long-lived Claude sign-in key (`claude setup-token`) and saving it in your Mac's Keychain yourself. It is never printed or stored in this folder. Make the token while signed in to the same Claude account you chose on your first sweep: the daily search trusts the token you saved. When you run `./jobs sweep` yourself, it checks which account is signed in and asks before switching.

### How jobs are scored

Every posting must pass four checks: a work setup and location you accept, hours that fit, the page opened and showing it is still open, and a role that matches your targets. Then it gets 0 to 2 points on each of: years asked for, your main skills, your specialist skills, must-haves you lack, location and hours, pay against your floor, and an extra interest you can set in `profile/config.json` (`"interest": "AI products"`, for example). 10 or more is **Ready**, 7 to 9 is **Stretch**, and anything lower is listed as filtered out with the reason.

## How it keeps your resume honest and human

- **Nothing is invented.** Every number in the resume must exist in your saved facts, and every employer must be one you listed. If not, the build stops and tells you which number and which section.
- **A never-mention list.** Tell Claude about anything that must stay off your resume, such as a current client or a confidential project. The build checks for it every time.
- **Plain language.** Words like "spearheaded" or "results-driven" are flagged so you can say what you actually did.
- **ATS-safe layout.** One column, no tables or photos, a standard font. The PDF is checked so your name, email and employers can be read as text, and so it fits the page limit (one page under 10 years of experience, two at most).

## Your data stays on your Mac

`profile/` (your facts and settings), `resume/` (your files), `data/` (your board) and `logs/` are never committed: they are in `.gitignore`. The job search runs from an empty folder with only web search and web page reading, so it can't see your files. The interview runs on your own Claude sign-in in a restricted session: Claude gets only file reading and writing, no commands, no web and none of your other Claude add-ons, and it can only change files in `profile/` without asking. If it ever asks to touch another file, say no.

## Contributing

`./setup` turns on a pre-push check that blocks real-looking emails and phone numbers (fictional ones like `example.com` or 555 numbers are fine). You can add your own private terms, one per line, to `~/.config/job-pipeline/denylist.txt`; that file never enters the repo. GitHub runs the same email and phone check on every push.

## Run the tests

```sh
python3 -m unittest discover -s tests
```

## License

MIT License. Copyright (c) 2026 Kerk Gerald Quinamot. See [LICENSE](LICENSE).
