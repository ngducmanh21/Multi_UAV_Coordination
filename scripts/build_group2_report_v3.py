"""Build the comprehensive, plain-Vietnamese A4 Word report:
docs/project/PRELIMINARY_REPORT_GROUP2_v3.docx
"""

import json
import math
import platform
import re
import sys
from pathlib import Path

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
DOCX_PATH = ROOT / "docs" / "project" / "PRELIMINARY_REPORT_GROUP2_v3.docx"
JSON_G2 = ROOT / "docs" / "project" / "benchmark_group2_results.json"
JSON_SCI = ROOT / "docs" / "project" / "benchmark_scientific_results.json"
JSON_SCALE = ROOT / "docs" / "project" / "benchmark_scale_results.json"

NAVY = "#132E49"
TEAL = "#0E6F73"
SLATE = "#334155"
MUTED = "#64748B"
BG_SOFT = "#F4F8FB"
BG_TEAL = "#E6F4F5"
BG_AMBER = "#FEF3C7"
AMBER = "#B45309"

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
    "pair_alns": "**★ Pair-ALNS (Của nhóm)***",
    "tabu_search": "Tabu Search",
    "ga": "Di truyền (GA)",
    "current_pair_alns": "Pair-ALNS (chưa tăng tốc)",
    "scalable_corridor_alns": "**★ Pair-ALNS nâng cấp***",
}
SWAP_LABELS = {
    "hub_charge_only": "Chỉ sạc tại trạm chính (Hub)",
    "swap_trigger_0.50": "Đổi pin khi pin ≤ 50%",
    "swap_trigger_0.65": "Đổi pin khi pin ≤ 65%",
    "swap_trigger_0.80": "Đổi pin khi pin ≤ 80%",
}


def _rgb(h):
    h = h.lstrip("#")
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _shade(cell, fill_hex):
    cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex.lstrip("#")}"/>'))


def _margins(cell, top=70, bottom=70, left=85, right=85):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        n = OxmlElement(f"w:{side}")
        n.set(qn("w:w"), str(val))
        n.set(qn("w:type"), "dxa")
        tcMar.append(n)
    tcPr.append(tcMar)


def _borders(table, color="CBD5E1", sz="4"):
    table._tbl.tblPr.append(
        parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
            f"</w:tblBorders>"
        )
    )


def _rich(paragraph, text, size=8.2, color=SLATE):
    for part in re.split(r"(\*\*.*?\*\*)", str(text)):
        if not part:
            continue
        is_bold = part.startswith("**") and part.endswith("**") and len(part) > 4
        r = paragraph.add_run(part[2:-2] if is_bold else part)
        r.font.name = "Segoe UI"
        r.bold = is_bold
        r.font.size = Pt(size)
        r.font.color.rgb = _rgb(NAVY if is_bold else color)


def h1(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Segoe UI"; r.bold = True; r.font.size = Pt(13.8); r.font.color.rgb = _rgb(NAVY)
    p._p.get_or_add_pPr().append(
        parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="10" w:space="3" w:color="{TEAL.lstrip("#")}"/></w:pBdr>')
    )
    return p


def h2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(3.5)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Segoe UI"; r.bold = True; r.font.size = Pt(11.0); r.font.color.rgb = _rgb(TEAL)
    return p


def h3(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Segoe UI"; r.bold = True; r.font.size = Pt(10.0); r.font.color.rgb = _rgb(NAVY)
    return p


def para(doc, text, bold_prefix=None, after=4.5, italic=False, color=SLATE, size=9.5):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = 1.2
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.font.name = "Segoe UI"; rb.bold = True; rb.font.size = Pt(size); rb.font.color.rgb = _rgb(NAVY)
    _rich(p, text, size=size, color=color)
    if italic:
        for run in p.runs:
            run.italic = True
    return p


def bullet(doc, bold_prefix, text, size=9.4):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(2.8)
    p.paragraph_format.line_spacing = 1.18
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.font.name = "Segoe UI"; rb.bold = True; rb.font.size = Pt(size); rb.font.color.rgb = _rgb(NAVY)
    _rich(p, text, size=size, color=SLATE)
    return p


def callout(doc, title, text, bg=BG_TEAL, border_hex=TEAL):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    c = tbl.cell(0, 0)
    c.width = Cm(16.9)
    _shade(c, bg)
    _margins(c, top=105, bottom=105, left=155, right=155)
    c._tc.get_or_add_tcPr().append(
        parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            f'<w:left w:val="single" w:sz="20" w:space="0" w:color="{border_hex.lstrip("#")}"/>'
            f'<w:top w:val="none"/><w:right w:val="none"/><w:bottom w:val="none"/>'
            f"</w:tcBorders>"
        )
    )
    p = c.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.18
    rt = p.add_run(title + " ")
    rt.font.name = "Segoe UI"; rt.bold = True; rt.font.size = Pt(9.3); rt.font.color.rgb = _rgb(NAVY)
    _rich(p, text, size=9.2, color=SLATE)
    doc.add_paragraph().paragraph_format.space_after = Pt(3)


def table(doc, headers, rows, widths=None, size=8.0, center=(), highlight_substr=("★",)):
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    _borders(tbl)
    for i, h in enumerate(headers):
        c = tbl.rows[0].cells[i]
        _shade(c, NAVY)
        _margins(c, top=70, bottom=70, left=60, right=60)
        c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i in center else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(h)
        r.font.name = "Segoe UI"; r.bold = True; r.font.size = Pt(size); r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    for r_idx, row_data in enumerate(rows):
        row_text = " ".join(str(x) for x in row_data)
        is_ours = any(tok in row_text for tok in highlight_substr)
        bg = BG_TEAL if is_ours else (BG_SOFT if r_idx % 2 == 1 else "FFFFFF")
        for c_idx, val in enumerate(row_data):
            c = tbl.rows[r_idx + 1].cells[c_idx]
            _shade(c, bg)
            _margins(c, top=55, bottom=55, left=60, right=60)
            c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = c.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_idx in center else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.13
            _rich(p, str(val), size=size)
    if widths:
        for row in tbl.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)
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
        sec.top_margin = Cm(1.7)
        sec.bottom_margin = Cm(1.7)
        sec.left_margin = Cm(2.05)
        sec.right_margin = Cm(2.05)
    doc.styles["Normal"].font.name = "Segoe UI"
    doc.styles["Normal"].font.size = Pt(9.5)

    # Banner
    banner = doc.add_table(rows=1, cols=1)
    banner.alignment = WD_TABLE_ALIGNMENT.CENTER
    bc = banner.cell(0, 0)
    bc.width = Cm(16.9)
    _shade(bc, NAVY)
    _margins(bc, top=220, bottom=220, left=240, right=240)
    p = bc.paragraphs[0]; p.paragraph_format.space_after = Pt(4)
    r = p.add_run("BÁO CÁO NGHIÊN CỨU CHI TIẾT · NHÓM 2 (PHIÊN BẢN 3)")
    r.font.name = "Segoe UI"; r.bold = True; r.font.size = Pt(10.0); r.font.color.rgb = _rgb("#5EEAD4")
    p2 = bc.add_paragraph(); p2.paragraph_format.space_after = Pt(6)
    r2 = p2.add_run("Nghiên cứu, Thiết kế & So sánh Thuật toán Điều phối Nhiều UAV tại Campus UTC")
    r2.font.name = "Segoe UI"; r2.bold = True; r2.font.size = Pt(17.2); r2.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    p3 = bc.add_paragraph(); p3.paragraph_format.space_after = Pt(0)
    r3 = p3.add_run(f"Dự án Multi UAV Coordination  ·  Ngày 2026-12-31  ·  Môi trường: Python 3.12.10, {platform.system()} {platform.release()}")
    r3.font.name = "Segoe UI"; r3.font.size = Pt(8.6); r3.font.color.rgb = _rgb("#CBD5E1")
    doc.add_paragraph().paragraph_format.space_after = Pt(4)

    callout(
        doc,
        "Tóm tắt điều hành:",
        "Báo cáo này giải thích cặn kẽ toàn bộ hệ thống điều phối nhiều UAV bằng tiếng Việt dễ hiểu, kèm ví dụ tính toán "
        "cụ thể và bảng thông số thực tế. Nhóm đã cài đặt và so sánh công bằng **5 thuật toán**: **★ Pair-ALNS (Của nhóm)*** "
        "(gồm chế độ tiêu chuẩn cho 4 UAV và chế độ tăng tốc cho 8–16+ UAV) đối chứng với 4 thuật toán khác "
        "(Tham lam, Regret-2, Tabu Search, Di truyền GA) trên cùng mô hình pin 3D, với **67 lượt chạy mô phỏng thật**, "
        "**duyệt chính xác 936 phương án** và thử nghiệm mở rộng từ **4 → 8 → 16 UAV**. "
        "Tất cả đều giữ **0 lần vi phạm khoảng cách an toàn ≥ 6 m**.",
    )

    # Compact TOC box
    h2(doc, "Cấu trúc báo cáo")
    table(
        doc,
        ["Mục", "Nội dung chính", "Điểm nổi bật cần đọc"],
        [
            ["Mục 1", "Bài toán, thông số Campus & mô hình pin", "Hiểu rõ luật chơi, kích thước bản đồ và công thức tính pin"],
            ["Mục 2", "Bốn yếu tố ảnh hưởng đến hiệu quả bay", "Ví dụ số thật: chở nặng 3 kg tốn pin gấp đôi bay rỗng"],
            ["Mục 3", "Giải thích chi tiết từng thuật toán (5 thuật toán)", "Ví von đời thường, từng bước chạy, ví dụ minh họa & tham số thật"],
            ["Mục 4", "Toàn bộ kết quả chạy thử & bảng chấm điểm chọn lọc", "Giải nghĩa từng cột số, 25 lượt so sánh, 5 seed, đổi pin, 4→8→16 UAV"],
            ["Mục 5", "Tổng quan nghiên cứu Trung Quốc & quốc tế", "Đối chiếu 8 tài liệu thật, ghi rõ phần nào có/chưa có số % công bố"],
            ["Mục 6", "Tối ưu đường bay cho các tuyến xa", "6 cặp bãi xa nhất (tới 746 m) và 3 giải pháp giảm tốn pin"],
            ["Mục 7", "Xuất dữ liệu sau chuyến & xử lý 6 loại sự cố", "Quy trình khôi phục an toàn khi đóng đường, pin yếu, lỗi Excel"],
            ["Mục 8", "Giới hạn hiện tại & lộ trình hoàn thiện 3 giai đoạn", "Những gì cần làm tiếp để lên báo cáo chính thức / bay thật"],
        ],
        widths=[1.6, 7.6, 7.7],
        size=8.0,
    )

    # SECTION 1
    h1(doc, "1. Bài toán điều phối & thông số hệ thống tại Campus UTC")
    para(
        doc,
        "Hãy hình dung khuôn viên Trường Đại học Giao thông Vận tải (Campus UTC) có **một trạm trung tâm (P-HUB)** và "
        "**22 bãi lấy/giao hàng** đặt trên mặt đất hoặc mái nhà. Các đơn hàng (thuốc y tế, tài liệu, bưu kiện...) "
        "xuất hiện liên tục với **mức ưu tiên** và **hạn giao** khác nhau. Nhiệm vụ của hệ thống là quyết định trong mỗi "
        "**10 giây mô phỏng**: chiếc UAV nào sẽ đi lấy đơn nào, ghé các bãi theo thứ tự nào, bay ở độ cao nào và "
        "khi nào cần đổi pin để giao đúng giờ, ít tốn điện và tuyệt đối không va chạm.",
    )
    h2(doc, "1.1. Bảng thông số kỹ thuật chuẩn đang dùng trong mô phỏng")
    table(
        doc,
        ["Thông số", "Giá trị", "Ý nghĩa dễ hiểu"],
        [
            ["Bản đồ không phận (CAMPUS_CORE)", "2.045 nút · 3.991 đoạn bay", "Mạng lưới hành lang bay đã kiểm tra không xuyên vào tòa nhà"],
            ["3 tầng độ cao bay", "35 m · 65 m · 105 m", "Phân tầng để UAV đi ngược chiều tránh đối đầu trực diện"],
            ["Số lượng UAV mặc định", "4 UAV (đã thử 8 và 16 UAV)", "Đặt tại 4 ô sạc riêng (H1–H4) cạnh trạm chính P-HUB"],
            ["Tải trọng & kích thước khay", "Tối đa 3,0 kg · 40×30×25 cm", "Đơn vượt tải hoặc quá khổ sẽ bị chặn ngay từ khâu nhập"],
            ["Tốc độ bay ngang", "1,8 – 3,0 m/s", "Mặc định 3,0 m/s; tự giảm xuống 2,4 hoặc 1,8 m/s để né nhau"],
            ["Dung lượng pin & dự phòng", "30 Wh · dự phòng 15% (4,5 Wh)", "Mọi chuyến bay bắt buộc còn dư ít nhất 4,5 Wh khi về trạm"],
            ["Mạng lưới trạm đổi pin", "11 trạm (tổng 42 cục pin)", "P-HUB (8 pin) + 10 bãi lớn (3–4 pin/bãi), đổi nhanh mất **10 giây**"],
            ["Tốc độ sạc", "Hub: 0,05 Wh/s · Khay trạm: 0,08 Wh/s", "Sạc thường rất chậm (mất nhiều phút); đổi pin chỉ mất 10 giây"],
            ["Khoảng cách an toàn tối thiểu", "≥ 6,0 m (kiểm tra liên tục)", "Không cho phép 2 UAV bay gần nhau hơn 6 m ở bất kỳ giây nào"],
            ["Thời gian phục vụ mỗi bãi", "2 giây", "Dừng lơ lửng nhận hoặc trả kiện; mỗi bãi chỉ 1 UAV vào 1 lúc"],
        ],
        widths=[5.0, 4.4, 7.5],
        size=8.0,
    )

    h2(doc, "1.2. Công thức tính điện năng & giải nghĩa từng ký hiệu")
    para(
        doc,
        "Khác với mô hình cũ (chỉ tính pin theo quãng đường phẳng), hệ thống hiện tại tính công suất tiêu thụ **theo cả "
        "khối lượng hàng đang chở lẫn việc bay lên/xuống**:",
    )
    callout(
        doc,
        "Công thức công suất (Watt):",
        "P = 2,4 × (m_UAV + m_hàng)^1,5  +  0,2 × v_ngang²  +  P_lên_xuống",
        bg=BG_SOFT, border_hex=NAVY,
    )
    table(
        doc,
        ["Ký hiệu", "Giá trị / đơn vị", "Giải thích dễ hiểu"],
        [
            ["m_UAV", "4,0 kg", "Khối lượng bản thân chiếc UAV khi không chở hàng"],
            ["m_hàng", "0 – 3,0 kg", "Tổng khối lượng hàng đang nằm trên UAV (tăng khi lấy, giảm khi trả)"],
            ["v_ngang", "0 – 3,0 m/s", "Tốc độ bay tới phía trước; càng bay nhanh càng tốn điện do cản gió"],
            ["P_lên_xuống", "Leo: 18 · Hạ: 6 (W·s/kg·m)", "Bay lên cao tốn sức **gấp 3 lần** hạ xuống cùng một độ cao"],
            ["Lũy thừa 1,5", "Phi tuyến", "Chở nặng thêm 1 kg ở mức 2→3 kg tốn điện nhiều hơn ở mức 0→1 kg"],
        ],
        widths=[3.0, 4.2, 9.7],
        size=8.0,
    )

    # SECTION 2
    h1(doc, "2. Bốn yếu tố chính ảnh hưởng đến hiệu quả vận hành")
    table(
        doc,
        ["Yếu tố", "Tác động trực tiếp", "Ví dụ số thật từ hệ thống"],
        [
            ["**1. Pin & khối lượng**", "Chở nặng và leo cao ngốn pin cực nhanh. Trả hàng nặng sớm giúp nhẹ máy cho phần còn lại của chuyến.", "Trên tuyến xa nhất (P-TECH ↔ P-ENERGY, 746 m): bay rỗng hết **2,43 Wh**, nhưng chở đủ 3 kg hết **4,97 Wh** (gấp **2,04 lần**)."],
            ["**2. Loại đơn & ưu tiên**", "Có 3 mức: **Khẩn cấp** (trọng số 20), **Quan trọng** (trọng số 6), **Thường** (trọng số 1). Đơn khẩn phải được giao trước.", "Ca chèn khẩn giữa chuyến: nếu không giữ ưu tiên, đơn thuốc bị chậm tới **390–578 s**; thuật toán mới kéo xuống còn **186–205 s**."],
            ["**3. Hạn giao & thời gian chờ**", "Chờ xếp hàng, dừng nhận/trả (2 s), đổi pin (10 s) hoặc bay chậm né nhau làm tăng tổng thời gian ca.", "Bật đổi pin nhanh 10 giây ở ca 50 đơn cắt thời gian sạc tại hub từ **2.194 giây** xuống chỉ còn **23–40 giây**."],
            ["**4. Sự cố đường bay**", "Đóng 1 đoạn đường buộc UAV bay vòng xa hơn, có thể không đủ pin dự phòng nếu không có trạm đổi pin gần.", "Ca 12 đơn khi đóng cạnh 129↔130: hệ thống tự bẻ tuyến vòng cho 4 nhiệm vụ mà không bay vào đoạn đóng."],
        ],
        widths=[3.4, 6.2, 7.3],
        size=8.0,
    )

    # SECTION 3 - DEEP PLAIN-VIETNAMESE ALGORITHM EXPLANATIONS
    h1(doc, "3. Giải thích chi tiết cách hoạt động của 5 thuật toán")
    callout(
        doc,
        "Quy ước đánh dấu thuật toán của đề tài:",
        "Nhóm chỉ đề xuất **1 thuật toán duy nhất**: **★ Pair-ALNS (Của nhóm)*** — được **tô nền xanh ngọc, in đậm và gắn dấu ★ ...***. "
        "Khi đội bay đông (8–16+ UAV), chính thuật toán này bật thêm **chế độ tăng tốc** (lọc 4 UAV gần nhất + bảng tra giữ đường 10 s). "
        "4 thuật toán còn lại (Tham lam, Regret-2, Tabu Search, Di truyền GA) là **thuật toán đối chứng** để so sánh khách quan.",
    )
    para(
        doc,
        "Điểm chung của hệ thống là chia làm **hai tầng rõ ràng**: **Tầng trên** quyết định *“UAV nào nhận đơn nào và đi "
        "theo thứ tự nào”*, còn **Tầng dưới** kiểm tra *“bay như vậy có va chạm nhau hoặc hết pin giữa đường không”*. "
        "Phần dưới giải thích cặn kẽ từng thuật toán (từ đơn giản đến nâng cao) để ai đọc cũng hình dung được.",
    )

    # 3.1 Greedy
    h3(doc, "3.1. Thuật toán 1: Tham lam (Greedy) — Bản so sánh cơ bản")
    para(doc, "Giống một người điều phối làm nhanh tay: có đơn nào tới thì giao ngay cho chiếc UAV rảnh gần nhất rồi thôi, không nhìn xa và không quay lại sắp xếp lại.", bold_prefix="Ví von dễ hiểu: ")
    bullet(doc, "Bước 1: ", "Xếp danh sách đơn đang chờ theo thứ tự ưu tiên hoặc hạn giao.")
    bullet(doc, "Bước 2: ", "Tìm những chiếc UAV đang rảnh (không hỏng, không đang đổi pin, chưa đầy tải).")
    bullet(doc, "Bước 3: ", "Giao ngay đơn đó cho UAV hợp lệ có chi phí đường bay thấp nhất, rồi gửi đi bay luôn.")
    bullet(doc, "Điểm mạnh / yếu: ", "Tính siêu nhanh (54–495 ms). Nhưng rất thiển cận: không chèn thêm đơn khác bãi dọc đường và không đổi lại kế hoạch khi có đơn Khẩn mới đến → gây **đảo ưu tiên rất nhiều** (22–46 lần ở ca 30–50 đơn).")

    # 3.2 Regret-2
    h3(doc, "3.2. Thuật toán 2: Regret-2 (Chèn theo mức độ “tiếc nuối”)")
    para(doc, "Nếu chỉ giao đơn nào “rẻ nhất” trước, ta dễ lấy mất chiếc UAV tốt duy nhất của một đơn “khó”. Regret-2 hỏi ngược lại: “Nếu đơn này không được giao cho UAV tốt nhất của nó thì sẽ bị thiệt thêm bao nhiêu?”. Đơn nào **thiệt nhiều nhất** thì được ưu tiên xếp trước.", bold_prefix="Ví von dễ hiểu: ")
    bullet(doc, "Bước 1: ", "Luôn khóa các đoạn đường UAV đang bay dở để không gây giật/quay đầu đột ngột giữa không trung.")
    bullet(doc, "Bước 2: ", "Duyệt nghiêm ngặt theo 3 tầng: **Khẩn cấp → Quan trọng → Thường**. Chưa xử lý xong đơn Khẩn khả thi thì không cho đơn Thường chiếm mất UAV rảnh.")
    bullet(doc, "Bước 3: ", "Với mỗi đơn chờ, thử mọi vị trí chèn hợp lệ (luôn đảm bảo *điểm lấy trước điểm trả*, đủ tải ≤ 3 kg, đủ pin dự phòng 15%) trên từng UAV. Tìm 2 phương án tốt nhất: **c1** (tốt nhất) và **c2** (tốt nhì).")
    bullet(doc, "Bước 4: ", "Tính điểm tiếc nuối = **(c2 − c1) + thưởng nếu sắp trễ hạn**. Chọn đơn có điểm cao nhất để chèn trước, rồi lặp lại cho đến khi hết đơn hoặc hết 0,25 giây.")
    para(doc, "Giả sử đơn thuốc A đi bằng UAV-01 hết 100 điểm, đi bằng UAV-02 hết 220 điểm (tiếc nuối = **120**). Đơn thường B đi UAV-01 hết 90, đi UAV-02 hết 100 (tiếc nuối = **10**). Regret-2 sẽ **chèn A vào UAV-01 trước** vì để lỡ sẽ thiệt tới 120 điểm!", bold_prefix="Ví dụ minh họa: ", size=8.9, color=MUTED)
    bullet(doc, "Điểm mạnh / yếu: ", "Giữ thứ tự ưu tiên cực sạch (**0 lần đảo trên 4/5 ca**). Nhược điểm: đã xếp xong là không quay lại chỉnh sửa nên vẫn còn có thể tối ưu thêm.")

    # 3.3 Pair-ALNS
    h3(doc, "3.3. ★ Thuật toán 3: Pair-ALNS* (Của đề tài mình — Mặc định)")
    para(doc, "Giống một người xếp hàng thông minh: sau khi Regret-2 xếp tạm xong, nó thử **rút ra 1–3 cặp đơn Thường** rồi xếp lại theo cách khác xem có gọn hơn, ít tốn pin hơn không. Mẹo nào hay giúp tiết kiệm thì nó sẽ tự “tăng điểm ưu tiên” để dùng mẹo đó nhiều hơn.", bold_prefix="Ví von dễ hiểu: ")
    bullet(doc, "Bước 1 (Khởi tạo): ", "Lấy kế hoạch ban đầu từ **Regret-2**. Tuyệt đối **không chạm vào** đơn Khẩn, đơn Quan trọng hay đoạn UAV đang bay dở.")
    bullet(doc, "Bước 2 (Rút đơn — 3 mẹo): ", "Chọn 1 trong 3 cách để gỡ 1–3 cặp (lấy, trả) mức Thường: (a) **Rút ngẫu nhiên** để thử hướng mới; (b) **Rút cặp xấu nhất** (quãng đường quá dài hoặc sát hạn giao); (c) **Rút nhóm gần nhau** (các đơn có điểm lấy và điểm trả nằm cạnh nhau để dễ ghép gọn lại).")
    bullet(doc, "Bước 3 (Xếp lại): ", "Dùng chính **Regret-2** để chèn lại các cặp vừa rút vào vị trí tốt nhất.")
    bullet(doc, "Bước 4 (Quyết định giữ hay bỏ): ", "Nếu tổng điểm tốt hơn thì nhận ngay. Nếu hơi kém hơn một chút, vẫn có thể chấp nhận theo xác suất nhỏ (cơ chế *làm nguội* giảm nhiệt độ từ 50 xuống 1) để tránh bị kẹt ở phương án “tạm ổn nhưng chưa hay nhất”.")
    bullet(doc, "Bước 5 (Tự học trọng số): ", "Cộng điểm thưởng cho mẹo vừa tạo được kỷ lục mới, lặp lại tối đa **12 vòng trong 0,15 giây**.")
    bullet(doc, "Điểm mạnh / yếu: ", "Cân bằng nhất mọi mặt: ít tốn pin nhất ở ca 50 đơn (**2,66 Wh/đơn**), đứng đầu cả tổng thời gian lẫn tốc độ giao đơn khẩn ở thử nghiệm 5 bộ đơn ngẫu nhiên.")

    # 3.4 Tabu Search
    h3(doc, "3.4. Thuật toán 4: Tabu Search (Tìm kiếm có “sổ ghi nhớ” — Mới viết thêm)")
    para(doc, "Khi bạn tìm đường trong mê cung và đánh dấu những ngã rẽ vừa đi qua để không quay lại lòng vòng — Tabu Search làm đúng như vậy khi hoán đổi đơn giữa các UAV.", bold_prefix="Ví von dễ hiểu: ")
    bullet(doc, "Bước 1 (Khởi tạo): ", "Bắt đầu từ nghiệm **Regret-2**.")
    bullet(doc, "Bước 2 (Thử nước đi lân cận): ", "Mỗi vòng thử 2 thao tác trên các cặp đơn Thường chưa khóa: (a) **Chuyển nhà** (lấy mẫu tối đa 5 đơn, chuyển sang UAV khác hoặc đổi vị trí ngay trên UAV cũ); (b) **Đổi chéo** (lấy mẫu 4 cặp đơn thuộc 2 UAV khác nhau và đổi chủ cho nhau).")
    bullet(doc, "Bước 3 (Danh sách cấm — Tabu): ", "Ghi bước vừa đi vào sổ cấm trong **5 vòng** tiếp theo để không đi đi lại lại cùng 1 cặp.")
    bullet(doc, "Bước 4 (Phá lệ nếu xuất sắc): ", "Nếu một bước đang nằm trong sổ cấm nhưng lại phá kỷ lục tốt nhất từ đầu đến giờ, thuật toán **cho phép phá lệ** nhận luôn. Chạy tối đa **16 vòng trong 0,15 giây**.")
    bullet(doc, "Điểm mạnh / yếu: ", "Rất sắc bén ở ca có đơn khẩn chèn giữa chuyến (**779 giây**, nhanh hơn Tham lam **25,2%**). Ở ca 50 đơn do lấy mẫu lân cận nhỏ trong 0,15 s nên hơi kém Pair-ALNS và GA.")

    # 3.5 GA
    h3(doc, "3.5. Thuật toán 5: Di truyền — GA (Chọn lọc & lai ghép — Mới viết thêm)")
    para(doc, "Thay vì chỉ sửa 1 phương án, GA nuôi cùng lúc **10 phương án khác nhau** rồi cho chúng “lai tạo” qua 8 thế hệ để kết hợp điểm mạnh của phương án này với điểm mạnh của phương án kia.", bold_prefix="Ví von dễ hiểu: ")
    bullet(doc, "Bước 1 (Tạo quần thể 10 phương án): ", "Phương án số 0 lấy từ **Regret-2**. 9 phương án còn lại tạo bằng cách gỡ ngẫu nhiên 35–75% đơn Thường rồi xếp lại có trộn thứ tự để tạo sự đa dạng.")
    bullet(doc, "Bước 2 (Chọn lọc giải đấu): ", "Lấy ngẫu nhiên 2 phương án đấu với nhau, bên nào điểm thấp (tốt) hơn thì thắng làm “cha”, làm lại để chọn “mẹ”.")
    bullet(doc, "Bước 3 (Lai ghép giữ nguyên cặp): ", "Giữ nguyên **50% đơn Thường** (kèm đúng vị trí) từ *cha*; nửa còn lại chèn vào với sự ưu tiên đặt lên đúng chiếc UAV mà *mẹ* đang dùng.")
    bullet(doc, "Bước 4 (Đột biến & giữ quán quân): ", "Với xác suất **35%**, gỡ 1–2 đơn và chèn lại ngẫu nhiên để tạo ý tưởng mới. Luôn giữ lại **1 phương án tốt nhất** không bị mất sang thế hệ sau (tối đa **8 thế hệ trong 0,15 giây**).")
    bullet(doc, "Điểm mạnh / yếu: ", "Đa dạng hóa tốt nhất → **xong cả ca 50 đơn nhanh nhất (1.504 giây, nhanh hơn Tham lam 19,2%)** và giao đơn khẩn động nhanh nhất (**186 giây**). Nhược điểm: tốn sức đánh giá 10 phương án mỗi thế hệ nên dễ bị cắt sớm khi nghẽn 1 bãi như ca 30 đơn dồn A1.")

    # Upgrade mode inside our single algorithm
    bullet(doc, "Chế độ nâng cấp khi mở rộng 8, 16+ UAV (tích hợp trong cùng ★ Pair-ALNS*): ", "Không phải thuật toán khác mà là **3 bước tăng tốc** bật lên khi đội bay đông: (1) **lọc nhanh 4 UAV gần và còn nhiều pin nhất** cho mỗi đơn thay vì xét cả 16 chiếc; (2) **bảng tra giữ đường theo từng ô 10 giây** (kiểm tra va chạm chỉ mất 5–12 ms thay vì so từng cặp UAV); và (3) **ưu tiên nhẹ bãi có sẵn pin đầy** khi UAV dưới 75% pin.")

    # 3.6 Parameter comparison table
    h2(doc, "3.6. Bảng tham số thực tế đang dùng trong mã nguồn")
    table(
        doc,
        ["Thuật toán", "Tệp mã nguồn", "Tham số chính", "Thời gian cho phép"],
        [
            ["Tham lam (Greedy)", "hub_workflow.py", "Không có vòng cải tiến, không ghép khác bãi", "Tức thời"],
            ["Regret-2", "core/online/pdptw.py", "k = 2, cửa sổ ≤ 16 đơn, tối đa 3 đơn/UAV", "≤ 0,25 s"],
            ["**★ Pair-ALNS (Của nhóm)***", "pdptw.py / scalable_pdptw.py", "12 vòng, 3 mẹo rút (1–3 cặp), T: 50 → 1; bản nâng cấp thêm Top-4 UAV & ô giờ 10 s", "≤ 0,15 s"],
            ["Tabu Search", "core/online/metaheuristics.py", "16 vòng, sổ cấm 5 vòng, 5 relocate + 4 swap", "≤ 0,15 s"],
            ["Di truyền (GA)", "core/online/metaheuristics.py", "10 phương án, 8 thế hệ, đột biến 35%, giữ top 1", "≤ 0,15 s"],
        ],
        widths=[3.4, 4.6, 6.4, 2.5],
        size=7.9,
        center=(3,),
    )

    h3(doc, "3.7. Tầng dưới dùng chung (Người gác cổng an toàn)")
    para(
        doc,
        "Mọi kế hoạch do Tầng trên đề xuất đều phải đi qua **3 lớp bảo vệ** trước khi UAV được phép cất cánh: "
        "(1) **Giữ chỗ ưu tiên** (UAV đang bay, chở hàng Khẩn, nhiệm vụ dài, sát hạn hoặc pin yếu được ưu tiên lấy đường trước); "
        "(2) **Gỡ xung đột 3 nấc** (giảm tốc từ 3,0 → 2,4 → 1,8 m/s; nếu vẫn kẹt thì đi nhánh vòng; nếu vẫn kẹt thì hoãn cất cánh 30/60/90 giây); "
        "(3) **Phản hồi pin** (tính lại năng lượng thực sau khi bay chậm/chờ — nếu dự kiến về dưới 15% pin thì trả đơn đó ngược lên Tầng trên để đổi UAV).",
    )

    # SECTION 4 - RESULTS
    h1(doc, "4. Toàn bộ kết quả chạy thử & so sánh với thuật toán khác")
    para(
        doc,
        "Trong mọi bảng bên dưới, **dòng nền xanh ngọc có dấu ★ ...*** là **thuật toán của đề tài nhóm mình**; "
        "các dòng còn lại là thuật toán khác dùng để đối chứng. "
        "Giải nghĩa nhanh: **Tổng (s)** = thời gian hoàn thành cả ca *(càng nhỏ càng tốt)*; "
        "**TB (s)** = thời gian giao trung bình mỗi đơn; **Khẩn max (s)** = đơn thuốc khẩn giao chậm nhất; "
        "**Bị đảo (K, QT)** = số lần đơn thường lại giao trước đơn Khẩn/Quan trọng *(0 là hoàn hảo)*; "
        "**Wh/đơn** = lượng điện trung bình tốn cho 1 đơn *(càng nhỏ càng tiết kiệm)*.",
        size=9.0,
    )

    h2(doc, "4.1. So sánh 5 thuật toán trên 5 tình huống (25 lượt — cùng mô hình pin 3D)")
    b_rows = []
    for r in g2_rows:
        b_rows.append([
            SCENARIO_LABELS.get(r["scenario"], r["scenario"]),
            METHOD_LABELS.get(r["method"], r["method"]),
            f"{r['delivered']}/{r['total_orders']}",
            r["makespan_s"],
            f"{r['avg_delivery_s']:.1f}",
            r["max_urgent_s"],
            f"({r['inversions_urgent_vs_lower']}, {r['inversions_important_vs_normal']})",
            f"{r['wh_per_order']:.2f}",
            r["battery_swaps"],
            f"{r['dispatch_mean_ms']:.0f}",
        ])
    table(
        doc,
        ["Tình huống thử", "Thuật toán", "Đã giao", "Tổng (s)", "TB (s)", "Khẩn max", "Bị đảo (K,QT)", "Wh/đơn", "Đổi pin", "Tính (ms)"],
        b_rows,
        widths=[3.2, 2.5, 1.3, 1.4, 1.3, 1.6, 1.7, 1.3, 1.3, 1.3],
        size=7.4,
        center=(2, 3, 4, 5, 6, 7, 8, 9),
    )
    doc.add_picture(str(FIG_BENCH), width=Cm(16.6))
    para(doc, "Hình 1. So sánh 5 thuật toán ở ca 50 đơn (tổng thời gian, điện năng mỗi đơn) và ca chèn khẩn giữa chuyến. Tất cả 25 lượt đều 0 lần vi phạm khoảng cách an toàn ≥ 6 m.", italic=True, color=MUTED, size=8.1)

    bullet(doc, "Giải thích ca 5 đơn (4/5 vs 5/5): ", "Tham lam giao được 5/5 nhưng để đơn Khẩn chờ tới **374 giây**. Bốn thuật toán D-PDPTW kéo đơn Khẩn xuống **184 giây (−50,8%)**, chấp nhận để 1 đơn Thường hạn quá ngắn hết hạn trong hàng chờ.")
    bullet(doc, "Giải thích điện năng ca 12 & 30 đơn: ", "Tham lam tốn ít điện hơn một chút (3,25 vs 4,12 và 3,00 vs 3,37 Wh/đơn) vì gom thuần theo quãng đường gần mà mặc kệ thứ tự ưu tiên — để xảy ra tới **22–25 lần đảo ưu tiên** ở ca 30 đơn.")
    bullet(doc, "Ca 50 đơn đầy ca: ", "**GA** hoàn thành nhanh nhất (**1.504 s**, nhanh hơn Tham lam **19,2%**); **Pair-ALNS** tiết kiệm pin nhất (**2,66 Wh/đơn**, 0 lần đảo ưu tiên, tính toán nhanh nhất trong nhóm mới: 1.195 ms).")
    bullet(doc, "Ca chèn khẩn giữa chuyến: ", "**Tabu Search** xong cả ca nhanh nhất (**779 s**, nhanh hơn Tham lam **25,2%**); **GA** giao đơn khẩn nhanh nhất (**186 s**, nhanh hơn Tham lam **67,8%**).")

    h2(doc, "4.2. Kiểm chứng độ tối ưu, hiệu quả đổi pin & chạy lặp 5 bộ đơn")
    bullet(doc, "1) So với đáp án tốt nhất tuyệt đối (4 đơn, 2 UAV): ", "Máy duyệt sạch **936 cách xếp hợp lệ** trong 0,29 giây → điểm tốt nhất là **1.925,18**. Cả 4 thuật toán mới (Regret-2, Pair-ALNS, Tabu Search, GA) đều tìm trúng **đúng 100% đáp án tối ưu (sai lệch 0,0%)**.")
    bullet(doc, "2) Thử nghiệm tắt / bật đổi pin trên ca 50 đơn (Pair-ALNS): ", "Chứng minh mạng 11 trạm đổi pin mang lại lợi ích cực lớn — khi đổi pin ở ngưỡng ≤ 80%, tổng thời gian ca giảm **22,3%** (2.047 s → 1.591 s), điện năng giảm **12,3%** (2,964 → 2,600 Wh/đơn), và xóa sạch các lần phải lập lại lịch vì thiếu pin (từ **109 xuống 0**).")
    table(
        doc,
        ["Chế độ năng lượng (50 đơn · Pair-ALNS)", "Tổng (s)", "TB (s)", "Wh/đơn", "Sạc hub (s)", "Lượt đổi pin", "Phải sửa vì pin"],
        [
            [SWAP_LABELS[r["config"]], r["makespan_s"], f"{r['avg_delivery_s']:.1f}", f"{r['wh_per_order']:.3f}", r["charge_uav_s"], r["battery_swaps"], r["energy_feedbacks"]]
            for r in sci["swap_ablation"]
        ],
        widths=[5.0, 1.8, 1.6, 1.8, 2.2, 2.0, 2.5],
        size=8.0,
        center=(1, 2, 3, 4, 5, 6),
    )

    bullet(doc, "3) Chạy lặp 5 bộ đơn ngẫu nhiên (trung bình ± độ lệch chuẩn): ", "Giúp chứng minh kết quả không phải do “ăn may” 1 kịch bản duy nhất:")
    ms_sum = sci["multiseed_summary"]
    ms_rows = [
        [
            METHOD_LABELS[mk],
            f"{ms_sum[mk]['makespan_s']['mean']:.1f} ± {ms_sum[mk]['makespan_s']['std']:.1f}",
            f"{ms_sum[mk]['avg_delivery_s']['mean']:.1f} ± {ms_sum[mk]['avg_delivery_s']['std']:.1f}",
            f"{ms_sum[mk]['max_urgent_s']['mean']:.1f} ± {ms_sum[mk]['max_urgent_s']['std']:.1f}",
            f"{ms_sum[mk]['wh_per_order']['mean']:.3f} ± {ms_sum[mk]['wh_per_order']['std']:.3f}",
            ms_sum[mk]["inv_urgent_total"],
        ]
        for mk in ("greedy_3d", "regret2", "pair_alns", "tabu_search", "ga")
    ]
    table(
        doc,
        ["Thuật toán (5 bộ đơn ngẫu nhiên)", "Tổng (s)", "TB giao (s)", "Khẩn max (s)", "Wh/đơn", "Đơn khẩn bị đảo"],
        ms_rows,
        widths=[4.6, 2.6, 2.6, 2.6, 2.4, 2.1],
        size=8.0,
        center=(1, 2, 3, 4, 5),
    )
    doc.add_picture(str(FIG_SCI), width=Cm(16.8))
    para(doc, "Hình 2. (Trái) Lợi ích đổi pin nhanh 10 giây; (Giữa) Mức thời gian hợp lý nhất cho vòng cải tiến là khoảng 0,30 giây (Pair-ALNS giảm còn 847 s, Tabu giảm còn 843 s); (Phải) Trung bình ± độ lệch chuẩn giao đơn khẩn qua 5 bộ đơn khác nhau — Pair-ALNS đứng đầu cả tổng thời gian (743 s) lẫn đơn khẩn (197 s).", italic=True, color=MUTED, size=8.1)

    h2(doc, "4.3. Thử tăng quy mô đội bay: 4 → 8 → 16 UAV")
    sc_rows = [
        [
            f"{r['fleet_size']} UAV",
            METHOD_LABELS[r["algorithm"]],
            f"{r['assigned_mean']:.0f}/48",
            f"{r['dispatch_ms_mean']:.1f}",
            f"{r['lower_ms_mean']:.1f}" if r.get("lower_ms_mean") is not None else "—",
            f"{r['wh_per_assigned']:.3f}" if r.get("wh_per_assigned") is not None else "—",
            f"{r['conflicts_resolved']:.0f}" if r.get("conflicts_resolved") is not None else "—",
        ]
        for r in scale_rows
    ]
    table(
        doc,
        ["Đội bay", "Thuật toán", "Gán trong 1 lượt", "Tổng tính (ms)", "Giữ đường (ms)", "Wh/đơn", "Xung đột đã né"],
        sc_rows,
        widths=[1.8, 3.6, 2.3, 2.3, 2.3, 2.1, 2.5],
        size=8.0,
        center=(0, 2, 3, 4, 5, 6),
    )
    doc.add_picture(str(FIG_SCALE), width=Cm(16.6))
    para(doc, "Hình 3. Khi tăng đội bay lên 8 và 16 chiếc, bản chưa tăng tốc bị nghẽn ngân sách 1,2 giây nên chỉ kịp gán 1/48 đơn; bản Pair-ALNS nâng cấp gán tới 23–33/48 đơn, bước giữ đường chỉ tăng từ 5,2 ms → 12,5 ms và tiền điện giảm 15,5% (3,738 → 3,157 Wh/đơn).", italic=True, color=MUTED, size=8.1)

    h2(doc, "4.4. Tóm tắt trực diện: ★ Pair-ALNS (Của nhóm)* hơn / kém các thuật toán khác bao nhiêu %?")
    p_alns_ms = ms_sum["pair_alns"]
    c50 = {(r["scenario"], r["method"]): r for r in g2_rows}
    alns_50 = c50[("07_shift_50_orders", "pair_alns")]

    def _pct(ours, other):
        val = 100.0 * (ours - other) / other
        return f"{val:+.1f}%"

    delta_rows = []
    for other_k in ("greedy_3d", "regret2", "tabu_search", "ga"):
        o_ms = ms_sum[other_k]
        o_50 = c50[("07_shift_50_orders", other_k)]
        delta_rows.append([
            f"So với {METHOD_LABELS[other_k]}",
            _pct(p_alns_ms["makespan_s"]["mean"], o_ms["makespan_s"]["mean"]),
            _pct(p_alns_ms["max_urgent_s"]["mean"], o_ms["max_urgent_s"]["mean"]),
            _pct(alns_50["wh_per_order"], o_50["wh_per_order"]),
            f"0 vs {o_ms['inv_urgent_total']}",
        ])
    table(
        doc,
        ["Đối chiếu (số âm = của nhóm tốt hơn)", "Tổng TG (5 bộ đơn)", "Khẩn max (5 bộ đơn)", "Wh/đơn (50 đơn)", "Đơn khẩn bị đảo"],
        delta_rows,
        widths=[4.9, 3.0, 3.2, 2.9, 2.9],
        size=8.0,
        center=(1, 2, 3, 4),
    )

    h2(doc, "4.5. Bảng chọn nhanh theo tình huống thực tế")
    table(
        doc,
        ["Tình huống vận hành", "Nên chọn phương án nào?", "Lý do ngắn gọn"],
        [
            ["Ca thường 4 UAV (mặc định)", "**★ Pair-ALNS + Đổi pin***", "Cân bằng tốt nhất: 743 s TB, 197 s đơn khẩn, 2,66 Wh/đơn (50 đơn)"],
            ["Đội bay lớn (8, 16+ UAV)", "**★ Pair-ALNS nâng cấp***", "Gán gấp 23–33 lần, bước giữ đường vẫn chỉ 8,5–12,5 ms"],
            ["Ca rất đông (≥ 50 đơn)", "Di truyền (GA)", "Xong cả ca nhanh nhất (1.504 s) và giao khẩn động rất nhanh (186 s)"],
            ["Nhiều đơn khẩn chen bất ngờ", "Tabu Search", "Xong ca chèn khẩn nhanh nhất (779 s), độ ổn định đơn khẩn cao nhất"],
            ["Cần đối chiếu làm nền", "Tham lam / Regret-2", "Dễ hiểu, tính rất nhanh, dùng làm thước đo so sánh"],
        ],
        widths=[4.6, 4.7, 7.6],
        size=8.0,
    )

    # SECTION 5 - LITERATURE REVIEW
    h1(doc, "5. Tổng quan nghiên cứu Trung Quốc & quốc tế")
    para(
        doc,
        "Tại Trung Quốc (chương trình “kinh tế tầm thấp” với Meituan, SF Express và các trường Beihang, Tsinghua, PolyU), "
        "xu hướng hiện nay khớp rất sát với kiến trúc 2 tầng, đổi pin nhanh và giữ chỗ hành lang theo khung giờ của dự án. "
        "Bảng dưới tóm tắt 5 bài tiêu biểu kèm **kết quả được công bố** (ghi chú trung thực với bài trả phí):",
    )
    table(
        doc,
        ["Nghiên cứu", "Họ giải bài toán gì?", "Kết quả nổi bật công bố trong bài", "Áp dụng gì cho dự án?"],
        [
            ["**Mulumba, Najy & Diabat (2024)**\nComputers & OR, Vol. 161", "Xe tải kết hợp UAV lấy–giao hàng, giải bằng ALNS", "Chứng minh ALNS giải nhanh và ổn định trên nhiều bộ mẫu so với cách tối ưu chính xác (số % chi tiết nằm trong bản gốc trả phí)", "Khẳng định Pair-ALNS là chuẩn mạnh cho bài toán lấy–giao"],
            ["**Meng et al. (2024)**\nEuropean J. Operational Research", "UAV ghé nhiều điểm lấy–giao có hạn giờ trong 1 chuyến", "Cho thấy gom nhiều điểm dừng giúp tận dụng tốt pin và tải trọng hơn bay từng đơn lẻ", "Cơ sở lý thuyết cho chuỗi nhiều điểm dừng của nhóm"],
            ["**Chen, Zheng & Zhang (2025)**\nMathematics 13(20):3243 (TQ)", "Vừa chọn chỗ đặt tủ đổi pin, vừa xếp đường giao hàng (Diệc Trang, Bắc Kinh & mẫu 7 nút)", "Branch-and-Price cải tiến giảm sai lệch so với nghiệm tối ưu khi tối ưu đồng thời vị trí tủ và lộ trình", "Định hướng nâng cấp: tối ưu chỗ đặt & số khay pin cho 11 trạm"],
            ["**Yao, Ding & Zhao (2026)**\narXiv:2608.11477 (Thâm Quyến)", "Đặt trước sức chứa hành lang bay theo khung giờ khi nhu cầu biến động", "Thử nghiệm tại Thâm Quyến: chỗ đặt tập trung ở trục trung tâm; nhu cầu & giá quyết định *lượng* giữ chỗ nhiều hơn *hướng* bay", "Cảm hứng trực tiếp cho bảng giữ chỗ theo khung giờ của Pair-ALNS nâng cấp"],
            ["**Pillac et al. (2013)**\nEJOR 225(1):1–11", "Tổng quan bài toán giao hàng động thời gian thực", "Chuẩn hóa cách lập lịch cửa sổ trượt (rolling-horizon) và khóa đoạn đã cam kết", "Nền tảng thiết kế chu kỳ 10 giây của dự án"],
        ],
        widths=[3.9, 4.1, 4.9, 4.0],
        size=7.7,
    )

    # SECTION 6 - LONG RANGE
    h1(doc, "6. Tối ưu đường bay cho các tuyến xa")
    para(
        doc,
        f"Trên tổng cộng **253 cặp bãi** tại Campus UTC (quãng đường phổ biến khoảng **{median_dist:.1f} m**), có tới "
        f"**{gt_20pct}/253 cặp ({100.0 * gt_20pct / len(all_pairs):.1f}%)** tốn hơn 20% cục pin 30 Wh cho một vòng "
        "đi–về khi chở đủ 3 kg. Dưới đây là 6 tuyến xa nhất trong toàn bản đồ:",
    )
    table(
        doc,
        ["Cặp bãi xa nhất", "Khoảng cách (m)", "Thời gian (s)", "Pin 0 kg (Wh)", "Pin 1,5 kg (Wh)", "Pin 3 kg (Wh)", "Tăng khi đầy tải"],
        [
            [f"{a.replace('P-', '')} ↔ {b.replace('P-', '')}", f"{d:.1f}", t, f"{e0:.2f}", f"{e15:.2f}", f"**{e30:.2f}**", f"{rat:.2f}×"]
            for d, a, b, t, e0, e15, e30, rat in top_pairs
        ],
        widths=[4.2, 2.3, 2.0, 2.0, 2.2, 2.0, 2.2],
        size=8.0,
        center=(1, 2, 3, 4, 5, 6),
    )
    doc.add_picture(str(FIG_RANGE), width=Cm(16.4))
    para(doc, "Hình 4. So sánh tiêu hao pin 1 chiều trên 6 tuyến xa nhất — chở đầy 3 kg luôn tốn gấp hơn 2 lần so với bay rỗng.", italic=True, color=MUTED, size=8.1)
    bullet(doc, "Giải pháp 1 — Bay tách tầng đi và về: ", "Tận dụng 3 độ cao 35 / 65 / 105 m để giảm tối đa xung đột ngược chiều trên các trục dài.")
    bullet(doc, "Giải pháp 2 — Tìm đường ít tốn pin nhất thay vì ngắn nhất: ", "Chuyển sang thuật toán A* có phạt nặng việc leo cao (gấp 3 lần hạ xuống) để UAV không leo/hạ vô ích.")
    bullet(doc, "Giải pháp 3 — Chủ động ghé trạm đổi pin giữa chặng: ", "Đưa sẵn điểm dừng đổi pin vào kế hoạch của tuyến xa thay vì đợi đáp xuống bãi mới kiểm tra.")

    # SECTION 7 - EXPORT & INCIDENTS
    h1(doc, "7. Xuất kết quả sau chuyến bay & quy trình xử lý 6 sự cố")
    para(
        doc,
        "Sau khi hoàn thành nhiệm vụ, hệ thống tự tạo **biên nhận giao hàng**, lưu **nhật ký bay 7 cột chuẩn** "
        "(mã ca, mã UAV, giây, tọa độ x/y/z, trạng thái) và cho phép tải toàn bộ báo cáo JSON gồm: danh sách đơn, "
        "từng chuyến bay, sự kiện, lượng pin, số lượt đổi pin, khoảng cách an toàn nhỏ nhất và số lần đổi tuyến. "
        "Khi gặp sự cố, hệ thống tự phản ứng theo bảng sau:",
    )
    table(
        doc,
        ["Tình huống sự cố", "Cách hệ thống tự xử lý", "Kết quả đã kiểm chứng"],
        [
            ["1. Đóng 1 đoạn đường giữa chuyến", "Tự tìm đường vòng qua các cạnh còn mở, không bay vào đoạn đóng", "Ca 12 đơn tự đổi tuyến 4 lần, 0 vi phạm"],
            ["2. Khóa lối duy nhất vào 1 bãi", "Tạm giữ ca an toàn, không cho UAV lao vào đường cụt; tự chạy tiếp khi mở lại", "Ca 08 giữ ca an toàn, mở lại giao đủ 10/10"],
            ["3. UAV hỏng / bảo trì / pin yếu", "Loại khỏi danh sách sẵn sàng, chuyển đơn sang UAV khác", "Ca 03 tự điều phối lại mượt mà"],
            ["4. Đơn khẩn đến bất ngờ", "Tạm rút đơn Thường chưa bay để ưu tiên UAV cho đơn Khẩn", "Đơn khẩn giảm còn 186–205 s (từ ~390–578 s)"],
            ["5. Tắt / bật lại máy chủ", "Luôn khôi phục ở trạng thái Tạm dừng an toàn và trả đơn treo về hàng chờ", "Không bị tự bay tiếp nguy hiểm"],
            ["6. Nhập file Excel bị lỗi", "Kiểm tra & báo lỗi từng dòng trước khi nhận vào ca (tối đa 50 đơn)", "Ca 04 (7 lỗi) và Ca 10 (51 dòng) bị chặn 100%"],
        ],
        widths=[4.4, 7.6, 4.9],
        size=7.9,
    )

    # SECTION 8 - ROADMAP & REFS
    h1(doc, "8. Giới hạn hiện tại & lộ trình 3 giai đoạn tiếp theo")
    callout(
        doc,
        "Giới hạn trung thực:",
        "Toàn bộ kết quả hiện tại chạy trong **môi trường mô phỏng phần mềm** (chưa tính gió, chưa tính chai pin theo thời gian, "
        "đổi pin cố định 10 giây, chưa bay UAV thật ngoài trời). Do đó, con số “0 vi phạm khoảng cách” chỉ chứng minh thuật toán "
        "đúng trong mô phỏng, chưa thay thế cho kiểm định an toàn bay thực tế.",
        bg=BG_AMBER, border_hex=AMBER,
    )
    table(
        doc,
        ["Giai đoạn", "Việc cần làm", "Mục tiêu đầu ra"],
        [
            ["Giai đoạn 1 (Ngắn hạn)", "Tích hợp chế độ Pair-ALNS nâng cấp vào vòng bay khép kín cho 8 & 16 UAV; tăng lên 10–30 bộ đơn ngẫu nhiên", "Kiểm chứng bay từ t=0 đến hết ca với đội bay lớn"],
            ["Giai đoạn 2 (Trung hạn)", "Bổ sung tìm đường A* theo năng lượng thực; chèn trạm đổi pin chủ động cho tuyến xa; tối ưu vị trí trạm theo Chen (2025)", "Giảm thêm điện năng tuyến dài & thời gian chờ đổi pin"],
            ["Giai đoạn 3 (Dài hạn)", "Đo dữ liệu pin & gió từ UAV thật; huấn luyện AI đồ thị (Graph-MAPPO) trên GPU NVIDIA", "Đưa thuật toán sát thực tế đô thị hơn"],
        ],
        widths=[3.6, 8.2, 5.1],
        size=8.0,
    )

    h2(doc, "Tài liệu tham khảo")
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
        para(doc, ref, size=8.1, color=MUTED, after=2.0)

    doc.save(DOCX_PATH)
    print(f"Saved detailed v3 Word report to {DOCX_PATH} ({DOCX_PATH.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
