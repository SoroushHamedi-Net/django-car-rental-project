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
        r'C:\Program Files\Google\Chrome\Application\chrome.exe',
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


def format_inline(text):
    escaped = html.escape(text, quote=False)
    code_tokens = []

    def _replace_code(match):
        code_tokens.append(f'<code dir="ltr">{match.group(1)}</code>')
        return f'@@CODE{len(code_tokens) - 1}@@'

    escaped = re.sub(r'`([^`]+)`', _replace_code, escaped)
    escaped = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', escaped)
    escaped = re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)', r'<em>\1</em>', escaped)
    escaped = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', escaped)
    for idx, token in enumerate(code_tokens):
        escaped = escaped.replace(f'@@CODE{idx}@@', token)
    return escaped


def parse_table(lines, idx):
    header_cells = [c.strip() for c in lines[idx].strip().strip('|').split('|')]
    idx += 2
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

        # Handle fenced code blocks cleanly
        if stripped.startswith('```'):
            close_lists()
            idx += 1
            code_lines = []
            while idx < len(lines) and not lines[idx].strip().startswith('```'):
                code_lines.append(html.escape(lines[idx]))
                idx += 1
            if idx < len(lines):
                idx += 1
            out.append(f'<pre dir="ltr"><code>{"\n".join(code_lines)}</code></pre>')
            continue

        # Process diagrams get a full portrait page; UI screenshots fit cleanly inline
        img_match = re.match(r'^!\[([^\]]*)\]\(([^)]+)\)$', stripped)
        if img_match:
            close_lists()
            alt = html.escape(img_match.group(1))
            rel_path = img_match.group(2)
            img_file = (docs_dir / rel_path).resolve()
            img_uri = img_file.as_uri() if img_file.exists() else rel_path
            if 'diagrams/' in rel_path.replace('\\', '/'):
                prefix_heading = ''
                if out and out[-1].startswith('<h3>') and out[-1].endswith('</h3>'):
                    prefix_heading = out.pop()
                out.append(
                    f'<section class="diagram-page">'
                    f'{prefix_heading}'
                    f'<figure class="diagram-figure">'
                    f'<figcaption>{alt}</figcaption>'
                    f'<img src="{img_uri}" alt="{alt}">'
                    f'</figure>'
                    f'</section>'
                )
            else:
                out.append(
                    f'<figure class="ui-screenshot">'
                    f'<img src="{img_uri}" alt="{alt}">'
                    f'<figcaption>{alt}</figcaption>'
                    f'</figure>'
                )
            idx += 1
            continue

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

        if stripped.startswith('>'):
            close_lists()
            quote_lines = []
            while idx < len(lines) and lines[idx].strip().startswith('>'):
                quote_lines.append(lines[idx].strip().lstrip('>').strip())
                idx += 1
            joined = '<br>'.join(format_inline(q) for q in quote_lines if q)
            out.append(f'<blockquote class="callout">{joined}</blockquote>')
            continue

        if stripped.startswith('|') and idx + 1 < len(lines) and re.match(r'^\|[\s:|-]+\|', lines[idx + 1].strip()):
            close_lists()
            table_html, idx = parse_table(lines, idx)
            out.append(table_html)
            continue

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

        sub_match = re.match(r'^\s{2,}[-*]\s+(.+)$', raw)
        if sub_match and (in_ul or in_ol):
            out.append(f'<li class="sub-item">{format_inline(sub_match.group(1))}</li>')
            idx += 1
            continue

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
    vazir_css = (base_dir / 'static' / 'vendor' / 'vazirmatn' / 'Vazirmatn-Variable-font-face.css').resolve().as_uri()
    logo_svg_path = (base_dir / 'static' / 'images' / 'rahsepar-logo.svg').resolve()
    logo_uri = logo_svg_path.as_uri() if logo_svg_path.exists() else ''

    md_text = md_path.read_text(encoding='utf-8')
    # Strip the top Markdown cover block (up to first '---') since we render a dedicated academic A4 cover page
    body_md = re.sub(r'^.*?^---\s*\n', '', md_text, count=1, flags=re.MULTILINE | re.DOTALL)
    body_html = markdown_to_html(body_md, docs_dir)

    cover_html = f"""
<section class="academic-cover-page">
    <div class="cover-top-badge">دانشگاه شهید مدنی آذربایجان · دانشکده فناوری اطلاعات و مهندسی کامپیوتر</div>
    <div class="cover-logo-wrap">
        {f'<img src="{logo_uri}" alt="رهسپار" class="cover-logo">' if logo_uri else ''}
    </div>
    <h1 class="cover-main-title">طراحی و پیاده‌سازی سامانه تحت وب اجاره خودرو</h1>
    <div class="cover-brand-name">رهسپار (Rahsepar)</div>
    <div class="cover-meta-card">
        <div class="cover-meta-row"><span>دانشگاه:</span><strong>دانشگاه شهید مدنی آذربایجان</strong></div>
        <div class="cover-meta-row"><span>دانشکده:</span><strong>فناوری اطلاعات و مهندسی کامپیوتر</strong></div>
        <div class="cover-meta-row"><span>رشته تحصیلی:</span><strong>مهندسی کامپیوتر</strong></div>
        <div class="cover-meta-row"><span>عنوان درس:</span><strong>برنامه‌نویسی وب</strong></div>
        <div class="cover-meta-row"><span>پدیدآورندگان:</span><strong>سروش حامدی (Soroush Hamedi) · نورا نورس فرد (Noora Norasfard)</strong></div>
        <div class="cover-meta-row"><span>نیمسال تحصیلی:</span><strong>نیمسال اول ۱۴۰۵–۱۴۰۶</strong></div>
    </div>
    <div class="cover-tech-footer">Django 5.1.15 · PostgreSQL 18 · Bootstrap 5.3 RTL · jdatetime · Leaflet</div>
</section>
"""

    full_html = f"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<title>طراحی و پیاده‌سازی سامانه تحت وب اجاره خودرو — رهسپار</title>
<link rel="stylesheet" href="{vazir_css}">
<style>
@page {{
    size: A4 portrait;
    margin: 16mm 14mm 18mm 14mm;
    @bottom-center {{
        content: counter(page);
        font-family: 'Vazirmatn', Tahoma, sans-serif;
        font-size: 8.5pt;
        color: #526176;
    }}
}}
@page :first {{
    margin: 14mm 14mm 14mm 14mm;
    @bottom-center {{
        content: none;
    }}
}}
@page diagram_portrait {{
    size: A4 portrait;
    margin: 12mm 10mm 16mm 10mm;
    @bottom-center {{
        content: counter(page);
        font-family: 'Vazirmatn', Tahoma, sans-serif;
        font-size: 8.5pt;
        color: #526176;
    }}
}}
* {{ box-sizing: border-box; }}
html, body {{
    font-family: 'Vazirmatn', Tahoma, 'Segoe UI', Arial, sans-serif;
    color: #172033;
    background-color: #FFFFFF;
    direction: rtl;
    font-size: 9.6pt;
    line-height: 1.75;
    margin: 0;
    padding: 0;
}}
.academic-cover-page {{
    page-break-after: always;
    min-height: 262mm;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    align-items: center;
    text-align: center;
    padding: 20mm 12mm;
    border: 2px solid #E1E7EF;
    border-radius: 12px;
    background: linear-gradient(180deg, #F7F9FC 0%, #FFFFFF 35%, #FFFFFF 85%, #F7F9FC 100%);
}}
.cover-top-badge {{
    background-color: #0F2038;
    color: #FFFFFF;
    padding: 8px 20px;
    border-radius: 999px;
    font-size: 10.5pt;
    font-weight: 700;
}}
.cover-logo-wrap {{
    margin: 10mm 0 4mm;
}}
.cover-logo {{
    height: 26mm;
    width: auto;
}}
.cover-main-title {{
    font-size: 20pt;
    font-weight: 800;
    color: #0F2038;
    margin: 4mm 0 2mm;
    line-height: 1.5;
}}
.cover-brand-name {{
    font-size: 14pt;
    font-weight: 700;
    color: #2563EB;
    margin-bottom: 10mm;
}}
.cover-meta-card {{
    width: 100%;
    max-width: 148mm;
    background-color: #FFFFFF;
    border: 1.5px solid #E1E7EF;
    border-right: 5px solid #2563EB;
    border-radius: 10px;
    padding: 7mm 9mm;
    text-align: right;
}}
.cover-meta-row {{
    display: flex;
    justify-content: space-between;
    gap: 12px;
    padding: 5px 0;
    border-bottom: 1px dashed #E1E7EF;
    font-size: 10pt;
}}
.cover-meta-row:last-child {{
    border-bottom: none;
}}
.cover-meta-row span {{
    color: #526176;
}}
.cover-meta-row strong {{
    color: #0F2038;
    font-weight: 700;
}}
.cover-tech-footer {{
    margin-top: 8mm;
    font-size: 8.8pt;
    color: #526176;
    direction: ltr;
}}
.cover-title {{
    background: linear-gradient(135deg, #0F2038 0%, #17365D 65%, #2563EB 100%);
    color: #FFFFFF;
    padding: 14px 18px;
    border-radius: 10px;
    margin-bottom: 12px;
}}
.cover-title h1 {{
    margin: 0;
    font-size: 15pt;
    font-weight: 800;
    color: #FFFFFF;
}}
h2 {{
    color: #0F2038;
    font-size: 12.2pt;
    font-weight: 800;
    border-bottom: 2px solid #2563EB;
    padding-bottom: 4px;
    margin-top: 16px;
    margin-bottom: 8px;
    break-after: avoid;
}}
h3 {{
    color: #17365D;
    font-size: 10.6pt;
    font-weight: 700;
    margin-top: 11px;
    margin-bottom: 5px;
    break-after: avoid;
}}
h4 {{
    color: #0F2038;
    font-size: 9.8pt;
    font-weight: 700;
    margin-top: 8px;
    margin-bottom: 3px;
    break-after: avoid;
}}
p {{ margin: 5px 0 8px; text-align: justify; }}
hr {{ border: none; border-top: 1px solid #E1E7EF; margin: 12px 0; }}
ul, ol {{ margin: 4px 0 9px; padding-right: 18px; }}
li {{ margin-bottom: 3px; }}
li.sub-item {{ margin-right: 16px; list-style-type: circle; color: #526176; }}
code {{
    font-family: Consolas, 'Courier New', monospace;
    background-color: #EFF6FF;
    color: #1D4ED8;
    border: 1px solid #BFDBFE;
    border-radius: 4px;
    padding: 0 3px;
    font-size: 8pt;
    direction: ltr;
    unicode-bidi: embed;
    overflow-wrap: anywhere;
}}
pre {{
    background-color: #F7F9FC;
    border: 1px solid #E1E7EF;
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 7.8pt;
    line-height: 1.45;
    overflow-x: auto;
    direction: ltr;
    text-align: left;
    break-inside: avoid;
}}
pre code {{
    background: transparent;
    border: none;
    padding: 0;
    color: #0F2038;
}}
figure.ui-screenshot {{
    margin: 8px 0 12px;
    padding: 8px;
    background-color: #F7F9FC;
    border: 1px solid #E1E7EF;
    border-radius: 8px;
    text-align: center;
    break-inside: avoid;
}}
figure.ui-screenshot img {{
    max-width: 100%;
    max-height: 108mm;
    height: auto;
    border-radius: 6px;
    border: 1px solid #CBD5E1;
}}
figure.ui-screenshot figcaption {{
    margin-top: 5px;
    font-size: 8.4pt;
    color: #526176;
    font-weight: 600;
}}
blockquote.callout {{
    background-color: #F8FAFC;
    border-right: 4px solid #047857;
    border: 1px solid #E2E8F0;
    border-right-width: 4px;
    border-right-color: #047857;
    border-radius: 8px;
    padding: 9px 13px;
    margin: 9px 0 12px;
    color: #0F172A;
    break-inside: avoid;
}}
.table-wrap {{ margin: 9px 0 12px; width: 100%; }}
table {{
    width: 100%;
    table-layout: fixed;
    border-collapse: collapse;
    font-size: 7.9pt;
    line-height: 1.48;
}}
thead {{ display: table-header-group; }}
tr {{ break-inside: avoid; }}
th {{
    background-color: #0F172A;
    color: #FFFFFF;
    font-weight: 700;
    text-align: right;
    padding: 5px 6px;
    border: 1px solid #0F172A;
    overflow-wrap: anywhere;
}}
td {{
    padding: 4px 6px;
    border: 1px solid #CBD5E1;
    vertical-align: top;
    overflow-wrap: anywhere;
}}
tbody tr:nth-child(even) {{ background-color: #F8FAFC; }}
section.diagram-page {{
    page: diagram_portrait;
    break-before: page;
    break-after: page;
    width: 100%;
    height: 100%;
    display: flex;
    flex-direction: column;
    align-items: stretch;
    justify-content: center;
}}
section.diagram-page h3 {{
    margin-top: 0;
    margin-bottom: 8px;
    text-align: right;
}}
figure.diagram-figure {{
    margin: 0;
    padding: 10px;
    width: 100%;
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 10px;
    text-align: center;
}}
figure.diagram-figure figcaption {{
    font-size: 11.5pt;
    color: #0F172A;
    font-weight: 800;
    margin-bottom: 8px;
}}
figure.diagram-figure img {{
    width: 100%;
    max-height: 228mm;
    height: auto;
    object-fit: contain;
    display: block;
    margin: 0 auto;
}}
</style>
</head>
<body>
{cover_html}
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

    print(f'[OK] Generated print-ready Persian RTL PDF (landscape diagram pages): {pdf_path} ({pdf_path.stat().st_size} bytes)')


if __name__ == '__main__':
    build_pdf()
