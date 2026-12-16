"""Render the research report directly from the committed study evidence."""
import csv
import json
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUTPUT = ROOT / "output/pdf/solarwatch-bd-research-report.pdf"
INK = colors.HexColor("#172c37")
MUTED = colors.HexColor("#455965")
TEAL = colors.HexColor("#087882")
PALE = colors.HexColor("#eaf3f3")
WHITE = colors.white
W, H = A4
LEFT = 48
BODY = W - LEFT * 2


def data(name):
    return json.loads((REPORTS / name).read_text())


def csv_rows(name):
    with (REPORTS / name).open() as stream:
        return list(csv.DictReader(stream))


def para(pdf, text, top, *, size=10.5, leading=15, color=INK):
    style = ParagraphStyle("body", fontName="Helvetica", fontSize=size, leading=leading,
                           textColor=color, alignment=TA_LEFT)
    paragraph = Paragraph(text, style)
    _, height = paragraph.wrap(BODY, H)
    paragraph.drawOn(pdf, LEFT, top - height)
    return top - height - 10


def heading(pdf, text, top, size=17):
    pdf.setFont("Helvetica-Bold", size)
    pdf.setFillColor(INK)
    pdf.drawString(LEFT, top - size, text)
    return top - size - 13


def table(pdf, headings, rows, widths, top):
    t = Table([headings, *rows], colWidths=widths, rowHeights=[27] * (len(rows) + 1))
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), TEAL),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("TEXTCOLOR", (0, 1), (-1, -1), INK),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9.2),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [PALE, WHITE]),
        ("LINEBELOW", (0, -1), (-1, -1), 0.5, TEAL),
    ]))
    _, height = t.wrap(BODY, H)
    t.drawOn(pdf, LEFT, top - height)
    return top - height - 15


def frame(pdf, chapter, number):
    pdf.setFillColor(TEAL)
    pdf.rect(LEFT, H - 47, 32, 3, fill=1, stroke=0)
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawString(LEFT + 42, H - 47, chapter.upper())
    pdf.setStrokeColor(PALE)
    pdf.line(LEFT, 45, W - LEFT, 45)
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 9)
    pdf.drawString(LEFT, 29, "SolarWatch BD  /  Research report")
    pdf.drawRightString(W - LEFT, 29, f"{number} / 4")
    return H - 76


def image(pdf, name, top):
    pic = ImageReader(str(REPORTS / name))
    w, h = pic.getSize()
    height = BODY / w * h
    pdf.drawImage(pic, LEFT, top - height, BODY, height)
    return top - height - 8


def link(url, label):
    return f'<link href="{escape(url)}" color="#087882">{escape(label)}</link>'


def main():
    quality = data("quality.json")
    paired = data("paired_summary.json")
    frozen = data("metrics.json")
    external = data("external/audit.json")
    exploratory = {r["model"]: r for r in csv_rows("exploration/accuracy.csv")}
    alerts = {r["model"]: r for r in csv_rows("exploration/alerts.csv")}
    names = {"clock_median": "Clock median", "ridge_time": "Time Ridge", "ridge_weather": "Weather Ridge",
             "hist_weather": "Weather histogram boosting", "weather_ridge": "Local-weather Ridge",
             "physics_hybrid": "Physics residual Ridge", "pvwatts_horizontal": "Horizontal PVWatts"}
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(OUTPUT), pagesize=A4, pageCompression=1)
    pdf.setTitle("SolarWatch BD | Rooftop PV research report")
    pdf.setAuthor("Dev-Maidul")
    pdf.setCreator("SolarWatch BD")
    pdf.setSubject("Dhaka rooftop PV pairing, retrospective estimation and independent ERA5 validation")

    y = frame(pdf, "Study overview", 1)
    y = heading(pdf, "SolarWatch BD", y, 35)
    y = para(pdf, "Rooftop photovoltaic monitoring in Dhaka", y, size=16, leading=22, color=TEAL)
    y = para(pdf, "Paired inspection candidates, retrospective expected output and a reproducible sensor-data audit.",
             y, size=12, leading=17, color=MUTED)
    y = table(pdf, ["RELEASE EVIDENCE", "VALUE"], [
        ("Recorded local dates", f"{quality['recorded_local_dates']} of {quality['campaign_days']}"),
        ("Valid matched timestamps", f"{quality['shared_valid_timestamps']:,}"),
        ("Median signed daily energy gap",
         f"{paired['median_daily_gap']:.1%} across {paired['eligible_daily_gaps']} eligible dates"),
        ("Independent exploration", f"{int(exploratory['physics_hybrid']['n']):,} validation hours"),
    ], [BODY * 0.57, BODY * 0.43], y - 7)
    y = heading(pdf, "Question and measurement", y)
    y = para(pdf, "When does one panel persistently fall below a comparable reference, and how much does weather "
                  "improve an expected-output estimate? The primary public release contains two nominal 20 Wp panels "
                  "with different maintenance roles. The calculated maximum-power field is the comparison target. "
                  "The available data do not include inverter telemetry or confirmed fault labels.", y)
    y = heading(pdf, "Sampling and reconstruction", y)
    y = para(pdf, "The rooftop series covers November 2019 through October 2020 in Dhaka local time. The importer "
                  "preserves source-row provenance, flags 17 inferred date inversions and separates coverage gaps "
                  "from low reference output. Energy integrates only matched elapsed intervals up to 75 seconds.", y)
    para(pdf, "The implementation and versioned numeric evidence are available in the "
              + link("https://github.com/Dev-Maidul/SolarWatch-BD", "SolarWatch BD repository") + ".", y, color=MUTED)
    pdf.showPage()

    y = frame(pdf, "Frozen chronological study", 2)
    y = heading(pdf, "Expected output and inspection signals", y, 23)
    y = para(pdf, "The earliest 177 dates fit the preprocessing and models. The next 59 dates guided selection. "
                  "The final 59 dates were reserved for the locked evaluation. Site weather is used retrospectively; "
                  "electrical terms and calculated irradiance used in the target derivation were excluded.", y)
    y = table(pdf, ["FROZEN MODEL", "WINDOWS", "MAE (W)", "RMSE (W)", "R-SQUARED"], [
        (names[r["model"]], str(r["n"]), f'{r["mae_w"]:.2f}', f'{r["rmse_w"]:.2f}', f'{r["r2"]:.2f}')
        for r in frozen["expected_output_accuracy"]["models"]
    ], [211, 66, 65, 72, BODY - 414], y)
    y = para(pdf, "Weather lowered the matched Ridge MAE from 3.01 W to 2.47 W. The validation-selected tree "
                  "underperformed the clock median in October. Simulated fixed-rule detection was 36/72 for "
                  "the paired method and 3/72 for the model method.", y)
    y = image(pdf, "holdout.png", y - 6)
    para(pdf, "Figure 1. Frozen monthly error and simulated on-time detections. August includes one holdout day. "
              "Natural inspection candidates have unknown ground truth.", y, size=9.5, leading=13, color=MUTED)
    pdf.showPage()

    y = frame(pdf, "Exploratory analyses", 3)
    y = heading(pdf, "Independent irradiance and transfer", y, 23)
    y = para(pdf, "The publisher's rooftop irradiance is calculated. This exploration uses independent ERA5 "
                  "reanalysis through Open-Meteo at its native hourly resolution. The PVWatts comparison assumes a "
                  "horizontal irradiance proxy and generic thermal parameters because rooftop orientation and the "
                  "manufacturer's temperature coefficient were unavailable.", y)
    y = table(pdf, ["HOURLY MODEL", "MAE", "RMSE", "R²", "DROPS", "UNMATCHED/DAY", "DELAY"], [
        (names[key], f'{float(exploratory[key]["mae_w"]):.2f}', f'{float(exploratory[key]["rmse_w"]):.2f}',
         f'{float(exploratory[key]["r2"]):.2f}', f'{alerts[key]["detected"]}/{alerts[key]["injected"]}',
         f'{float(alerts[key]["unmatched_alerts_per_date"]):.2f}',
         f'{float(alerts[key]["median_delay_minutes"]):.0f} min')
        for key in ("clock_median", "weather_ridge", "pvwatts_horizontal", "physics_hybrid")
    ], [162, 50, 52, 38, 54, 92, BODY - 448], y)
    y = para(pdf, "Errors are in watts. All models share 660 previously explored validation hours. Alert scores "
                  "come from 45 simulated drops and use the same fixed rule. Delay is conditional on timely "
                  "detection. The hybrid improved estimation and increased unmatched alerts versus weather Ridge.", y)
    y = heading(pdf, "External Dhaka dataset", y)
    y = para(pdf, f"The external release contains {external['rows']:,} half-hour records across "
                  f"{external['observed_dates']} dates, while its catalogue describes 30-second logging. The "
                  "tracking channel has one material power versus voltage-times-current discrepancy. The shared "
                  "irradiance plane, load and nameplate are unresolved. The released power is consistent with an "
                  "operating electrical product and the primary target is calculated maximum power. Those "
                  "differences prevent an interpretable transfer score.", y)
    para(pdf, "The fixed and tracking configurations are operating designs. No field fault labels, transfer MAE, "
              "or evidence for external alert sensitivity are available.", y, color=MUTED)
    pdf.showPage()

    y = frame(pdf, "Reproduction and sources", 4)
    y = heading(pdf, "Evidence and interpretation", y, 23)
    y = para(pdf, "The frozen archive digest, feature policy, row counts and chronological boundaries are recorded "
                  "in configs/frozen.json. The release comparison checks 15 numeric evidence files. The dashboard "
                  "publishes a compact attributed extract and reads precomputed tables at launch.", y)
    y = table(pdf, ["REPRODUCTION COMMAND", "PURPOSE"], [
        ("make setup PYTHON=python3.13", "Install the locked research environment"),
        ("make pipeline && make verify", "Rebuild and verify the frozen chronological study"),
        ("pip install -r requirements-research.txt", "Add optional physics and reporting dependencies"),
        ("make physics && make external", "Reproduce the exploratory analysis and external audit"),
        ("make app", "Open the read-only dashboard locally"),
    ], [223, BODY - 223], y)
    y = heading(pdf, "Sources", y)
    sources = [
        ("Primary data (CC BY 4.0)", "https://doi.org/10.17632/g6pxf8nnt6.1"),
        ("Related panel field study and specifications", "https://doi.org/10.1109/WIECON-ECE52138.2020.9398017"),
        ("External Dhaka field dataset (CC BY 4.0)", "https://doi.org/10.17632/x8wg7shknb.1"),
        ("Open-Meteo Historical Weather API and ERA5 definitions", "https://open-meteo.com/en/docs/historical-weather-api"),
        ("pvlib PVWatts DC model reference", "https://pvlib-python.readthedocs.io/en/stable/reference/generated/pvlib.pvsystem.pvwatts_dc.html"),
        ("Public repository and machine-readable research evidence", "https://github.com/Dev-Maidul/SolarWatch-BD"),
    ]
    for label, url in sources:
        y = para(pdf, link(url, label), y, size=10, leading=12)
    para(pdf, "Engineering use is limited by one rooftop, a calculated primary target and absent maintenance truth. "
              "A prospective follow-up would log irradiance in each panel plane, loading, and maintenance.",
         y - 5, color=MUTED)
    pdf.showPage()
    pdf.save()
    print(OUTPUT)


if __name__ == "__main__":
    main()
