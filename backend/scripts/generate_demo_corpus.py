"""Generate a READABLE synthetic KMRL corpus for the demo archive.

Different job from scripts/generate_dataset.py: that one writes JSONL rows to
train and evaluate the classifier. This one writes documents a human opens —
PDF, DOCX, TXT and MD, with letterheads, reference numbers and signatures —
so the Documents register on the projector looks like a real KMRL archive
instead of a folder of text blobs.

Every document is fictional. Names, asset ids, amounts and dates are invented
by the local model; nothing here derives from a real KMRL document, and no
personal file of the operator's ever enters this corpus.

Output (default data/demo_corpus/, kept OUT of data/samples so the original
demo's seed set is untouched):
    KMRL-SAF-CIR-2026-014_platform_screen_door_override.pdf
    KMRL-MTN-RPT-2026-088_track_geometry_quarterly.docx
    ...

Usage (Ollama must be running):
    python scripts/generate_demo_corpus.py                  # all documents
    python scripts/generate_demo_corpus.py --only Safety    # one department
    python scripts/generate_demo_corpus.py --force          # regenerate
    python scripts/generate_demo_corpus.py --deliver        # + copy to inbox
"""
import argparse
import html
import re
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings  # noqa: E402
from app.pipeline.llm import chat  # noqa: E402

ROOT = Path(settings.samples_dir).parent          # <project>/data
OUT_DIR = ROOT / "demo_corpus"

CHROME = ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")

DEPT_CODE = {
    "Engineering": "ENG", "Operations": "OPS", "Maintenance": "MTN",
    "Safety": "SAF", "Finance": "FIN", "HR": "HRD",
    "Procurement": "PRC", "Legal": "LGL", "Administration": "ADM",
}
TYPE_CODE = {
    "Report": "RPT", "Circular": "CIR", "Invoice": "INV", "Drawing": "DRG",
    "Manual": "MAN", "Correspondence": "COR", "MinutesOfMeeting": "MOM",
    "Policy": "POL", "Tender": "TND",
}

# The corpus. Chosen so every rail of the demo has something to show: nine
# departments, eight document types, four file formats, and a few documents
# that deliberately touch the same asset (the Aluva platform screen doors) so
# search and Ask have something to actually connect across departments.
DOCS: list[dict] = [
    dict(dept="Safety", type="Circular", fmt="pdf", seq=14,
         slug="platform_screen_door_override", issued="2026-06-30",
         sign="Vinod Raghavan, Chief Safety Officer",
         title="Revised Procedure for Manual Override of Platform Screen Doors",
         subject="revised procedure for manual override of platform screen "
                 "doors at Aluva station after the June inspection"),
    dict(dept="Maintenance", type="Report", fmt="docx", seq=88,
         slug="track_geometry_quarterly", issued="2026-04-22",
         sign="Deepa Nair, Senior Maintenance Engineer",
         title="Quarterly Track Geometry Recording Run — Aluva to Muttom",
         subject="quarterly track geometry recording run over the Aluva to "
                 "Muttom section, with tamping recommendations"),
    dict(dept="Engineering", type="Report", fmt="pdf", seq=41,
         slug="psd_actuator_failure_analysis", issued="2026-06-25",
         sign="Suresh Pillai, Deputy Chief Engineer (Systems)",
         title="Root Cause Analysis: Repeated PSD Actuator Failures at Aluva",
         subject="root cause analysis of repeated pneumatic actuator "
                 "failures on platform screen doors at Aluva"),
    dict(dept="Operations", type="MinutesOfMeeting", fmt="docx", seq=27,
         slug="weekly_operations_review", issued="2026-10-06",
         sign="Lekshmi Menon, Deputy General Manager (Operations)",
         title="Minutes of the Weekly Operations Review",
         subject="weekly operations review covering headway during the "
                 "Gandhi Jayanti weekend rush, one signalling delay and PSD availability"),
    dict(dept="Procurement", type="Tender", fmt="pdf", seq=9,
         slug="psd_spares_two_year_supply",
         sign="Thomas Varghese, General Manager (Procurement)",
         title="Tender Notice: Two-Year Supply of Platform Screen Door Spares",
         subject="tender notice for a two-year supply contract for platform "
                 "screen door spares and consumables"),
    dict(dept="Finance", type="Invoice", fmt="pdf", seq=203,
         slug="traction_energy_august", issued="2026-09-15",
         sign="R. Balakrishnan, Assistant Executive Engineer, KSEB",
         title="Invoice — Traction Energy Charges for August 2026",
         subject="monthly invoice from the state electricity board for "
                 "traction energy drawn in August, with a demand surcharge"),
    dict(dept="HR", type="Circular", fmt="txt", seq=55,
         slug="station_staff_shift_roster",
         sign="Anjali Thomas, Senior Officer (Human Resources)",
         title="Revised Shift Roster and Overtime Claim Procedure",
         subject="revised shift roster and overtime claim procedure for "
                 "station controllers during the festival period"),
    dict(dept="Legal", type="Correspondence", fmt="docx", seq=6,
         slug="contractor_claim_response",
         sign="Praveen Mathew, Company Secretary and Chief Legal Officer",
         title="Reply to Claim for Extension of Time — Depot Workshop Extension",
         subject="reply to a contractor's claim for extension of time on the "
                 "depot workshop extension, citing the contract clauses"),
    dict(dept="Administration", type="Circular", fmt="txt", seq=31,
         slug="office_records_retention", issued="2026-03-01",
         sign="Sunitha Joseph, Deputy General Manager (Administration)",
         title="Records Retention and File Weeding Schedule",
         subject="records retention and file weeding schedule for station "
                 "and headquarters offices"),
    dict(dept="Engineering", type="Manual", fmt="md", seq=12,
         slug="psd_maintenance_procedure",
         sign="Arun Krishnan, Senior Engineer (PSD Systems)",
         title="Platform Screen Door Sliding Units — Maintenance Procedure",
         subject="maintenance procedure extract for platform screen door "
                 "sliding units: inspection intervals and torque settings"),
    dict(dept="Safety", type="Report", fmt="pdf", seq=19,
         slug="near_miss_investigation_muttom",
         sign="Nisha Abraham, Safety Investigation Officer",
         title="Investigation Report: Near Miss During Shunting at Muttom Depot",
         subject="investigation into a near miss at Muttom depot where a "
                 "shunting move was authorised over an occupied road"),
    dict(dept="Operations", type="Circular", fmt="txt", seq=63,
         slug="revised_first_train_timings", issued="2026-03-02",
         sign="Rajeev Menon, Chief Operations Officer",
         title="Revised First and Last Train Timings — Aluva Line",
         subject="revised first and last train timings on the Aluva line "
                 "with effect from the coming month"),
]

_SYSTEM = (
    "You write realistic INTERNAL documents for Kochi Metro Rail Limited "
    "(KMRL), an Indian metro operator headquartered in Kochi, Kerala. The "
    "documents are entirely fictional: invent officer names, dates, asset "
    "ids, section numbers and amounts. Never state or hint that the document "
    "is fictional, and never add commentary before or after it. Write the "
    "document body only — no letterhead, no reference number line, no title "
    "line: those are added by the template."
)

_SHAPE = {
    "Circular": "Open with the purpose in one sentence, then numbered "
                "instructions (4-7 of them), then who to contact. End with a "
                "distribution list.",
    "Report": "Use headings: Background, Observations, Analysis, "
              "Recommendations. Include at least one small markdown table of "
              "readings or counts.",
    "MinutesOfMeeting": "Start with attendees (5-6 fictional names with "
                        "designations), then numbered agenda items, each with "
                        "a decision and an action owner with a target date.",
    "Tender": "Include scope of supply, eligibility criteria, earnest money "
              "deposit, and a schedule table of key dates.",
    "Invoice": "Include a line-item markdown table with quantities, unit "
               "rates and amounts, a subtotal, GST at 18 percent, and the "
               "total in figures and words. Add payment terms.",
    "Correspondence": "Write as a formal letter: reference to the earlier "
                      "communication, the position taken, the clauses relied "
                      "on, and the action expected, with a deadline.",
    "Manual": "Write as a procedure extract: numbered steps, a small table "
              "of intervals or settings, and clearly flagged cautions.",
    "Policy": "Numbered clauses with scope, responsibility and review cycle.",
}


def draft(doc: dict) -> str:
    shape = _SHAPE.get(doc["type"], "Use clear numbered sections.")
    prompt = (
        f"Write a fictional KMRL internal document.\n"
        f"Issuing department: {doc['dept']}\n"
        f"Document type: {doc['type']}\n"
        f"Subject: {doc['subject']}\n"
        f"Structure: {shape}\n"
        "Mark every section heading as a markdown heading with '## '.\n"
        "Length: 300-450 words. Use Indian rail and Kerala context "
        "(stations such as Aluva, Muttom depot, Edappally, Palarivattom; "
        "amounts in rupees; dates in 2026).\n"
        # Left to itself the model signs almost everything "Rajesh Kumar",
        # and one person signing as safety officer, maintenance engineer and
        # HR officer is the kind of detail a panel notices on a projector.
        f"Sign off as: {doc['sign']}.\n"
        "Output only the document body in markdown."
    )
    return chat(prompt, system=_SYSTEM, temperature=0.85).strip()


def ref_no(doc: dict) -> str:
    return (f"KMRL/{DEPT_CODE[doc['dept']]}/{TYPE_CODE[doc['type']]}/"
            f"2026/{doc['seq']:03d}")


def filename(doc: dict) -> str:
    return (f"KMRL-{DEPT_CODE[doc['dept']]}-{TYPE_CODE[doc['type']]}"
            f"-2026-{doc['seq']:03d}_{doc['slug']}.{doc['fmt']}")


def title_of(doc: dict) -> str:
    return doc["title"]


def issue_date(doc: dict) -> str:
    # `issued` pins the letterhead date to the dates the body talks about;
    # without it a circular could be dated after its own deadlines.
    if doc.get("issued"):
        return date.fromisoformat(doc["issued"]).strftime("%d %B 2026")
    day = (doc["seq"] % 27) + 1
    month = (doc["seq"] % 8) + 1
    return date(2026, month, day).strftime("%d %B 2026")


# The model writes some section headers as "**Observations**" rather than
# "## Observations". Rendered literally those collapse into ordinary
# paragraphs and the document loses its structure, so treat a short, fully
# bold line as the heading it plainly is.
_BOLD_LINE = re.compile(r"^\*\*(.{2,70}?)\*\*:?$")

# ...and more often it writes them as a bare line with no marker at all
# ("Observations" on its own, then the paragraph). Guessing from shape alone
# would promote signature lines and one-line paragraphs, so match against the
# vocabulary these documents actually use instead.
_SECTION_WORDS = {
    "background", "introduction", "purpose", "scope", "scope of supply",
    "observations", "findings", "analysis", "discussion", "conclusion",
    "recommendations", "action taken", "action items", "next steps",
    "eligibility", "eligibility criteria", "earnest money deposit",
    "schedule", "key dates", "attendees", "present", "agenda", "decisions",
    "payment terms", "terms and conditions", "distribution",
    "distribution list", "references", "annexure", "cautions", "procedure",
    "steps", "materials", "tools required", "safety precautions",
    "responsibility", "review cycle", "instructions", "summary",
    "inspection intervals", "torque settings", "definitions",
}


def _as_heading(line: str) -> str | None:
    stripped = line.strip()
    m = _BOLD_LINE.match(stripped)
    if m:
        return m.group(1).strip()
    bare = stripped.rstrip(":").strip()
    if bare.lower() in _SECTION_WORDS and len(bare.split()) <= 4:
        return bare
    return None


# --- renderers -------------------------------------------------------------

def _strip_md(text: str) -> str:
    """Markdown -> readable plain text, keeping tables aligned enough to read."""
    out = []
    for line in text.splitlines():
        line = re.sub(r"^#{1,6}\s*", "", line)
        line = re.sub(r"\*\*(.+?)\*\*", r"\1", line)
        line = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*", r"\1", line)
        out.append(line)
    return "\n".join(out)


def render_txt(doc: dict, body: str, path: Path) -> None:
    head = (
        "KOCHI METRO RAIL LIMITED\n"
        f"{doc['dept']} Department\n"
        f"{'-' * 68}\n"
        f"Ref: {ref_no(doc)}\n"
        f"Date: {issue_date(doc)}\n\n"
        f"{title_of(doc).upper()}\n\n"
    )
    path.write_text(head + _strip_md(body) + "\n", encoding="utf-8")


def render_md(doc: dict, body: str, path: Path) -> None:
    head = (
        "# Kochi Metro Rail Limited\n\n"
        f"**{doc['dept']} Department**\n\n"
        f"Ref: `{ref_no(doc)}`  \n"
        f"Date: {issue_date(doc)}\n\n"
        f"## {title_of(doc)}\n\n"
    )
    path.write_text(head + body + "\n", encoding="utf-8")


def render_docx(doc: dict, body: str, path: Path) -> None:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt

    d = Document()
    org = d.add_paragraph()
    org.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = org.add_run("KOCHI METRO RAIL LIMITED")
    run.bold = True
    run.font.size = Pt(15)
    sub = d.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub.add_run(f"{doc['dept']} Department").italic = True

    meta = d.add_paragraph()
    meta.add_run(f"Ref: {ref_no(doc)}\n").bold = True
    meta.add_run(f"Date: {issue_date(doc)}")

    d.add_heading(title_of(doc), level=1)

    table_buf: list[list[str]] = []

    def flush_table() -> None:
        if not table_buf:
            return
        cols = max(len(r) for r in table_buf)
        t = d.add_table(rows=0, cols=cols)
        t.style = "Table Grid"
        for i, row in enumerate(table_buf):
            cells = t.add_row().cells
            for j in range(cols):
                cells[j].text = row[j] if j < len(row) else ""
                if i == 0:
                    for p in cells[j].paragraphs:
                        for r in p.runs:
                            r.bold = True
        table_buf.clear()

    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("|") and stripped.endswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if all(set(c) <= set("-: ") for c in cells):
                continue
            table_buf.append(cells)
            continue
        flush_table()
        if not stripped:
            continue
        if stripped.startswith("#"):
            level = min(len(stripped) - len(stripped.lstrip("#")), 4)
            d.add_heading(_strip_md(stripped), level=max(level, 2))
        elif _as_heading(stripped):
            d.add_heading(_as_heading(stripped), level=2)
        elif re.match(r"^[-*]\s+", stripped):
            d.add_paragraph(_strip_md(stripped[2:]), style="List Bullet")
        elif re.match(r"^\d+[.)]\s+", stripped):
            d.add_paragraph(_strip_md(re.sub(r"^\d+[.)]\s+", "", stripped)),
                            style="List Number")
        else:
            d.add_paragraph(_strip_md(stripped))
    flush_table()
    d.save(path)


def _md_to_html(body: str) -> str:
    """Small markdown subset -> HTML. Enough for headings, lists and tables."""
    lines = body.splitlines()
    out: list[str] = []
    i = 0
    list_tag: str | None = None

    def close_list() -> None:
        nonlocal list_tag
        if list_tag:
            out.append(f"</{list_tag}>")
            list_tag = None

    def inline(s: str) -> str:
        s = html.escape(s)
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*", r"<em>\1</em>", s)
        return s

    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("|") and line.endswith("|"):
            close_list()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(set(c) <= set("-: ") for c in cells):
                    rows.append(cells)
                i += 1
            if rows:
                out.append("<table>")
                head, *rest = rows
                out.append("<thead><tr>"
                           + "".join(f"<th>{inline(c)}</th>" for c in head)
                           + "</tr></thead><tbody>")
                for r in rest:
                    out.append("<tr>" + "".join(f"<td>{inline(c)}</td>"
                                                for c in r) + "</tr>")
                out.append("</tbody></table>")
            continue
        if not line:
            # A blank line between two list items must NOT close the list:
            # closing it opens a fresh <ol> and the numbering restarts at 1,
            # which is exactly how a real circular does not look. Peek at the
            # next non-blank line and keep the list open if it continues.
            nxt = next((l.strip() for l in lines[i + 1:] if l.strip()), "")
            same = ((list_tag == "ol" and re.match(r"^\d+[.)]\s+", nxt))
                    or (list_tag == "ul" and re.match(r"^[-*]\s+", nxt)))
            if not same:
                close_list()
        elif line.startswith("#"):
            close_list()
            level = min(len(line) - len(line.lstrip("#")), 4)
            out.append(f"<h{max(level, 2)}>{inline(line.lstrip('# '))}"
                       f"</h{max(level, 2)}>")
        elif _as_heading(line):
            close_list()
            out.append(f"<h2>{inline(_as_heading(line))}</h2>")
        elif re.match(r"^[-*]\s+", line):
            if list_tag != "ul":
                close_list()
                out.append("<ul>")
                list_tag = "ul"
            out.append(f"<li>{inline(line[2:])}</li>")
        elif re.match(r"^\d+[.)]\s+", line):
            if list_tag != "ol":
                close_list()
                out.append("<ol>")
                list_tag = "ol"
            out.append(f"<li>{inline(re.sub(r'^\d+[.)]\s+', '', line))}</li>")
        else:
            close_list()
            out.append(f"<p>{inline(line)}</p>")
        i += 1
    close_list()
    return "\n".join(out)


_PDF_CSS = """
@page { size: A4; margin: 20mm 18mm 18mm 18mm; }
* { box-sizing: border-box; }
body { font-family: "Times New Roman", Georgia, serif; font-size: 11.5pt;
       color: #14181d; line-height: 1.5; margin: 0; }
.letterhead { text-align: center; border-bottom: 2.5px solid #0b6b4f;
              padding-bottom: 8px; margin-bottom: 4px; }
.org { font-family: Helvetica, Arial, sans-serif; font-size: 17pt;
       font-weight: 700; letter-spacing: .04em; color: #0b6b4f; }
.unit { font-family: Helvetica, Arial, sans-serif; font-size: 9.5pt;
        letter-spacing: .16em; text-transform: uppercase; color: #4a5560;
        margin-top: 3px; }
.rule { border-bottom: 1px solid #0b6b4f; margin-bottom: 16px; }
.meta { display: flex; justify-content: space-between;
        font-family: Helvetica, Arial, sans-serif; font-size: 9.5pt;
        color: #3a444e; margin-bottom: 18px; }
h1 { font-family: Helvetica, Arial, sans-serif; font-size: 13pt;
     text-align: center; text-transform: uppercase; letter-spacing: .03em;
     margin: 0 0 18px; }
h2 { font-family: Helvetica, Arial, sans-serif; font-size: 11pt;
     margin: 16px 0 6px; color: #0b3a2c; }
h3 { font-family: Helvetica, Arial, sans-serif; font-size: 10.5pt;
     margin: 12px 0 4px; }
p { margin: 0 0 8px; text-align: justify; }
ul, ol { margin: 0 0 10px 0; padding-left: 22px; }
li { margin-bottom: 4px; }
table { border-collapse: collapse; width: 100%; margin: 10px 0 14px;
        font-size: 10pt; }
th, td { border: 1px solid #b9c2ca; padding: 5px 7px; text-align: left; }
th { background: #eef4f1; font-family: Helvetica, Arial, sans-serif; }
.footer { margin-top: 26px; border-top: 1px solid #ccd4da; padding-top: 6px;
          font-family: Helvetica, Arial, sans-serif; font-size: 8pt;
          color: #7a848d; display: flex; justify-content: space-between; }
"""


def render_pdf(doc: dict, body: str, path: Path) -> None:
    page = f"""<!doctype html><html><head><meta charset="utf-8">
<title>{html.escape(title_of(doc))}</title><style>{_PDF_CSS}</style></head>
<body>
<div class="letterhead">
  <div class="org">KOCHI METRO RAIL LIMITED</div>
  <div class="unit">{html.escape(doc['dept'])} Department &middot; Kochi, Kerala</div>
</div>
<div class="rule"></div>
<div class="meta"><span>Ref: {ref_no(doc)}</span>
<span>Date: {issue_date(doc)}</span></div>
<h1>{html.escape(title_of(doc))}</h1>
{_md_to_html(body)}
<div class="footer"><span>{ref_no(doc)}</span>
<span>Internal &middot; Not for circulation outside KMRL</span></div>
</body></html>"""
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "doc.html"
        src.write_text(page, encoding="utf-8")
        subprocess.run(
            [CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer",
             f"--print-to-pdf={path}", src.as_uri()],
            check=True, capture_output=True, timeout=120)


RENDERERS = {"pdf": render_pdf, "docx": render_docx,
             "txt": render_txt, "md": render_md}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT_DIR))
    ap.add_argument("--only", help="generate one department only")
    ap.add_argument("--force", action="store_true",
                    help="regenerate documents that already exist")
    ap.add_argument("--rerender", action="store_true",
                    help="rebuild files from the cached drafts, no LLM calls")
    ap.add_argument("--deliver", metavar="INBOX",
                    help="also copy the finished corpus into this inbox")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if not Path(CHROME).exists():
        print(f"!! Chrome not found at {CHROME} — PDFs cannot be rendered")

    if args.rerender:
        args.force = True
    todo = [d for d in DOCS if not args.only or d["dept"] == args.only]
    made = 0
    for n, doc in enumerate(todo, 1):
        path = out / filename(doc)
        if path.exists() and not args.force:
            print(f"[{n}/{len(todo)}] skip (exists)  {path.name}")
            continue
        print(f"[{n}/{len(todo)}] {doc['dept']}/{doc['type']} -> {path.name}",
              flush=True)
        # The drafted markdown is cached beside the corpus so that fixing a
        # renderer costs nothing: --rerender rebuilds every file from these
        # without going near the model again.
        cache = out / ".raw" / f"{path.stem}.md"
        if args.rerender and cache.exists():
            body = cache.read_text(encoding="utf-8")
        else:
            body = draft(doc)
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(body, encoding="utf-8")
        RENDERERS[doc["fmt"]](doc, body, path)
        made += 1
        print(f"          {path.stat().st_size / 1024:.1f} KB", flush=True)

    print(f"\n{made} document(s) written to {out}")
    if args.deliver:
        inbox = Path(args.deliver)
        inbox.mkdir(parents=True, exist_ok=True)
        for doc in todo:
            src = out / filename(doc)
            if src.exists():
                (inbox / src.name).write_bytes(src.read_bytes())
        print(f"delivered {len(todo)} document(s) to {inbox}")


if __name__ == "__main__":
    main()
