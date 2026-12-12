"""Start the Claude resume interview.

Copyright (c) 2026 Kerk Gerald Quinamot. MIT License.
"""
import shutil, subprocess
from pathlib import Path

ALLOWED = ["Read(./profile/**)", "Edit(./profile/**)", "Write(./profile/**)"]
DENIED = ["Bash", "WebSearch", "WebFetch"]


def command(repo, updating=False):
    repo = Path(repo)
    prompt = (repo / "prompts" / "resume-interview.md").read_text(encoding="utf-8")
    first = "Start the resume interview."
    if (repo / "profile" / "old-resume.txt").exists():
        first += " My old resume is in profile/old-resume.txt."
    if updating:
        first += " I already have profile/facts.json; help me update it."
    # --restricted removes command-running tools and confines file tools to this folder;
    # --tools keeps only Read/Edit/Write; --strict-mcp-config drops the user's MCP servers;
    # manual mode means anything outside profile/ still needs the user's explicit yes.
    return ["claude", "--restricted", "--tools", "Read,Edit,Write", "--strict-mcp-config",
            "--permission-mode", "manual", "--append-system-prompt", prompt,
            "--allowedTools", *ALLOWED, "--disallowedTools", *DENIED, "--", first]


def import_old_resume(src, profile_dir, run=subprocess.run):
    """Convert an old PDF/DOCX/TXT resume to profile/old-resume.txt so Claude can read it."""
    src, out = Path(src), Path(profile_dir) / "old-resume.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    ext = src.suffix.lower()
    if ext == ".pdf":
        run(["pdftotext", "-layout", str(src), str(out)], check=True)
    elif ext in (".docx", ".doc", ".rtf", ".odt"):
        run(["textutil", "-convert", "txt", "-output", str(out), str(src)], check=True)
    elif ext in (".txt", ".md"):
        shutil.copyfile(src, out)
    else:
        raise ValueError(f"Can't read {ext} files. Use PDF, Word or plain text.")
    return out
