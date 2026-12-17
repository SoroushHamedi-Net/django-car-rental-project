import os
import re
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageChops

if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

DIAGRAMS = {
    "process_1": {
        "title": "فرآیند ۱: ثبت درخواست اجاره خودرو، تقویم شمسی و تثبیت پیش‌فاکتور",
        "targets_png": ["process_1_rental_request.png"],
        "target_svg": "process_1_rental_request.svg",
        "code": """flowchart TB
    subgraph Customer ["مشتری (Customer)"]
        A1["انتخاب خودرو و تاریخ شمسی [start, end)<br/>+ دریافت توکن پیش‌فاکتور از سرور"] --> A2["تبدیل دقیق به میلادی و ارسال فرم رزرو"]
    end

    subgraph System ["سرویس دامنه و امنیت (rentals/quotes.py & services.py)"]
        B1{"تاریخ معتبر و بازه مجاز؟<br/>امروز تا ۱۸۰ روز · ۱ تا ۳۰ روز"}
        B2{"خودرو آزاد، بدون معوق<br/>و سهمیه کمتر از ۳ معلق؟"}
        B3{"جریان پیش‌فاکتور معتبر (RentalQuote)<br/>و نرخ بدون تغییر؟"}
        B_PRG["PRG + صدور جریان مستقل qflow<br/>(ایزوله در هر تب · باطل با تغییر/انقضا)"]
        B4["قفل ثابت User → Car (select_for_update)<br/>ثبت PENDING با نرخ Decimal"]
    end

    subgraph Outcome ["PostgreSQL و اعلان"]
        DB_RENTAL[("rentals_rentalcontract<br/>+ ExclusionConstraint")]
        DB_LOG[("on_commit: NotificationLog<br/>ایمیل (SMTP/نمایشی) + پیامک شبیه‌سازی")]
        A_OK["هدایت PRG به رزروهای من<br/>نمایش تاریخ شمسی و کد پیگیری"]
    end

    A2 --> B1
    B1 -- "نامعتبر" --> B_PRG
    B1 -- "معتبر" --> B2
    B2 -- "غیرمجاز / معوق / سهمیه" --> B_PRG
    B2 -- "مجاز" --> B3
    B3 -- "تداخل / تغییر نرخ یا بازه" --> B_PRG
    B3 -- "معتبر و آزاد" --> B4
    B4 --> DB_RENTAL
    B4 --> DB_LOG
    B4 --> A_OK

    classDef default fill:#ffffff,stroke:#17365D,stroke-width:2px,color:#172033;
    classDef decision fill:#fef3c7,stroke:#b45309,stroke-width:2px,color:#78350f;
    classDef error fill:#fee2e2,stroke:#b91c1c,stroke-width:2px,color:#7f1d1d;
    classDef success fill:#dcfce7,stroke:#047857,stroke-width:2px,color:#14532d;
    classDef db fill:#eff6ff,stroke:#2563eb,stroke-width:2px,color:#0f2038;
    class B1,B2,B3 decision;
    class B_PRG error;
    class A_OK success;
    class DB_RENTAL,DB_LOG db;
"""
    },
    "process_2": {
        "title": "فرآیند ۲: بررسی مستقل، تأیید یا رد درخواست توسط مدیر",
        "targets_png": ["process_2_manager_review.png"],
        "target_svg": "process_2_manager_review.svg",
        "code": """flowchart TB
    subgraph Manager ["مدیر سامانه (Manager)"]
        M1["صفحه بررسی قرارداد PENDING<br/>(انتخاب پیش‌فرض خنثی)"] --> M_DEC{"تصمیم صریح مدیر"}
    end

    subgraph System ["تراکنش اتمیک (rentals/services.py)"]
        S_SELF{"درخواست متعلق به<br/>خود مدیر است؟"}
        S_LOCK["قفل ثابت Car → RentalContract<br/>و بررسی PENDING بودن"]
        S_CHECK{"شروع معتبر، غیرتعمیرگاه،<br/>بدون معوق و بدون تداخل؟"}
        S_ERR["خطای 403 یا رد انتقال<br/>(بدون ایجاد اعلان)"]
        S_SET_REJ["تغییر به REJECTED<br/>و آزادسازی بازه"]
        S_SET_APP["تغییر به APPROVED + ExclusionConstraint<br/>ثبت reviewed_by و کنترل RENTED"]
        S_NOTIF["on_commit: رزرو اتمیک اعلان<br/>ایمیل + پیامک شبیه‌سازی"]
    end

    subgraph Customer ["نتیجه برای مشتری (Customer)"]
        C_REJ["وضعیت REJECTED<br/>+ یادداشت کامل مدیر"]
        C_APP["قرارداد APPROVED<br/>+ آدرس محل تحویل"]
    end

    M_DEC --> S_SELF
    S_SELF -- "بله (ممنوع)" --> S_ERR
    S_SELF -- "خیر" --> S_LOCK
    S_LOCK -- "رد" --> S_SET_REJ --> S_NOTIF --> C_REJ
    S_LOCK -- "تأیید" --> S_CHECK
    S_CHECK -- "نامعتبر / معوق / تداخل" --> S_ERR
    S_CHECK -- "معتبر" --> S_SET_APP --> S_NOTIF --> C_APP

    classDef default fill:#ffffff,stroke:#1e40af,stroke-width:2px,color:#0f172a;
    classDef decision fill:#fef3c7,stroke:#b45309,stroke-width:2px,color:#78350f;
    classDef error fill:#fee2e2,stroke:#b91c1c,stroke-width:2px,color:#7f1d1d;
    classDef success fill:#dcfce7,stroke:#047857,stroke-width:2px,color:#14532d;
    class M_DEC,S_SELF,S_CHECK decision;
    class S_ERR,S_SET_REJ,C_REJ error;
    class S_SET_APP,C_APP success;
"""
    },
    "process_3": {
        "title": "فرآیند ۳: لغو درخواست یا قرارداد آینده توسط مشتری",
        "targets_png": ["process_3_cancellation.png"],
        "target_svg": "process_3_cancellation.svg",
        "code": """flowchart TB
    subgraph Customer ["مشتری مالک (Customer)"]
        U1["ورود به رزروهای من"] --> U2{"کلیک لغو و<br/>تأیید پیام هشدار؟"}
        U2 -- "انصراف" --> U_STAY["بدون هیچ تغییر"]
    end

    subgraph System ["تراکنش اتمیک (rentals/services.py)"]
        V1{"کاربر مالک است؟"}
        V2["قفل ثابت Car → RentalContract"]
        V3{"PENDING یا APPROVED<br/>و پیش از تاریخ شروع؟"}
        V4["تغییر به CANCELLED<br/>و آزادسازی بازه و سهمیه"]
        V5["on_commit: رزرو اتمیک اعلان لغو"]
    end

    subgraph Result ["نتیجه نهایی"]
        U_ERR["نمایش خطا / 403<br/>(بدون اعلان)"]
        U_OK["وضعیت CANCELLED<br/>در فهرست رزروهای من"]
    end

    U2 -- "تأیید (POST)" --> V1
    V1 -- "خیر" --> U_ERR
    V1 -- "بله" --> V2 --> V3
    V3 -- "خیر" --> U_ERR
    V3 -- "بله" --> V4 --> V5 --> U_OK

    classDef default fill:#ffffff,stroke:#1e40af,stroke-width:2px,color:#0f172a;
    classDef decision fill:#fef3c7,stroke:#b45309,stroke-width:2px,color:#78350f;
    classDef error fill:#fee2e2,stroke:#b91c1c,stroke-width:2px,color:#7f1d1d;
    classDef success fill:#dcfce7,stroke:#047857,stroke-width:2px,color:#14532d;
    class U2,V1,V3 decision;
    class U_ERR error;
    class U_OK,V4 success;
"""
    },
    "process_4": {
        "title": "فرآیند ۴: ثبت بازگشت واقعی خودرو و وضعیت تعمیرگاه",
        "targets_png": ["process_4_vehicle_return.png"],
        "target_svg": "process_4_vehicle_return.svg",
        "code": """flowchart TB
    subgraph Trigger ["آغاز بازگشت توسط مدیر (Manager)"]
        R1["تحویل فیزیکی خودرو"] --> M_FORM["انتخاب وضعیت پس از بازگشت<br/>(سالم یا تعمیرگاه) + یادداشت"]
    end

    subgraph System ["تراکنش اتمیک (rentals/services.py)"]
        S_LOCK["قفل ثابت Car → RentalContract"]
        S_VALID{"APPROVED و از روز<br/>شروع به بعد؟"}
        S_ERR["رد درخواست (قبل از شروع<br/>یا وضعیت غیر APPROVED)"]
        S_CLOSE["ثبت COMPLETED و حفظ نرخ تاریخی"]
        M_INSPECT{"وضعیت انتخاب‌شده؟"}
        M_MAINT["انتقال به MAINTENANCE<br/>و هشدار تعارض رزروهای آینده"]
        M_OK["بررسی نبود قرارداد فعال دیگر:<br/>AVAILABLE یا حفظ RENTED"]
        S_NOTIF["on_commit: رزرو اتمیک اعلان اتمام"]
    end

    subgraph EndState ["وضعیت نهایی"]
        R_END["مشتری: وضعیت COMPLETED<br/>و ثبت گزارش بازگشت"]
        M_MAINT_DONE["مدیر: خروج دستی از تعمیرگاه<br/>به AVAILABLE پس از رفع عیب"]
    end

    M_FORM --> S_LOCK --> S_VALID
    S_VALID -- "خیر" --> S_ERR
    S_VALID -- "بله" --> S_CLOSE --> M_INSPECT
    M_INSPECT -- "نیاز به تعمیر" --> M_MAINT --> S_NOTIF --> R_END
    M_MAINT -. "تغییر دستی بعدی مدیر" .-> M_MAINT_DONE
    M_INSPECT -- "سالم" --> M_OK --> S_NOTIF

    classDef default fill:#ffffff,stroke:#1e40af,stroke-width:2px,color:#0f172a;
    classDef decision fill:#fef3c7,stroke:#b45309,stroke-width:2px,color:#78350f;
    classDef error fill:#fee2e2,stroke:#b91c1c,stroke-width:2px,color:#7f1d1d;
    classDef success fill:#dcfce7,stroke:#047857,stroke-width:2px,color:#14532d;
    class S_VALID,M_INSPECT decision;
    class M_MAINT,S_ERR error;
    class M_MAINT_DONE,M_OK,S_CLOSE,R_END success;
"""
    }
}


def find_browser():
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


def crop_diagram(image_path, pad=28):
    im = Image.open(image_path).convert("RGB")
    bg = Image.new("RGB", im.size, (255, 255, 255))
    diff = ImageChops.difference(im, bg)
    bbox = diff.getbbox()
    if bbox:
        crop_box = (
            max(0, bbox[0] - pad),
            max(0, bbox[1] - pad),
            min(im.width, bbox[2] + pad),
            min(im.height, bbox[3] + pad),
        )
        cropped = im.crop(crop_box)
        cropped.save(image_path, "PNG", optimize=True)
        return cropped.size
    return im.size


def export_all_diagrams():
    browser = find_browser()
    if not browser:
        print("ERROR: Neither Microsoft Edge nor Google Chrome was found on this system.")
        sys.exit(1)

    base_dir = Path(__file__).resolve().parent.parent
    scripts_dir = base_dir / "scripts"
    out_dir = base_dir / "docs" / "diagrams"
    out_dir.mkdir(parents=True, exist_ok=True)

    mermaid_js = (scripts_dir / "mermaid.min.js").resolve().as_uri()
    vazir_css = (base_dir / "static" / "vendor" / "vazirmatn" / "Vazirmatn-Variable-font-face.css").resolve().as_uri()

    print(f"Using headless browser: {browser}")
    print(f"Using local mermaid.min.js: {mermaid_js}")

    for key, data in DIAGRAMS.items():
        primary_png = out_dir / data["targets_png"][0]
        svg_path = out_dir / data["target_svg"]
        temp_html_path = scripts_dir / f"_render_{key}.html"
        code = data["code"]

        print(f"\n[+] Rendering {key}: {data['title']}...")

        html_content = f"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<link rel="stylesheet" href="{vazir_css}">
<style>
* {{
    font-family: 'Vazirmatn', Tahoma, 'Segoe UI', Arial, sans-serif !important;
}}
html, body {{
    background-color: #ffffff !important;
    margin: 0;
    padding: 40px;
    direction: rtl;
    display: inline-block;
    width: auto;
}}
.mermaid {{
    display: inline-block;
    font-size: 20px;
    direction: rtl;
    text-align: center;
    width: max-content !important;
}}
.mermaid svg {{
    max-width: none !important;
}}
.nodeLabel, .edgeLabel, .cluster-label, span.nodeLabel {{
    font-size: 18px !important;
    font-weight: 600 !important;
    line-height: 1.4 !important;
}}
.cluster-label span {{
    font-size: 18px !important;
    font-weight: 800 !important;
    background-color: #ffffff !important;
    padding: 1px 8px !important;
    border-radius: 6px !important;
}}
</style>
<script src="{mermaid_js}"></script>
<script>
mermaid.initialize({{
    startOnLoad: true,
    theme: 'base',
    themeVariables: {{
        fontFamily: 'Vazirmatn, Tahoma, "Segoe UI", Arial, sans-serif',
        fontSize: '18px',
        primaryColor: '#ffffff',
        primaryTextColor: '#172033',
        primaryBorderColor: '#17365D',
        lineColor: '#334155',
        secondaryColor: '#fef3c7',
        tertiaryColor: '#f7f9fc'
    }},
    flowchart: {{
        htmlLabels: true,
        curve: 'basis',
        padding: 26,
        diagramPadding: 20,
        nodeSpacing: 32,
        rankSpacing: 46
    }}
}});
window.addEventListener('load', async () => {{
    if (document.fonts) await document.fonts.ready;
    setTimeout(() => {{
        const svg = document.querySelector('.mermaid svg');
        if (svg) {{
            const vb = svg.viewBox.baseVal;
            if (vb && vb.width > 0) {{
                svg.style.width = vb.width + 'px';
                svg.style.height = vb.height + 'px';
                svg.style.maxWidth = 'none';
            }}
        }}
    }}, 350);
}});
</script>
</head>
<body>
<div class="mermaid">
{code}
</div>
</body>
</html>
"""
        temp_html_path.write_text(html_content, encoding="utf-8")
        html_url = temp_html_path.resolve().as_uri()
        try:
            dom_proc = subprocess.run(
                [browser, "--headless=new", "--disable-gpu", "--allow-file-access-from-files", "--virtual-time-budget=6000", "--dump-dom", html_url],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            match = re.search(
                r'(<svg[^>]*id=["\']mermaid-[^>]*>.*?</svg>|<svg[^>]*class=["\']mermaid["\'][^>]*>.*?</svg>|<svg[^>]*>.*?</svg>)',
                dom_proc.stdout,
                re.DOTALL,
            )
            if match:
                svg_content = match.group(1)
                if svg_path.exists():
                    svg_path.unlink()
                svg_path.write_bytes(svg_content.encode("utf-8"))
                print(f"  [OK] Saved SVG: {svg_path.name} ({len(svg_content)} bytes)")
            else:
                print(f"  [WARN] Could not extract SVG for {key}")

            if primary_png.exists():
                primary_png.unlink()
            cmd_png = [
                browser,
                "--headless=new",
                "--disable-gpu",
                "--allow-file-access-from-files",
                "--force-device-scale-factor=1.5",
                "--virtual-time-budget=7000",
                "--window-size=2200,3400",
                f"--screenshot={str(primary_png.resolve())}",
                html_url,
            ]
            subprocess.run(cmd_png, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
            if primary_png.exists() and primary_png.stat().st_size > 5000:
                final_size = crop_diagram(str(primary_png), pad=45)
                print(f"  [OK] Saved PNG: {primary_png.name} (size={final_size}, {primary_png.stat().st_size} bytes)")
            else:
                print(f"  [FAIL] Failed to generate {primary_png.name}")
        finally:
            if temp_html_path.exists():
                temp_html_path.unlink()

    print("\n[OK] All 4 diagrams generated using local mermaid.min.js without duplicate aliases!")


if __name__ == "__main__":
    export_all_diagrams()
