"""The user's resume versions, as the board shows them.

Copyright (c) 2026 Kerk Gerald Quinamot. MIT License.
"""
import json
from pathlib import Path

from .render import file_stem


def versions(root):
    try:
        resume = json.loads((Path(root) / "profile" / "resume.json").read_text())
        return [{"key": v["key"], "title": v.get("title", ""), "file": file_stem(resume, v) + ".pdf"}
                for v in resume.get("versions") or []]
    except (OSError, ValueError, KeyError, TypeError):
        return []
