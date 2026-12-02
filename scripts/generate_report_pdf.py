"""Convert the submission Markdown report into a styled technical PDF with cover page & page numbers."""

from __future__ import annotations

import base64
import html
import re
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SUBMISSION_DIR = PROJECT_ROOT / "submission"
MD_PATH = SUBMISSION_DIR / "FlytBase_AI_Engineer_Assignment_Report.md"
HTML_PATH = SUBMISSION_DIR / "_report_render.html"
PDF_PATH = SUBMISSION_DIR / "FlytBase_AI_Engineer_Assignment_Report.pdf"
CHROME_PATH = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
EDGE_PATH = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")


def _img_to_data_uri(img_path: Path) -> str:
    data = img_path.read_bytes()
    b64 = base64.b64encode(data).decode("ascii")
    mime = "image/png" if img_path.suffix.lower() == ".png" else "image/jpeg"
    return f"data:{mime};base64,{b64}"


def _inline_md(text: str) -> str:
    escaped = html.escape(text)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"\*(.+?)\*", r"<em>\1</em>", escaped)
    escaped = re.sub(r"`(.+?)`", r"<code>\1</code>", escaped)
    return escaped


def md_to_html_body(md_text: str) -> str:
    lines = md_text.splitlines()
    out = []
    in_ul = False
    in_ol = False
    in_table = False
    table_header_done = False

    def close_lists():
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    def close_table():
        nonlocal in_table, table_header_done
        if in_table:
            out.append("</tbody></table>")
            in_table = False
            table_header_done = False

    # Skip top cover lines until first '---'
    body_lines = lines
    for i, ln in enumerate(lines):
        if ln.strip() == "---":
            body_lines = lines[i + 1 :]
            break

    for raw in body_lines:
        line = raw.rstrip()
        stripped = line.strip()

        if not stripped:
            close_lists()
            close_table()
            continue

        if stripped == "---":
            close_lists()
            close_table()
            out.append("<hr/>")
            continue

        # Image: ![alt](relative_path)
        img_match = re.match(r"^!\[(.*?)\]\((.+?)\)$", stripped)
        if img_match:
            close_lists()
            close_table()
            alt, rel = img_match.group(1), img_match.group(2)
            img_file = (SUBMISSION_DIR / rel).resolve()
            if img_file.exists():
                uri = _img_to_data_uri(img_file)
                out.append(
                    f'<figure><img src="{uri}" alt="{html.escape(alt)}"/><figcaption>{html.escape(alt)}</figcaption></figure>'
                )
            else:
                out.append(f"<p><em>[Missing image: {html.escape(rel)}]</em></p>")
            continue

        # Table row
        if stripped.startswith("|") and stripped.endswith("|"):
            close_lists()
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if all(re.match(r"^:?-{2,}:?$", c) for c in cells):
                table_header_done = True
                continue
            if not in_table:
                out.append("<table><thead><tr>")
                for c in cells:
                    out.append(f"<th>{_inline_md(c)}</th>")
                out.append("</tr></thead><tbody>")
                in_table = True
                table_header_done = False
            else:
                out.append("<tr>")
                for c in cells:
                    out.append(f"<td>{_inline_md(c)}</td>")
                out.append("</tr>")
            continue
        else:
            close_table()

        # Headings
        if stripped.startswith("### "):
            close_lists()
            out.append(f"<h3>{_inline_md(stripped[4:])}</h3>")
            continue
        if stripped.startswith("## "):
            close_lists()
            out.append(f"<h2>{_inline_md(stripped[3:])}</h2>")
            continue
        if stripped.startswith("# "):
            close_lists()
            out.append(f"<h1>{_inline_md(stripped[2:])}</h1>")
            continue

        # Blockquote
        if stripped.startswith("> "):
            close_lists()
            out.append(f"<blockquote>{_inline_md(stripped[2:])}</blockquote>")
            continue

        # Unordered list
        if stripped.startswith("- "):
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{_inline_md(stripped[2:])}</li>")
            continue

        # Ordered list
        ol_match = re.match(r"^(\d+)\.\s+(.+)$", stripped)
        if ol_match:
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{_inline_md(ol_match.group(2))}</li>")
            continue

        close_lists()
        out.append(f"<p>{_inline_md(stripped)}</p>")

    close_lists()
    close_table()
    return "\n".join(out)


def build_full_html(body_html: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>FlytBase AI Engineer Assignment Report</title>
<style>
  @page {{
    size: A4;
    margin: 18mm 16mm 18mm 16mm;
    @bottom-right {{
      content: "Page " counter(page) " of " counter(pages);
      font-family: 'Segoe UI', Arial, sans-serif;
      font-size: 9pt;
      color: #64748b;
    }}
    @bottom-left {{
      content: "FlytBase AI Engineer Assignment — Drone Security Analyst Agent";
      font-family: 'Segoe UI', Arial, sans-serif;
      font-size: 9pt;
      color: #64748b;
    }}
  }}
  @page :first {{
    @bottom-right {{ content: none; }}
    @bottom-left {{ content: none; }}
  }}
  body {{
    font-family: 'Segoe UI', Arial, sans-serif;
    color: #1e293b;
    font-size: 10.2pt;
    line-height: 1.52;
    margin: 0;
  }}
  .cover-page {{
    page-break-after: always;
    background: linear-gradient(155deg, #0b111a 0%, #102033 65%, #162e49 100%);
    color: #f8fafc;
    padding: 58mm 20mm 30mm 20mm;
    border-radius: 8px;
    min-height: 225mm;
    box-sizing: border-box;
  }}
  .cover-badge {{
    display: inline-block;
    border: 1px solid #38bdf8;
    color: #38bdf8;
    padding: 4px 12px;
    border-radius: 999px;
    font-size: 9pt;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    margin-bottom: 18px;
  }}
  .cover-title {{
    font-size: 27pt;
    font-weight: 700;
    line-height: 1.18;
    margin: 0 0 14px 0;
    color: #ffffff;
  }}
  .cover-subtitle {{
    font-size: 13pt;
    color: #cbd5e1;
    margin: 0 0 36px 0;
    line-height: 1.45;
  }}
  .cover-meta {{
    border-top: 1px solid #334155;
    padding-top: 18px;
    font-size: 10pt;
    color: #94a3b8;
    line-height: 1.7;
  }}
  h1, h2 {{
    color: #0f172a;
    border-bottom: 2px solid #e2e8f0;
    padding-bottom: 4px;
    margin-top: 22px;
    page-break-after: avoid;
  }}
  h3 {{
    color: #1e3a5f;
    margin-top: 14px;
    page-break-after: avoid;
  }}
  p, li {{
    color: #1e293b;
  }}
  code {{
    background: #f1f5f9;
    color: #0f172a;
    padding: 1px 5px;
    border-radius: 4px;
    font-family: Consolas, monospace;
    font-size: 9pt;
  }}
  blockquote {{
    border-left: 4px solid #0284c7;
    background: #f0f9ff;
    padding: 10px 14px;
    margin: 12px 0;
    color: #0c4a6e;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 12px 0 16px 0;
    font-size: 9pt;
    page-break-inside: avoid;
  }}
  th, td {{
    border: 1px solid #cbd5e1;
    padding: 6px 8px;
    text-align: left;
    vertical-align: top;
  }}
  th {{
    background-color: #0f172a;
    color: #f8fafc;
    font-weight: 600;
  }}
  tr:nth-child(even) td {{
    background-color: #f8fafc;
  }}
  figure {{
    margin: 14px 0 18px 0;
    text-align: center;
    page-break-inside: avoid;
  }}
  figure img {{
    max-width: 100%;
    max-height: 135mm;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
  }}
  figcaption {{
    font-size: 8.8pt;
    color: #475569;
    margin-top: 5px;
    font-style: italic;
  }}
  hr {{
    border: none;
    border-top: 1px solid #e2e8f0;
    margin: 18px 0;
  }}
</style>
</head>
<body>
  <div class="cover-page">
    <div class="cover-badge">FlytBase AI Engineer Assignment</div>
    <div class="cover-title">Drone Security Analyst Agent</div>
    <div class="cover-subtitle">
      Autonomous Docked-Drone Perimeter Surveillance, Cross-Frame Context Management,
      SQLite Frame-by-Frame Indexing, Deterministic Alerting &amp; Grounded AI Incident Analysis
    </div>
    <div class="cover-meta">
      <strong>System:</strong> FLYT-DOCK-01 Fixed-Property Surveillance Prototype<br/>
      <strong>Stack:</strong> Python 3.12 · Streamlit · Plotly · OpenCV · Hugging Face BLIP · LangChain Core · SQLite · Pytest<br/>
      <strong>Deliverables:</strong> Live Deployable App, 22 Automated Tests, Architecture Diagrams, Live Screenshots &amp; Technical Report<br/>
      <strong>Date:</strong> December 2026
    </div>
  </div>
  {body_html}
</body>
</html>
"""


def main() -> None:
    md_text = MD_PATH.read_text(encoding="utf-8")
    body_html = md_to_html_body(md_text)
    full_html = build_full_html(body_html)
    HTML_PATH.write_text(full_html, encoding="utf-8")

    browser = CHROME_PATH if CHROME_PATH.exists() else EDGE_PATH
    if not browser.exists():
        raise RuntimeError("Chrome or Edge executable is required to render PDF.")

    cmd = [
        str(browser),
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={PDF_PATH}",
        HTML_PATH.resolve().as_uri(),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    HTML_PATH.unlink(missing_ok=True)
    print(f"Generated PDF report: {PDF_PATH} ({PDF_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
