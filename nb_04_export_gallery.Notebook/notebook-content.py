# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {}
# META }

# CELL ********************

import io
import math
import time
import zipfile
from pathlib import Path
from IPython.display import Image as IPyImage, display
from PIL import Image, ImageDraw, ImageFont
import sempy.fabric as fabric

# ==============================================================================
# KONFIGURACJA
# ==============================================================================
# Jeśli chcesz pominąć prywatne raporty przed publikacją na GitHub, odkomentuj:
EXCLUDE_REPORTS = [
    # "05 - Workday Monitor",
    # "05 - Professional Profile",
]

# Jeśli chcesz wyeksportować konkretną stronę (np. Forecast dla #16), wpisz tu:
PREFERRED_PAGE_INDEX = 0  # 0 = pierwsza / domyślna strona raportu
PAUSE_BETWEEN_REPORTS_SEC = 2

lh_files = Path("/lakehouse/default/Files")
OUT_DIR = (lh_files / "portfolio_exports") if lh_files.exists() else Path("portfolio_exports")
OUT_DIR.mkdir(parents=True, exist_ok=True)
(OUT_DIR / "pages").mkdir(parents=True, exist_ok=True)


# ==============================================================================
# POMOCNICZE FUNKCJE EXPORTTO (POWER BI REST API)
# ==============================================================================
def get_first_page_name(pbi: fabric.PowerBIRestClient, ws_id: str, rep_id: str) -> str | None:
    resp = pbi.get(f"v1.0/myorg/groups/{ws_id}/reports/{rep_id}/pages")
    if resp.status_code != 200:
        return None
    pages = resp.json().get("value", [])
    if not pages:
        return None
    idx = min(PREFERRED_PAGE_INDEX, len(pages) - 1)
    return pages[idx].get("name")


def export_report_png(
    pbi: fabric.PowerBIRestClient, ws_id: str, rep_id: str, page_name: str | None = None
) -> bytes:
    body: dict = {"format": "PNG"}
    if page_name:
        body["powerBIReportConfiguration"] = {"pages": [{"pageName": page_name}]}

    # Start export (z prostym retry na 429)
    for attempt in range(3):
        resp = pbi.post(f"v1.0/myorg/groups/{ws_id}/reports/{rep_id}/ExportTo", json=body)
        if resp.status_code == 429:
            wait_s = int(resp.headers.get("Retry-After", "15"))
            print(f"  429 throttling — czekam {wait_s}s...")
            time.sleep(wait_s)
            continue
        break

    if resp.status_code != 202:
        raise RuntimeError(f"ExportTo HTTP {resp.status_code}: {resp.text[:300]}")

    export_id = resp.json()["id"]
    poll_url = f"v1.0/myorg/groups/{ws_id}/reports/{rep_id}/exports/{export_id}"

    # Poll aż Succeeded
    for _ in range(90):
        st_resp = pbi.get(poll_url)
        st = st_resp.json()
        state = st.get("status")
        if state == "Succeeded":
            file_resp = pbi.get(f"{poll_url}/file")
            if file_resp.status_code != 200:
                raise RuntimeError(f"Download HTTP {file_resp.status_code}")
            raw = file_resp.content
            # Jeśli Power BI zwróci ZIP (wiele stron), wyciągnij pierwszy PNG
            if raw[:4] == b"PK\x03\x04":
                with zipfile.ZipFile(io.BytesIO(raw)) as zf:
                    pngs = sorted(n for n in zf.namelist() if n.lower().endswith(".png"))
                    if not pngs:
                        raise RuntimeError("ZIP nie zawiera żadnego PNG.")
                    return zf.read(pngs[0])
            return raw
        if state in ("Failed", "Cancelled"):
            raise RuntimeError(f"Export {state}: {st}")
        time.sleep(max(int(st_resp.headers.get("Retry-After", "3")), 2))

    raise TimeoutError("Przekroczono czas oczekiwania na ExportTo.")


def load_font(size: int, bold: bool = False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def build_mosaic_and_pdf(items: list[tuple[str, bytes]], out_dir: Path):
    TILE_W, TILE_H = 640, 360
    COLS = 4 if len(items) > 9 else 3
    GAP, PAD, HEADER_H, LABEL_H = 24, 36, 96, 38
    rows = math.ceil(len(items) / COLS)

    canvas_w = PAD * 2 + COLS * TILE_W + (COLS - 1) * GAP
    canvas_h = PAD * 2 + HEADER_H + rows * (TILE_H + LABEL_H) + (rows - 1) * GAP

    mosaic = Image.new("RGB", (canvas_w, canvas_h), "#0F172A")
    draw = ImageDraw.Draw(mosaic)
    f_title = load_font(34, bold=True)
    f_sub = load_font(18, bold=False)
    f_label = load_font(18, bold=True)

    draw.text((PAD, PAD), "MICROSOFT FABRIC  |  ANALYTICS PORTFOLIO HUB", fill="#FFFFFF", font=f_title)
    draw.text(
        (PAD, PAD + 46),
        f"{len(items)} live PBIR reports across cross-workspace semantic models  •  app_analytics_portfolio",
        fill="#94A3B8",
        font=f_sub,
    )

    pdf_pages = []
    for r_idx in range(rows):
        row_items = items[r_idx * COLS : (r_idx + 1) * COLS]
        row_w = len(row_items) * TILE_W + (len(row_items) - 1) * GAP
        start_x = (canvas_w - row_w) // 2
        y = PAD + HEADER_H + r_idx * (TILE_H + LABEL_H + GAP)

        for c_idx, (name, raw_png) in enumerate(row_items):
            x = start_x + c_idx * (TILE_W + GAP)
            img = Image.open(io.BytesIO(raw_png)).convert("RGB")
            pdf_pages.append(img.copy())

            thumb = img.resize((TILE_W, TILE_H), Image.Resampling.LANCZOS)
            # Delikatna ramka karty
            draw.rounded_rectangle(
                [x - 2, y - 2, x + TILE_W + 2, y + TILE_H + LABEL_H + 2],
                radius=10,
                fill="#1E293B",
                outline="#334155",
                width=2,
            )
            mosaic.paste(thumb, (x, y))
            draw.text((x + 12, y + TILE_H + 8), name, fill="#E2E8F0", font=f_label)

    mosaic_path = out_dir / "portfolio_mosaic.png"
    mosaic.save(mosaic_path, format="PNG", optimize=True)

    pdf_path = out_dir / "portfolio_showcase.pdf"
    if pdf_pages:
        pdf_pages[0].save(
            pdf_path,
            format="PDF",
            save_all=True,
            append_images=pdf_pages[1:],
            resolution=150.0,
        )

    return mosaic_path, pdf_path


# ==============================================================================
# URUCHOMIENIE EKSPORTU
# ==============================================================================
ws_id = fabric.get_workspace_id()
pbi = fabric.PowerBIRestClient()

all_reports = sorted(
    pbi.get(f"v1.0/myorg/groups/{ws_id}/reports").json().get("value", []),
    key=lambda r: r.get("name", ""),
)
targets = [r for r in all_reports if r.get("name") not in EXCLUDE_REPORTS]
print(f"Znaleziono {len(targets)} raportów do eksportu -> {OUT_DIR}\n")

exported: list[tuple[str, bytes]] = []
failed: list[tuple[str, str]] = []

for i, rep in enumerate(targets, 1):
    name = rep["name"]
    rid = rep["id"]
    try:
        pg = get_first_page_name(pbi, ws_id, rid)
        png_bytes = export_report_png(pbi, ws_id, rid, pg)
        safe = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in name)
        (OUT_DIR / "pages" / f"{i:02d}_{safe}.png").write_bytes(png_bytes)
        exported.append((name, png_bytes))
        print(f"OK     [{i:02d}/{len(targets)}] {name} ({len(png_bytes)//1024} KB)")
    except Exception as e:
        failed.append((name, str(e)))
        print(f"FAILED [{i:02d}/{len(targets)}] {name}: {e}")
    time.sleep(PAUSE_BETWEEN_REPORTS_SEC)

print(f"\n=== EKSPORT: {len(exported)}/{len(targets)} OK | {len(failed)} błędów ===")
if exported:
    mosaic_path, pdf_path = build_mosaic_and_pdf(exported, OUT_DIR)
    print(f"Kolaż PNG: {mosaic_path}")
    print(f"PDF:       {pdf_path}")
    # Podgląd mniejszego kolażu prosto w notebooku (prawy klik -> Zapisz obraz jako)
    display(IPyImage(filename=str(mosaic_path), width=1100))


# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

import base64
from pathlib import Path
from IPython.display import HTML, display

for fname, mime in [
    ("portfolio_mosaic.png", "image/png"),
    ("portfolio_showcase.pdf", "application/pdf"),
]:
    b64 = base64.b64encode((Path("portfolio_exports") / fname).read_bytes()).decode("ascii")
    display(HTML(f'<p><a download="{fname}" href="data:{mime};base64,{b64}" style="font-size:16px;font-weight:bold;">Pobierz {fname}</a></p>'))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
