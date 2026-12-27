"""
Export Complete Rev 3 Fabrication Package (JLCPCB 1oz Gerbers + CPL + STEP +
High-Res 3D Renders + 1:1 DIY Pen-Plotter / Toner-Transfer SVGs & PDFs).
Run with KiCad 10 bundled Python:
    & "C:\\Users\\VoltRare\\AppData\\Local\\Programs\\KiCad\\10.0\\bin\\python.exe" scripts\\export_rev3_fab.py
"""
import csv
import glob
import os
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB_PATH = os.path.join(ROOT, "HV_HBridge_Spindle_Driver.kicad_pcb")
FAB_DIR = os.path.join(ROOT, "fab")
GERBER_DIR = os.path.join(FAB_DIR, "gerbers")
DIY_DIR = os.path.join(FAB_DIR, "diy_plotter")
GERBER_ZIP = os.path.join(FAB_DIR, "HV_HBridge_Spindle_Driver_JLCPCB_Gerbers.zip")
CPL_PATH = os.path.join(FAB_DIR, "HV_HBridge_Spindle_Driver_CPL.csv")
BOM_PATH = os.path.join(FAB_DIR, "HV_HBridge_Spindle_Driver_BOM.csv")
STEP_PATH = os.path.join(FAB_DIR, "HV_HBridge_Spindle_Driver_3D.step")
TOP_PNG = os.path.join(FAB_DIR, "PCB_Top.png")
BOT_PNG = os.path.join(FAB_DIR, "PCB_Bottom.png")
KICAD_CLI = r"C:\Users\VoltRare\AppData\Local\Programs\KiCad\10.0\bin\kicad-cli.exe"


def run_cli(args, label):
    print(f"-> {label}...", flush=True)
    res = subprocess.run([KICAD_CLI] + args, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"ERROR in {label}:\nSTDOUT: {res.stdout}\nSTDERR: {res.stderr}")
        sys.exit(res.returncode)
    if res.stdout.strip():
        print("  ", res.stdout.strip().replace("\n", "\n   "))


def main():
    os.makedirs(FAB_DIR, exist_ok=True)
    os.makedirs(DIY_DIR, exist_ok=True)

    # 1. Clean old gerber artifacts so ZIP is 100% spotless
    if os.path.exists(GERBER_DIR):
        shutil.rmtree(GERBER_DIR)
    os.makedirs(GERBER_DIR, exist_ok=True)

    # 2. Export JLCPCB-compatible Protel-extension Gerbers + Excellon drills + drill map
    run_cli([
        "pcb", "export", "gerbers",
        "--output", GERBER_DIR + os.sep,
        "--layers", "F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts",
        "--subtract-soldermask",
        "--use-drill-file-origin",
        PCB_PATH,
    ], "Export JLCPCB Gerbers")

    run_cli([
        "pcb", "export", "drill",
        "--output", GERBER_DIR + os.sep,
        "--format", "excellon",
        "--excellon-units", "mm",
        "--excellon-zeros-format", "decimal",
        "--generate-map",
        "--map-format", "gerberx2",
        PCB_PATH,
    ], "Export Excellon drill + map")

    # Zip all files in fab/gerbers -> HV_HBridge_Spindle_Driver_JLCPCB_Gerbers.zip
    if os.path.exists(GERBER_ZIP):
        os.remove(GERBER_ZIP)
    gfiles = sorted(os.listdir(GERBER_DIR))
    with zipfile.ZipFile(GERBER_ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
        for fn in gfiles:
            zf.write(os.path.join(GERBER_DIR, fn), arcname=fn)
    print(f"-> Packed {len(gfiles)} files into {os.path.basename(GERBER_ZIP)} ({os.path.getsize(GERBER_ZIP):,} bytes)")

    # 3. Export updated CPL (Pick-and-Place CSV in mm) and verify BOM alignment
    run_cli([
        "pcb", "export", "pos",
        "--output", CPL_PATH,
        "--side", "both",
        "--format", "csv",
        "--units", "mm",
        "--exclude-dnp",
        PCB_PATH,
    ], "Export Pick-and-Place CPL")

    with open(CPL_PATH, "r", encoding="utf-8") as f:
        cpl_rows = list(csv.DictReader(f))
    cpl_refs = {r["Ref"] for r in cpl_rows}
    bom_refs = set()
    if os.path.exists(BOM_PATH):
        with open(BOM_PATH, "r", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                for tok in r["Refs"].split(","):
                    tok = tok.strip()
                    if tok:
                        bom_refs.add(tok)
    missing_in_cpl = sorted(bom_refs - cpl_refs)
    extra_in_cpl = sorted(cpl_refs - bom_refs)
    print(f"-> CPL/BOM check: CPL={len(cpl_refs)} parts, BOM={len(bom_refs)} parts, missing_in_CPL={missing_in_cpl}, extra_in_CPL={extra_in_cpl}")

    # 4. Export 1:1 DIY Pen-Plotter & Toner-Transfer Copper Masks (SVGs + PDFs)
    # Clean old files in diy_plotter except README.md
    for p in glob.glob(os.path.join(DIY_DIR, "*")):
        if os.path.basename(p).lower() != "readme.md":
            os.remove(p)

    diy_jobs = [
        # Direct pen-plotter (resist pen draws directly onto facing copper side!)
        ("F_Cu_direct_plot",          "F.Cu,Edge.Cuts",              False, 1),
        ("B_Cu_direct_plot_mirrored", "B.Cu,Edge.Cuts",              True,  1),
        # Laser toner-transfer (printed on paper, ironed face-down onto copper!)
        ("F_Cu_toner_mirrored",       "F.Cu,Edge.Cuts",              True,  1),
        ("B_Cu_toner_unmirrored",     "B.Cu,Edge.Cuts",              False, 1),
        # 1:1 Assembly / Drill Alignment Template (top-down reference)
        ("Drill_Map_1to1",            "F.Cu,F.Silkscreen,Edge.Cuts", False, 1),
    ]
    for stem, layers, mirror, drill_opt in diy_jobs:
        svg_out = os.path.join(DIY_DIR, stem + ".svg")
        pdf_out = os.path.join(DIY_DIR, stem + ".pdf")
        svg_args = [
            "pcb", "export", "svg",
            "--output", svg_out,
            "--layers", layers,
            "--black-and-white",
            "--exclude-drawing-sheet",
            "--page-size-mode", "2",
            "--drill-shape-opt", str(drill_opt),
            "--mode-single",
            "--scale", "1",
        ]
        pdf_args = [
            "pcb", "export", "pdf",
            "--output", pdf_out,
            "--layers", layers,
            "--black-and-white",
            "--drill-shape-opt", str(drill_opt),
            "--mode-single",
            "--scale", "1",
        ]
        if mirror:
            svg_args.append("--mirror")
            pdf_args.append("--mirror")
        run_cli(svg_args + [PCB_PATH], f"Export DIY SVG {stem}")
        run_cli(pdf_args + [PCB_PATH], f"Export DIY PDF {stem}")

    # Also export dedicated drill report & PDF drill hit map into diy_plotter/
    run_cli([
        "pcb", "export", "drill",
        "--output", DIY_DIR + os.sep,
        "--format", "excellon",
        "--excellon-units", "mm",
        "--generate-map",
        "--map-format", "pdf",
        "--generate-report",
        "--report-path", os.path.join(DIY_DIR, "Drill_Summary.txt"),
        PCB_PATH,
    ], "Export DIY Drill Map PDF + Summary")
    # Remove duplicate raw .drl in diy_plotter (keep only human-friendly drill PDF + summary)
    for fn in os.listdir(DIY_DIR):
        if fn.endswith(".drl"):
            os.remove(os.path.join(DIY_DIR, fn))

    # 5. Export updated 3D STEP model
    run_cli([
        "pcb", "export", "step",
        "--output", STEP_PATH,
        "--subst-models",
        PCB_PATH,
    ], "Export 3D STEP model")

    # 6. Render high-resolution (2000x2000) raytraced Top & Bottom PNGs
    run_cli([
        "pcb", "render",
        "--output", TOP_PNG,
        "--side", "top",
        "--quality", "high",
        "--width", "2000",
        "--height", "2000",
        "--background", "opaque",
        "--zoom", "1.05",
        PCB_PATH,
    ], "Render high-res PCB_Top.png")

    run_cli([
        "pcb", "render",
        "--output", BOT_PNG,
        "--side", "bottom",
        "--quality", "high",
        "--width", "2000",
        "--height", "2000",
        "--background", "opaque",
        "--zoom", "1.05",
        PCB_PATH,
    ], "Render high-res PCB_Bottom.png")

    # 7. Remove temporary preview / scratch DRC files from fab/
    for tmp in ("PCB_Top_preview.png", "PCB_Bottom_preview.png", "drc_rev3.json"):
        tp = os.path.join(FAB_DIR, tmp)
        if os.path.exists(tp):
            os.remove(tp)
            print(f"-> Cleaned temporary file fab/{tmp}")

    print("\nALL REV 3 FABRICATION EXPORTS COMPLETE!")


if __name__ == "__main__":
    main()
