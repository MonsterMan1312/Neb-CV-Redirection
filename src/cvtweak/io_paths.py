from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path


def project_root(cwd: Path | None = None) -> Path:
    return (cwd or Path.cwd()).resolve()


def masters_dir(root: Path | None = None) -> Path:
    return project_root(root) / "masters"


def config_dir(root: Path | None = None) -> Path:
    return project_root(root) / "config"


def output_dir(root: Path | None = None) -> Path:
    return project_root(root) / "output"


def cv_master_path(root: Path | None = None) -> Path:
    return masters_dir(root) / "cv.md"


def cover_letter_master_path(root: Path | None = None) -> Path:
    return masters_dir(root) / "cover-letter.md"


def profile_path(root: Path | None = None) -> Path:
    return config_dir(root) / "profile.yaml"


def slug_from_title(title: str) -> str:
    s = title.strip().lower()
    s = re.sub(r"[^a-z0-9]+", "_", s)
    return s.strip("_") or "untitled"


def run_output_dir(job_title: str, root: Path | None = None, when: datetime | None = None) -> Path:
    ts = (when or datetime.now()).strftime("%Y%m%d_%H%M")
    slug = slug_from_title(job_title)
    return output_dir(root) / f"{slug}_{ts}"


def truncate_requirements(text: str, max_chars: int = 24_000) -> tuple[str, bool]:
    if len(text) <= max_chars:
        return text, False
    return text[:max_chars], True
