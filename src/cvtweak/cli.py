from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import typer
import yaml

from cvtweak import io_paths, llm_client, prompts

app = typer.Typer(help="Tailor CV and cover letter Markdown from masters + job spec.")

PROFILE_TEMPLATE = """# Edit these fields — used on every tweak run
transition_story: >
  Brief honest narrative: your background, specialism, and why you are moving into roles like the one you apply for.
years_game_dev: 0
specialism: "Your core strength (e.g. tools programming, networking, build systems)"
tone: "professional and direct"
"""

CV_TEMPLATE = """# Your Name

**Location** · **email@example.com** · **phone**

## Summary
One short paragraph. Facts only.

## Experience
### Role — Company — Dates
- Bullet points from real work.

## Education
- Degree, institution, year

## Skills
- List skills that appear in your real experience.
"""

COVER_TEMPLATE = """Dear Hiring Manager,

Opening paragraph referencing the role and your genuine interest, grounded in facts from your CV.

Body: connect 1–2 relevant themes from your experience to the type of role, without inventing details.

Closing and sign-off,

Your Name
"""


@app.command()
def init(
    root: Path | None = typer.Option(
        None,
        "--root",
        "-r",
        help="Project root (default: current working directory)",
        file_okay=False,
        dir_okay=True,
        resolve_path=True,
    ),
) -> None:
    """Create masters/, config/profile.yaml, and starter templates if missing."""
    r = (root or Path.cwd()).resolve()
    m = io_paths.masters_dir(r)
    c = io_paths.config_dir(r)
    m.mkdir(parents=True, exist_ok=True)
    c.mkdir(parents=True, exist_ok=True)

    cv_p = io_paths.cv_master_path(r)
    cl_p = io_paths.cover_letter_master_path(r)
    prof_p = io_paths.profile_path(r)

    created: list[str] = []
    if not cv_p.exists():
        cv_p.write_text(CV_TEMPLATE, encoding="utf-8")
        created.append(str(cv_p))
    if not cl_p.exists():
        cl_p.write_text(COVER_TEMPLATE, encoding="utf-8")
        created.append(str(cl_p))
    if not prof_p.exists():
        prof_p.write_text(PROFILE_TEMPLATE, encoding="utf-8")
        created.append(str(prof_p))

    if created:
        typer.echo("Created:\n  " + "\n  ".join(created))
    else:
        typer.echo("Nothing to create; masters and profile already exist.")


def _normalize_output_markdown(text: str) -> str:
    """Replace em dashes in written outputs; they read as stiff or model-like on CVs."""
    return text.replace("\u2014", " - ")


def _read_text(path: Path, label: str) -> str:
    if not path.is_file():
        raise typer.BadParameter(f"{label} not found: {path}")
    return path.read_text(encoding="utf-8")


def _load_profile(raw: str) -> dict:
    data = yaml.safe_load(raw)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise typer.BadParameter("profile.yaml must be a mapping at the top level")
    return data


def _pandoc_pdf_engine_args() -> list[str]:
    """Return extra pandoc args for PDF, or raise if no engine is available."""
    for exe, extra in (
        ("pdflatex", []),
        ("xelatex", ["--pdf-engine", "xelatex"]),
        ("lualatex", ["--pdf-engine", "lualatex"]),
        ("typst", ["--pdf-engine", "typst"]),
    ):
        if shutil.which(exe):
            return extra
    raise SystemExit(
        "No PDF engine on PATH. Install LaTeX (e.g. `brew install --cask basictex` "
        "and add /Library/TeX/texbin to PATH) or Typst (`brew install typst`), "
        "or use the .md files only."
    )


def _pandoc_markdown_to_pdf(md_path: Path) -> None:
    if shutil.which("pandoc") is None:
        raise SystemExit(
            "pandoc is not installed or not on PATH. Install Pandoc "
            "(https://pandoc.org/) to generate PDFs, or use the .md files only."
        )
    pdf_path = md_path.with_suffix(".pdf")
    cmd = ["pandoc", str(md_path), "-o", str(pdf_path), *_pandoc_pdf_engine_args()]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        msg = (result.stderr or result.stdout or "").strip()
        raise SystemExit(
            f"pandoc failed for {md_path.name}"
            + (f":\n{msg}" if msg else ". Check that a PDF engine (e.g. LaTeX) is installed.")
        )


def _run_tweak(title: str, requirements: Path, root: Path | None) -> None:
    """Resolve root, read inputs, call LLM, write Markdown and PDFs."""
    r = (root or Path.cwd()).resolve()

    cv_master = _read_text(io_paths.cv_master_path(r), "CV master")
    cover_master = _read_text(io_paths.cover_letter_master_path(r), "Cover letter master")
    profile_raw = _read_text(io_paths.profile_path(r), "Profile")
    profile_dict = _load_profile(profile_raw)

    if str(requirements) == "-":
        req_text = sys.stdin.read()
    else:
        req_text = requirements.read_text(encoding="utf-8")
    req_used, truncated = io_paths.truncate_requirements(req_text)
    if truncated:
        typer.echo(
            typer.style(
                f"Warning: requirements truncated to {len(req_used)} characters.",
                fg=typer.colors.YELLOW,
            ),
            err=True,
        )

    profile_yaml = yaml.dump(profile_dict, default_flow_style=False, allow_unicode=True)

    client = llm_client.get_client()
    model = llm_client.default_model()
    typer.echo(f"Using model: {model}")

    user_cv = prompts.user_cv_block(
        job_title=title,
        requirements=req_used,
        profile_yaml=profile_yaml,
        master_cv=cv_master,
        truncated=truncated,
    )
    typer.echo("Generating CV…")
    cv_out = llm_client.complete_markdown(
        client, system=prompts.SYSTEM_CV, user=user_cv, model=model
    )

    user_cl = prompts.user_cover_block(
        job_title=title,
        requirements=req_used,
        profile_yaml=profile_yaml,
        master_cover=cover_master,
        truncated=truncated,
    )
    typer.echo("Generating cover letter…")
    cl_out = llm_client.complete_markdown(
        client, system=prompts.SYSTEM_COVER, user=user_cl, model=model
    )

    out_dir = io_paths.run_output_dir(title, root=r)
    out_dir.mkdir(parents=True, exist_ok=True)
    cv_md = out_dir / "cv.md"
    cl_md = out_dir / "cover-letter.md"
    cv_md.write_text(_normalize_output_markdown(cv_out) + "\n", encoding="utf-8")
    cl_md.write_text(_normalize_output_markdown(cl_out) + "\n", encoding="utf-8")

    typer.echo("Building PDFs with pandoc…")
    _pandoc_markdown_to_pdf(cv_md)
    _pandoc_markdown_to_pdf(cl_md)

    typer.echo(
        typer.style(
            f"Wrote:\n  {cv_md}\n  {cl_md}\n  {cv_md.with_suffix('.pdf')}\n  {cl_md.with_suffix('.pdf')}",
            fg=typer.colors.GREEN,
        )
    )


@app.callback(invoke_without_command=True)
def _main(ctx: typer.Context) -> None:
    if ctx.invoked_subcommand is not None:
        return
    typer.echo(
        "Tip: run `cvtweak init` to set up templates, or `cvtweak tweak --help` for flag-based use."
    )
    while True:
        title = typer.prompt("Job title").strip()
        if title:
            break
        typer.echo(typer.style("Job title cannot be empty.", fg=typer.colors.RED), err=True)
    requirements: Path
    while True:
        raw = typer.prompt("Path to job requirements (file, or '-' for stdin)").strip()
        if raw == "-":
            requirements = Path("-")
            break
        candidate = Path(raw).expanduser().resolve()
        if candidate.is_file():
            requirements = candidate
            break
        typer.echo(
            typer.style(f"Not a file: {candidate}", fg=typer.colors.RED),
            err=True,
        )
    _run_tweak(title, requirements, root=None)


@app.command()
def tweak(
    title: str = typer.Option(..., "--title", "-t", help="Job title from the posting"),
    requirements: Path = typer.Option(
        ...,
        "--requirements",
        "-r",
        exists=True,
        dir_okay=False,
        readable=True,
        resolve_path=True,
        allow_dash=True,
        help="Path to job requirements, or '-' to read from stdin",
    ),
    root: Path | None = typer.Option(
        None,
        "--root",
        help="Project root (default: cwd)",
        file_okay=False,
        dir_okay=True,
        resolve_path=True,
    ),
) -> None:
    """Read masters + profile + requirements; call the LLM; write timestamped output."""
    _run_tweak(title, requirements, root)


if __name__ == "__main__":
    app()
