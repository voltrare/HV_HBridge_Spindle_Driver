# DIY Home Etching & Pen-Plotter Fabrication Pack (Rev 3)

These 1:1 (`100.0 × 100.0 mm`) black-and-white copper artwork files are generated directly from `HV_HBridge_Spindle_Driver.kicad_pcb` (Rev 3 Dual-Purpose layout) with **small pilot drill dimples** (`--drill-shape-opt 1`) etched into the center of every pad and via for self-centering hand drilling.

## Which Files to Use

| Fabrication Method | Top Copper (`F.Cu`) | Bottom Copper (`B.Cu`) | Notes |
|---|---|---|---|
| **Direct Pen Plotter** (resist pen / Sharpie drawing directly onto bare copper) | `F_Cu_direct_plot.svg` (or `.pdf`) | `B_Cu_direct_plot_mirrored.svg` (or `.pdf`) | Place `F.Cu` face-up to plot top; flip blank horizontally and plot `B_Cu_direct_plot_mirrored` onto the bottom face. |
| **Laser Toner Transfer** (print on glossy/transfer paper, iron face-down onto copper) | `F_Cu_toner_mirrored.pdf` (or `.svg`) | `B_Cu_toner_unmirrored.pdf` (or `.svg`) | Print at **100% / Actual Size** (disable "Fit to Page"). Verify the outer border measures exactly `100.0 × 100.0 mm`. |
| **Hand Drilling & Assembly Guide** | `Drill_Map_1to1.pdf` (or `.svg`) | `HV_HBridge_Spindle_Driver-drl_map.pdf` + `Drill_Summary.txt` | Lists exact bit sizes and hole counts. |

## Rev 3 DIY Design Guarantees
- **Minimum trace width:** `0.60 mm` (`23.6 mil`) everywhere — zero narrow neck-downs.
- **Minimum spacing:** `≥ 0.50–0.60 mm` logic/gate, `≥ 1.15 mm` Voronoi HV channels, `8.85 mm` uninterrupted galvanic isolation gap (`5.7 kVrms`).
- **Zero `90°` sharp corners** (`218` tangent `PCB_ARC` curves on parallel `0°/45°/90°` buses + `100%` curved teardrops on all non-SOIC pads and vias) to prevent over-etch acid traps.
- **Safe DIY Cutting & M3 Mounting Margins:** Logic copper pulled `≥ 2.10 mm` inside top/left/right edges, `100 V` HV copper pulled `≥ 3.05 mm` inside left/right edges and `≥ 2.90 mm` behind the bottom heatsink edge (zero copper south of `Q1–Q5`), plus circular M3 screw-head / standoff keepouts (`Ø 6.1 mm` on `H1/H2`, `Ø 7.1 mm` on `H3/H4`) so cutting the board or tightening standoffs can never chip or short copper.
- **DIY-drillable vias (`101` total, down `34%` from `153` in Rev 2):**
  - Signal / Gate vias (`90×`): `1.5 mm` pad / `0.8 mm` drill (`0.35 mm` annular ring).
  - High-voltage bus vias (`11×`): `2.0 mm` pad / `1.0 mm` drill (`0.50 mm` annular ring).
- **Non-PTH Double-Sided Soldering Ready:** All `28` through-hole pins under flush plastic bodies (`J1–J5`, `C25–C29`, `F1`) have bottom-side (`B.Cu`) copper continuity, with `4` exposed off-body wire-jumper stitching vias placed cleanly outside component bodies.

## DIY Build Tips (1 oz Copper, `35 µm`)
1. **Registration:** Drill the 4 corner mounting holes (`H1–H4`, `3.2 mm`) or two diagonal alignment vias (`0.8 mm`) first to align `F.Cu` and `B.Cu` within `±0.15 mm` before etching.
2. **Via Stitching (No PTH):** Thread `0.5–0.6 mm` solid tinned copper wire (or salvaged resistor lead cutoffs) through the `0.8 mm` signal vias and `0.8 mm` wire through the `1.0 mm` HV bus vias, solder both faces, and trim flush.
3. **10 A Busbar Tinning:** Because bare home-etched boards have no solder mask, tin the wide Voronoi `/HV_100V`, `/M_PLUS`, `/M_MINUS`, `/BRK_SW`, and `GNDPWR` busbars with a thin fillet of `63/37` solder (or lay a single `18 AWG` bare copper reinforcement wire along the `100 V` bus if running continuous `10 A` peak loads).
4. **Heatsink Mounting (`Q1–Q5`):** All five TO-247 MOSFETs align along the bottom edge (`Y = 95.0 mm`). Use **silicone thermal pads + nylon shoulder washers** on every MOSFET tab (`Drain` is electrically live at `100 V` on `Q1/Q2`, `M+/M-` on `Q3/Q4`, and `/BRK_SW` on `Q5`!).
