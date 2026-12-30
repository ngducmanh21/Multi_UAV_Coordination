"""Build the polished A4 Word report docs/project/PRELIMINARY_REPORT_GROUP2.docx with 300 DPI charts."""

import json
import math
import platform
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

FIG_DIR = ROOT / "docs" / "project" / "figures"
FIG_BENCH = FIG_DIR / "fig9_group2_comparison.png"
FIG_RANGE = FIG_DIR / "fig10_long_range_corridors.png"
FIG_SCI = FIG_DIR / "fig11_scientific_suite.png"
FIG_SCALE = FIG_DIR / "fig12_scalability_4_8_16.png"
DOCX_PATH = ROOT / "docs" / "project" / "PRELIMINARY_REPORT_GROUP2.docx"
JSON_G2 = ROOT / "docs" / "project" / "benchmark_group2_results.json"
JSON_SCI = ROOT / "docs" / "project" / "benchmark_scientific_results.json"
JSON_SCALE = ROOT / "docs" / "project" / "benchmark_scale_results.json"

NAVY = "#132E49"
TEAL = "#0E6F73"
BLUE = "#1D5E9B"
AMBER = "#D97706"
GREEN = "#15803D"
PURPLE = "#6D28D9"
SLATE = "#334155"
MUTED = "#64748B"
BG_SOFT = "#F4F8FB"
BG_TEAL = "#E6F4F5"
BORDER = "#CBD5E1"


def _setup_plt():
    plt.rcParams["font.family"] = "DejaVu Sans"
    for name in ("Segoe UI", "Arial", "Tahoma"):
        try:
            from matplotlib import font_manager
            if any(name.lower() in f.name.lower() for f in font_manager.fontManager.ttflist):
                plt.rcParams["font.family"] = name
                break
        except Exception:
            pass
    plt.rcParams["axes.unicode_minus"] = False


def build_benchmark_chart(rows):
    _setup_plt()
    by_key = {(r["scenario"], r["method"]): r for r in rows}
    methods = [
        ("greedy_3d", "Greedy\n3D", "#64748B"),
        ("regret2", "Regret-2", "#0EA5E9"),
        ("pair_alns", "Pair-ALNS", GREEN),
        ("tabu_search", "Tabu\nSearch", AMBER),
        ("ga", "GA", PURPLE),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(11.2, 4.0), dpi=300)
    panels = [
        ("50 đơn · Makespan (thấp tốt hơn)", "giây (s)", "07_shift_50_orders", "makespan_s", "{:.0f}"),
        ("50 đơn · Năng lượng / đơn", "Wh / đơn", "07_shift_50_orders", "wh_per_order", "{:.2f}"),
        ("Chèn khẩn · Max giao khẩn", "giây (s)", "dyn_midflight_urgent", "max_urgent_s", "{:.0f}"),
    ]
    for ax, (title, ylabel, scen, field, fmt) in zip(axes, panels):
        labels = [m[1] for m in methods]
        vals = [by_key[(scen, m[0])][field] for m in methods]
        cols = [m[2] for m in methods]
        bars = ax.bar(labels, vals, color=cols, width=0.62, edgecolor="#0F172A", linewidth=0.4, zorder=3)
        ax.set_title(title, fontsize=10.2, fontweight="bold", color=NAVY, pad=10)
        ax.set_ylabel(ylabel, fontsize=8.8, color=SLATE)
        ax.grid(axis="y", linestyle="--", color="#CBD5E1", linewidth=0.6, zorder=0)
        ax.set_ylim(0, max(vals) * 1.22)
        ax.tick_params(axis="x", labelsize=8.2, colors=SLATE)
        ax.tick_params(axis="y", labelsize=8.0, colors=MUTED)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color(BORDER)
        ax.spines["bottom"].set_color(BORDER)
        for b, v in zip(bars, vals):
            ax.text(
                b.get_x() + b.get_width() / 2,
                v + max(vals) * 0.025,
                fmt.format(v),
                ha="center",
                va="bottom",
                fontsize=8.0,
                fontweight="bold",
                color=NAVY,
            )
    fig.suptitle(
        "So sánh công bằng 5 phương pháp (cùng mô hình năng lượng 3D + 11 trạm đổi pin)",
        fontsize=11.8,
        fontweight="bold",
        color=NAVY,
        y=0.99,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_BENCH, dpi=300, facecolor="white")
    plt.close(fig)


def compute_long_range_pairs():
    from core.online.campus import campus_hub_scenario
    from core.online.hub_workflow import HubWorkflowEnv
    from core.online.pdptw import pdptw_config, _leg_profile, _leg_energy_from_profile

    cfg = campus_hub_scenario()
    env = HubWorkflowEnv(cfg)
    cfg_dp = pdptw_config(env)
    homes = {v["home"] for v in env.vehicles}
    pads = [p for p in cfg["campus"]["pads"] if p["node"] not in homes]
    pairs = []
    for i, a in enumerate(pads):
        for b in pads[i + 1 :]:
            prof = _leg_profile(env, a["node"], b["node"], 3.0)
            if not math.isfinite(prof[0]):
                continue
            dist, ticks, _, _ = prof
            e0 = _leg_energy_from_profile(cfg_dp, prof, 0.0)
            e15 = _leg_energy_from_profile(cfg_dp, prof, 1.5)
            e30 = _leg_energy_from_profile(cfg_dp, prof, 3.0)
            pairs.append((dist, a["code"], b["code"], ticks, e0, e15, e30, e30 / max(1e-6, e0)))
    pairs.sort(reverse=True)
    return pairs


def build_long_range_chart(top_pairs):
    _setup_plt()
    labels = [f"{a.replace('P-', '')} ↔ {b.replace('P-', '')}\n({d:.0f} m)" for d, a, b, *_ in top_pairs]
    e0 = [p[4] for p in top_pairs]
    e15 = [p[5] for p in top_pairs]
    e30 = [p[6] for p in top_pairs]

    x = np.arange(len(labels))
    w = 0.25
    fig, ax = plt.subplots(figsize=(10.2, 3.8), dpi=300)
    b1 = ax.bar(x - w, e0, w, label="Bay rỗng (0 kg)", color="#94A3B8", zorder=3)
    b2 = ax.bar(x, e15, w, label="Tải 1,5 kg", color="#0EA5E9", zorder=3)
    b3 = ax.bar(x + w, e30, w, label="Đầy tải 3,0 kg", color=NAVY, zorder=3)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8.2, color=SLATE)
    ax.set_ylabel("Năng lượng 1 chiều (Wh)", fontsize=9.0, color=SLATE)
    ax.set_title(
        "6 tuyến hành lang xa nhất trên CAMPUS_CORE: Ảnh hưởng phi tuyến của tải trọng",
        fontsize=11.0,
        fontweight="bold",
        color=NAVY,
        pad=10,
    )
    ax.set_ylim(0, max(e30) * 1.24)
    ax.grid(axis="y", linestyle="--", color="#CBD5E1", linewidth=0.6, zorder=0)
    ax.legend(frameon=True, facecolor="white", edgecolor=BORDER, fontsize=8.5, ncol=3, loc="upper right")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    for bars in (b1, b3):
        for b in bars:
            v = b.get_height()
            ax.text(b.get_x() + b.get_width() / 2, v + 0.08, f"{v:.2f}", ha="center", va="bottom", fontsize=7.4, color=NAVY)
    fig.tight_layout()
    fig.savefig(FIG_RANGE, dpi=300, facecolor="white")
    plt.close(fig)


# --- Word styling helpers ---
def _hex_to_rgb(h):
    h = h.lstrip("#")
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _set_cell_shading(cell, fill_hex):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex.lstrip("#")}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(cell, top=80, bottom=80, left=100, right=100):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def _set_table_borders(table, color="CBD5E1", sz="4"):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
        f"</w:tblBorders>"
    )
    tblPr.append(borders)


def add_heading(doc, text, level=1):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14 if level == 1 else 10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Segoe UI"
    r.bold = True
    r.font.size = Pt(14 if level == 1 else 11.2)
    r.font.color.rgb = _hex_to_rgb(NAVY if level == 1 else TEAL)
    if level == 1:
        pPr = p._p.get_or_add_pPr()
        pBdr = parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="10" w:space="3" w:color="{TEAL.lstrip("#")}"/></w:pBdr>')
        pPr.append(pBdr)
    return p


def add_para(doc, text, bold_prefix=None, space_after=5, italic=False, color=SLATE, size=9.8):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.18
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.font.name = "Segoe UI"
        rb.bold = True
        rb.font.size = Pt(size)
        rb.font.color.rgb = _hex_to_rgb(NAVY)
    r = p.add_run(text)
    r.font.name = "Segoe UI"
    r.italic = italic
    r.font.size = Pt(size)
    r.font.color.rgb = _hex_to_rgb(color)
    return p


def add_bullet(doc, bold_prefix, text):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.15
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.font.name = "Segoe UI"
        rb.bold = True
        rb.font.size = Pt(9.6)
        rb.font.color.rgb = _hex_to_rgb(NAVY)
    r = p.add_run(text)
    r.font.name = "Segoe UI"
    r.font.size = Pt(9.6)
    r.font.color.rgb = _hex_to_rgb(SLATE)
    return p


def add_callout(doc, title, text, bg=BG_TEAL, border_hex=TEAL):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    cell = tbl.cell(0, 0)
    cell.width = Cm(16.6)
    _set_cell_shading(cell, bg)
    _set_cell_margins(cell, top=110, bottom=110, left=160, right=160)
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:left w:val="single" w:sz="20" w:space="0" w:color="{border_hex.lstrip("#")}"/>'
        f'<w:top w:val="none"/><w:right w:val="none"/><w:bottom w:val="none"/>'
        f"</w:tcBorders>"
    )
    tcPr.append(tcBorders)
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.16
    rt = p.add_run(title + " ")
    rt.font.name = "Segoe UI"
    rt.bold = True
    rt.font.size = Pt(9.4)
    rt.font.color.rgb = _hex_to_rgb(NAVY)
    rb = p.add_run(text)
    rb.font.name = "Segoe UI"
    rb.font.size = Pt(9.4)
    rb.font.color.rgb = _hex_to_rgb(SLATE)
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)


def add_styled_table(doc, headers, rows, col_widths_cm=None, font_size=8.3, highlight_cols=()):
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    _set_table_borders(tbl)
    hdr_row = tbl.rows[0]
    for i, h in enumerate(headers):
        c = hdr_row.cells[i]
        _set_cell_shading(c, NAVY)
        _set_cell_margins(c, top=75, bottom=75, left=70, right=70)
        c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i > 0 else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(h)
        r.font.name = "Segoe UI"
        r.bold = True
        r.font.size = Pt(font_size)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    for r_idx, row_data in enumerate(rows):
        bg = BG_SOFT if r_idx % 2 == 1 else "FFFFFF"
        row = tbl.rows[r_idx + 1]
        for c_idx, val in enumerate(row_data):
            c = row.cells[c_idx]
            _set_cell_shading(c, bg)
            _set_cell_margins(c, top=58, bottom=58, left=70, right=70)
            c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = c.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_idx in highlight_cols else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_after = Pt(0)
            txt = str(val)
            bold = False
            if txt.startswith("**") and txt.endswith("**"):
                txt = txt[2:-2]
                bold = True
            r = p.add_run(txt)
            r.font.name = "Segoe UI"
            r.bold = bold
            r.font.size = Pt(font_size)
            r.font.color.rgb = _hex_to_rgb(NAVY if bold else SLATE)
    if col_widths_cm:
        for row in tbl.rows:
            for i, w in enumerate(col_widths_cm):
                row.cells[i].width = Cm(w)
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)
    return tbl


def main():
    g2_rows = json.loads(JSON_G2.read_text(encoding="utf-8"))
    build_benchmark_chart(g2_rows)
    all_pairs = compute_long_range_pairs()
    top_pairs = all_pairs[:6]
    median_dist = all_pairs[len(all_pairs) // 2][0]
    gt_20pct = sum(1 for p in all_pairs if 2 * p[6] > 6.0)
    build_long_range_chart(top_pairs)

    doc = Document()
    for sec in doc.sections:
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.top_margin = Cm(1.8)
        sec.bottom_margin = Cm(1.8)
        sec.left_margin = Cm(2.1)
        sec.right_margin = Cm(2.1)

    # Normal style font
    normal = doc.styles["Normal"]
    normal.font.name = "Segoe UI"
    normal.font.size = Pt(9.8)

    # Header banner
    banner = doc.add_table(rows=1, cols=1)
    banner.alignment = WD_TABLE_ALIGNMENT.CENTER
    bc = banner.cell(0, 0)
    bc.width = Cm(16.8)
    _set_cell_shading(bc, NAVY)
    _set_cell_margins(bc, top=220, bottom=220, left=240, right=240)
    bp1 = bc.paragraphs[0]
    bp1.paragraph_format.space_after = Pt(4)
    rt = bp1.add_run("BÁO CÁO SƠ BỘ · NHÓM 2")
    rt.font.name = "Segoe UI"
    rt.bold = True
    rt.font.size = Pt(10.5)
    rt.font.color.rgb = _hex_to_rgb("#5EEAD4")
    bp2 = bc.add_paragraph()
    bp2.paragraph_format.space_after = Pt(6)
    rh = bp2.add_run("Nghiên cứu và Tối ưu hóa Thuật toán Điều phối Đa UAV trên Campus UTC")
    rh.font.name = "Segoe UI"
    rh.bold = True
    rh.font.size = Pt(17.5)
    rh.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    bp3 = bc.add_paragraph()
    bp3.paragraph_format.space_after = Pt(0)
    rs = bp3.add_run(
        "Dự án Multi UAV Coordination  ·  Ngày 2026-12-30  ·  Commit tham chiếu: 1417ff9  ·  "
        "Môi trường: Python 3.12.10, " + platform.system() + " " + platform.release()
    )
    rs.font.name = "Segoe UI"
    rs.font.size = Pt(8.8)
    rs.font.color.rgb = _hex_to_rgb("#CBD5E1")

    doc.add_paragraph().paragraph_format.space_after = Pt(4)

    add_callout(
        doc,
        "Tóm tắt điều hành:",
        "Báo cáo làm rõ thuật toán D-PDPTW Bi-Layer Rolling-Horizon đang vận hành, mở rộng mã nguồn với "
        "hai metaheuristic mới (Tabu Search và Genetic Algorithm), hoàn tất kiểm thử 16/16 unit tests OK "
        "và tổng cộng 67 lượt thực nghiệm trên cùng mô hình năng lượng 3D: 25/25 lượt benchmark 5 phương pháp, "
        "Exact Optimality Gap (936 phương án khả thi — 0,0% gap), Battery Swap Ablation (4 cấu hình), "
        "Budget Sensitivity (12 lượt) và Multi-seed 5×5 (25 lượt, tính mean ± std). "
        "Cấu hình khuyến nghị là D-PDPTW Bi-Layer (Regret-2 + Pair-ALNS) + Trạm đổi pin tự động.",
    )

    # Section 1
    add_heading(doc, "1. Thuật toán đang sử dụng, khả năng mở rộng và điều kiện phát triển", level=1)
    add_para(
        doc,
        "Hệ thống giải bài toán D-PDPTW (Dynamic Pickup and Delivery Problem with Time Windows) "
        "trên đồ thị hành lang 3D CAMPUS_CORE (2.045 nút, 3.991 cạnh, 23 bãi giao–nhận, 4 ô sạc riêng H1–H4 "
        "tại P-HUB, 3 tầng độ cao 35 / 65 / 105 m) theo chu kỳ cửa sổ trượt ΔT = 10 s (tổng ngân sách 1,2 s/chu kỳ).",
    )
    add_bullet(doc, "Tầng trên (Assignment & Sequencing): ", "Khóa tiền tố đã cam kết (vehicle_commitment); khởi tạo bằng Regret-2 Insertion (0,25 s, cửa sổ ≤ 16 đơn, tối đa 3 đơn/UAV); cải tiến cục bộ trên các cặp normal chưa khóa bằng cờ upper_solver ∈ {regret2, alns, tabu, ga} (0,15 s); áp dụng Priority Tier Gate để bảo vệ thứ tự giao urgent → important → normal.")
    add_bullet(doc, "Tầng dưới (Space–Time Reservation & Energy Feedback): ", "Đặt chỗ ưu tiên (uav_priority) với giãn cách ≥ 6,0 m và khóa bãi độc chiếm; xử lý xung đột 3 lớp (giảm tốc 1,8–3,0 m/s, đổi nhánh tránh phạt mềm, hoãn cất cánh 30/60/90 s); nếu pin về hub dự kiến < 15% (4,5 Wh), cặp (order, uav) bị đẩy vào forbidden_pairs và trả ngược lên Tầng trên.")
    add_bullet(doc, "Mạng lưới 11 trạm đổi pin tự động: ", "P-HUB (8 pin) + 10 bãi hiện trường (3–4 pin/trạm, tổng 42 khay), đổi nhanh 10 s khi pin ≤ 65% tại bãi (≤ 95% tại hub), tự sạc lại trong khay 0,08 Wh/s.")

    add_heading(doc, "1.1. Khả năng mở rộng và điều kiện cần thiết để phát triển", level=2)
    add_styled_table(
        doc,
        ["Trục mở rộng", "Hiện trạng", "Nút thắt kỹ thuật", "Điều kiện cần để phát triển"],
        [
            ["Số lượng UAV", "4 UAV mượt; đã thử 8 UAV", "Replanning đặt chỗ 8 UAV có lúc > 7 s", "Chỉ mục đặt chỗ gia tăng (incremental reservation), giữ P95 < 1,2 s"],
            ["Mật độ đơn hàng", "50 đơn/ca; cửa sổ 16 đơn", "Cửa sổ cố định dễ mất tối ưu toàn cục", "Cửa sổ thích nghi theo độ khẩn và phân cụm không gian"],
            ["Quy mô bản đồ", "CAMPUS_CORE (2.045 nút)", "Dijkstra lặp lại có cache", "Chuyển sang A* / contraction hierarchies cho tuyến liên khu"],
            ["Nhánh MARL", "Graph-MAPPO v2 (CPU pilot)", "Thời gian chờ +31,4% so với Heuristic", "Huấn luyện đa seed trên GPU NVIDIA, mở rộng học phân đơn"],
            ["Hạ tầng vận hành", "Backend local (PG / JSON)", "Chưa có HTTPS public & UAV thật", "Hiệu chuẩn mô hình công suất thực nghiệm & deploy backend HTTPS"],
        ],
        col_widths_cm=[2.8, 3.6, 4.4, 6.0],
        font_size=8.2,
    )

    # Section 1.2 - Literature Review (China & International)
    add_heading(doc, "1.2. Tổng quan nghiên cứu Trung Quốc và quốc tế (Literature Review)", level=2)
    add_para(
        doc,
        "Bối cảnh 'kinh tế tầm thấp' (Low-Altitude Economy / 低空经济) tại Trung Quốc (Meituan tại Thâm Quyến/Bắc Kinh, "
        "SF Express, các nhóm Beihang, Tsinghua, GDUT, PolyU) thúc đẩy mạnh các mô hình giao hàng đô thị dùng mạng "
        "hành lang an toàn, tủ nhận hàng thông minh và trạm đổi pin tự động. Bảng dưới đối chiếu các công trình tiêu biểu "
        "với kiến trúc hiện tại của dự án:",
    )
    add_styled_table(
        doc,
        ["Công trình", "Bài toán & Phương pháp chính", "Điểm giao thoa / Bài học cho dự án"],
        [
            ["**Mulumba et al. (2024)**\nComputers & Operations Research", "Drone-assisted Pickup & Delivery (PDP) giải bằng ALNS", "Khẳng định ALNS là chuẩn metaheuristic mạnh cho bài toán ghép cặp nhận–trả có UAV"],
            ["**Meng et al. (2024)**\nEuropean J. Operational Research", "Multi-visit drone-assisted PDPTW (đa điểm dừng, cửa sổ thời gian)", "Cơ sở lý thuyết cho route_stops đa điểm thay vì giao 1 kiện/chuyến"],
            ["**Chen, Zheng & Zhang (2025)**\nMathematics 13(20):3243 (TQ)", "Multi-Depot Battery Swapping Cabinet LRP (BSC-LRP) bằng Branch-and-Price cải tiến", "Hướng nâng cấp từ 11 trạm đổi pin cố định sang tối ưu đồng thời vị trí & số khay pin"],
            ["**Yao, Ding & Zhao (2026)**\narXiv:2608.11477 (Thâm Quyến)", "Stochastic Corridor Time Network Capacity Planning; Benders decomposition", "Trùng khớp bài toán đặt chỗ hành lang theo khung thời gian (time-expanded corridor) của Tầng dưới"],
            ["**Pillac et al. (2013)**\nEJOR 225(1):1–11", "Tổng quan Dynamic VRP & cơ chế rolling-horizon", "Nền tảng thiết kế cửa sổ trượt ΔT = 10 s và điểm cam kết (commitment point)"],
        ],
        col_widths_cm=[4.4, 6.2, 6.2],
        font_size=7.9,
    )

    # Section 2
    add_heading(doc, "2. Các yếu tố ảnh hưởng đến quá trình vận hành UAV", level=1)
    add_bullet(doc, "Năng lượng (mô hình 3D hai chiều): ", "P(m_uav + m_e, v_h, v_z) = 2,4·(m_uav + m_e)^1.5 + 0,2·v_h² + P_vertical, với m_uav = 4,0 kg, hệ số leo 18,0 W·s/(kg·m) (gấp 3× hạ 6,0 W·s/(kg·m)). Khối lượng thay đổi sau mỗi điểm dừng nên trả kiện nặng sớm giúp tiết kiệm trực tiếp điện năng. Mạng đổi pin 10 s cắt mạnh thời gian sạc chậm ở hub (ca 50 đơn: từ 2.640 s xuống 4 s).")
    add_bullet(doc, "Vận đơn: ", "Tải tối đa 3,0 kg/UAV, kích thước khay 40 × 30 × 25 cm, 3 mức ưu tiên (urgent, important, normal) và cấu trúc ghép điểm (same-pad vs cross-pad).")
    add_bullet(doc, "Thời gian: ", "Hạn giao (deadline_s), thời gian phục vụ bãi (2 s), đổi pin (10 s) và giảm tốc tránh xung đột (1,8–3,0 m/s) quyết định trực tiếp makespan và tỷ lệ đúng hạn.")
    add_bullet(doc, "Hành lang & sự cố: ", "Đóng hành lang giữa chuyến kéo dài đường vòng, có thể kích hoạt Energy Feedback hoặc giữ ca an toàn khi bãi bị cô lập (ví dụ Ca 08: đóng cạnh 310 ↔ 2042).")

    # Section 3
    add_heading(doc, "3. Tổng hợp & so sánh 05 mô hình (Input → Problem → Output → Comparison)", level=1)
    add_styled_table(
        doc,
        ["Mô hình / Thuật toán", "Input", "Problem (Cơ chế giải)", "Output & Đặc tính"],
        [
            ["**1. Greedy 3D**\n(greedy_3d)", "Đơn chờ, vị trí/pin UAV, đồ thị CAMPUS_CORE", "Gán tham lam theo ưu tiên/khoảng cách gần nhất, không tối ưu lại chuỗi dừng", "Tính nhanh nhất; dễ đảo ưu tiên nghiêm trọng khi tải lớn hoặc đơn khẩn đến sau"],
            ["**2. Regret-2**\n(regret2)", "≤ 16 đơn chờ, tiền tố khóa, forbidden_pairs, sàn ETA", "Chèn lặp cặp (p, d) theo chỉ số tiếc nuối Regret-2 + slack_boost; không chạy metaheuristic", "Nhanh, ổn định, 0 đảo ưu tiên trên 4/5 kịch bản"],
            ["**3. Pair-ALNS**\n(pair_alns — mặc định)", "Nghiệm Regret-2, budget 0,15 s, 12 vòng, 3 toán tử", "Phá hủy–sửa chữa thích nghi theo cặp (random, worst, Shaw) + Simulated Annealing", "Cân bằng nhất giữa năng lượng (2,66 Wh/đơn ở 50 đơn), độ trễ và kỷ luật ưu tiên"],
            ["**4. Tabu Search**\n(tabu_search — mới)", "Nghiệm Regret-2, budget 0,15 s, max_iter=16, tenure=5", "Lân cận Relocate & Swap liên UAV, danh sách tabu + tiêu chuẩn aspiration", "Mạnh ở ca chèn khẩn động (makespan 779 s, −25,2% so với Greedy)"],
            ["**5. Genetic Algorithm**\n(ga — mới)", "Quần thể 10 nghiệm (seed Regret-2), 8 thế hệ, p_mut=0,35", "Tournament, lai ghép bảo toàn cặp & kế thừa UAV, đột biến relocate/swap, elitism=1", "Dẫn đầu makespan 50 đơn (1.504 s) và max giao khẩn động (186 s)"],
        ],
        col_widths_cm=[3.2, 3.8, 5.2, 4.6],
        font_size=8.0,
    )

    # Section 3.0 - Detailed algorithm mechanics
    add_heading(doc, "3.0. Cơ chế hoạt động chi tiết của từng thuật toán", level=2)
    add_para(
        doc,
        "Để đảm bảo so sánh minh bạch, cả 4 thuật toán D-PDPTW (Regret-2, Pair-ALNS, Tabu Search, GA) đều dùng chung "
        "hàm kiểm tra tính khả thi evaluate_stops_preliminary (coupling, precedence, tải trọng ≤ 3 kg, hạn giao, "
        "năng lượng 3D + dự phòng 15%), cùng tiền tố khóa vehicle_commitment và cùng Tầng dưới. "
        "Sự khác biệt nằm ở cách mỗi thuật toán xây dựng và cải tiến tập lộ trình chưa khóa:",
    )

    add_heading(doc, "a) Greedy 3D (greedy_3d — Baseline tham lam)", level=2)
    add_bullet(doc, "Ý tưởng cốt lõi: ", "Tại mỗi lượt rảnh, hệ thống chọn đơn ưu tiên cao hoặc gần nhất và gán ngay cho UAV khả dụng có chi phí chèn cục bộ thấp nhất. Không dùng chuỗi route_stops linh hoạt để chèn động đơn khác bãi giữa chuyến, không thực hiện vòng lặp cải tiến sau khi gán.")
    add_bullet(doc, "Luồng chạy: ", "(1) Sắp xếp hàng đợi đơn chờ → (2) Lọc các UAV rảnh không bị sự cố/đổi pin → (3) Chọn cặp (đơn, UAV) hợp lệ đầu tiên có chi phí thấp nhất → (4) Gửi thẳng sang kiểm tra đặt chỗ & xuất phát.")
    add_bullet(doc, "Độ phức tạp & đặc tính: ", "O(|I|·|K|), thời gian dispatch rất nhỏ (54–495 ms trên các ca 12–50 đơn). Nhược điểm: quyết định mang tính thiển cận (myopic), không thể hoán đổi hay tái sắp xếp lại đơn khi đơn khẩn đến sau → gây đảo ưu tiên nghiêm trọng (22, 25 lần ở 30 đơn; 13, 46 lần ở 50 đơn).")

    add_heading(doc, "b) D-PDPTW Regret-2 Insertion (regret2 — Heuristic xây dựng)", level=2)
    add_bullet(doc, "Ý tưởng cốt lõi: ", "Thay vì chèn đơn rẻ nhất trước (dễ bỏ lỡ đơn 'khó' chỉ có 1 UAV phù hợp), Regret-2 ưu tiên chèn đơn có 'chi phí tiếc nuối' lớn nhất — tức là chênh lệch chi phí giữa UAV tốt nhất và tốt nhì.")
    add_bullet(doc, "Công thức & luồng chạy: ", "Duyệt nghiêm ngặt theo 3 tầng urgent → important → normal. Với mỗi đơn o, thử mọi cặp vị trí chèn hợp lệ (p_idx < d_idx sau điểm khóa) trên từng UAV khả dụng để lấy chi phí biên Δc1 ≤ Δc2. Tính Regret(o) = (Δc2 − Δc1) + slack_boost(deadline). Chọn đơn có Regret lớn nhất, chèn vào UAV tốt nhất, cập nhật sàn ETA tầng ưu tiên rồi lặp đến khi hết đơn hoặc hết ngân sách 0,25 s.")
    add_bullet(doc, "Ưu & nhược điểm: ", "Giữ 0 đảo ưu tiên trên 4/5 kịch bản, xử lý tự nhiên đơn đa điểm và sàn ETA. Tuy nhiên không sửa lại nghiệm đã chèn nên dễ rơi vào cực tiểu cục bộ khi nhiều đơn normal tranh cùng hành lang.")

    add_heading(doc, "c) D-PDPTW Pair-ALNS (pair_alns — Metaheuristic thích nghi, mặc định)", level=2)
    add_bullet(doc, "Ý tưởng cốt lõi (theo Ropke & Pisinger, 2006): ", "Khởi tạo từ nghiệm Regret-2, sau đó lặp lại chu trình Destroy → Repair trên các cặp (pickup, delivery) mức normal chưa khóa để thoát cực tiểu cục bộ. Các toán tử được chọn theo trọng số thích nghi (tăng trọng số cho toán tử thường xuyên cải thiện nghiệm).")
    add_bullet(doc, "3 toán tử phá hủy (Destroy): ", "(1) Random pair removal: gỡ ngẫu nhiên 1–3 cặp để đa dạng hóa; (2) Worst-cost pair removal: gỡ cặp có quãng đường dài / hạn giao chặt nhất; (3) Shaw relatedness removal: gỡ cụm các cặp gần nhau về điểm lấy và điểm giao để dễ ghép tuyến lại tối ưu hơn.")
    add_bullet(doc, "Sửa chữa & chấp nhận: ", "Tái chèn các cặp vừa gỡ bằng chính regret_k_insert (k = 2). Chấp nhận nghiệm mới nếu tốt hơn, hoặc chấp nhận nghiệm kém hơn một chút theo xác suất Simulated Annealing exp(−Δcost / T) với T giảm dần từ 50 → 1 theo vòng lặp (tối đa 12 vòng trong ngân sách 0,15 s).")
    add_bullet(doc, "Ưu & nhược điểm: ", "Tái cấu trúc tốt các cụm cặp đơn liên quan → tiết kiệm năng lượng nhất ở ca 50 đơn (2,66 Wh/đơn) và cân bằng nhất giữa tốc độ, năng lượng và kỷ luật ưu tiên.")

    add_heading(doc, "d) D-PDPTW Tabu Search (tabu_search — Tìm kiếm có bộ nhớ)", level=2)
    add_bullet(doc, "Ý tưởng cốt lõi (theo Glover, 1989/1990): ", "Khởi tạo từ nghiệm Regret-2. Tại mỗi vòng lặp (tối đa 16 vòng trong 0,15 s), khám phá có kiểm soát các nghiệm lân cận và chọn bước di chuyển tốt nhất ngay cả khi làm tăng nhẹ chi phí, đồng thời dùng danh sách tabu (tabu_tenure = 5 vòng) để cấm quay lại trạng thái vừa đi qua.")
    add_bullet(doc, "2 cấu trúc lân cận: ", "(1) Relocate move: lấy mẫu tối đa 5 cặp normal chưa khóa, gỡ khỏi UAV nguồn và chèn vào vị trí tốt nhất trên UAV khác (hoặc đổi vị trí trên chính UAV đó); (2) Inter-UAV Swap move: lấy mẫu tối đa 4 cặp đơn thuộc 2 UAV khác nhau và hoán đổi chéo.")
    add_bullet(doc, "Tiêu chuẩn phá lệ (Aspiration): ", "Một bước di chuyển đang bị tabu vẫn được chấp nhận nếu nó tạo ra nghiệm tốt hơn kỷ lục toàn cục (best_cost) hiện tại.")
    add_bullet(doc, "Ưu & nhược điểm: ", "Khám phá lân cận sâu và có tính định hướng tốt → đạt kết quả xuất sắc ở ca chèn khẩn động (makespan 779 s, dispatch 795 ms). Tuy nhiên ở ca 50 đơn bị giới hạn bởi mẫu lân cận nhỏ trong 0,15 s nên makespan (1.863 s) kém Pair-ALNS và GA.")

    add_heading(doc, "e) D-PDPTW Genetic Algorithm (ga — Thuật toán di truyền)", level=2)
    add_bullet(doc, "Ý tưởng cốt lõi (theo Goldberg, 1989): ", "Duy trì một quần thể gồm pop_size = 10 nghiệm khả thi tiến hóa qua tối đa generations = 8 thế hệ trong ngân sách 0,15 s. Nghiệm số 0 luôn được gieo hạt từ Regret-2; 9 nghiệm còn lại tạo bằng cách gỡ ngẫu nhiên 35–75% cặp normal và chèn lại có ngẫu nhiên hóa.")
    add_bullet(doc, "Các toán tử tiến hóa: ", "(1) Selection: chọn lọc giải đấu (tournament size = 2) chọn 2 cá thể cha/mẹ; (2) Crossover (bảo toàn cặp & kế thừa UAV): giữ nguyên 50% cặp normal từ Parent A (giữ đúng vị trí dừng), các cặp còn lại chèn ưu tiên theo UAV sở hữu của Parent B; (3) Mutation (p = 0,35): gỡ 1–2 cặp và tái chèn ngẫu nhiên; (4) Elitism = 1: giữ lại cá thể tốt nhất sang thế hệ kế tiếp.")
    add_bullet(doc, "Ưu & nhược điểm: ", "Tìm kiếm toàn cục song song trên nhiều vùng nghiệm → dẫn đầu makespan ca 50 đơn (1.504 s, −19,2% so với Greedy) và đạt max giao khẩn tốt nhất ở ca động (186 s). Nhược điểm: chi phí đánh giá quần thể lớn hơn, dễ bị cắt sớm trên ca nghẽn bãi như 06_burst_30_a1 (1.789 s).")

    add_heading(doc, "f) Tầng dưới dùng chung (Prioritized Planning + Khóa bãi + Đổi pin 10 s)", level=2)
    add_para(
        doc,
        "Mọi nghiệm của Tầng trên đều phải đi qua bộ đặt chỗ không gian–thời gian Tầng dưới theo thứ tự uav_priority "
        "(tầng ưu tiên → đang bay → nhiệm vụ dài → deadline sớm → pin thấp): kiểm tra giãn cách ≥ 6,0 m theo chỉ mục "
        "lưới swept-XY, khóa độc chiếm bãi đáp [t_arrive, t_arrive + t_service], và giải xung đột 3 lớp "
        "(giảm tốc [1,0 / 0,8 / 0,6] → đổi nhánh phạt mềm → hoãn cất cánh 30/60/90 s). "
        "Nếu pin thực tế dự kiến về hub < 15%, cặp (order, uav) bị đẩy vào forbidden_pairs để Tầng trên lập lại lịch. "
        "Khi đỗ tại trạm đổi pin có pin ≤ 65% (bãi) hoặc ≤ 95% (hub), UAV tự đổi sang cục pin sẵn sàng ≥ 85% trong 10 s.",
    )

    add_heading(doc, "3.1. Kết quả benchmark công bằng (25/25 lượt, cùng năng lượng 3D + 11 trạm đổi pin)", level=2)
    b_rows = []
    for r in g2_rows:
        inv_txt = f"({r['inversions_urgent_vs_lower']}, {r['inversions_important_vs_normal']})"
        b_rows.append([
            r["scenario"],
            r["method"],
            f"{r['delivered']}/{r['total_orders']}",
            r["makespan_s"],
            f"{r['avg_delivery_s']:.1f}",
            r["max_urgent_s"],
            inv_txt,
            f"{r['wh_per_order']:.2f}",
            r["battery_swaps"],
            f"{r['dispatch_mean_ms']:.0f}",
            r["separation_violations"],
        ])
    add_styled_table(
        doc,
        ["Kịch bản", "Phương pháp", "Giao", "Make (s)", "Avg (s)", "Max khẩn", "Đảo (K,QT)", "Wh/đơn", "Đổi pin", "Disp ms", "Vi phạm"],
        b_rows,
        col_widths_cm=[3.0, 2.0, 1.1, 1.3, 1.3, 1.4, 1.5, 1.2, 1.2, 1.4, 1.2],
        font_size=7.4,
        highlight_cols=(2, 3, 4, 5, 6, 7, 8, 9, 10),
    )

    doc.add_picture(str(FIG_BENCH), width=Cm(16.6))
    add_para(
        doc,
        "Hình 1. So sánh Makespan (50 đơn), năng lượng/đơn (50 đơn) và thời gian giao đơn khẩn tối đa (chèn khẩn giữa chuyến) giữa 5 phương pháp trên cùng mô hình năng lượng 3D và mạng 11 trạm đổi pin.",
        italic=True, color=MUTED, size=8.4, space_after=6,
    )

    add_heading(doc, "3.2. Phân tích đánh đổi Pareto và lựa chọn phương án", level=2)
    add_bullet(doc, "Vì sao greedy_3d giao 5/5 ở 01_priority_deadline nhưng 4 phương pháp D-PDPTW giao 4/5? ", "D-PDPTW áp dụng Priority Tier Gate để ưu tiên tuyệt đối đơn urgent (giảm max giao khẩn từ 374 s xuống 184 s, −50,8%) và important, nên chấp nhận để 1 đơn normal hạn ngắn quá hạn trong hàng đợi. Đây là sự đánh đổi chủ đích theo hàm mục tiêu phân cấp.")
    add_bullet(doc, "Vì sao greedy_3d tốn ít Wh/đơn hơn ở 05_mid_12_orders và 06_burst_30_a1? ", "Ở hai ca dồn tải này, greedy_3d gom đơn thuần theo địa lý nên chấp nhận đảo ưu tiên nghiêm trọng (22, 25 lần ở 30 đơn; 13, 46 lần ở 50 đơn). Ngược lại, Priority Tier Gate của D-PDPTW buộc tách chuyến sớm cho đơn khẩn/quan trọng.")
    add_bullet(doc, "Khuyến nghị lựa chọn: ", "Chọn D-PDPTW Bi-Layer (Regret-2 + Pair-ALNS) + 11 trạm đổi pin làm cấu hình vận hành chuẩn (tốt nhất về năng lượng ca 50 đơn: 2,66 Wh/đơn, avg thấp nhất nhóm D-PDPTW: 851,7 s, 0 đảo ưu tiên, dispatch TB 1.195 ms). Có thể bật GA cho ca tải nặng ≥ 50 đơn (makespan 1.504 s) hoặc Tabu Search cho ca chèn khẩn dày đặc (makespan 779 s).")

    # Section 3.3 - Scientific Suite (Optimality Gap, Swap Ablation, Budget Sensitivity, Multi-seed)
    sci = json.loads(JSON_SCI.read_text(encoding="utf-8"))
    add_heading(doc, "3.3. Bộ thực nghiệm khoa học bổ sung (42 lượt + 936 phương án duyệt chính xác)", level=2)

    add_para(
        doc,
        "• Exact Optimality Gap (4 đơn, 2 UAV tĩnh — duyệt toàn bộ 936 phương án hợp lệ trong 286,8 ms): "
        "nghiệm tối ưu toàn cục = 1.925,18. Cả 4 bộ giải (regret2, pair_alns, tabu_search, ga) đều đạt đúng 1.925,18 (gap = 0,0%).",
    )

    add_styled_table(
        doc,
        ["Cấu hình đổi pin (50 đơn · pair_alns)", "Makespan (s)", "Avg (s)", "Wh/đơn", "Sạc hub (s)", "Đổi pin", "Energy FB", "Vi phạm"],
        [
            [r["config"], r["makespan_s"], f"{r['avg_delivery_s']:.1f}", f"{r['wh_per_order']:.3f}", r["charge_uav_s"], r["battery_swaps"], r["energy_feedbacks"], r["separation_violations"]]
            for r in sci["swap_ablation"]
        ],
        col_widths_cm=[4.8, 1.8, 1.5, 1.6, 1.8, 1.5, 1.8, 1.6],
        font_size=7.9,
        highlight_cols=(1, 2, 3, 4, 5, 6, 7),
    )

    ms_sum = sci["multiseed_summary"]
    ms_rows = []
    for mk in ("greedy_3d", "regret2", "pair_alns", "tabu_search", "ga"):
        s = ms_sum[mk]
        ms_rows.append([
            f"**{mk}**" if mk == "pair_alns" else mk,
            f"{s['makespan_s']['mean']:.1f} ± {s['makespan_s']['std']:.1f}",
            f"{s['avg_delivery_s']['mean']:.1f} ± {s['avg_delivery_s']['std']:.1f}",
            f"{s['max_urgent_s']['mean']:.1f} ± {s['max_urgent_s']['std']:.1f}",
            f"{s['wh_per_order']['mean']:.3f} ± {s['wh_per_order']['std']:.3f}",
            s["inv_urgent_total"],
        ])
    add_styled_table(
        doc,
        ["Phương pháp (5 seed độc lập)", "Makespan (s)", "Avg giao (s)", "Max khẩn (s)", "Wh/đơn", "Tổng đảo khẩn"],
        ms_rows,
        col_widths_cm=[3.8, 2.8, 2.8, 2.8, 2.6, 2.0],
        font_size=8.0,
        highlight_cols=(1, 2, 3, 4, 5),
    )

    if FIG_SCI.exists():
        doc.add_picture(str(FIG_SCI), width=Cm(16.8))
        add_para(
            doc,
            "Hình 2. (Trái) Ablation ngưỡng đổi pin trên 50 đơn; (Giữa) Độ nhạy ngân sách tính toán budget_s trên 12 đơn; "
            "(Phải) Thời gian giao đơn khẩn tối đa trung bình ± độ lệch chuẩn trên 5 seed độc lập.",
            italic=True, color=MUTED, size=8.2, space_after=5,
        )

    add_para(
        doc,
        "Nhận định thống kê 5 seed: Pair-ALNS đứng đầu cả makespan trung bình (743,0 ± 169,8 s, −7,2% so với greedy_3d) "
        "lẫn max giao khẩn (197,0 ± 53,2 s, −49,5% so với greedy_3d 389,8 ± 84,0 s) với 0 đảo khẩn (vs 3 ở greedy_3d). "
        "Cả 3 metaheuristic (ALNS 743 s, Tabu 793 s, GA 802 s) đều nhanh hơn Regret-2 thuần (854 s).",
        size=9.2,
    )

    # Section 3.4 - 4/8/16 UAV Scalability (Paper-inspired Scalable Corridor-ALNS)
    scale_rows_raw = json.loads(JSON_SCALE.read_text(encoding="utf-8"))
    add_heading(doc, "3.4. Mở rộng quy mô 4 → 8 → 16 UAV (Scalable Corridor-ALNS)", level=2)
    add_para(
        doc,
        "Dựa trên 3 công trình 2024–2026 (Yao et al. 2026, Mulumba et al. 2024 / Meng et al. 2024, Chen et al. 2025), "
        "dự án đã cài đặt mô-đun mở rộng core/online/scalable_pdptw.py tích hợp: "
        "(1) Time-Expanded Corridor Capacity Index dạng bảng băm (edge_key, time_bucket) thay vì quét tuyến tính O(|K|²); "
        "(2) Top-4 Spatial Candidate-UAV Pruning; và (3) Swap-Station-Aware Bonus ưu tiên nhẹ trạm đổi pin sẵn sàng. "
        "Bảng dưới so sánh trực tiếp với thuật toán hiện tại trên cùng bài toán 48 đơn CAMPUS_CORE (3 lần lặp/cấu hình):",
    )
    sc_rows = []
    for r in scale_rows_raw:
        lo_txt = f"{r['lower_ms_mean']:.1f}" if r.get("lower_ms_mean") is not None else "—"
        wh_txt = f"{r['wh_per_assigned']:.3f}" if r.get("wh_per_assigned") is not None else "—"
        cf_txt = f"{r['conflicts_resolved']:.0f}" if r.get("conflicts_resolved") is not None else "—"
        sc_rows.append([
            f"{r['fleet_size']} UAV",
            f"**{r['algorithm']}**" if r["algorithm"] == "scalable_corridor_alns" else r["algorithm"],
            f"{r['assigned_mean']:.0f}/48",
            f"{r['dispatch_ms_mean']:.1f}",
            lo_txt,
            wh_txt,
            cf_txt,
        ])
    add_styled_table(
        doc,
        ["Đội bay", "Thuật toán", "Gán / chu kỳ", "Dispatch TB (ms)", "Tầng dưới (ms)", "Wh / đơn", "Xung đột xử lý"],
        sc_rows,
        col_widths_cm=[1.8, 3.9, 2.1, 2.5, 2.3, 2.0, 2.2],
        font_size=7.9,
        highlight_cols=(0, 2, 3, 4, 5, 6),
    )
    if FIG_SCALE.exists():
        doc.add_picture(str(FIG_SCALE), width=Cm(16.6))
        add_para(
            doc,
            "Hình 3. So sánh độ trễ lập lịch trung bình và số đơn gán được trong 1 chu kỳ (trên 48 đơn) khi mở rộng đội bay 4 → 8 → 16 UAV.",
            italic=True, color=MUTED, size=8.2, space_after=5,
        )
    add_para(
        doc,
        "Kết quả nổi bật: Ở đội hình 4 → 8 → 16 UAV, thời gian kiểm tra đặt chỗ Tầng dưới mới tăng gần tuyến tính "
        "(5,2 → 8,5 → 12,5 ms — chỉ 2,4× khi đội bay tăng 4×), số đơn gán được tăng vọt (3× / 23× / 33× so với thuật toán "
        "hiện tại vốn bị nghẽn ngân sách 1,2 s) và năng lượng giảm từ 3,738 → 3,157 Wh/đơn (−15,5%). "
        "Lưu ý: bucket_s = 10 s đóng vai trò bộ lập lịch nhanh; khi thực thi vẫn cần giữ lớp kiểm chứng va chạm liên tục ≥ 6 m của reservations.py.",
        size=9.0,
    )

    # Section 4
    add_heading(doc, "4. Phương án kết hợp thuật toán (Hybridization)", level=1)
    add_bullet(doc, "Lớp 1 — Xây dựng + Cải tiến (Tầng trên): ", "Regret-2 tạo nghiệm khả thi nhanh và giữ chặt ưu tiên; Pair-ALNS / Tabu Search / GA chỉ tinh chỉnh các cặp normal chưa khóa trong ngân sách cứng 0,15 s, đảm bảo không làm trễ đơn khẩn đã cam kết.")
    add_bullet(doc, "Lớp 2 — Tối ưu + Vật lý an toàn (Bi-Layer Feedback): ", "Tầng dưới kiểm tra đặt chỗ 3D, khóa bãi độc chiếm và giảm tốc tránh xung đột; khi vi phạm biên pin dự phòng 15%, cặp (order, uav) bị phản hồi ngược lên Tầng trên (Energy Feedback).")
    add_bullet(doc, "Lớp 3 — Định hướng lai MARL (Nghiên cứu): ", "Giữ nguyên phân đơn D-PDPTW ở tầng trên, thay điều phối chuyển động cục bộ bằng Graph-MAPPO v2 + kiểm tra bắt buộc bởi Joint Shield (đã đạt 15/16 phiên hoàn tất, 0 deadlock nhưng thời gian chờ còn cao hơn Heuristic +31,4%).")

    # Section 5
    add_heading(doc, "5. Tối ưu hành lang bay và tuyến phạm vi xa", level=1)
    add_para(
        doc,
        f"Trên đồ thị CAMPUS_CORE (253 cặp bãi giao–nhận, trung vị khoảng cách {median_dist:.1f} m), có "
        f"{gt_20pct}/253 cặp ({100.0 * gt_20pct / len(all_pairs):.1f}%) tiêu tốn trên 20% dung lượng pin 30 Wh "
        "cho một vòng khứ hồi khi đầy tải 3,0 kg. Tuyến xa nhất dài gấp "
        f"{top_pairs[0][0] / median_dist:.2f}× trung vị và tiêu thụ gấp {top_pairs[0][7]:.2f}× năng lượng khi đầy tải so với bay rỗng.",
    )
    lr_rows = [
        [f"{a} ↔ {b}", f"{d:.1f}", t, f"{e0:.2f}", f"{e15:.2f}", f"**{e30:.2f}**", f"{rat:.2f}×"]
        for d, a, b, t, e0, e15, e30, rat in top_pairs
    ]
    add_styled_table(
        doc,
        ["Cặp bãi xa nhất", "Khoảng cách (m)", "Thời gian (s)", "E (0 kg) Wh", "E (1,5 kg) Wh", "E (3 kg) Wh", "Hệ số 3/0 kg"],
        lr_rows,
        col_widths_cm=[4.2, 2.3, 2.1, 2.1, 2.1, 2.1, 1.9],
        font_size=8.2,
        highlight_cols=(1, 2, 3, 4, 5, 6),
    )
    doc.add_picture(str(FIG_RANGE), width=Cm(16.4))
    add_para(
        doc,
        "Hình 4. So sánh tiêu hao năng lượng một chiều trên 6 cặp bãi xa nhất của CAMPUS_CORE theo mức tải trọng.",
        italic=True, color=MUTED, size=8.4, space_after=6,
    )
    add_bullet(doc, "Phân tầng chiều bay (directional_tier_bias): ", "Tách dòng đi–về trên 3 tầng 35 / 65 / 105 m để giảm xung đột đối đầu và chi phí chờ giữa chặng.")
    add_bullet(doc, "Tối ưu tìm đường A* theo năng lượng thực (Wh): ", "Thay Dijkstra thuần khoảng cách bằng A* dùng trọng số năng lượng (phạt leo 18 so với hạ 6 W·s/(kg·m)) nhằm tránh đổi tầng cao không cần thiết.")
    add_bullet(doc, "Đổi pin chủ động dọc tuyến (Proactive En-route Swap): ", "Đưa trạm đổi pin trung gian vào chuỗi route_stops ngay ở Tầng trên thay vì chờ hạ cánh thụ động (≤ 65%) mới kích hoạt.")

    # Section 6
    add_heading(doc, "6. Xuất kết quả sau nhiệm vụ và xử lý vấn đề phát sinh", level=1)
    add_bullet(doc, "Xuất dữ liệu & báo cáo chuẩn hóa: ", "Telemetry 7 cột (run_id, uav_id, time_s, x, y, z, status — hệ ENU); biên nhận giao hàng tự động; xuất JSON toàn ca qua GET /api/operations/{run_id}/export gồm orders, trips, events, chỉ số pin, đổi pin, min_separation_m và separation_violations. Lưu trữ PostgreSQL single-owner (hoặc FileStore -JsonOnly).")
    add_bullet(doc, "Đóng hành lang giữa chuyến: ", "Tự lập lại tuyến vòng (Ca 05: 4 nhiệm vụ đổi tuyến, 0 lượt vào cạnh đóng); nếu bãi bị cô lập thì giữ ca an toàn (Ca 08) và tự chạy tiếp khi mở lại.")
    add_bullet(doc, "Bảo trì / pin thấp / mất kết nối UAV: ", "Tự loại UAV lỗi khỏi tập khả dụng, điều phối đơn sang UAV khác; khôi phục sau restart luôn ở trạng thái paused và tự requeue đơn treo (_requeue_orphaned_pickups).")
    add_bullet(doc, "Kiểm soát dữ liệu đầu vào: ", "Xem trước & chặn toàn bộ lô Excel lỗi trước khi vào ca (Ca 04, Ca 10); reset ca sạch về t = 0 qua POST /api/operations/reset.")

    # Section 7
    add_heading(doc, "7. Giới hạn khoa học, hướng hoàn thiện & Tài liệu tham khảo", level=1)
    add_para(
        doc,
        "Ở phạm vi báo cáo sơ bộ, kết quả đa seed đã nâng lên 5 seed độc lập (mean ± std) kèm kiểm tra Exact Optimality Gap "
        "(0,0% trên 4 đơn / 2 UAV), Battery Swap Ablation và Budget Sensitivity. Vẫn còn các giả định mô phỏng phần mềm "
        "(không có gió, chưa tính suy giảm pin theo nhiệt/chu kỳ, đổi pin cố định 10 s). "
        "Bước nâng cấp cho bản chính thức / bài báo: (1) mở rộng lên 10–30 seed kèm kiểm định Wilcoxon / Bootstrap 95% CI; "
        "(2) hoàn thiện chỉ mục đặt chỗ gia tăng (incremental reservation) để chạy mượt đội hình ≥ 8 UAV; "
        "(3) đo optimality gap trên bài toán lớn hơn (6–8 đơn) bằng MILP / Branch-and-Price.",
    )
    add_para(doc, "[1] V. Pillac, M. Gendreau, C. Guéret, and A. L. Medaglia, “A review of dynamic vehicle routing problems,” European Journal of Operational Research, vol. 225, no. 1, pp. 1–11, 2013.", size=8.4, color=MUTED, space_after=2)
    add_para(doc, "[2] S. Ropke and D. Pisinger, “An adaptive large neighborhood search heuristic for the pickup and delivery problem with time windows,” Transportation Science, vol. 40, no. 4, pp. 455–472, 2006.", size=8.4, color=MUTED, space_after=2)
    add_para(doc, "[3] F. Glover, “Tabu Search — Part I & II,” ORSA Journal on Computing, vol. 1, pp. 190–206, 1989; vol. 2, pp. 4–32, 1990.", size=8.4, color=MUTED, space_after=2)
    add_para(doc, "[4] D. E. Goldberg, Genetic Algorithms in Search, Optimization, and Machine Learning. Addison-Wesley, 1989.", size=8.4, color=MUTED, space_after=2)

    add_para(doc, "[5] T. Mulumba et al., “The drone-assisted pickup and delivery problem: An adaptive large neighborhood search metaheuristic,” Computers & Operations Research, 2024.", size=8.4, color=MUTED, space_after=2)
    add_para(doc, "[6] X. Meng et al., “The multi-visit drone-assisted pickup and delivery problem with time windows,” European Journal of Operational Research, 2024.", size=8.4, color=MUTED, space_after=2)
    add_para(doc, "[7] Y. Chen, H. Zheng, and S. Zhang, “Solving a Multi-Depot Battery Swapping Cabinet Location-Routing Problem with Time Windows via a Heuristic-Enhanced Branch-and-Price Algorithm,” Mathematics, vol. 13, no. 20, art. 3243, 2025, doi: 10.3390/math13203243.", size=8.4, color=MUTED, space_after=2)
    add_para(doc, "[8] Y. Yao, L. Ding, and Y. Zhao, “Stochastic Corridor Time Network Capacity Planning for Low Altitude Airspace Systems,” arXiv:2608.11477, 2026.", size=8.4, color=MUTED, space_after=2)

    doc.save(DOCX_PATH)
    print(f"Saved Word report to {DOCX_PATH} ({DOCX_PATH.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
