"""Generate 300 DPI block/results figures and export the technical report to Word (.docx)."""

from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import numpy as np

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = ROOT / "docs" / "project" / "figures"
DOCX_PATH = ROOT / "docs" / "project" / "REPORT_Multi_UAV_Coordination.docx"

# Shared visual palette
NAVY = "#132E49"
TEAL = "#0E6F73"
BLUE = "#1D5E9B"
AMBER = "#D97706"
RED = "#C83232"
GREEN = "#15803D"
INDIGO = "#3730A3"
SLATE = "#334155"
MUTED = "#64748B"
BG_SOFT = "#F4F8FB"
BG_TEAL = "#E6F4F5"
BG_AMBER = "#FEF3C7"
BG_GREEN = "#DCFCE7"
BG_INDIGO = "#EEF2FF"
BORDER = "#94A3B8"


def _setup_plt():
    plt.rcParams["font.family"] = "DejaVu Sans"
    for preferred in ("Segoe UI", "Arial", "Tahoma"):
        try:
            from matplotlib import font_manager

            if any(preferred.lower() in f.name.lower() for f in font_manager.fontManager.ttflist):
                plt.rcParams["font.family"] = preferred
                break
        except Exception:
            pass
    plt.rcParams["axes.unicode_minus"] = False


def _box(
    ax,
    x,
    y,
    w,
    h,
    title,
    body="",
    fc="#FFFFFF",
    ec=NAVY,
    title_color=NAVY,
    body_color=SLATE,
    lw=1.6,
    title_fs=10.2,
    body_fs=8.5,
):
    patch = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.06,rounding_size=0.14",
        facecolor=fc,
        edgecolor=ec,
        linewidth=lw,
        zorder=2,
    )
    ax.add_patch(patch)
    cx = x + w / 2
    if body:
        title_lines = title.count("\n") + 1
        body_drop = 0.45 + 0.24 * (title_lines - 1)
        ax.text(
            cx,
            y + h - 0.16,
            title,
            ha="center",
            va="top",
            fontsize=title_fs,
            fontweight="bold",
            color=title_color,
            linespacing=1.18,
            zorder=3,
        )
        ax.text(
            cx,
            y + h - body_drop,
            body,
            ha="center",
            va="top",
            fontsize=body_fs,
            color=body_color,
            linespacing=1.28,
            zorder=3,
        )
    else:
        ax.text(
            cx,
            y + h / 2,
            title,
            ha="center",
            va="center",
            fontsize=title_fs,
            fontweight="bold",
            color=title_color,
            linespacing=1.25,
            zorder=3,
        )


def _arrow(ax, x1, y1, x2, y2, color=NAVY, lw=1.7, ls="-", rad=0.0):
    ax.annotate(
        "",
        xy=(x2, y2),
        xytext=(x1, y1),
        arrowprops=dict(
            arrowstyle="-|>,head_width=0.26,head_length=0.42",
            color=color,
            lw=lw,
            linestyle=ls,
            connectionstyle=f"arc3,rad={rad}",
            shrinkA=2,
            shrinkB=2,
        ),
        zorder=4,
    )


def make_fig_report_system_blocks():
    """Create overall 5-subsystem architecture block diagram."""
    fig, ax = plt.subplots(figsize=(14.2, 8.0))
    ax.set_xlim(0, 14.2)
    ax.set_ylim(0, 8.0)
    ax.axis("off")

    ax.text(
        7.1,
        7.70,
        "Sơ đồ khối tổng thể hệ thống Multi UAV Coordination",
        ha="center",
        va="center",
        fontsize=14.2,
        fontweight="bold",
        color=NAVY,
    )
    ax.text(
        7.1,
        7.35,
        "5 phân hệ liên kết khép kín từ tiếp nhận đơn → lập lịch D-PDPTW hai tầng → đổi pin → mô phỏng Campus 3D & Joint Shield → giám sát trực quan",
        ha="center",
        va="center",
        fontsize=9.3,
        color=MUTED,
    )

    # Khối 1 (Top Left)
    _box(
        ax,
        0.30,
        4.35,
        3.35,
        2.35,
        "Khối 1. Tiếp nhận & Quản trị ca",
        "• Missions thủ công / Excel (1–50 đơn)\n"
        "• Kiểm tra tải ≤ 3 kg, khổ, bãi & hạn\n"
        "• Chống trùng mã & từ chối file > 50 đơn\n"
        "• Hàng đợi theo mức ưu tiên:\n"
        "  urgent / important / normal",
        fc="#EFF6FF",
        ec=BLUE,
        title_color=BLUE,
        title_fs=10.1,
        body_fs=8.3,
    )

    # Khối 2 (Top Center container with 2 inner layers)
    outer2 = FancyBboxPatch(
        (4.55, 3.85),
        5.15,
        3.05,
        boxstyle="round,pad=0.08,rounding_size=0.16",
        facecolor="#F8FAFC",
        edgecolor=TEAL,
        linewidth=1.9,
        zorder=1,
    )
    ax.add_patch(outer2)
    ax.text(
        7.125,
        6.68,
        "Khối 2. Lõi D-PDPTW Bi-Layer (ΔT = 10 s, ≤ 1,2 s/chu kỳ)",
        ha="center",
        va="center",
        fontsize=9.8,
        fontweight="bold",
        color=TEAL,
        zorder=3,
    )

    _box(
        ax,
        4.78,
        5.38,
        4.69,
        1.02,
        "Tầng trên: Lập lịch & Chèn đơn động",
        "Commitment Point · Regret-2 Insertion · Pair-ALNS (12 vòng)\nPriority Tier Gate (urgent: 20 / important: 6 / normal: 1)",
        fc=BG_TEAL,
        ec=TEAL,
        title_color=TEAL,
        title_fs=9.3,
        body_fs=8.0,
    )
    _box(
        ax,
        4.78,
        4.00,
        4.69,
        1.02,
        "Tầng dưới: Đặt chỗ & Phản hồi năng lượng",
        "Prioritized Planning · Khóa bãi độc chiếm · Giảm tốc [1,8–3,0 m/s]\nTrì hoãn hub (30/60/90 s) · Energy Feedback (dự phòng ≥ 15%)",
        fc=BG_INDIGO,
        ec=INDIGO,
        title_color=INDIGO,
        title_fs=9.3,
        body_fs=8.0,
    )
    # Bi-directional arrows between upper & lower layer (clean 0.36 gap)
    _arrow(ax, 6.25, 5.33, 6.25, 5.07, color=TEAL, lw=1.7)
    ax.text(6.08, 5.20, "route_stops", ha="right", va="center", fontsize=7.6, fontweight="bold", color=TEAL, zorder=5)
    _arrow(ax, 7.65, 5.07, 7.65, 5.33, color=AMBER, lw=1.7)
    ax.text(7.80, 5.20, "Phản hồi pin", ha="left", va="center", fontsize=7.6, fontweight="bold", color="#B45309", zorder=5)

    # Khối 3 (Top Right)
    _box(
        ax,
        10.65,
        4.35,
        3.25,
        2.35,
        "Khối 3. Mạng 11 Trạm đổi pin",
        "• P-HUB (8 pin) + 10 bãi hiện trường\n"
        "  (3–4 pin/trạm, tổng 42 khay pin)\n"
        "• Đổi nhanh 10 s khi pin ≤ 65%\n"
        "• Tự động sạc lại pin cạn\n"
        "  (0,08 Wh/s, ngưỡng sẵn sàng 85%)",
        fc=BG_AMBER,
        ec=AMBER,
        title_color="#92400E",
        body_color="#78350F",
        title_fs=10.1,
        body_fs=8.3,
    )

    # Khối 4 (Bottom Right)
    _box(
        ax,
        7.55,
        0.95,
        6.35,
        2.15,
        "Khối 4. Mô phỏng Campus 3D & Joint Shield",
        "• Đồ thị CAMPUS_CORE: 2.045 nút · 3.991 cạnh · 23 bãi · 4 ô sạc H1–H4\n"
        "• Công suất hai chiều: P = 2,4·(m_UAV + m_e)^1,5 + 0,2·v_h² + P_vertical\n"
        "• Điều phối: Heuristic đặt chỗ hoặc Graph-MAPPO v2 (88 features / 7 actions)\n"
        "• Joint Shield từng giây: giãn cách liên tục ≥ 6,0 m & tự khôi phục đơn bị rơi",
        fc=BG_GREEN,
        ec=GREEN,
        title_color=GREEN,
        title_fs=10.1,
        body_fs=8.2,
    )

    # Khối 5 (Bottom Left)
    _box(
        ax,
        0.30,
        0.95,
        6.35,
        2.15,
        "Khối 5. Backend & Giám sát trực quan thời gian thực",
        "• FastAPI (PostgreSQL hoặc JSON store -JsonOnly), khôi phục trạng thái tạm dừng\n"
        "• Live Map 3D (Cesium): tuyến cả đội nét đứt, trạm pin, Full màn 3D, đệm 0,4 s\n"
        "• Toàn cảnh lập lịch: route_stops, ETA, Chèn động / Đổi tuyến / Giảm tốc / Pin\n"
        "• System: KPI, biểu đồ telemetry, đóng hành lang / bảo trì & xuất báo cáo JSON",
        fc=BG_SOFT,
        ec=NAVY,
        title_color=NAVY,
        title_fs=10.1,
        body_fs=8.2,
    )

    # Connecting arrows between the 5 blocks
    _arrow(ax, 3.72, 5.52, 4.48, 5.52, color=BLUE, lw=1.9)
    ax.text(4.10, 5.72, "Đơn\nhợp lệ", ha="center", va="bottom", fontsize=7.8, fontweight="bold", color=BLUE)

    _arrow(ax, 9.77, 5.68, 10.58, 5.68, color=AMBER, lw=1.9)
    _arrow(ax, 10.58, 5.15, 9.77, 5.15, color=TEAL, lw=1.7, ls="--")
    ax.text(10.175, 5.86, "Yêu cầu &\nPin sẵn sàng", ha="center", va="bottom", fontsize=7.7, fontweight="bold", color="#B45309")

    _arrow(ax, 8.70, 3.78, 8.70, 3.17, color=GREEN, lw=1.9)
    ax.text(8.82, 3.47, "Lệnh bay & quỹ đạo\nđã đặt chỗ", ha="left", va="center", fontsize=7.8, fontweight="bold", color=GREEN)

    _arrow(ax, 12.25, 3.17, 12.25, 4.28, color=AMBER, lw=1.8)
    ax.text(12.37, 3.72, "Cập nhật Wh\n& đổi pin 10 s", ha="left", va="center", fontsize=7.8, fontweight="bold", color="#B45309")

    _arrow(ax, 7.48, 2.02, 6.72, 2.02, color=NAVY, lw=1.9)
    ax.text(7.10, 2.24, "Telemetry\n& Sự kiện", ha="center", va="bottom", fontsize=7.8, fontweight="bold", color=NAVY)

    _arrow(ax, 1.98, 3.17, 1.98, 4.28, color=MUTED, lw=1.7, ls="--")
    ax.text(2.10, 3.72, "Đóng hành lang / Tạm dừng\n& Trạng thái đội bay mới", ha="left", va="center", fontsize=7.8, color=SLATE)

    ax.text(
        7.1,
        0.34,
        "Ghi chú: Không có UAV vật lý; mọi tọa độ 3D ENU, tiêu hao pin, đổi pin và biên nhận giao hàng đều sinh từ mô phỏng phần mềm cùng chuẩn schema.",
        ha="center",
        va="center",
        fontsize=8.9,
        style="italic",
        color=SLATE,
        bbox=dict(boxstyle="round,pad=0.32", fc="#F8FAFC", ec="#CBD5E1"),
    )

    fig.savefig(
        FIG_DIR / "fig_report_system_blocks.png",
        dpi=300,
        bbox_inches="tight",
        pad_inches=0.18,
        facecolor="white",
    )
    plt.close(fig)


def make_fig_report_results_comparison():
    """Create 2-panel quantitative evaluation figure from verified Excel & MARL results."""
    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(12.8, 5.2), gridspec_kw={"width_ratios": [1.1, 1.0], "wspace": 0.24}
    )
    fig.suptitle(
        "Tổng hợp kết quả kiểm chứng thực nghiệm (Kịch bản tải dồn Excel & Đối chứng Campus Graph-MAPPO)",
        fontsize=13.0,
        fontweight="bold",
        color=NAVY,
        y=0.99,
    )

    # Panel A: Excel operational scenarios 05-09
    cases = [
        "Ca 05\n(12 đơn,\nđóng cạnh)",
        "Ca 06\n(30 đơn\nburst A1)",
        "Ca 07\n(50 đơn\ngiới hạn)",
        "Ca 08\n(10 đơn,\nkhóa trục)",
        "Ca 09\n(10 đơn,\nthuốc khẩn)",
    ]
    ontime_pct = [100.0, 100.0, 100.0, 100.0, 50.0]
    min_dist_m = [20.00, 20.00, 10.00, 11.18, 11.18]
    note_labels = ["12/12", "30/30", "50/50", "10/10", "5/10\n(3/3 khẩn)"]

    x = np.arange(len(cases))
    colors = [TEAL, TEAL, GREEN, BLUE, AMBER]
    bars = ax1.bar(x, ontime_pct, width=0.52, color=colors, edgecolor=NAVY, linewidth=0.8, zorder=3)
    for bar, lbl, md in zip(bars, note_labels, min_dist_m):
        h = bar.get_height()
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            h + 2.2,
            f"{lbl}\n(d_min={md:.2f} m)",
            ha="center",
            va="bottom",
            fontsize=8.0,
            fontweight="bold",
            color=NAVY,
        )

    ax1.set_xticks(x)
    ax1.set_xticklabels(cases, fontsize=8.4)
    ax1.set_ylim(0, 124)
    ax1.set_ylabel("Tỷ lệ giao đúng hạn (%)", fontsize=9.4)
    ax1.set_title("A. Kịch bản Excel 05–09 (0 bước vi phạm giãn cách ≥ 6 m)", fontsize=10.3, fontweight="bold", color=NAVY)
    ax1.grid(axis="y", linestyle=":", alpha=0.55, zorder=0)

    # Panel B: Campus Graph-MAPPO v1 vs v2 vs Heuristic
    policies = ["Heuristic\n(16 seeds)", "Graph-MAPPO v2\n(16 seeds)", "Graph-MAPPO v1\n(5 seeds cũ)"]
    completed_pct = [15 / 16 * 100.0, 15 / 16 * 100.0, 3 / 5 * 100.0]
    order_pct = [183 / 184 * 100.0, 183 / 184 * 100.0, 39 / 42 * 100.0]
    wait_labels = ["Wait: 1.304 s\n0 deadlock", "Wait: 1.713 s (+31,4%)\n0 deadlock", "2 deadlock\n(40001 & 50002)"]

    x2 = np.arange(len(policies))
    w = 0.34
    b_comp = ax2.bar(x2 - w / 2, completed_pct, w, label="Hoàn tất phiên (%)", color=BLUE, edgecolor=NAVY, linewidth=0.8, zorder=3)
    b_ord = ax2.bar(x2 + w / 2, order_pct, w, label="Đơn giao thành công (%)", color=TEAL, edgecolor=NAVY, linewidth=0.8, zorder=3)

    for b in b_comp:
        v = b.get_height()
        ax2.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{v:.1f}%", ha="center", va="bottom", fontsize=8.2, fontweight="bold", color=BLUE)
    for b in b_ord:
        v = b.get_height()
        ax2.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{v:.1f}%", ha="center", va="bottom", fontsize=8.2, fontweight="bold", color=TEAL)

    for idx, wl in enumerate(wait_labels):
        ax2.text(
            idx,
            10.0,
            wl,
            ha="center",
            va="bottom",
            fontsize=7.8,
            fontweight="bold",
            color="#1E293B",
            bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=BORDER, alpha=0.92),
            zorder=4,
        )

    ax2.set_xticks(x2)
    ax2.set_xticklabels(policies, fontsize=8.6)
    ax2.set_ylim(0, 118)
    ax2.set_ylabel("Tỷ lệ (%)", fontsize=9.4)
    ax2.set_title("B. Đối chứng Campus 3D (CPU pilot — 0 vi phạm)", fontsize=10.3, fontweight="bold", color=NAVY)
    ax2.grid(axis="y", linestyle=":", alpha=0.55, zorder=0)
    ax2.legend(loc="upper right", fontsize=8.2)

    fig.savefig(
        FIG_DIR / "fig_report_results_comparison.png",
        dpi=300,
        bbox_inches="tight",
        pad_inches=0.18,
        facecolor="white",
    )
    plt.close(fig)


def generate_report_figures():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    _setup_plt()
    make_fig_report_system_blocks()
    make_fig_report_results_comparison()


# --- Word formatting helpers ---

def _set_cell_shading(cell, hex_color):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(cell, top=90, bottom=90, left=130, right=130):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def _set_table_borders(table, border_color="CBD5E1"):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>'
        f'<w:bottom w:val="single" w:sz="8" w:space="0" w:color="132E49"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def _add_page_number_to_run(run):
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_sep)
    run._r.append(fld_end)


def _add_bottom_border(paragraph, color="132E49", sz="10"):
    pPr = paragraph._p.get_or_add_pPr()
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="{sz}" w:space="4" w:color="{color}"/></w:pBdr>'
    )
    pPr.append(pBdr)


def _add_callout(doc, title, body_lines, bg="EDF6FA", accent="0E6F73", title_rgb=(14, 111, 115)):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    cell = tbl.cell(0, 0)
    cell.width = Cm(16.4)
    _set_cell_shading(cell, bg)
    _set_cell_margins(cell, top=115, bottom=115, left=180, right=150)
    tcPr = cell._tc.get_or_add_tcPr()
    borders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:left w:val="single" w:sz="24" w:space="0" w:color="{accent}"/>'
        f'<w:top w:val="single" w:sz="4" w:space="0" w:color="DCE8EE"/>'
        f'<w:right w:val="single" w:sz="4" w:space="0" w:color="DCE8EE"/>'
        f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="DCE8EE"/>'
        f'</w:tcBorders>'
    )
    tcPr.append(borders)
    tbl.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))

    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.18
    r_title = p.add_run(title)
    r_title.bold = True
    r_title.font.name = "Times New Roman"
    r_title.font.size = Pt(11.5)
    r_title.font.color.rgb = RGBColor(*title_rgb)

    for idx, line in enumerate(body_lines):
        lp = cell.add_paragraph()
        lp.paragraph_format.space_before = Pt(0)
        lp.paragraph_format.space_after = Pt(2 if idx < len(body_lines) - 1 else 0)
        lp.paragraph_format.line_spacing = 1.18
        lp.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        r = lp.add_run(line)
        r.font.name = "Times New Roman"
        r.font.size = Pt(11)
        r.font.color.rgb = RGBColor(30, 41, 59)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)


def _add_equation(doc, eq_text, eq_num, legend_text):
    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    c0, c1 = tbl.cell(0, 0), tbl.cell(0, 1)
    c0.width, c1.width = Cm(14.6), Cm(1.8)
    for c in (c0, c1):
        _set_cell_shading(c, "F8FAFC")
        _set_cell_margins(c, top=80, bottom=80, left=100, right=100)
        c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    _set_table_borders(tbl, border_color="E2E8F0")
    tbl.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))

    p0 = c0.paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p0.paragraph_format.space_after = Pt(0)
    r0 = p0.add_run(eq_text)
    r0.font.name = "Cambria Math"
    r0.font.size = Pt(11.5)
    r0.bold = True
    r0.font.color.rgb = RGBColor(19, 46, 73)

    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p1.paragraph_format.space_after = Pt(0)
    r1 = p1.add_run(f"({eq_num})")
    r1.font.name = "Times New Roman"
    r1.font.size = Pt(11)
    r1.font.color.rgb = RGBColor(71, 85, 105)

    if legend_text:
        p_leg = doc.add_paragraph()
        p_leg.paragraph_format.space_before = Pt(3)
        p_leg.paragraph_format.space_after = Pt(6)
        p_leg.paragraph_format.line_spacing = 1.18
        p_leg.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        rl = p_leg.add_run(legend_text)
        rl.font.name = "Times New Roman"
        rl.font.size = Pt(11)
        rl.font.color.rgb = RGBColor(51, 65, 85)


def _add_styled_table(doc, headers, rows, col_widths_cm, col_aligns=None, caption=None):
    if caption:
        cp = doc.add_paragraph()
        cp.paragraph_format.space_before = Pt(6)
        cp.paragraph_format.space_after = Pt(3)
        cp.paragraph_format.keep_with_next = True
        rc = cp.add_run(caption)
        rc.bold = True
        rc.font.name = "Times New Roman"
        rc.font.size = Pt(11)
        rc.font.color.rgb = RGBColor(19, 46, 73)

    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    _set_table_borders(tbl)

    hdr_row = tbl.rows[0]
    hdr_trPr = hdr_row._tr.get_or_add_trPr()
    hdr_trPr.append(OxmlElement("w:tblHeader"))
    hdr_trPr.append(OxmlElement("w:cantSplit"))
    for j, text in enumerate(headers):
        cell = hdr_row.cells[j]
        cell.width = Cm(col_widths_cm[j])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        _set_cell_shading(cell, "132E49")
        _set_cell_margins(cell, top=100, bottom=100, left=90, right=90)
        p = cell.paragraphs[0]
        p.alignment = col_aligns[j] if col_aligns else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(text)
        r.bold = True
        r.font.name = "Times New Roman"
        r.font.size = Pt(10.2)
        r.font.color.rgb = RGBColor(255, 255, 255)

    for i, row_vals in enumerate(rows):
        row = tbl.rows[i + 1]
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        bg = "F4F8FB" if i % 2 == 1 else "FFFFFF"
        for j, val in enumerate(row_vals):
            cell = row.cells[j]
            cell.width = Cm(col_widths_cm[j])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            _set_cell_shading(cell, bg)
            _set_cell_margins(cell, top=80, bottom=80, left=90, right=90)
            p = cell.paragraphs[0]
            p.alignment = col_aligns[j] if col_aligns else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            r = p.add_run(val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(10.0)
            if j == 0:
                r.bold = True
                r.font.color.rgb = RGBColor(19, 46, 73)
            else:
                r.font.color.rgb = RGBColor(30, 41, 59)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(5)


def _add_figure(doc, filename, caption, width_cm=16.2):
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(3)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(FIG_DIR / filename), width=Cm(width_cm))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(8)
    rc = p_cap.add_run(caption)
    rc.italic = True
    rc.font.name = "Times New Roman"
    rc.font.size = Pt(10.5)
    rc.font.color.rgb = RGBColor(71, 85, 105)


def _h1(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    _add_bottom_border(p, color="132E49", sz="10")
    r = p.add_run(text)
    r.bold = True
    r.font.name = "Times New Roman"
    r.font.size = Pt(15)
    r.font.color.rgb = RGBColor(19, 46, 73)
    return p


def _h2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.font.name = "Times New Roman"
    r.font.size = Pt(13)
    r.font.color.rgb = RGBColor(14, 90, 109)
    return p


def _h3(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(7)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.font.name = "Times New Roman"
    r.font.size = Pt(11.8)
    r.font.color.rgb = RGBColor(30, 58, 95)
    return p


def _p(doc, text, bold_prefix=None, after=5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = 1.22
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.bold = True
        rb.font.name = "Times New Roman"
        rb.font.size = Pt(11.5)
        rb.font.color.rgb = RGBColor(19, 46, 73)
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(11.5)
    r.font.color.rgb = RGBColor(30, 41, 59)
    return p


def _bullet(doc, bold_lead, text):
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.20
    if bold_lead:
        rb = p.add_run(bold_lead)
        rb.bold = True
        rb.font.name = "Times New Roman"
        rb.font.size = Pt(11.5)
        rb.font.color.rgb = RGBColor(19, 46, 73)
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(11.5)
    r.font.color.rgb = RGBColor(30, 41, 59)
    return p


def build_docx():
    doc = Document()

    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.1)
    sec.bottom_margin = Cm(2.1)
    sec.left_margin = Cm(2.5)
    sec.right_margin = Cm(2.1)
    sec.different_first_page_header_footer = True

    hp = sec.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hr = hp.add_run("Báo cáo kỹ thuật · Điều phối đội UAV giao hàng theo mô hình D-PDPTW hai tầng")
    hr.italic = True
    hr.font.name = "Times New Roman"
    hr.font.size = Pt(9.5)
    hr.font.color.rgb = RGBColor(100, 116, 139)

    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fr1 = fp.add_run("Trang ")
    fr1.font.name = "Times New Roman"
    fr1.font.size = Pt(9.5)
    fr1.font.color.rgb = RGBColor(100, 116, 139)
    fr_pg = fp.add_run()
    fr_pg.font.name = "Times New Roman"
    fr_pg.font.size = Pt(9.5)
    fr_pg.font.color.rgb = RGBColor(100, 116, 139)
    _add_page_number_to_run(fr_pg)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(11.5)

    # --- COVER / PAGE 1 ---
    p_eyebrow = doc.add_paragraph()
    p_eyebrow.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_eyebrow.paragraph_format.space_before = Pt(4)
    p_eyebrow.paragraph_format.space_after = Pt(6)
    re = p_eyebrow.add_run("BÁO CÁO KỸ THUẬT TỔNG HỢP")
    re.bold = True
    re.font.name = "Times New Roman"
    re.font.size = Pt(11.5)
    re.font.color.rgb = RGBColor(14, 111, 115)

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(2)
    p_title.paragraph_format.space_after = Pt(6)
    rt = p_title.add_run(
        "Điều phối, lập lịch động và giám sát đội UAV giao hàng đa điểm\n"
        "theo mô hình D-PDPTW hai tầng trên mạng hành lang Campus 3D"
    )
    rt.bold = True
    rt.font.name = "Times New Roman"
    rt.font.size = Pt(18.5)
    rt.font.color.rgb = RGBColor(19, 46, 73)

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_after = Pt(12)
    rs = p_sub.add_run(
        "Dự án Multi UAV Coordination · Trường Đại học Giao thông vận tải (Campus UTC)\n"
        "Cập nhật kiểm chứng ngày 17 tháng 12 năm 2026"
    )
    rs.italic = True
    rs.font.name = "Times New Roman"
    rs.font.size = Pt(11)
    rs.font.color.rgb = RGBColor(71, 85, 105)

    _add_callout(
        doc,
        "Tóm tắt điều hành",
        [
            "Báo cáo tổng hợp bài toán nghiên cứu, kiến trúc phương pháp theo sơ đồ khối, kết quả thực nghiệm/kiểm chứng và hướng phát triển tiếp theo của hệ thống mô phỏng phần mềm Multi UAV Coordination tại Campus UTC.",
            "Hệ thống giải bài toán điều phối giao hàng đa UAV nhận–trả nhiều điểm có cửa sổ thời gian (D-PDPTW) trên mạng lưới hành lang bay phân tầng 3D CAMPUS_CORE (2.045 nút, 3.991 cạnh, 23 bãi, 4 ô sạc H1–H4) theo kiến trúc hai tầng cửa sổ trượt (Bi-Layer Rolling-Horizon), tích hợp mạng 11 trạm đổi pin tự động, bộ điều phối học tăng cường Graph-MAPPO v2 (tùy chọn thử nghiệm), lá chắn an toàn Joint Shield và giao diện giám sát Live Map 3D / System.",
            "Tính đến ngày 17/12/2026, hệ thống đạt 75 test Python OK (12 test tùy chọn PyTorch/PostgreSQL được bỏ qua có kiểm soát), 38/38 test JavaScript & hợp đồng dữ liệu đạt, vượt qua bộ 10 ca diễn tập Excel (lên đến 50 đơn dồn, đóng hành lang giữa chuyến, khóa trục bãi A1) với 0 bước vi phạm giãn cách ≥ 6 m, đồng thời ghi nhận trung thực các giới hạn về benchmark thống kê 30 seed và huấn luyện GPU NVIDIA.",
        ],
        bg="F4F8FB",
        accent="132E49",
        title_rgb=(19, 46, 73),
    )

    _p(
        doc,
        "Điều phối đa UAV · D-PDPTW · Bi-Layer Rolling-Horizon · Regret-2 Insertion · Pair-ALNS · Trạm đổi pin tự động · Graph-MAPPO · Joint Shield · Live Map 3D.",
        bold_prefix="Từ khóa: ",
        after=8,
    )

    # --- SECTION 1 ---
    _h1(doc, "1. Giới thiệu (Tên vấn đề giải quyết)")

    _h2(doc, "1.1. Tên vấn đề giải quyết")
    _p(
        doc,
        "Điều phối, lập lịch động và giám sát đội UAV giao hàng đa điểm có cửa sổ thời gian (D-PDPTW — Dynamic Pickup and Delivery Problem with Time Windows) trên mạng lưới hành lang bay phân tầng 3D tại Campus UTC.",
        bold_prefix="Tên vấn đề nghiên cứu: ",
    )
    _p(
        doc,
        "Trong khuôn viên trường đại học hoặc đô thị có mật độ công trình cao, đội UAV xuất phát từ một trạm trung tâm (P-HUB) phải tiếp nhận liên tục các đơn hàng phát sinh theo thời gian với mức độ ưu tiên khác nhau (Khẩn — urgent, Quan trọng — important, Thường — normal), tải trọng khác nhau (tối đa 3,0 kg/UAV) và hạn giao chặt chẽ. Không phận bay bị giới hạn bởi công trình, vùng cấm bay và các bãi đáp mặt đất/mái nhà có không gian phục vụ đơn lẻ (tại một thời điểm chỉ một UAV được thao tác lấy hoặc trả kiện).",
    )

    _h2(doc, "1.2. Thách thức cốt lõi và bối cảnh thực tế")
    _bullet(
        doc,
        "Đơn đến động và xung đột ưu tiên: ",
        "Khi đơn khẩn cấp (như thuốc y tế) phát sinh muộn sau hàng loạt đơn thường có hạn ngắn, việc lập lịch thuần theo hạn giao hoặc ghép tuyến thiếu kiểm soát dễ khiến đơn khẩn chậm trễ hoặc ngược lại làm nhóm đơn thường bị đẩy tới quá hạn.",
    )
    _bullet(
        doc,
        "Tải trọng biến thiên hai chiều và tiêu hao năng lượng phi tuyến: ",
        "Khác với giao hàng một chiều từ kho, lộ trình nhận–trả đa điểm dừng khiến khối lượng mang trên khoang thay đổi sau mỗi điểm dừng (tăng khi lấy tại p_i, giảm khi trả tại d_i), làm công suất bay biến thiên phi tuyến theo (m_UAV + m_e)^1,5 kèm công suất leo/hạ độ cao.",
    )
    _bullet(
        doc,
        "Nghẽn tại bãi đáp, ống cất/hạ cánh và rủi ro bế tắc (deadlock): ",
        "Khi nhiều UAV cùng tiếp cận một bãi phổ biến (như P-A1) hoặc đóng/mở hành lang đột xuất, các UAV có thể xung đột đối đầu trên ống thẳng đứng, hết biên pin dự phòng trên đường quay về hub, hoặc dừng chờ kéo dài dẫn đến bế tắc.",
    )
    _bullet(
        doc,
        "Giới hạn phạm vi mô phỏng phần mềm: ",
        "Toàn bộ dự án là nền tảng mô phỏng phần mềm thuần túy (không có UAV vật lý gửi telemetry ngoài thực địa). Mọi vị trí 3D hệ ENU, mức pin, biên nhận và sự cố đều do engine phần mềm sinh ra; kết quả mô phỏng không được diễn giải thành chứng nhận an toàn bay thật.",
    )

    _h2(doc, "1.3. Phát biểu toán học tóm tắt")
    _p(
        doc,
        "Tại mỗi chu kỳ cửa sổ trượt ΔT = 10 s (hoặc ngay khi có sự kiện đơn mới / UAV rảnh / đóng mở hành lang), bộ điều phối lập lịch cho đội bay K = {UAV-01..UAV-04} trên đồ thị hành lang phân tầng G = (V, E). Mỗi đơn i ∈ I gồm cặp điểm nhận–trả (p_i → d_i), khối lượng m_i, hạn giao d_i và trọng số ưu tiên (urgent = 20,0; important = 6,0; normal = 1,0 trong hàm chấm điểm và bậc ưu tiên cứng PRIORITY_LEVEL).",
    )
    _add_equation(
        doc,
        "lex max ( U ,  D ,  -E ,  -W ),   trong đó  D = Σ y_i",
        "1",
        "Hàm mục tiêu phân cấp theo thứ tự từ điển: tối đa hóa số đơn khẩn đúng hạn (U), tổng số đơn đúng hạn (D), đồng thời tối thiểu hóa tổng điện năng tiêu thụ (E, Wh) và tổng thời gian chờ (W, s).",
    )
    _add_equation(
        doc,
        "P(m_UAV + m_e, v_h, v_z) = 2,4 · (m_UAV + m_e)^1,5 + 0,2 · v_h² + P_vertical(m_UAV + m_e, v_z)",
        "2",
        "Mô hình công suất hai chiều phụ thuộc tải tức thời m_e ∈ [0; 3,0] kg và khối lượng rỗng m_UAV = 4,0 kg; hệ số leo 18,0 W·s/(kg·m) khi v_z > 0 và hạ 6,0 W·s/(kg·m) khi v_z < 0. Mức pin luôn thỏa B_k(t) ≥ F_k + H_k + R_k với dự phòng R_k = 15% · 30 Wh = 4,5 Wh.",
    )
    _add_equation(
        doc,
        "min_{t ∈ [0, T]} || p_k(t) - p_j(t) ||_2 ≥ d_safe = 6,0 m   (∀ k ≠ j)",
        "3",
        "Ràng buộc giãn cách an toàn liên tục giữa mọi cặp UAV (tính cả nội suy giữa các giây) và khóa độc chiếm khung thời gian [t_arrive, t_arrive + t_service] tại mỗi bãi đáp và ô sạc.",
    )

    _h2(doc, "1.4. Ba câu hỏi nghiên cứu định hướng")
    _styled_q = [
        ("C1 · Hiệu quả D-PDPTW đa điểm dừng", "Greedy 1 kiện / ghép tĩnh 2 kiện vs. D-PDPTW Bi-Layer (Regret-2 + Pair-ALNS + đổi pin)", "Tỷ lệ đúng hạn theo kịch bản đến (dồn / theo đợt) và từng nhóm ưu tiên (Khẩn, Quan trọng, Thường)."),
        ("C2 · Đánh đổi thuật toán tầng trên", "Giữ cố định Tầng dưới (đặt chỗ + khóa bãi + phản hồi pin), thay bộ lập lịch Tầng trên (Greedy, D-PDPTW Bi-Layer, GA, Tabu)", "Tỷ lệ đúng hạn từng nhóm, Wh/biên nhận, độ trễ P95, số lần Energy Feedback."),
        ("C3 · Vai trò đồ thị trong Graph-MAPPO", "Giữ cố định phân đơn, thay điều phối chuyển động: Quy tắc/Đặt chỗ, MAPPO-MLP, Graph-MAPPO", "Thời gian chờ (tách chờ bãi vs. chờ hành lang), hoàn tất phiên, tỷ lệ can thiệp của Joint Shield."),
    ]
    _add_styled_table(
        doc,
        ["Câu hỏi", "Yếu tố đối chứng", "Chỉ số đánh giá chính"],
        _styled_q,
        [4.2, 6.2, 6.0],
        caption="Bảng 1. Ba câu hỏi nghiên cứu và tiêu chí đối chứng của đề tài",
    )

    # --- SECTION 2 ---
    _h1(doc, "2. Phương pháp thực hiện (Sơ đồ khối)")

    _h2(doc, "2.1. Sơ đồ khối tổng thể hệ thống")
    _p(
        doc,
        "Hệ thống Multi UAV Coordination được thiết kế theo kiến trúc mô-đun gồm 5 khối chức năng liên kết khép kín: (1) Tiếp nhận & Quản trị ca, (2) Lõi lập lịch D-PDPTW Bi-Layer Rolling-Horizon, (3) Mạng 11 Trạm đổi pin tự động, (4) Mô phỏng Campus 3D & Joint Shield, và (5) Backend FastAPI & Giao diện giám sát thời gian thực. Mọi thuật toán heuristic hay học tăng cường đều vận hành trên cùng đồ thị, mô hình vật lý và lá chắn an toàn để bảo đảm tính công bằng khi đối chứng.",
    )
    _add_figure(
        doc,
        "fig_report_system_blocks.png",
        "Hình 1. Sơ đồ khối tổng thể 5 phân hệ của hệ thống Multi UAV Coordination.",
        width_cm=16.3,
    )

    _h2(doc, "2.2. Hạ tầng hành lang bay Campus 3D (CAMPUS_CORE)")
    _p(
        doc,
        "Không phận khuôn viên UTC được rời rạc hóa từ mô hình 3D gốc (unity_blender_model/utc3_6_7.fbx kết hợp extension.glb và stands.glb) thành đồ thị có hướng CAMPUS_CORE gồm 2.045 nút, 3.991 cạnh và 23 bãi đỗ mặt đất/mái nhà (cộng thêm 4 ô sạc riêng H1..H4 gắn tại P-HUB với trục tiếp cận thẳng đứng độc lập). Hình học đồ thị được băm cố định bằng SHA-256 (22ca80c09b81653c0266d5d5e968b7646700ed3058b077b7e93d9701a6e3651b) và đã qua kiểm định Blender 1.010.532 tam giác / 107.343 tia với 0 giao cắt vật cản.",
    )
    _bullet(
        doc,
        "Phân tầng độ cao và làn bay: ",
        "Mạng hành lang gồm 3 tầng độ cao (35 m, 65 m, 105 m) với 3 mức bề rộng (6 m, 12 m, 18 m, giữ khoảng hở tối thiểu 3 m tới công trình) và bật cơ chế directional_tier_bias để tách chiều đi – về theo tầng, giảm xung đột đối đầu trên không.",
    )
    _bullet(
        doc,
        "Ống cất/hạ cánh thẳng đứng & vòng đời đơn: ",
        "Mỗi bãi nối lên tầng 35 m qua trục đứng riêng. Mỗi đơn đi qua các pha accepted → checked → queued → to_pickup → pickup → in_flight → delivered/confirmed (hoặc expired/failed), kèm cơ chế _requeue_orphaned_pickups tự động trả đơn về hàng đợi nếu bị rơi khỏi lịch trình sau biến cố.",
    )
    _add_figure(
        doc,
        "fig2_corridor_architecture.png",
        "Hình 2. Cấu trúc phân tầng hành lang bay Campus 3D, cụm 4 ô sạc H1–H4 tại P-HUB và khóa bãi độc chiếm.",
        width_cm=16.2,
    )

    _h2(doc, "2.3. Kiến trúc lập lịch hai tầng D-PDPTW Bi-Layer Rolling-Horizon")
    _p(
        doc,
        "Nhằm giải quyết đồng thời bài toán gán đơn đa điểm dừng và bài toán tránh xung đột không gian–thời gian dưới giới hạn thời gian thực (≤ 1,2 s mỗi chu kỳ lập lịch), hệ thống sử dụng kiến trúc hai tầng theo cửa sổ trượt ΔT = 10 s:",
    )
    _add_figure(
        doc,
        "fig1_bilayer_flow.png",
        "Hình 3. Sơ đồ khối luồng xử lý vòng lặp D-PDPTW hai tầng theo cửa sổ trượt (Bi-Layer Rolling-Horizon).",
        width_cm=16.2,
    )
    _bullet(
        doc,
        "Tầng trên — Lập lịch & Chèn đơn động (core/online/pdptw.py): ",
        "Đóng băng tiền tố đã cam kết (Commitment Point: cạnh đang bay dở hoặc tác vụ đang phục vụ tại bãi) qua hàm vehicle_commitment. Phần đuôi chưa khóa và tối đa 16 đơn chờ trong cửa sổ (max_window_orders = 16, giới hạn tối đa 3 đơn/UAV) được giải bằng Regret-2 Insertion (ngân sách 0,25 s) kết hợp Pair-ALNS tối đa 12 vòng (ngân sách 0,15 s). Hệ thống áp dụng phân tầng ưu tiên chặt (PRIORITY_LEVEL, Priority Tier Gate không cho phép đẩy đơn thường lên trước đơn khẩn và ưu tiên phân tán đơn urgent sang các UAV đang rảnh trước).",
    )
    _bullet(
        doc,
        "Tầng dưới — Đặt chỗ không gian–thời gian & Phản hồi năng lượng (core/online/reservations.py, hub_workflow.py): ",
        "Ánh xạ chuỗi điểm dừng route_stops thành quỹ đạo hợp lệ theo thứ tự ưu tiên uav_priority (UAV đang bay, UAV chở đơn urgent, UAV biên pin thấp được đặt chỗ trước). Tầng dưới dùng cấu trúc chỉ mục lưới swept-XY (_CampusReservations) để kiểm tra giãn cách ≥ 6 m và vùng giữ đầu cuối 21 s, khóa khung bãi [t_arrive, t_arrive + t_service], và giải quyết xung đột theo 3 lớp: (i) giảm tốc độ theo hệ số [1,0; 0,8; 0,6] trong dải [1,8–3,0] m/s, (ii) chọn nhánh tránh phạt mềm _campus_penalized_route, (iii) trì hoãn cất cánh tại hub theo các nấc (30, 60, 90) s. Nếu pin dự kiến về hub < 15% (4,5 Wh), cặp (uav, order) bị từ chối vào forbidden_pairs và đẩy ngược lên Tầng trên qua vòng Energy Feedback.",
    )

    _h2(doc, "2.4. Mạng lưới 11 Trạm đổi pin tự động phân tán")
    _p(
        doc,
        "Khắc phục nút thắt phải quay về P-HUB sạc chậm (0,05 Wh/s) khi chạy tải cao hoặc liên hoàn nhiều đơn, phiên bản cập nhật bổ sung mạng lưới 11 trạm đổi pin tự động (core/online/battery_stations.py, campus.py): trạm trung tâm P-HUB (8 cục pin) cùng 10 trạm tại các bãi giao/nhận chính (P-A1, P-LIBRARY, P-MEDICAL, P-ENERGY mỗi trạm 4 cục pin; P-SPORTS, P-B, P-C, P-DORM, P-A8, P-LOGISTICS mỗi trạm 3 cục pin).",
    )
    _bullet(
        doc,
        "Cơ chế vận hành: ",
        "Khi UAV đỗ tại bãi hoặc hub có mức pin dưới ngưỡng kích hoạt (≤ 65% tại trạm hiện trường hoặc ≤ 95% tại hub) và trong khay có cục pin sẵn sàng (≥ 85% dung lượng và cao hơn pin hiện tại ít nhất 2,5 Wh), hệ thống thực hiện đổi pin nhanh trong 10 s. Các cục pin cạn được nạp lại tự động trong khay với tốc độ 0,08 Wh/s.",
    )

    _h2(doc, "2.5. Bộ điều phối học tăng cường Graph-MAPPO + Joint Shield")
    _p(
        doc,
        "Để nghiên cứu câu hỏi C3 (điều phối chuyển động tại các nút giao và hành lang chung), hệ thống xây dựng bộ điều phối lai giữ nguyên tầng phân đơn Greedy/ALNS và thay bước di chuyển theo quy tắc bằng mạng chính sách GAT shared edge actor (core/online/campus_learning.py, training.py). Ở phiên bản cải tiến v2, quan sát tăng từ 66 lên 88 đặc trưng (bổ sung tiến độ cạnh, khoảng cách dự báo của 7 hành động, gợi ý lịch đặt chỗ đã cam kết và thứ tự ưu tiên shield), huấn luyện bằng Corrective DAgger + PPO và luôn chạy qua lá chắn an toàn Joint Shield từng giây.",
    )
    _add_figure(
        doc,
        "fig5_graph_mappo.png",
        "Hình 4. Sơ đồ khối bộ điều phối Graph-MAPPO kết hợp kiểm tra bắt buộc bởi Joint Shield.",
        width_cm=15.8,
    )

    _h2(doc, "2.6. Kiến trúc phần mềm Backend & Giám sát trực quan thời gian thực")
    _p(
        doc,
        "Backend FastAPI (backend/app.py, operations.py, storage.py) quản lý vòng đời ca đơn chủ (single-owner), hỗ trợ lưu trữ kép PostgreSQL hoặc JSON store (-JsonOnly), bảo đảm chống ghi đè snapshot cũ và luôn khôi phục về trạng thái tạm dừng sau restart. Giao diện web trên Cesium 3D (web/) gộp 3.991 cạnh hành lang thành một primitive duy nhất để tối ưu khung hình, dùng bộ đệm đồng hồ 0,4 s qua /api/operations/map, đồng thời cung cấp: bảng Toàn cảnh lập lịch tất cả đơn (ScheduleOverview.js), lớp hiển thị toàn bộ tuyến bay cả đội nét đứt (fleetRoutePlans), bảng Trạm đổi pin & Tình trạng pin (BatteryStationsPanel.js), chế độ Full màn 3D và trang System chuyên sâu.",
    )

    # --- SECTION 3 ---
    _h1(doc, "3. Kết quả và phân tích")

    _h2(doc, "3.1. Kết quả kiểm chứng phần mềm và vận hành hệ thống (mốc 2026-12-17)")
    _p(
        doc,
        "Các kiểm thử tự động và kiểm tra endpoint trực tiếp đã được thực hiện sau các nâng cấp gần nhất (D-PDPTW 4 pha, Toàn cảnh lập lịch, trạm đổi pin tự động và tối ưu giao diện Live Map):",
    )
    _add_styled_table(
        doc,
        ["Hạng mục kiểm chứng", "Kết quả đo được", "Phạm vi và ghi chú kỹ thuật"],
        [
            ("Kiểm thử Python (unittest)", "75 tests OK (12 skipped)", "12 test bỏ qua thuộc phần tùy chọn PyTorch/PostgreSQL; bao phủ đổi pin tại P-HUB & P-A1, burst 30/50 đơn, PRIORITY_LEVEL & Tier Gate."),
            ("Kiểm thử JS & Hợp đồng", "38 / 38 tests pass", "Kiểm tra scheduleModel, batteryStationsModel, fleetRoutePlans, tách đoạn hành lang đóng và schema v2/v3."),
            ("Build & Tĩnh hệ thống", "Đạt sạch (0 lỗi)", "npm run build và git diff --check sạch; /health, /app/, Live Map & BatteryStationsPanel trả HTTP 200."),
            ("Hiệu năng đồng bộ Live Map", "Trung vị 16,3 KB · RTT 33,6 ms", "Đo 371 phản hồi /api/operations/map trên PostgreSQL riêng với ca 02; toàn ca xuất JSON tại t=533 s là 1,41 MB."),
        ],
        [4.5, 4.0, 7.9],
        caption="Bảng 2. Tổng hợp kết quả kiểm chứng phần mềm và hiệu năng truyền tải Live Map",
    )

    _h2(doc, "3.2. Kết quả kiểm chứng trên bộ 10 kịch bản diễn tập Excel (01–10)")
    _p(
        doc,
        "Bộ 10 workbook chuẩn hóa (scenarios/excel/01..10) được chạy qua API xem trước/nhập đơn và lõi mô phỏng đội 4 UAV nhằm kiểm chứng xử lý ưu tiên, tải dồn, sự cố đóng cạnh giữa chuyến, khóa/mở trục bãi và kiểm tra hợp lệ đầu vào:",
    )
    _add_styled_table(
        doc,
        ["Ca Excel", "Tình huống kiểm tra", "Kết quả đạt được", "d_min (m)", "Vi phạm"],
        [
            ("Ca 01", "Tranh lượt & hết hạn (t=120 s)", "4 biên nhận tự động, 1 đơn thường quá hạn đúng dự kiến", "—", "0"),
            ("Ca 02", "4 đơn cùng tới P-A1 + đổi tuyến", "6 biên nhận tự động, 5 lượt cảnh báo chờ đặt chỗ", "—", "0"),
            ("Ca 03", "Bảo trì UAV-01, pin thấp UAV-03, sự cố kép", "4 biên nhận tự động, tự chuyển UAV khả dụng & sạc đúng ô", "—", "0"),
            ("Ca 04", "Lô nhập có 7 lỗi dữ liệu (dòng 3–9)", "Chặn ở bước xem trước với 7 lỗi theo dòng, 0 đơn vào ca", "—", "—"),
            ("Ca 05", "12 đơn tới A1, đóng cạnh 129↔130 ở t=105 s", "12/12 đúng hạn, 4 nhiệm vụ tự đổi tuyến vòng, 0 lượt vào cạnh đóng", "20,00", "0"),
            ("Ca 06", "Burst 30 đơn cùng lúc về P-A1 (t=0)", "30/30 đúng hạn, 26 đơn xếp hàng điều phối tuần tự", "20,00", "0"),
            ("Ca 07", "Chạm giới hạn 50 đơn (tải 3 kg, gửi lặp)", "50/50 đúng hạn; gửi lại nhận 0 đơn mới; đơn thứ 51 bị từ chối", "10,00", "0"),
            ("Ca 08", "Khóa trục duy nhất P-A1 (310↔2042) ở t=31 s", "Giữ ca an toàn khi bãi cô lập; mở lại giao đúng hạn 10/10", "11,18", "0"),
            ("Ca 09", "3 đơn thuốc khẩn đến cuối + đơn hạn 4 phút", "5/10 đúng hạn gồm đủ 3/3 đơn khẩn; 5 đơn thường hết hạn", "11,18", "0"),
            ("Ca 10", "File 51 dòng vượt giới hạn 50 đơn/ca", "Từ chối toàn bộ file ở bước xem trước, nhận 0 đơn", "—", "—"),
        ],
        [1.7, 5.2, 6.2, 1.7, 1.6],
        col_aligns=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT],
        caption="Bảng 3. Kết quả chạy kiểm chứng 10 kịch bản diễn tập Excel trên hệ thống",
    )

    _h2(doc, "3.3. Kết quả định lượng mốc cơ sở 50 đơn (seed 85131) và động lực nâng cấp")
    _p(
        doc,
        "Trước khi tích hợp D-PDPTW Bi-Layer, cấu hình cơ sở trên bộ 50 đơn (10 Khẩn, 15 Quan trọng, 25 Thường; seed 85131) cho thấy giới hạn rõ rệt của chiến lược đơn kiện và ghép tĩnh 2 kiện trùng cả điểm lấy lẫn điểm giao (Bảng 4 và Hình 5–6):",
    )
    _add_styled_table(
        doc,
        ["Phương án cơ sở", "Dồn · Đúng hạn", "Dồn · Thường", "Dồn · Wh/đơn", "5 đợt · Đúng hạn", "5 đợt · Wh/đơn", "Dồn P95 (s)"],
        [
            ("Greedy 1 (1 kiện)", "40% (20/50)", "3/25", "1,92", "64% (32/50)", "2,21", "2,68"),
            ("ALNS 1 (1 kiện)", "40% (20/50)", "3/25", "1,92", "64% (32/50)", "2,21", "3,10"),
            ("Greedy 2 (ghép 2 kiện)", "48% (24/50)", "2/25", "1,63", "66% (33/50)", "2,13", "2,88"),
            ("ALNS 2 (ghép 2 kiện)", "44% (22/50)", "3/25", "1,67", "66% (33/50)", "2,13", "1,79"),
        ],
        [3.6, 2.3, 2.0, 2.1, 2.4, 2.2, 1.8],
        col_aligns=[WD_ALIGN_PARAGRAPH.LEFT] + [WD_ALIGN_PARAGRAPH.RIGHT] * 6,
        caption="Bảng 4. Đối chứng định lượng mốc cơ sở 50 đơn (seed 85131, tất cả 0 vi phạm, d_min = 11,18 m)",
    )
    _add_figure(
        doc,
        "fig6_baseline_ontime.png",
        "Hình 5. Tỷ lệ giao đúng hạn toàn ca và phân rã theo nhóm ưu tiên ở mốc cơ sở (seed 85131).",
        width_cm=16.0,
    )
    _add_figure(
        doc,
        "fig7_baseline_energy.png",
        "Hình 6. Tiêu hao điện năng trung bình (Wh/đơn) và độ trễ phân đơn P95 ở mốc cơ sở.",
        width_cm=16.0,
    )
    _p(
        doc,
        "Ở kịch bản dồn, ghép 2 kiện giúp giảm điện năng mỗi đơn từ 1,92 xuống 1,63 Wh và tăng tỷ lệ đúng hạn từ 40% lên 48%, nhưng vẫn chỉ phục vụ được 2/25–3/25 đơn thường do chưa hỗ trợ chèn đơn dọc đường, đổi pin hiện trường và khóa khung thao tác đa điểm dừng. Đây là cơ sở trực tiếp dẫn đến việc xây dựng kiến trúc D-PDPTW Bi-Layer và mạng 11 trạm đổi pin ở Mục 2.",
        bold_prefix="Phân tích đánh đổi: ",
    )

    _h2(doc, "3.4. Kết quả thực nghiệm học tăng cường đa tác tử (CPU pilot)")
    _p(
        doc,
        "Để đánh giá tính khả thi của điều phối chuyển động học bằng mạng nơ-ron (câu hỏi C3), hai đợt thí nghiệm trên CPU đã được thực hiện và ghi nhận đầy đủ cả các phiên thất bại (không loại bỏ phiên lỗi để làm đẹp số liệu):",
    )
    _add_styled_table(
        doc,
        ["Nhóm kịch bản (corridor-4)", "Policy", "Giao được (%)", "Hoàn tất / tổng", "Bế tắc", "Vi phạm", "Can thiệp Shield (%)"],
        [
            ("Primary tĩnh (40001–40003)", "heuristic / mappo-gnn", "100,0 / 83,3 ± 8,3", "3/3  vs.  3/9", "0  vs.  6", "0 / 0", "0,0%  vs.  30,1%"),
            ("Primary động (40001–40003)", "heuristic / mappo-gnn", "100,0 / 70,1 ± 10,4", "3/3  vs.  2/9", "0  vs.  6", "0 / 0", "0,0%  vs.  32,4%"),
            ("ALNS động (seed 1)", "heuristic / mappo-gnn", "100,0 / 100,0 ± 0,0", "3/3  vs.  3/3", "0  vs.  0", "0 / 0", "0,0%  vs.  3,8%"),
            ("Unseen-map động (seed 1)", "heuristic / mappo-gnn", "100,0 / 84,6 ± 26,6", "3/3  vs.  2/3", "0  vs.  1", "0 / 0", "0,0%  vs.  19,4%"),
            ("Scale-8 động (seed 1)", "heuristic / mappo-gnn", "100,0 / 22,9 ± 10,8", "3/3  vs.  0/3", "0  vs.  3", "0 / 0", "0,0%  vs.  1,2%"),
        ],
        [4.0, 3.0, 2.6, 2.1, 1.5, 1.4, 1.8],
        col_aligns=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT],
        caption="Bảng 5. Kết quả CPU pilot trên engine corridor-4 (trích từ acceptance-results; ippo-mlp và mappo-mlp đạt 0/9 hoàn tất ở primary)",
    )
    _p(
        doc,
        "Trên đồ thị Campus 3D thực tế, bản Graph-MAPPO v1 (66 đặc trưng, seed 40001–40003 tĩnh và 50001–50002 động) gặp 2 ca bế tắc tại đầu trục hạ cánh P-A1 (giao 23/24 tĩnh và 16/18 động). Sau khi nâng cấp lên Campus Graph-MAPPO v2 (88 đặc trưng, bổ sung tiến độ cạnh, dự báo clearance và gợi ý lịch đặt chỗ, huấn luyện Corrective DAgger 5.836 bước + PPO 2.944 bước trên CPU), nhóm thực nghiệm đánh giá khóa trước trên 16 seed mới (61001–61005, 62001–62005 cho 4 UAV; 63001–63003, 64001–64003 cho 8 UAV):",
    )
    _add_figure(
        doc,
        "fig_report_results_comparison.png",
        "Hình 7. Tổng hợp kết quả kịch bản Excel 05–09 (trái) và đối chứng Heuristic vs. Campus Graph-MAPPO v1/v2 (phải).",
        width_cm=16.2,
    )
    _p(
        doc,
        "Cả Heuristic và Campus Graph-MAPPO v2 đều hoàn tất 15/16 phiên, giao 183/184 đơn với 0 bế tắc và 0 bước vi phạm giãn cách (chỉ riêng seed 62004 bị truncated ở 1.200 s do đơn phát sinh tại t=56 s với hạn 427 s còn pending ở cả hai phương pháp). Tuy nhiên, tổng thời gian chờ cộng dồn của Graph-MAPPO v2 là 1.713 s so với 1.304 s của Heuristic (+31,4%), tổng điện năng 244,66 Wh so với 237,73 Wh (+2,9%), và thời gian replanning ở bài toán 8 UAV vẫn có lúc vượt 7 s. Do đó, chính sách học tăng cường đã sửa được bế tắc nhưng chưa vượt qua baseline Heuristic.",
        bold_prefix="Nhận xét đối chứng: ",
    )

    # --- SECTION 4 ---
    _h1(doc, "4. Kết luận, hạn chế và hướng phát triển (Future Work)")

    _h2(doc, "4.1. Kết luận")
    _bullet(
        doc,
        "Hoàn thiện kiến trúc điều phối D-PDPTW Bi-Layer Rolling-Horizon trên Campus 3D: ",
        "Hệ thống đã tích hợp trọn vẹn 4 pha lập lịch hai tầng (Regret-2, Pair-ALNS, Prioritized Planning, Terminal Resource Locking, điều chỉnh vận tốc, công suất hai chiều và Energy Feedback), cùng mạng lưới 11 trạm đổi pin tự động giúp mở rộng khả năng hoạt động liên tục.",
    )
    _bullet(
        doc,
        "Đạt độ tin cậy cao trong kiểm thử phần mềm và ca diễn tập tải dồn: ",
        "75 test Python và 38 test JS/hợp đồng đều đạt; các tình huống 30/50 đơn dồn, đóng hành lang giữa chuyến, khóa trục độc đạo, bảo trì và phục hồi đơn treo đều vận hành đúng quy tắc với 0 bước vi phạm khoảng cách ≥ 6 m.",
    )
    _bullet(
        doc,
        "Hoàn thiện nền tảng giám sát và đối chứng khoa học: ",
        "Live Map 3D (hiển thị tuyến cả đội, trạm pin ⚡, Full màn 3D) và bảng Toàn cảnh lập lịch cho phép quan sát trực tiếp hành vi thuật toán; Campus Graph-MAPPO v2 đã xử lý triệt để lỗi deadlock cũ của v1 trên tập kiểm thử 16 seed.",
    )

    _h2(doc, "4.2. Hạn chế hiện tại và phạm vi diễn giải")
    _add_styled_table(
        doc,
        ["Hạn chế đã ghi nhận", "Tác động tới diễn giải kết quả"],
        [
            ("Chưa chạy xong benchmark 30 seed cho D-PDPTW Bi-Layer & đổi pin", "Chưa công bố tỷ lệ % cải thiện thống kê mới so với mốc cơ sở 48% / 66% (seed 85131) hoặc so sánh với GA / Tabu Search."),
            ("MARL mới dừng ở CPU pilot, chưa chạy GPU NVIDIA thật", "Graph-MAPPO v2 chưa vượt baseline Heuristic (thời gian chờ cao hơn 31,4%, mới chỉ học bước chuyển động, chưa học phân đơn) và chưa đủ cơ sở tuyên bố hội tụ."),
            ("Độ trễ replanning ở đội hình 8 UAV còn cao (> 7 s)", "Chưa phù hợp cho điều phối thời gian thực quy mô lớn khi nhiều UAV đồng thời tái lập lịch đặt chỗ."),
            ("Mô phỏng phần mềm thuần túy, chưa có UAV vật lý", "Thông số khí động học/pin là mô hình ước lượng; kết quả 0 vi phạm mô phỏng không phải chứng nhận an toàn bay thật."),
            ("Backend local (-JsonOnly / PostgreSQL local), chưa public", "Bản trên Vercel là frontend tĩnh và replay; vận hành live hiện chạy trên hạ tầng local."),
            ("Chưa kiểm chứng usability rộng rãi với người dùng mới", "Mới kiểm tra thao tác kỹ thuật desktop/mobile không tràn bố cục và không lỗi console."),
        ],
        [6.4, 10.0],
        caption="Bảng 6. Các hạn chế hiện tại và quy tắc diễn giải trung thực",
    )

    _h2(doc, "4.3. Hướng phát triển (Future Work)")
    _bullet(
        doc,
        "1. Benchmark thống kê 30 seed độc lập & đối chứng GA/Tabu: ",
        "Chạy ghép cặp cấu hình D-PDPTW Bi-Layer (kèm mạng trạm đổi pin) với Greedy 1/2, ALNS 1/2, GA và Tabu Search trên 30 bộ đơn độc lập (cả lịch dồn và lịch 5 đợt), dùng Bootstrap 10.000 lần tính khoảng tin cậy 95% và tách rõ 3 thành phần thời gian chờ (chờ phân công, chờ khóa bãi/ống đứng, chờ xung đột hành lang).",
    )
    _bullet(
        doc,
        "2. Tối ưu lập lịch chủ động qua mạng trạm đổi pin: ",
        "Tích hợp dự báo tồn kho pin sẵn sàng tại 10 trạm hiện trường vào hàm chi phí Regret-2 và Tầng dưới để UAV chủ động ghé trạm đổi pin trên tuyến dài thay vì chỉ phản ứng theo ngưỡng thụ động tại bãi.",
    )
    _bullet(
        doc,
        "3. Huấn luyện Graph-MAPPO trên hạ tầng GPU NVIDIA & mở rộng phạm vi học: ",
        "Thực hiện huấn luyện đa seed (≥ 3 seed độc lập) với ngân sách lớn bằng scripts/train-campus.ps1 trên GPU NVIDIA, kết hợp học quyết định gán đơn/nhường trục với dữ liệu đối chứng công bằng trên bộ 50 đơn.",
    )
    _bullet(
        doc,
        "4. Tăng tốc tái lập lịch đặt chỗ cho quy mô ≥ 8 UAV: ",
        "Tối ưu cấu trúc không gian–thời gian gia tăng (incremental reservation update) nhằm đưa thời gian replanning P95 ở kịch bản 8 UAV xuống dưới ngưỡng thời gian thực (< 1,2 s).",
    )
    _bullet(
        doc,
        "5. Hiệu chuẩn mô hình vật lý và hoàn thiện triển khai backend HTTPS/PostgreSQL: ",
        "Thu thập dữ liệu bay/tiêu hao năng lượng thực nghiệm để hiệu chuẩn hệ số mô hình công suất (2) và triển khai dịch vụ backend HTTPS/PostgreSQL công khai cho hệ thống giao diện trên Vercel.",
    )

    # --- REFERENCES ---
    _h1(doc, "Tài liệu tham khảo")
    refs = [
        "[1] V. Pillac, M. Gendreau, C. Guéret, and A. L. Medaglia, “A review of dynamic vehicle routing problems,” European Journal of Operational Research, vol. 225, no. 1, pp. 1–11, Feb. 2013, doi: 10.1016/j.ejor.2012.08.015.",
        "[2] S. Ropke and D. Pisinger, “An adaptive large neighborhood search heuristic for the pickup and delivery problem with time windows,” Transportation Science, vol. 40, no. 4, pp. 455–472, 2006, doi: 10.1287/trsc.1050.0135.",
        "[3] J. Schulman, F. Wolski, P. Dhariwal, A. Radford, and O. Klimov, “Proximal policy optimization algorithms,” arXiv:1707.06347, 2017. Available: https://arxiv.org/abs/1707.06347",
        "[4] C. Yu et al., “The surprising effectiveness of PPO in cooperative multi-agent games,” in Advances in Neural Information Processing Systems, vol. 35, 2022, doi: 10.52202/068431-1787.",
        "[5] B.-J. Lin and C.-Y. Lee, “HGAP: Boosting permutation invariant and permutation equivariant in multi-agent reinforcement learning via graph attention network,” in Proc. 41st Int. Conf. Machine Learning, PMLR, vol. 235, 2024, pp. 30189–30210.",
    ]
    for ref in refs:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.18
        p.paragraph_format.left_indent = Cm(0.7)
        p.paragraph_format.first_line_indent = Cm(-0.7)
        r = p.add_run(ref)
        r.font.name = "Times New Roman"
        r.font.size = Pt(11)
        r.font.color.rgb = RGBColor(30, 41, 59)

    DOCX_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(DOCX_PATH))


if __name__ == "__main__":
    generate_report_figures()
    build_docx()
    print(f"Generated figures in {FIG_DIR} and Word document at {DOCX_PATH}")
