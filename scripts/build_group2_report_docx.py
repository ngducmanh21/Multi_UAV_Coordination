"""Build a clean, plain-Vietnamese A4 Word report: docs/project/PRELIMINARY_REPORT_GROUP2.docx."""

import json
import math
import platform
import re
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
DOCX_PATH = ROOT / "docs" / "project" / "PRELIMINARY_REPORT_GROUP2_v2.docx"
JSON_G2 = ROOT / "docs" / "project" / "benchmark_group2_results.json"
JSON_SCI = ROOT / "docs" / "project" / "benchmark_scientific_results.json"
JSON_SCALE = ROOT / "docs" / "project" / "benchmark_scale_results.json"

NAVY = "#132E49"
TEAL = "#0E6F73"
GREEN = "#15803D"
AMBER = "#D97706"
PURPLE = "#6D28D9"
SLATE = "#334155"
MUTED = "#64748B"
BG_SOFT = "#F4F8FB"
BG_TEAL = "#E6F4F5"
BORDER = "#CBD5E1"

SCENARIO_LABELS = {
    "01_priority_deadline": "Ca 5 đơn (ưu tiên)",
    "05_mid_12_orders": "Ca 12 đơn (đến A1)",
    "06_burst_30_a1": "Ca 30 đơn (dồn A1)",
    "07_shift_50_orders": "Ca 50 đơn (đầy ca)",
    "dyn_midflight_urgent": "Chèn khẩn giữa chuyến",
}

METHOD_LABELS = {
    "greedy_3d": "Tham lam (Greedy)",
    "regret2": "Regret-2",
    "pair_alns": "Pair-ALNS",
    "tabu_search": "Tabu Search",
    "ga": "Di truyền (GA)",
    "current_pair_alns": "Pair-ALNS hiện tại",
    "scalable_corridor_alns": "Corridor-ALNS (mới)",
}

SWAP_LABELS = {
    "hub_charge_only": "Chỉ sạc tại trạm chính (Hub)",
    "swap_trigger_0.50": "Đổi pin khi pin ≤ 50%",
    "swap_trigger_0.65": "Đổi pin khi pin ≤ 65%",
    "swap_trigger_0.80": "Đổi pin khi pin ≤ 80%",
}


def _hex_to_rgb(h):
    h = h.lstrip("#")
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _set_cell_shading(cell, fill_hex):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex.lstrip("#")}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(cell, top=75, bottom=75, left=85, right=85):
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


def _write_rich_text(paragraph, text, font_size=8.2, default_color=SLATE):
    """Render inline **bold** segments properly with zero literal asterisks."""
    parts = re.split(r"(\*\*.*?\*\*)", str(text))
    for part in parts:
        if not part:
            continue
        is_bold = part.startswith("**") and part.endswith("**") and len(part) > 4
        content = part[2:-2] if is_bold else part
        r = paragraph.add_run(content)
        r.font.name = "Segoe UI"
        r.bold = is_bold
        r.font.size = Pt(font_size)
        r.font.color.rgb = _hex_to_rgb(NAVY if is_bold else default_color)


def add_heading(doc, text, level=1):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14 if level == 1 else 10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Segoe UI"
    r.bold = True
    r.font.size = Pt(13.8 if level == 1 else 11.0)
    r.font.color.rgb = _hex_to_rgb(NAVY if level == 1 else TEAL)
    if level == 1:
        pPr = p._p.get_or_add_pPr()
        pBdr = parse_xml(
            f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="10" w:space="3" w:color="{TEAL.lstrip("#")}"/></w:pBdr>'
        )
        pPr.append(pBdr)
    return p


def add_para(doc, text, bold_prefix=None, space_after=5, italic=False, color=SLATE, size=9.7):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.2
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
    p.paragraph_format.space_after = Pt(3.2)
    p.paragraph_format.line_spacing = 1.18
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.font.name = "Segoe UI"
        rb.bold = True
        rb.font.size = Pt(9.5)
        rb.font.color.rgb = _hex_to_rgb(NAVY)
    r = p.add_run(text)
    r.font.name = "Segoe UI"
    r.font.size = Pt(9.5)
    r.font.color.rgb = _hex_to_rgb(SLATE)
    return p


def add_callout(doc, title, text, bg=BG_TEAL, border_hex=TEAL):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    cell = tbl.cell(0, 0)
    cell.width = Cm(16.8)
    _set_cell_shading(cell, bg)
    _set_cell_margins(cell, top=115, bottom=115, left=160, right=160)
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
    p.paragraph_format.line_spacing = 1.18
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


def add_styled_table(doc, headers, rows, col_widths_cm=None, font_size=8.1, center_cols=()):
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    _set_table_borders(tbl)
    hdr_row = tbl.rows[0]
    for i, h in enumerate(headers):
        c = hdr_row.cells[i]
        _set_cell_shading(c, NAVY)
        _set_cell_margins(c, top=75, bottom=75, left=65, right=65)
        c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i in center_cols else WD_ALIGN_PARAGRAPH.LEFT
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
            _set_cell_margins(c, top=60, bottom=60, left=65, right=65)
            c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = c.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_idx in center_cols else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.12
            _write_rich_text(p, str(val), font_size=font_size)
    if col_widths_cm:
        for row in tbl.rows:
            for i, w in enumerate(col_widths_cm):
                row.cells[i].width = Cm(w)
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)
    return tbl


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


def main():
    g2_rows = json.loads(JSON_G2.read_text(encoding="utf-8"))
    sci = json.loads(JSON_SCI.read_text(encoding="utf-8"))
    scale_rows = json.loads(JSON_SCALE.read_text(encoding="utf-8"))
    all_pairs = compute_long_range_pairs()
    top_pairs = all_pairs[:6]
    median_dist = all_pairs[len(all_pairs) // 2][0]
    gt_20pct = sum(1 for p in all_pairs if 2 * p[6] > 6.0)

    doc = Document()
    for sec in doc.sections:
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.top_margin = Cm(1.75)
        sec.bottom_margin = Cm(1.75)
        sec.left_margin = Cm(2.05)
        sec.right_margin = Cm(2.05)

    doc.styles["Normal"].font.name = "Segoe UI"
    doc.styles["Normal"].font.size = Pt(9.7)

    # Banner
    banner = doc.add_table(rows=1, cols=1)
    banner.alignment = WD_TABLE_ALIGNMENT.CENTER
    bc = banner.cell(0, 0)
    bc.width = Cm(16.9)
    _set_cell_shading(bc, NAVY)
    _set_cell_margins(bc, top=210, bottom=210, left=230, right=230)
    bp1 = bc.paragraphs[0]
    bp1.paragraph_format.space_after = Pt(4)
    rt = bp1.add_run("BÁO CÁO SƠ BỘ · NHÓM 2")
    rt.font.name = "Segoe UI"; rt.bold = True; rt.font.size = Pt(10.5); rt.font.color.rgb = _hex_to_rgb("#5EEAD4")
    bp2 = bc.add_paragraph()
    bp2.paragraph_format.space_after = Pt(6)
    rh = bp2.add_run("Nghiên cứu & Tối ưu hóa Thuật toán Điều phối Nhiều UAV tại Campus UTC")
    rh.font.name = "Segoe UI"; rh.bold = True; rh.font.size = Pt(17.0); rh.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    bp3 = bc.add_paragraph()
    bp3.paragraph_format.space_after = Pt(0)
    rs = bp3.add_run(
        f"Dự án Multi UAV Coordination  ·  Ngày 2026-12-30  ·  Python 3.12.10, {platform.system()} {platform.release()}"
    )
    rs.font.name = "Segoe UI"; rs.font.size = Pt(8.8); rs.font.color.rgb = _hex_to_rgb("#CBD5E1")
    doc.add_paragraph().paragraph_format.space_after = Pt(3)

    add_callout(
        doc,
        "Tóm tắt nhanh:",
        "Báo cáo trình bày dễ hiểu cách hệ thống điều phối nhiều UAV hoạt động, so sánh 5 thuật toán trên cùng "
        "một bài toán và cùng mô hình pin 3D (67 lượt chạy thật + duyệt chính xác 936 phương án), bổ sung thử nghiệm "
        "mở rộng lên 4 → 8 → 16 UAV theo hướng các bài báo Trung Quốc & quốc tế gần đây. "
        "Phương án tốt nhất cho vận hành hiện tại là cặp đôi Regret-2 + Pair-ALNS kết hợp 11 trạm đổi pin nhanh 10 giây; "
        "khi đội bay đông hơn (≥ 8 UAV) nên dùng bản cải tiến Corridor-ALNS.",
    )

    # 1. System Overview
    add_heading(doc, "1. Hệ thống đang hoạt động thế nào & khả năng mở rộng", level=1)
    add_para(
        doc,
        "Mỗi UAV phải bay lấy hàng tại điểm hẹn rồi giao đến đúng nơi trong hạn thời gian, tránh va chạm nhau "
        "và tránh đâm vào tòa nhà trên bản đồ Campus UTC (3 tầng độ cao: 35 m, 65 m, 105 m; 23 bãi lấy/giao "
        "và 4 ô sạc riêng tại trạm chính P-HUB). Cứ mỗi 10 giây mô phỏng, bộ điều phối lập lịch lại một lần "
        "theo kiến trúc hai tầng:",
    )
    add_bullet(doc, "Tầng trên (Chia đơn & xếp thứ tự điểm dừng): ", "Giữ nguyên những đoạn bay UAV đang thực hiện dở để không đổi hướng đột ngột; sau đó chia các đơn đang chờ (tối đa 16 đơn/lượt, mỗi UAV chở tối đa 3 đơn) sao cho đơn Khẩn cấp luôn được giao trước đơn Quan trọng và đơn Thường.")
    add_bullet(doc, "Tầng dưới (Giữ đường bay an toàn & kiểm tra pin): ", "Giữ chỗ từng đoạn hành lang và bãi đáp theo thời gian để hai UAV luôn cách nhau ít nhất 6 m và không cùng đáp xuống 1 bãi. Nếu vướng nhau, hệ thống tự giảm tốc, đổi sang nhánh phụ hoặc cho cất cánh trễ hơn. Nếu tính lại thấy pin về không đủ mức dự phòng 15%, đơn đó sẽ bị trả ngược lên Tầng trên để giao cho UAV khác.")
    add_bullet(doc, "Mạng 11 trạm đổi pin nhanh (10 giây): ", "Thay vì bay về trạm chính sạc chậm, UAV có thể đổi sang cục pin đầy ngay tại trạm chính (8 pin) hoặc 10 bãi giao hàng lớn (mỗi bãi 3–4 pin) khi pin tụt dưới 65%. Pin cạn tự sạc lại trong khay.")

    add_heading(doc, "1.1. Khả năng mở rộng và điều kiện để phát triển tiếp", level=2)
    add_styled_table(
        doc,
        ["Hạng mục", "Hiện làm được gì", "Điểm nghẽn hiện tại", "Cần làm gì tiếp"],
        [
            ["Số lượng UAV", "4 UAV chạy mượt; đã thử đến 16 UAV", "Thuật toán cũ kiểm tra mọi cặp UAV nên chậm nhanh khi đông máy", "Dùng bảng giữ chỗ theo khung giờ (Corridor-ALNS)"],
            ["Số lượng đơn", "50 đơn/ca, xét 16 đơn mỗi lượt", "Xét theo cửa sổ nhỏ dễ bỏ sót cách gom tốt hơn", "Mở rộng cửa sổ tự động khi đơn dồn đông"],
            ["Bản đồ bay", "2.045 nút, 3.991 đoạn trong Campus", "Tìm đường lặp lại tốn công khi mở rộng liên khu", "Đổi sang tìm đường A* tính theo năng lượng thực"],
            ["Học tăng cường", "Đã thử bản AI đồ thị (Graph-MAPPO v2)", "Chậm hơn thuật toán quy tắc (+31% thời gian chờ)", "Huấn luyện trên GPU NVIDIA với nhiều dữ liệu hơn"],
            ["Triển khai thật", "Chạy mượt trên máy local", "Chưa bay UAV thật, chưa có máy chủ public HTTPS", "Đo pin thực tế để chỉnh công thức và đưa lên server"],
        ],
        col_widths_cm=[2.6, 3.8, 5.2, 5.3],
        font_size=8.1,
    )

    # 1.2 Literature Review WITH published results/findings
    add_heading(doc, "1.2. Đối chiếu với các nghiên cứu Trung Quốc & quốc tế", level=2)
    add_para(
        doc,
        "Tại Trung Quốc (chương trình 'kinh tế tầm thấp' với Meituan, SF Express và các trường Beihang, Tsinghua, PolyU), "
        "nhiều bài báo mới tập trung đúng vào 3 bài toán mà dự án đang làm: gom nhiều đơn cho UAV, đổi pin nhanh, "
        "và giữ chỗ hành lang bay theo khung giờ. Bảng dưới tóm tắt cách làm và kết quả được công bố của từng bài:",
    )
    add_styled_table(
        doc,
        ["Nghiên cứu", "Họ giải bài toán gì?", "Kết quả nổi bật công bố trong bài", "Áp dụng gì cho dự án?"],
        [
            ["**Mulumba, Najy & Diabat (2024)**\nComputers & OR, Vol. 161", "Xe tải kết hợp UAV lấy–giao hàng, giải bằng ALNS", "Chứng minh ALNS giải nhanh và ổn định trên nhiều bộ dữ liệu so với cách tối ưu chính xác (số % chi tiết nằm trong bản gốc trả phí)", "Khẳng định Pair-ALNS là hướng đúng để gom cặp đơn lấy–giao"],
            ["**Meng et al. (2024)**\nEuropean J. Operational Research", "UAV ghé nhiều điểm lấy–giao có hạn giờ trong 1 chuyến", "Mở rộng mô hình đa điểm dừng, cho thấy gom nhiều đơn giúp tận dụng tốt pin và tải trọng UAV", "Cơ sở lý thuyết cho lộ trình nhiều điểm dừng của nhóm"],
            ["**Chen, Zheng & Zhang (2025)**\nMathematics 13(20):3243 (TQ)", "Vừa chọn vị trí đặt tủ đổi pin, vừa xếp lộ trình giao hàng (thử trên mạng lưới Diệc Trang, Bắc Kinh & mẫu 7 nút)", "Thuật toán Branch-and-Price cải tiến giảm khoảng cách tới nghiệm tối ưu khi đồng thời tối ưu vị trí tủ và đường đi", "Gợi ý nâng cấp từ 11 trạm cố định sang tối ưu chỗ đặt trạm"],
            ["**Yao, Ding & Zhao (2026)**\narXiv:2608.11477 (Thâm Quyến)", "Đặt trước sức chứa hành lang bay theo khung giờ khi nhu cầu chưa chắc chắn", "Thử nghiệm thực tế tại Thâm Quyến cho thấy: chỗ giữ tập trung mạnh ở các trục trung tâm; nhu cầu & giá ảnh hưởng đến *lượng* đặt nhiều hơn *hướng* bay", "Cảm hứng trực tiếp cho bảng giữ chỗ hành lang theo khung giờ ở Mục 3.4"],
            ["**Pillac et al. (2013)**\nEJOR 225(1):1–11", "Tổng quan bài toán giao hàng động theo thời gian thực", "Chuẩn hóa cách lập lịch cửa sổ trượt (rolling-horizon) và khóa đoạn đã cam kết", "Nền tảng thiết kế chu kỳ 10 giây của dự án"],
        ],
        col_widths_cm=[3.9, 4.1, 4.9, 4.0],
        font_size=7.7,
    )
    add_para(
        doc,
        "Lưu ý trung thực về số liệu: Với các bài báo trả phí (Mulumba 2024, Meng 2024), báo cáo không tự suy diễn con số phần trăm "
        "mà chỉ ghi lại đúng những kết luận có trong tóm tắt công bố chính thức. Các bài mở (Chen 2025, Yao 2026) đều có bối cảnh "
        "thực tế tại Trung Quốc (Bắc Kinh, Thâm Quyến).",
        italic=True, color=MUTED, size=8.0, space_after=4,
    )

    # 2. Factors
    add_heading(doc, "2. Bốn yếu tố chính ảnh hưởng đến hiệu quả bay", level=1)
    add_bullet(doc, "Pin và khối lượng hàng: ", "Càng chở nặng thì UAV càng tốn pin nhanh (không tăng đều mà tăng theo lũy thừa 1,5). Ngoài ra, bay lên cao tốn sức gấp 3 lần hạ xuống. Vì vậy, trả món hàng nặng trước giúp tiết kiệm pin rõ rệt.")
    add_bullet(doc, "Đặc điểm đơn hàng: ", "Mỗi UAV chở tối đa 3 kg và kích thước hộp tối đa 40 × 30 × 25 cm. Đơn có 3 mức ưu tiên (Khẩn cấp, Quan trọng, Thường); đơn càng phân tán thì càng khó gom chung chuyến.")
    add_bullet(doc, "Thời gian và độ trễ: ", "Hạn giao, thời gian dừng nhận/trả (2 giây), đổi pin (10 giây) và việc phải bay chậm lại khi tránh nhau (1,8–3,0 m/s) đều ảnh hưởng trực tiếp tới tổng thời gian hoàn thành ca.")
    add_bullet(doc, "Sự cố hành lang: ", "Khi một đoạn đường bay bị đóng giữa chừng, UAV phải bay vòng xa hơn nên tốn thêm pin. Nếu bãi bị cô lập hoàn toàn, hệ thống tự giữ an toàn chờ mở lại.")

    # 3. Algorithms in plain Vietnamese
    add_heading(doc, "3. So sánh 5 thuật toán (Đầu vào → Cách giải → Đầu ra)", level=1)
    add_styled_table(
        doc,
        ["Thuật toán", "Đầu vào", "Ý tưởng giải bài toán", "Đầu ra & đặc điểm nổi bật"],
        [
            ["**1. Tham lam (Greedy)**", "Đơn chờ, vị trí & pin UAV", "Thấy đơn nào tiện nhất thì giao ngay cho UAV rảnh gần nhất, không tính xa", "Nhanh nhất nhưng hay để đơn khẩn bị kẹt sau đơn thường"],
            ["**2. Regret-2**", "≤ 16 đơn chờ + các đoạn đang khóa", "Tính xem nếu không giao đơn này cho UAV tốt nhất thì thiệt bao nhiêu; đơn càng 'khó' càng xếp trước", "Rất nhanh, giữ đúng thứ tự ưu tiên (0 lần đảo ở 4/5 ca)"],
            ["**3. Pair-ALNS**\n*(mặc định)*", "Nghiệm Regret-2, thời gian 0,15 giây", "Thử rút vài cặp đơn thường ra rồi xếp lại bằng 3 cách khác nhau, cách nào hiệu quả hơn thì ưu tiên dùng tiếp", "Cân bằng nhất: ít tốn pin nhất ca 50 đơn, giữ tốt ưu tiên"],
            ["**4. Tabu Search**\n*(mới viết thêm)*", "Nghiệm Regret-2, thời gian 0,15 giây", "Chuyển đơn sang UAV khác hoặc đổi chéo 2 đơn giữa 2 UAV, có 'sổ ghi nhớ' để tránh quay lại cách cũ vừa thử", "Rất mạnh khi có đơn khẩn chèn bất ngờ giữa chuyến"],
            ["**5. Di truyền (GA)**\n*(mới viết thêm)*", "10 phương án mẫu, 8 vòng tiến hóa", "Giữ phương án tốt, lai ghép 2 phương án cha/mẹ để lấy điểm hay của cả hai và thử thay đổi ngẫu nhiên", "Xong cả ca 50 đơn nhanh nhất (1.504 s) và giao khẩn động nhanh nhất (186 s)"],
        ],
        col_widths_cm=[3.0, 3.2, 5.7, 5.0],
        font_size=8.0,
    )

    add_heading(doc, "3.1. Giải thích dễ hiểu cách hoạt động từng thuật toán", level=2)
    add_bullet(doc, "1) Tham lam (Greedy): ", "Giống người điều phối làm việc nhanh tay: có đơn nào thì giao ngay cho chiếc rảnh gần nhất rồi thôi. Không quay lại sửa kế hoạch khi đơn khẩn mới đến, nên dễ xảy ra cảnh đơn thường đi trước còn thuốc khẩn phải chờ.")
    add_bullet(doc, "2) Regret-2 (Chèn theo mức độ tiếc nuối): ", "Thay vì chọn đơn gần nhất, thuật toán hỏi: 'Đơn này mà bỏ lỡ chiếc UAV tốt nhất thì phải vòng xa hơn bao nhiêu?'. Đơn nào thiệt nhiều nhất sẽ được xếp trước. Luôn xét theo thứ tự: Khẩn cấp → Quan trọng → Thường.")
    add_bullet(doc, "3) Pair-ALNS (Phá ra xếp lại thích nghi): ", "Bắt đầu từ kết quả Regret-2, lặp tối đa 12 lần trong 0,15 giây. Mỗi lần, nó rút 1–3 cặp đơn Thường theo 1 trong 3 mẹo: (a) rút ngẫu nhiên để thử hướng mới, (b) rút cặp xa/gấp nhất, hoặc (c) rút nhóm đơn nằm gần nhau để ghép lại cho gọn. Cách nào hay giúp tiết kiệm thì được ưu tiên chọn nhiều hơn ở các vòng sau.")
    add_bullet(doc, "4) Tabu Search (Tìm kiếm có sổ ghi nhớ): ", "Từ kết quả Regret-2, mỗi vòng thử 2 thao tác: chuyển 1 đơn sang UAV khác hoặc đổi chéo 2 đơn giữa 2 UAV. Nó dùng 'danh sách cấm' (giữ trong 5 vòng) để không loay hoay lặp lại bước cũ — trừ khi bước đó tạo ra kỷ lục mới tốt nhất từ đầu đến giờ.")
    add_bullet(doc, "5) Di truyền — GA (Chọn lọc & lai ghép): ", "Nuôi cùng lúc 10 phương án (phương án đầu lấy từ Regret-2). Mỗi thế hệ chọn 2 phương án tốt để 'lai' (giữ nửa số đơn của cha, nửa còn lại xếp ưu tiên theo UAV của mẹ), thỉnh thoảng đổi ngẫu nhiên 1–2 đơn để tìm bất ngờ, và luôn giữ lại phương án giỏi nhất sang vòng sau.")
    add_bullet(doc, "Tầng dưới dùng chung (Giữ an toàn): ", "Mọi kế hoạch của 5 thuật toán trên đều phải qua bước kiểm tra an toàn: không để 2 UAV cách nhau dưới 6 m, không tranh cùng 1 bãi đáp, tự giảm tốc hoặc bay vòng khi kẹt đường, và đổi pin trong 10 giây nếu pin xuống thấp.")

    # 3.2 Benchmark 25 runs
    add_heading(doc, "3.2. Kết quả chạy thử công bằng (25 lượt, cùng mô hình pin 3D + 11 trạm đổi pin)", level=2)
    b_rows = []
    for r in g2_rows:
        inv_txt = f"({r['inversions_urgent_vs_lower']}, {r['inversions_important_vs_normal']})"
        b_rows.append([
            SCENARIO_LABELS.get(r["scenario"], r["scenario"]),
            METHOD_LABELS.get(r["method"], r["method"]),
            f"{r['delivered']}/{r['total_orders']}",
            r["makespan_s"],
            f"{r['avg_delivery_s']:.1f}",
            r["max_urgent_s"],
            inv_txt,
            f"{r['wh_per_order']:.2f}",
            r["battery_swaps"],
            f"{r['dispatch_mean_ms']:.0f}",
        ])
    add_styled_table(
        doc,
        ["Tình huống thử", "Thuật toán", "Đã giao", "Tổng (s)", "TB (s)", "Khẩn max (s)", "Bị đảo (K,QT)", "Wh/đơn", "Đổi pin", "Tính (ms)"],
        b_rows,
        col_widths_cm=[3.2, 2.5, 1.3, 1.4, 1.3, 1.6, 1.7, 1.3, 1.3, 1.3],
        font_size=7.4,
        center_cols=(2, 3, 4, 5, 6, 7, 8, 9),
    )
    doc.add_picture(str(FIG_BENCH), width=Cm(16.6))
    add_para(
        doc,
        "Hình 1. So sánh tổng thời gian ca 50 đơn, điện năng trung bình mỗi đơn và thời gian giao đơn khẩn chậm nhất (tất cả 25 lượt đều 0 vi phạm khoảng cách an toàn ≥ 6 m).",
        italic=True, color=MUTED, size=8.2, space_after=5,
    )
    add_bullet(doc, "Vì sao ở ca 5 đơn, Tham lam giao 5/5 còn các thuật toán mới giao 4/5? ", "Vì các thuật toán mới ưu tiên bảo vệ đơn thuốc Khẩn (rút ngắn từ 374 giây xuống 184 giây, giảm một nửa) nên chấp nhận để 1 đơn Thường hạn ngắn hết hạn trong hàng chờ.")
    add_bullet(doc, "Vì sao ở ca 12 và 30 đơn, Tham lam tốn ít điện hơn một chút? ", "Vì nó chỉ gom theo quãng đường gần mà mặc kệ thứ tự ưu tiên — dẫn đến đảo ưu tiên tới 22–46 lần ở ca đông đơn. Thuật toán mới buộc tách chuyến sớm cho đơn Khẩn nên đi thêm vài đoạn nhỏ.")

    # 3.3 Scientific Suite
    add_heading(doc, "3.3. Kiểm chứng khoa học bổ sung (Độ tối ưu, Đổi pin & Chạy lặp 5 lần)", level=2)
    add_bullet(doc, "Kiểm tra cách nghiệm tốt nhất bao xa (bài toán nhỏ 4 đơn, 2 UAV): ", "Máy duyệt toàn bộ 936 cách xếp hợp lệ để tìm đáp án chuẩn nhất (điểm 1.925,18). Cả 4 thuật toán mới (Regret-2, Pair-ALNS, Tabu Search, GA) đều tìm trúng đúng đáp án tốt nhất này (sai lệch 0,0%).")
    add_styled_table(
        doc,
        ["Chế độ năng lượng (50 đơn · Pair-ALNS)", "Tổng (s)", "TB (s)", "Wh/đơn", "Sạc hub (s)", "Lượt đổi pin", "Phải lập lại vì pin"],
        [
            [SWAP_LABELS.get(r["config"], r["config"]), r["makespan_s"], f"{r['avg_delivery_s']:.1f}", f"{r['wh_per_order']:.3f}", r["charge_uav_s"], r["battery_swaps"], r["energy_feedbacks"]]
            for r in sci["swap_ablation"]
        ],
        col_widths_cm=[4.9, 1.9, 1.7, 1.8, 2.2, 2.0, 2.4],
        font_size=8.0,
        center_cols=(1, 2, 3, 4, 5, 6),
    )
    ms_sum = sci["multiseed_summary"]
    ms_rows = []
    for mk in ("greedy_3d", "regret2", "pair_alns", "tabu_search", "ga"):
        s = ms_sum[mk]
        label = f"**{METHOD_LABELS[mk]}**" if mk == "pair_alns" else METHOD_LABELS[mk]
        ms_rows.append([
            label,
            f"{s['makespan_s']['mean']:.1f} ± {s['makespan_s']['std']:.1f}",
            f"{s['avg_delivery_s']['mean']:.1f} ± {s['avg_delivery_s']['std']:.1f}",
            f"{s['max_urgent_s']['mean']:.1f} ± {s['max_urgent_s']['std']:.1f}",
            f"{s['wh_per_order']['mean']:.3f} ± {s['wh_per_order']['std']:.3f}",
            s["inv_urgent_total"],
        ])
    add_styled_table(
        doc,
        ["Thuật toán (trung bình 5 bộ đơn ngẫu nhiên)", "Tổng (s)", "TB giao (s)", "Khẩn max (s)", "Wh/đơn", "Đơn khẩn bị đảo"],
        ms_rows,
        col_widths_cm=[4.7, 2.6, 2.6, 2.6, 2.4, 2.0],
        font_size=8.0,
        center_cols=(1, 2, 3, 4, 5),
    )
    doc.add_picture(str(FIG_SCI), width=Cm(16.8))
    add_para(
        doc,
        "Hình 2. (Trái) Lợi ích rõ rệt của mạng đổi pin nhanh 10 giây; (Giữa) Thời gian chạy vòng cải tiến hợp lý nhất khoảng 0,30 giây; (Phải) Trung bình ± độ lệch chuẩn của đơn khẩn trên 5 bộ đơn khác nhau — Pair-ALNS tốt nhất cả tổng thời gian (743 s) lẫn đơn khẩn (197 s, nhanh hơn gần gấp đôi Tham lam 390 s).",
        italic=True, color=MUTED, size=8.1, space_after=5,
    )

    # 3.4 Scale 4 -> 8 -> 16 UAV
    add_heading(doc, "3.4. Thử tăng quy mô lên 4 → 8 → 16 UAV", level=2)
    add_para(
        doc,
        "Từ gợi ý của các bài báo mới (đặc biệt Yao 2026 và Mulumba 2024), nhóm viết thêm bản cải tiến "
        "Corridor-ALNS với 3 nâng cấp dễ hiểu: (1) dùng 'bảng tra nhanh theo khung giờ' thay vì so từng cặp UAV "
        "một cách chậm chạp; (2) với mỗi đơn, chỉ xét 4 UAV gần và còn nhiều pin nhất thay vì xét cả 16 chiếc; "
        "và (3) ưu tiên nhẹ đường bay đi qua bãi có sẵn pin đầy. Thử trên cùng bài toán 48 đơn tại Campus:",
    )
    sc_rows = []
    for r in scale_rows:
        lo_txt = f"{r['lower_ms_mean']:.1f}" if r.get("lower_ms_mean") is not None else "—"
        wh_txt = f"{r['wh_per_assigned']:.3f}" if r.get("wh_per_assigned") is not None else "—"
        cf_txt = f"{r['conflicts_resolved']:.0f}" if r.get("conflicts_resolved") is not None else "—"
        sc_rows.append([
            f"{r['fleet_size']} UAV",
            f"**{METHOD_LABELS[r['algorithm']]}**" if r["algorithm"] == "scalable_corridor_alns" else METHOD_LABELS[r["algorithm"]],
            f"{r['assigned_mean']:.0f}/48",
            f"{r['dispatch_ms_mean']:.1f}",
            lo_txt,
            wh_txt,
            cf_txt,
        ])
    add_styled_table(
        doc,
        ["Đội bay", "Thuật toán", "Gán trong 1 lượt", "Tổng tính (ms)", "Giữ đường (ms)", "Wh/đơn", "Xung đột đã né"],
        sc_rows,
        col_widths_cm=[1.8, 3.6, 2.3, 2.3, 2.3, 2.1, 2.5],
        font_size=8.0,
        center_cols=(0, 2, 3, 4, 5, 6),
    )
    doc.add_picture(str(FIG_SCALE), width=Cm(16.6))
    add_para(
        doc,
        "Hình 3. Khi tăng đội bay gấp 4 lần (4 → 16 UAV), thuật toán hiện tại bị nghẽn thời gian nên chỉ kịp gán 1/48 đơn mỗi lượt; bản Corridor-ALNS gán tới 33/48 đơn, bước giữ đường chỉ tăng nhẹ từ 5,2 ms lên 12,5 ms và tiền điện mỗi đơn giảm 15,5% (từ 3,738 xuống 3,157 Wh/đơn).",
        italic=True, color=MUTED, size=8.1, space_after=5,
    )

    # 4. Hybridization
    add_heading(doc, "4. Cách kết hợp các thuật toán để đạt hiệu quả tốt nhất", level=1)
    add_bullet(doc, "Kết hợp xếp nhanh + sửa khéo: ", "Dùng Regret-2 xếp nhanh phương án nền đảm bảo đúng ưu tiên trước, rồi dùng Pair-ALNS (hoặc Tabu Search / GA) tinh chỉnh riêng các đơn Thường trong 0,15 giây — vừa nhanh vừa không làm trễ đơn Khẩn.")
    add_bullet(doc, "Kết hợp lập kế hoạch + kiểm tra pin thực tế: ", "Tầng dưới phát hiện kẹt đường và tính lại pin chính xác; nếu thiếu pin thì báo ngược lên Tầng trên để đổi UAV ngay.")
    add_bullet(doc, "Hướng mở rộng kết hợp AI: ", "Vẫn giữ thuật toán chia đơn ở trên, chỉ thử dùng AI đồ thị (Graph-MAPPO) ở khâu tránh nhau từng giây kèm lớp chặn an toàn bắt buộc. Hiện bản AI còn chờ lâu hơn quy tắc (+31%) nên chưa đưa vào chạy chính.")

    # 5. Long-range corridors
    add_heading(doc, "5. Tối ưu đường bay, đặc biệt là các tuyến xa", level=1)
    add_para(
        doc,
        f"Trong 253 cặp bãi tại Campus (quãng đường phổ biến khoảng {median_dist:.1f} m), có tới "
        f"{gt_20pct}/253 cặp ({100.0 * gt_20pct / len(all_pairs):.1f}%) tốn hơn 20% cục pin 30 Wh cho một vòng "
        f"đi–về khi chở đủ 3 kg. Dưới đây là 6 tuyến xa nhất:",
    )
    lr_rows = [
        [f"{a.replace('P-', '')} ↔ {b.replace('P-', '')}", f"{d:.1f}", t, f"{e0:.2f}", f"{e15:.2f}", f"**{e30:.2f}**", f"{rat:.2f}×"]
        for d, a, b, t, e0, e15, e30, rat in top_pairs
    ]
    add_styled_table(
        doc,
        ["Cặp bãi xa nhất", "Khoảng cách (m)", "Thời gian (s)", "Pin 0 kg (Wh)", "Pin 1,5 kg (Wh)", "Pin 3 kg (Wh)", "Tăng khi đầy tải"],
        lr_rows,
        col_widths_cm=[4.2, 2.3, 2.0, 2.0, 2.2, 2.0, 2.2],
        font_size=8.0,
        center_cols=(1, 2, 3, 4, 5, 6),
    )
    doc.add_picture(str(FIG_RANGE), width=Cm(16.4))
    add_para(
        doc,
        "Hình 4. Cùng một quãng đường xa nhất (746 m), khi chở đầy 3 kg năng lượng tiêu tốn tăng hơn gấp đôi (4,97 Wh so với 2,43 Wh lúc bay rỗng).",
        italic=True, color=MUTED, size=8.1, space_after=5,
    )
    add_bullet(doc, "Bay tách tầng đi – về: ", "Dùng 3 độ cao 35 / 65 / 105 m để hạn chế đối đầu trực diện.")
    add_bullet(doc, "Chọn đường ít tốn pin thay vì chỉ chọn đường ngắn: ", "Hạn chế lên xuống độ cao thừa vì bay lên tốn sức gấp 3 lần bay xuống.")
    add_bullet(doc, "Chủ động ghé trạm đổi pin dọc đường: ", "Cho phép chèn sẵn trạm đổi pin vào lộ trình dài thay vì đợi hạ cánh rồi mới kiểm tra pin.")

    # 6. Export & incidents
    add_heading(doc, "6. Xuất báo cáo sau chuyến bay & xử lý sự cố", level=1)
    add_bullet(doc, "Xuất dữ liệu đầy đủ: ", "Sau mỗi ca, hệ thống tự lưu nhật ký bay 7 cột chuẩn (mã ca, mã UAV, giây, tọa độ x/y/z, trạng thái), biên nhận giao hàng và cho tải file JSON tổng hợp (pin, đổi pin, khoảng cách nhỏ nhất, số lần đổi tuyến).")
    add_bullet(doc, "Đóng đường bay đột xuất: ", "UAV tự bay vòng qua cạnh còn mở (ca 12 đơn tự đổi tuyến 4 lần mà không bay vào đoạn đóng); nếu bãi bị khóa lối duy nhất thì tạm dừng an toàn chờ mở lại.")
    add_bullet(doc, "Hỏng hóc, pin yếu hoặc khởi động lại: ", "Tự loại UAV lỗi và giao đơn cho UAV khác; khi bật lại hệ thống luôn ở trạng thái tạm dừng an toàn (không tự bay tiếp) và tự trả các đơn bị treo về hàng chờ.")
    add_bullet(doc, "Chặn dữ liệu nhập lỗi: ", "Khi nhập file Excel, hệ thống kiểm tra và báo lỗi từng dòng trước khi cho chạy (từ chối sạch file sai hoặc vượt quá 50 đơn).")

    # 7. Limits & References
    add_heading(doc, "7. Giới hạn hiện tại & Tài liệu tham khảo", level=1)
    add_para(
        doc,
        "Mọi số liệu đều chạy trong môi trường mô phỏng (chưa tính gió, chưa tính chai pin theo thời gian, "
        "thời gian đổi pin cố định 10 giây, chưa bay UAV thật). Ở bước hoàn thiện bản báo cáo chính thức, "
        "nhóm sẽ chạy thêm nhiều bộ đơn ngẫu nhiên (10–30 bộ), tích hợp bản Corridor-ALNS vào vòng bay khép kín "
        "cho đội 16 UAV, và tối ưu đồng thời vị trí đặt trạm đổi pin theo hướng Chen et al. (2025).",
    )
    refs = [
        "[1] V. Pillac, M. Gendreau, C. Guéret, and A. L. Medaglia, “A review of dynamic vehicle routing problems,” European Journal of Operational Research, vol. 225, no. 1, pp. 1–11, 2013.",
        "[2] S. Ropke and D. Pisinger, “An adaptive large neighborhood search heuristic for the pickup and delivery problem with time windows,” Transportation Science, vol. 40, no. 4, pp. 455–472, 2006.",
        "[3] F. Glover, “Tabu Search — Part I & II,” ORSA Journal on Computing, vol. 1, pp. 190–206, 1989; vol. 2, pp. 4–32, 1990.",
        "[4] D. E. Goldberg, Genetic Algorithms in Search, Optimization, and Machine Learning. Addison-Wesley, 1989.",
        "[5] T. Mulumba, W. Najy, and A. Diabat, “The drone-assisted pickup and delivery problem: An adaptive large neighborhood search metaheuristic,” Computers & Operations Research, vol. 161, 2024.",
        "[6] X. Meng et al., “The multi-visit drone-assisted pickup and delivery problem with time windows,” European Journal of Operational Research, 2024.",
        "[7] Y. Chen, H. Zheng, and S. Zhang, “Solving a Multi-Depot Battery Swapping Cabinet Location-Routing Problem with Time Windows via a Heuristic-Enhanced Branch-and-Price Algorithm,” Mathematics, vol. 13, no. 20, art. 3243, 2025, doi: 10.3390/math13203243.",
        "[8] Y. Yao, L. Ding, and Y. Zhao, “Stochastic Corridor Time Network Capacity Planning for Low Altitude Airspace Systems,” arXiv:2608.11477, 2026.",
    ]
    for ref in refs:
        add_para(doc, ref, size=8.2, color=MUTED, space_after=2)

    doc.save(DOCX_PATH)
    print(f"Saved clean Word report to {DOCX_PATH} ({DOCX_PATH.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
