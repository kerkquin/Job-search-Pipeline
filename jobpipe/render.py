"""Turn profile/resume.json into .docx and .pdf files, then check the PDF.

Copyright (c) 2026 Kerk Gerald Quinamot. MIT License.
"""
import json, os, re, shutil, subprocess, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class RenderError(Exception):
    pass


def _slug(text):
    return "_".join(re.findall(r"[^\W_]+", text, re.UNICODE))


def file_stem(resume, version):
    stem = f"{_slug(resume['contact']['name'])}_{_slug(version['title'])}"
    same = [v for v in resume.get("versions", []) if v.get("title") == version.get("title")]
    return stem + f"_{_slug(version['key'])}" if len(same) > 1 else stem


def build(resume_path, out_dir, key, run=subprocess.run):
    resume = json.load(open(resume_path, encoding="utf-8"))
    version = next((v for v in resume["versions"] if v["key"] == key), None)
    if version is None:
        raise RenderError(f"no version '{key}' in {resume_path}")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    docx = out_dir / (file_stem(resume, version) + ".docx")
    p = run(["node", str(ROOT / "render" / "build_resume.js"), str(resume_path), key, str(docx)],
                       capture_output=True, text=True, cwd=ROOT)
    if p.returncode != 0 or not docx.exists():
        raise RenderError("Word file not made: " + (p.stderr.strip() or "node failed") + ". Run ./setup.")
    pdf = docx.with_suffix(".pdf")
    if pdf.exists():
        pdf.unlink()  # never report last run's PDF as new
    soffice = shutil.which("soffice") or "/Applications/LibreOffice.app/Contents/MacOS/soffice"
    profile = tempfile.mkdtemp(prefix="lo-")  # separate profile so an open LibreOffice window doesn't block us
    try:
        p = run([soffice, f"-env:UserInstallation=file://{profile}", "--headless", "--convert-to", "pdf",
                            "--outdir", str(out_dir), str(docx)], capture_output=True, text=True, timeout=180)
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        raise RenderError(f"PDF not made ({e.__class__.__name__}). Install LibreOffice: brew install --cask libreoffice")
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    if not pdf.exists():
        raise RenderError("PDF not made: " + (p.stderr.strip() or "LibreOffice gave no output"))
    return pdf


def pages_problem(pages, limit):
    if not pages:
        return "Couldn't count the PDF's pages. Open it and check it yourself."
    if pages > limit:
        return f"Pages: {pages}, your limit is {limit}. Cut the weakest bullets, not the font size."
    return None


def check_pdf(pdf, limit, resume, version):
    problems = []
    info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout
    m = re.search(r"Pages:\s+(\d+)", info)
    pp = pages_problem(int(m.group(1)) if m else None, limit)
    if pp:
        problems.append(pp)
    text = " ".join(subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, text=True).stdout.split())
    must = [resume["contact"].get("name", ""), resume["contact"].get("email", "")] + [r["company"] for r in version.get("roles", [])]
    for s in must:
        if s and " ".join(s.split()) not in text:
            problems.append(f"'{s}' can't be read as text in the PDF; an applicant tracking system would miss it.")
    return problems
