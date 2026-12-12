# Job Search Pipeline

A free, open-source job search pipeline for people who were recently laid off. It runs on your own Mac with your own Claude subscription.

**Part 1, available now: resume builder.** Claude interviews you one question at a time, saves only the facts you confirm, drafts the wording in plain human language for you to approve, and builds two ATS-friendly resumes (a general one and a specialist one) as Word and PDF files.

Coming next: a daily job finder that checks every posting is real and still open, scores how well it fits you, and puts it on a local board with follow-up reminders.

## This pipeline uses AI

The pipeline is a set of plain scripts, but the parts that think run on **Claude**, Anthropic's AI, through the Claude Code command line, using your own paid Claude plan:

- **The resume interview:** Claude asks the questions, keeps track of your answers, and drafts the wording for you to approve.
- **The job finder (coming next):** Claude searches job sites, opens each posting to check it's real and open, and scores the fit.

What does **not** use AI: building the Word and PDF files, every check on your resume (invented numbers, never-mention list, page count, readable text), and the privacy checks. Those are ordinary code that behaves the same every time.

AI can still get things wrong. Read every line of your resume before you send it.

## What you need

- A Mac with Terminal
- A paid Claude plan and [Claude Code](https://claude.com/claude-code), signed in
- [Homebrew](https://brew.sh), then: `brew install python node poppler && brew install --cask libreoffice`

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

## How it keeps your resume honest and human

- **Nothing is invented.** Every number in the resume must exist in your saved facts, and every employer must be one you listed. If not, the build stops and tells you which number and which section.
- **A never-mention list.** Tell Claude about anything that must stay off your resume, such as a current client or a confidential project. The build checks for it every time.
- **Plain language.** Words like "spearheaded" or "results-driven" are flagged so you can say what you actually did.
- **ATS-safe layout.** One column, no tables or photos, a standard font. The PDF is checked so your name, email and employers can be read as text, and so it fits the page limit (one page under 10 years of experience, two at most).

## Your data stays on your Mac

`profile/` (your facts) and `resume/` (your files) are never committed: they are in `.gitignore`. The interview runs on your own Claude sign-in in a restricted session: Claude gets only file reading and writing, no commands, no web and none of your other Claude add-ons, and it can only change files in `profile/` without asking. If it ever asks to touch another file, say no.

## Contributing

`./setup` turns on a pre-push check that blocks real-looking emails and phone numbers (fictional ones like `example.com` or 555 numbers are fine). You can add your own private terms, one per line, to `~/.config/job-pipeline/denylist.txt`; that file never enters the repo. GitHub runs the same email and phone check on every push.

## Run the tests

```sh
python3 -m unittest discover -s tests
```

## License

MIT License. Copyright (c) 2026 Kerk Gerald Quinamot. See [LICENSE](LICENSE).
