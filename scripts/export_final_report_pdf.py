import html
import os
import re
import subprocess
import sys
from pathlib import Path

if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass


def find_browser():
    candidates = [
        r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
        r'C:\Program Files\Microsoft\Edge\Application\msedge.exe',
        r'C:\Program Files\Google\Chrome\Application\chrome.exe',
        r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


def format_inline(text):
    escaped = html.escape(text, quote=False)
    # Inline code first so asterisks inside code aren't italicized
    code_tokens = []

    def _replace_code(match):
        code_tokens.append(f'<code dir="ltr">{match.group(1)}</code>')
        return f'@@CODE{len(code_tokens) - 1}@@'

    escaped = re.sub(r'`([^`]+)`', _replace_code, escaped)
    escaped = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', escaped)
    escaped = re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)', r'<em>\1</em>', escaped)
    escaped = re.sub(
        r'\[([^\]]+)\]\(([^)]+)\)',
        r'<a href="\2">\1</a>',
        escaped,
    )
    for idx, token in enumerate(code_tokens):
        escaped = escaped.replace(f'@@CODE{idx}@@', token)
    return escaped


def parse_table(lines, idx):
    header_cells = [c.strip() for c in lines[idx].strip().strip('|').split('|')]
    idx += 2  # skip separator row
    rows = []
    while idx < len(lines) and lines[idx].strip().startswith('|'):
        row_cells = [c.strip() for c in lines[idx].strip().strip('|').split('|')]
        rows.append(row_cells)
        idx += 1

    out = ['<div class="table-wrap"><table><thead><tr>']
    for cell in header_cells:
        out.append(f'<th>{format_inline(cell)}</th>')
    out.append('</tr></thead><tbody>')
    for row in rows:
        out.append('<tr>')
        for cell in row:
            # Preserve <br> used inside table cells
            parts = [format_inline(p.strip()) for p in re.split(r'<br\s*/?>', cell)]
            out.append(f'<td>{"<br>".join(parts)}</td>')
        out.append('</tr>')
    out.append('</tbody></table></div>')
    return '\n'.join(out), idx


def markdown_to_html(md_text, docs_dir):
    lines = md_text.splitlines()
    out = []
    idx = 0
    in_ul = False
    in_ol = False

    def close_lists():
        nonlocal in_ul, in_ol
        if in_ul:
            out.append('</ul>')
            in_ul = False
        if in_ol:
            out.append('</ol>')
            in_ol = False

    while idx < len(lines):
        raw = lines[idx]
        stripped = raw.strip()

        if not stripped:
            close_lists()
            idx += 1
            continue

        if stripped == '---':
            close_lists()
            out.append('<hr>')
            idx += 1
            continue

        # Image block: ![alt](relpath)
        img_match = re.match(r'^!\[([^\]]*)\]\(([^)]+)\)$', stripped)
        if img_match:
            close_lists()
            alt = html.escape(img_match.group(1))
            rel_path = img_match.group(2)
            img_file = (docs_dir / rel_path).resolve()
            img_uri = img_file.as_uri() if img_file.exists() else rel_path
            out.append(
                f'<figure class="diagram-figure">'
                f'<img src="{img_uri}" alt="{alt}">'
                f'<figcaption>{alt}</figcaption>'
                f'</figure>'
            )
            idx += 1
            continue

        # Headings
        h_match = re.match(r'^(#{1,4})\s+(.+)$', stripped)
        if h_match:
            close_lists()
            level = len(h_match.group(1))
            text = format_inline(h_match.group(2))
            if level == 1:
                out.append(f'<div class="cover-title"><h1>{text}</h1></div>')
            else:
                out.append(f'<h{level}>{text}</h{level}>')
            idx += 1
            continue

        # Blockquote
        if stripped.startswith('>'):
            close_lists()
            quote_lines = []
            while idx < len(lines) and lines[idx].strip().startswith('>'):
                quote_lines.append(lines[idx].strip().lstrip('>').strip())
                idx += 1
            joined = '<br>'.join(format_inline(q) for q in quote_lines if q)
            out.append(f'<blockquote class="callout">{joined}</blockquote>')
            continue

        # Table
        if stripped.startswith('|') and idx + 1 < len(lines) and re.match(r'^\|[\s:|-]+\|', lines[idx + 1].strip()):
            close_lists()
            table_html, idx = parse_table(lines, idx)
            out.append(table_html)
            continue

        # Unordered list
        ul_match = re.match(r'^[-*]\s+(.+)$', stripped)
        if ul_match:
            if in_ol:
                out.append('</ol>')
                in_ol = False
            if not in_ul:
                out.append('<ul>')
                in_ul = True
            out.append(f'<li>{format_inline(ul_match.group(1))}</li>')
            idx += 1
            continue

        # Ordered list
        ol_match = re.match(r'^\d+\.\s+(.+)$', stripped)
        if ol_match:
            if in_ul:
                out.append('</ul>')
                in_ul = False
            if not in_ol:
                out.append('<ol>')
                in_ol = True
            out.append(f'<li>{format_inline(ol_match.group(1))}</li>')
            idx += 1
            continue

        # Indented sub-bullet under ordered/unordered list
        sub_match = re.match(r'^\s{2,}[-*]\s+(.+)$', raw)
        if sub_match and (in_ul or in_ol):
            out.append(f'<li class="sub-item">{format_inline(sub_match.group(1))}</li>')
            idx += 1
            continue

        # Paragraph
        close_lists()
        para_lines = [stripped]
        idx += 1
        while idx < len(lines):
            nxt = lines[idx].strip()
            if (
                not nxt
                or nxt == '---'
                or nxt.startswith(('#', '>', '|', '- ', '* ', '!['))
                or re.match(r'^\d+\.\s+', nxt)
            ):
                break
            para_lines.append(nxt)
            idx += 1
        out.append(f'<p>{"<br>".join(format_inline(p) for p in para_lines)}</p>')

    close_lists()
    return '\n'.join(out)


def build_pdf():
    browser = find_browser()
    if not browser:
        print('ERROR: Microsoft Edge or Google Chrome is required to export PDF.')
        sys.exit(1)

    base_dir = Path(__file__).resolve().parent.parent
    docs_dir = base_dir / 'docs'
    md_path = docs_dir / 'FINAL_PROJECT_REPORT.md'
    pdf_path = docs_dir / 'FINAL_PROJECT_REPORT.pdf'
    temp_html_path = base_dir / 'scripts' / '_temp_final_report.html'

    md_text = md_path.read_text(encoding='utf-8')
    body_html = markdown_to_html(md_text, docs_dir)

    full_html = f"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<title>گزارش نهایی پروژه سامانه اجاره خودرو</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Vazirmatn:wght@300;400;500;600;700;800&display=swap" rel="stylesheet">
<style>
@page {{
    size: A4;
    margin: 15mm 14mm 15mm 14mm;
}}
* {{
    box-sizing: border-box;
}}
html, body {{
    font-family: 'Vazirmatn', Tahoma, 'Segoe UI', Arial, sans-serif;
    color: #1E293B;
    background-color: #FFFFFF;
    direction: rtl;
    font-size: 10.2pt;
    line-height: 1.8;
    margin: 0;
    padding: 0;
}}
.cover-title {{
    background: linear-gradient(135deg, #0F172A 0%, #1E293B 65%, #1D4ED8 100%);
    color: #FFFFFF;
    padding: 18px 22px;
    border-radius: 12px;
    margin-bottom: 14px;
    border-right: 6px solid #059669;
}}
.cover-title h1 {{
    margin: 0;
    font-size: 17pt;
    font-weight: 800;
    color: #FFFFFF;
}}
h2 {{
    color: #0F172A;
    font-size: 13pt;
    font-weight: 800;
    border-bottom: 2px solid #2563EB;
    padding-bottom: 5px;
    margin-top: 20px;
    margin-bottom: 10px;
    page-break-after: avoid;
    break-after: avoid;
}}
h3 {{
    color: #1D4ED8;
    font-size: 11.2pt;
    font-weight: 700;
    margin-top: 14px;
    margin-bottom: 6px;
    page-break-after: avoid;
    break-after: avoid;
}}
h4 {{
    color: #0F172A;
    font-size: 10.5pt;
    font-weight: 700;
    margin-top: 10px;
    margin-bottom: 4px;
    page-break-after: avoid;
    break-after: avoid;
}}
p {{
    margin: 6px 0 9px;
    text-align: justify;
}}
hr {{
    border: none;
    border-top: 1px solid #CBD5E1;
    margin: 14px 0;
}}
ul, ol {{
    margin: 4px 0 10px;
    padding-right: 20px;
}}
li {{
    margin-bottom: 4px;
}}
li.sub-item {{
    margin-right: 18px;
    list-style-type: circle;
    color: #334155;
}}
code {{
    font-family: Consolas, 'Courier New', monospace;
    background-color: #EFF6FF;
    color: #1D4ED8;
    border: 1px solid #DBEAFE;
    border-radius: 4px;
    padding: 0 4px;
    font-size: 8.2pt;
    direction: ltr;
    unicode-bidi: embed;
    overflow-wrap: anywhere;
    word-break: break-word;
    white-space: normal;
}}
blockquote.callout {{
    background-color: #F8FAFC;
    border-right: 4px solid #059669;
    border-top: 1px solid #E2E8F0;
    border-bottom: 1px solid #E2E8F0;
    border-left: 1px solid #E2E8F0;
    border-radius: 8px;
    padding: 10px 14px;
    margin: 10px 0 14px;
    color: #0F172A;
    break-inside: avoid;
}}
.table-wrap {{
    margin: 10px 0 14px;
    break-inside: auto;
    width: 100%;
}}
table {{
    width: 100%;
    table-layout: fixed;
    border-collapse: collapse;
    font-size: 8.1pt;
    line-height: 1.5;
}}
thead {{
    display: table-header-group;
}}
tr {{
    break-inside: avoid;
    page-break-inside: avoid;
}}
th {{
    background-color: #0F172A;
    color: #FFFFFF;
    font-weight: 700;
    text-align: right;
    padding: 6px 6px;
    border: 1px solid #0F172A;
    overflow-wrap: anywhere;
    word-break: break-word;
}}
td {{
    padding: 5px 6px;
    border: 1px solid #CBD5E1;
    vertical-align: top;
    overflow-wrap: anywhere;
    word-break: break-word;
}}
tbody tr:nth-child(even) {{
    background-color: #F8FAFC;
}}
figure.diagram-figure {{
    margin: 10px 0 16px;
    padding: 10px;
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 10px;
    text-align: center;
    break-inside: avoid;
    page-break-inside: avoid;
}}
figure.diagram-figure img {{
    max-width: 100%;
    max-height: 290px;
    width: auto;
    height: auto;
    display: block;
    margin: 0 auto 6px;
}}
figure.diagram-figure figcaption {{
    font-size: 8.8pt;
    color: #475569;
    font-weight: 600;
}}
</style>
</head>
<body>
{body_html}
</body>
</html>
"""
    temp_html_path.write_text(full_html, encoding='utf-8')
    try:
        cmd = [
            browser,
            '--headless=new',
            '--disable-gpu',
            '--allow-file-access-from-files',
            '--virtual-time-budget=8000',
            '--no-pdf-header-footer',
            f'--print-to-pdf={str(pdf_path.resolve())}',
            temp_html_path.resolve().as_uri(),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            print(f'PDF export failed (code {proc.returncode}): {proc.stderr}')
            sys.exit(proc.returncode)
    finally:
        if temp_html_path.exists():
            temp_html_path.unlink()

    if not pdf_path.exists() or pdf_path.stat().st_size < 10000:
        print('ERROR: Generated PDF is missing or unexpectedly small.')
        sys.exit(1)

    print(f'[OK] Generated print-ready Persian RTL PDF: {pdf_path} ({pdf_path.stat().st_size} bytes)')


if __name__ == '__main__':
    build_pdf()
