# CV TWEAKER (cvtweak)

CLI tool that keeps canonical Markdown masters for your CV and cover letter, plus a YAML profile for your transition story, then uses the OpenAI API to produce tailored copies for a specific job posting.

## Setup

Requires Python 3.11+ and [Pandoc](https://pandoc.org/) on your PATH (used after each run to build `cv.pdf` and `cover-letter.pdf`). PDF output usually needs a LaTeX distribution (e.g. MacTeX, TeX Live) unless you configure another PDF engine.

```bash
cd "/path/to/CV TWEAKER"
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .
```

Copy `.env.example` to `.env` and set `OPENAI_API_KEY`. Optionally set `OPENAI_MODEL` (default: `gpt-4o-mini`). **Do not commit `.env`.**

## Usage

1. Initialize templates (once per project folder):

   ```bash
   cvtweak init
   ```

2. Edit `masters/cv.md`, `masters/cover-letter.md`, and `config/profile.yaml` with your real content.

3. Run a tweak. The usual flow is interactive: run `cvtweak` with no subcommand and answer the prompts for job title and requirements path (use `-` at the path prompt to read the job ad from stdin; end with Ctrl-D on Unix).

   For scripts or CI, use flags instead:

   ```bash
   cvtweak tweak --title "Junior IT Engineer" --requirements requirements.txt
   ```

   To pipe the ad text with flags, use `--requirements -` and write stdin (end with Ctrl-D on Unix).

Output appears under `output/<slug-from-title>_<YYYYMMDD_HHMM>/` as `cv.md`, `cover-letter.md`, and matching `cv.pdf` / `cover-letter.pdf` (via pandoc). Tailored text uses British English spelling.

## Extra exports with Pandoc

From an output folder you can still run pandoc yourself for other formats, for example:

```bash
pandoc cover-letter.md -o cover-letter.docx
```
