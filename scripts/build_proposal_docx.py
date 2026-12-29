"""Generate crisp flow/chart figures and export the updated Vietnamese D-PDPTW proposal to Word (.docx)."""

from pathlib import Path
import json
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon
import numpy as np

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = ROOT / "docs" / "project" / "figures"
DOCX_PATH = ROOT / "docs" / "project" / "PROPOSAL_Multi_UAV_DPDPTW.docx"

# Shared visual palette
NAVY = "#132E49"
TEAL = "#0E6F73"
BLUE = "#1D5E9B"
AMBER = "#D97706"
RED = "#C83232"
GREEN = "#15803D"
SLATE = "#334155"
MUTED = "#64748B"
BG_SOFT = "#F4F8FB"
BG_TEAL = "#E6F4F5"
BG_AMBER = "#FEF3C7"
BG_GREEN = "#DCFCE7"
BG_RED = "#FEE2E2"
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


def _box(ax, x, y, w, h, title, body="", fc="#FFFFFF", ec=NAVY, title_color=NAVY, body_color=SLATE, lw=1.6, title_fs=10.5, body_fs=8.8):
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
        body_drop = 0.48 + 0.24 * (title_lines - 1)
        ax.text(cx, y + h - 0.18, title, ha="center", va="top", fontsize=title_fs, fontweight="bold", color=title_color, linespacing=1.18, zorder=3)
        ax.text(cx, y + h - body_drop, body, ha="center", va="top", fontsize=body_fs, color=body_color, linespacing=1.28, zorder=3)
    else:
        ax.text(cx, y + h / 2, title, ha="center", va="center", fontsize=title_fs, fontweight="bold", color=title_color, linespacing=1.28, zorder=3)


def _arrow(ax, x1, y1, x2, y2, color=NAVY, lw=1.8, ls="-", rad=0.0):
    ax.annotate(
        "",
        xy=(x2, y2),
        xytext=(x1, y1),
        arrowprops=dict(
            arrowstyle="-|>,head_width=0.28,head_length=0.45",
            color=color,
            lw=lw,
            linestyle=ls,
            connectionstyle=f"arc3,rad={rad}",
            shrinkA=2,
            shrinkB=2,
        ),
        zorder=4,
    )


def make_fig1_bilayer_flow():
    fig, ax = plt.subplots(figsize=(12.6, 6.5))
    ax.set_xlim(0, 12.6)
    ax.set_ylim(0, 6.5)
    ax.axis("off")

    ax.text(6.3, 6.22, "Kiến trúc vòng lặp D-PDPTW hai tầng theo cửa sổ trượt (Bi-Layer Rolling-Horizon)", ha="center", va="center", fontsize=13.5, fontweight="bold", color=NAVY)
    ax.text(6.3, 5.88, "Chu kỳ ΔT = 10 giây (hoặc khi có đơn mới / UAV rảnh / đóng mở hành lang) · Ngân sách tối đa 1,2 giây/chu kỳ", ha="center", va="center", fontsize=9.3, color=MUTED)

    # Top row (y=3.95..5.55)
    _box(ax, 0.25, 3.95, 2.55, 1.58, "1. Tiếp nhận & Quản lý ca",
         "• Đơn từ Missions / Excel\n• Theo dõi vị trí 3D, Wh pin,\n  tải trọng & hàng đợi", fc="#EFF6FF", ec=BLUE, title_color=BLUE)
    _box(ax, 3.20, 3.95, 2.65, 1.58, "2. Đóng băng cửa sổ trượt",
         "• Khóa tiền tố đã cam kết\n  (Commitment Point)\n• Chọn tối đa 16 đơn chờ", fc=BG_SOFT, ec=NAVY)
    _box(ax, 6.25, 3.95, 2.85, 1.58, "3. Tầng trên (≤ 0,40 s)",
         "• Regret-2 + Pair-ALNS (12 vòng)\n• Khóa ưu tiên toàn cục\n  (Khẩn → Quan trọng → Thường)", fc=BG_TEAL, ec=TEAL, title_color=TEAL)
    _box(ax, 9.50, 3.95, 2.85, 1.58, "4. Tầng dưới (Đặt chỗ)",
         "• Prioritized Planning + ETA check\n• Giảm tốc [1,8–3,0 m/s]\n• Khóa bãi & Đổi pin 10 s", fc="#EEF2FF", ec="#4338CA", title_color="#3730A3")

    _arrow(ax, 2.86, 4.74, 3.14, 4.74)
    _arrow(ax, 5.91, 4.74, 6.19, 4.74)
    _arrow(ax, 9.16, 4.74, 9.44, 4.74)

    # Decision diamond under Step 4 (center 10.92, 2.15)
    cx, cy, dw, dh = 10.92, 2.15, 2.45, 1.55
    diamond = Polygon(
        [(cx, cy + dh / 2), (cx + dw / 2, cy), (cx, cy - dh / 2), (cx - dw / 2, cy)],
        closed=True,
        facecolor=BG_AMBER,
        edgecolor=AMBER,
        linewidth=1.8,
        zorder=2,
    )
    ax.add_patch(diamond)
    ax.text(cx, cy, "Pin thực tế\n≥ 15% (4,5 Wh)?", ha="center", va="center", fontsize=9.3, fontweight="bold", color="#92400E", zorder=3)

    # Arrow Step 4 -> Diamond
    _arrow(ax, 10.92, 3.89, 10.92, 2.98, color="#3730A3")

    # Energy feedback loop: Diamond top-left -> Step 3 bottom (cleanly centered between rows)
    ax.plot([9.95, 8.55, 7.67], [2.62, 3.25, 3.25], color=AMBER, lw=1.9, ls="--", zorder=4)
    _arrow(ax, 7.67, 3.25, 7.67, 3.89, color=AMBER, lw=1.9, ls="--")
    ax.text(8.72, 3.34, "Không đạt: Energy Feedback\n(Từ chối cặp & đẩy lại Tầng trên)", ha="center", va="bottom", fontsize=8.2, fontweight="bold", color="#B45309",
            bbox=dict(boxstyle="round,pad=0.22", fc="#FFFBEB", ec="#F59E0B", lw=0.9), zorder=5)

    # Bottom row: Step 5 and Step 6
    _box(ax, 5.15, 1.38, 3.45, 1.54, "5. Mô phỏng & Joint Shield",
         "• Phát lệnh bay chính thức\n• Kiểm tra giãn cách ≥ 6 m từng giây\n• Cập nhật tọa độ, Wh & biên nhận", fc=BG_GREEN, ec=GREEN, title_color=GREEN)
    _box(ax, 0.25, 1.38, 3.75, 1.54, "6. Giám sát & Lưu trữ",
         "• Live Map 3D (tuyến cả đội, full màn)\n• Toàn cảnh lập lịch mọi đơn hàng\n• Lưu trữ JSON / PostgreSQL", fc=BG_SOFT, ec=NAVY)

    # Arrow Diamond -> Step 5
    _arrow(ax, 9.64, 2.15, 8.66, 2.15, color=GREEN, lw=2.0)
    ax.text(9.15, 1.85, "Đạt\n(Phát lệnh)", ha="center", va="top", fontsize=8.5, fontweight="bold", color=GREEN)

    # Arrow Step 5 -> Step 6
    _arrow(ax, 5.09, 2.15, 4.06, 2.15, color=NAVY)

    # Return arrow Step 6 -> Step 1
    _arrow(ax, 1.52, 2.98, 1.52, 3.89, color=MUTED, lw=1.6, ls="--")
    ax.text(1.62, 3.44, "Trạng thái mới cho\nchu kỳ ΔT kế tiếp", ha="left", va="center", fontsize=8.2, color=MUTED)

    ax.text(6.3, 0.45, "Ý nghĩa: Tầng trên giải bài toán CHỌN AI GIAO ĐƠN NÀO, Tầng dưới giải bài toán BAY ĐƯỜNG NÀO & TỐC ĐỘ BAO NHIÊU để không đụng và không cạn pin.",
            ha="center", va="center", fontsize=9.0, style="italic", color=SLATE,
            bbox=dict(boxstyle="round,pad=0.35", fc="#F8FAFC", ec="#CBD5E1"))

    fig.savefig(FIG_DIR / "fig1_bilayer_flow.png", dpi=300, bbox_inches="tight", pad_inches=0.18, facecolor="white")
    plt.close(fig)


def make_fig2_corridor_architecture():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.8), gridspec_kw={"width_ratios": [1.05, 1.15], "wspace": 0.16})
    fig.suptitle("Hạ tầng hành lang bay Campus 3D (G = (V, E)) và Cơ chế khóa bãi độc chiếm", fontsize=13.5, fontweight="bold", color=NAVY, y=0.98)

    # Left panel: horizontal cross-section + hub
    ax1.set_xlim(0, 10)
    ax1.set_ylim(0, 8.2)
    ax1.axis("off")
    ax1.set_title("A. Bề rộng làn ngang & Cụm 4 ô sạc tại P-HUB", fontsize=11, fontweight="bold", color=TEAL, pad=8)

    # Lane widths
    lane_specs = [
        (6.6, 2.2, 1, "6 m · 1 làn bay"),
        (5.2, 4.4, 2, "12 m · 2 làn (tâm cách nhau 6 m)"),
        (3.8, 6.6, 3, "18 m · 3 làn (khoảng hở vật cản ≥ 3 m)"),
    ]
    for y, w, nlanes, label in lane_specs:
        x0 = 5.0 - w / 2
        ax1.add_patch(FancyBboxPatch((x0, y), w, 0.82, boxstyle="round,pad=0.02,rounding_size=0.08", fc="#EFF6FF", ec=BLUE, lw=1.4))
        for i in range(1, nlanes):
            lx = x0 + i * (w / nlanes)
            ax1.plot([lx, lx], [y + 0.08, y + 0.74], color=BLUE, ls="--", lw=1.0)
        for i in range(nlanes):
            cx = x0 + (i + 0.5) * (w / nlanes)
            ax1.text(cx, y + 0.41, f"Làn {i+1}", ha="center", va="center", fontsize=8.5, fontweight="bold", color=NAVY)
        ax1.text(5.0, y + 0.92, label, ha="center", va="bottom", fontsize=8.4, color=SLATE, fontweight="bold")

    # Hub schematic at bottom
    ax1.add_patch(FancyBboxPatch((0.6, 0.35), 8.8, 2.7, boxstyle="round,pad=0.05,rounding_size=0.14", fc="#F8FAFC", ec=BORDER, lw=1.2))
    ax1.text(5.0, 2.82, "Trạm trung tâm P-HUB & 4 ô sạc tách biệt (cách nhau ≥ 6 m)", ha="center", va="center", fontsize=9.2, fontweight="bold", color=NAVY)
    _box(ax1, 3.85, 1.85, 2.3, 0.68, "Locker P-HUB", fc=BG_TEAL, ec=TEAL, title_color=TEAL, title_fs=9.2)
    for idx, hx in enumerate([1.15, 3.25, 5.35, 7.45], 1):
        _box(ax1, hx, 0.62, 1.4, 0.72, f"Ô sạc H{idx}\n(UAV-0{idx})", fc="#FFFFFF", ec=NAVY, title_fs=8.3)
        _arrow(ax1, hx + 0.7, 1.38, 5.0, 1.82, color=MUTED, lw=1.1, ls=":")

    # Right panel: vertical tiers + terminal lock
    ax2.set_xlim(0, 10)
    ax2.set_ylim(0, 8.2)
    ax2.axis("off")
    ax2.set_title("B. Phân tầng độ cao & Khóa bãi độc chiếm (Terminal Locking)", fontsize=11, fontweight="bold", color=TEAL, pad=8)

    tiers = [
        (6.75, "Tầng 105 m", "Chiều đi / Tuyến dài ưu tiên", "#DBEAFE", BLUE),
        (5.05, "Tầng 65 m", "Chiều về tách tầng (giảm đối đầu)", "#E0F2FE", TEAL),
        (3.35, "Tầng 35 m", "Tầng gom nhánh địa phương", "#ECFDF5", GREEN),
    ]
    for y, tname, desc, fc, ec in tiers:
        ax2.add_patch(FancyBboxPatch((1.3, y), 7.8, 0.78, boxstyle="round,pad=0.03,rounding_size=0.1", fc=fc, ec=ec, lw=1.5))
        ax2.text(1.55, y + 0.39, tname, ha="left", va="center", fontsize=9.5, fontweight="bold", color=NAVY)
        ax2.text(5.55, y + 0.39, desc, ha="center", va="center", fontsize=8.6, color=SLATE)

    # Directional arrows on tiers
    _arrow(ax2, 7.6, 7.14, 8.85, 7.14, color=BLUE, lw=1.8)
    _arrow(ax2, 8.85, 5.44, 7.6, 5.44, color=TEAL, lw=1.8)
    _arrow(ax2, 7.6, 3.74, 8.85, 3.74, color=GREEN, lw=1.8)

    # Vertical access shaft
    ax2.plot([3.3, 3.3], [1.75, 6.75], color=NAVY, lw=2.6, zorder=1)
    ax2.scatter([3.3, 3.3, 3.3], [6.75, 5.05, 3.35], s=55, color=NAVY, zorder=4)
    ax2.text(3.55, 4.5, "Ống cất/hạ cánh\nthẳng đứng\n(Trục đổi tầng)", ha="left", va="center", fontsize=8.3, fontweight="bold", color=NAVY,
             bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=BORDER, lw=0.8))

    # Ground Pad + Terminal Resource Lock highlight
    _box(ax2, 0.70, 0.35, 8.95, 1.42, "Bãi đáp nhận/giao hàng (Locker / Pad) — Khóa bãi độc chiếm",
         "Khung đặt chỗ: [t_arrive, t_arrive + t_service]\nChỉ 1 UAV được thao tác tại một thời điểm · UAV khác giảm tốc hoặc chờ",
         fc=BG_AMBER, ec=AMBER, title_color="#92400E", body_color="#78350F", title_fs=9.1, body_fs=8.2)

    fig.savefig(FIG_DIR / "fig2_corridor_architecture.png", dpi=300, bbox_inches="tight", pad_inches=0.18, facecolor="white")
    plt.close(fig)


def make_fig3_order_lifecycle():
    fig, ax = plt.subplots(figsize=(12.6, 5.2))
    ax.set_xlim(0, 12.6)
    ax.set_ylim(0, 5.2)
    ax.axis("off")

    ax.text(6.3, 4.88, "Vòng đời đơn hàng D-PDPTW & Cơ chế tự khôi phục đơn bị rơi", ha="center", va="center", fontsize=13.5, fontweight="bold", color=NAVY)
    ax.text(6.3, 4.54, "Mọi đơn hợp lệ đều được theo dõi xuyên suốt để đối chiếu ETA, hạn giao và tránh mất đơn khi đổi lịch", ha="center", va="center", fontsize=9.2, color=MUTED)

    stages = [
        (0.25, "1. Đơn đến", "accepted\nGhi hạn & ưu tiên", "#EFF6FF", BLUE),
        (2.30, "2. Kiểm tra", "checked\nBãi, khối lượng ≤ 3 kg", BG_SOFT, NAVY),
        (4.35, "3. Hàng đợi", "queued\nChờ phân công", BG_AMBER, AMBER),
        (6.40, "4. Lấy kiện", "to_pickup → pickup\nXác nhận đúng UAV", BG_TEAL, TEAL),
        (8.45, "5. Bay giao", "in_flight\nBay theo hành lang", "#EEF2FF", "#4338CA"),
        (10.50, "6. Hoàn tất", "confirmed\nGhi Wh & đúng hạn", BG_GREEN, GREEN),
    ]
    for idx, (x, title, body, fc, ec) in enumerate(stages):
        _box(ax, x, 2.25, 1.78, 1.35, title, body, fc=fc, ec=ec, title_color=ec, title_fs=9.6, body_fs=8.2)
        if idx < len(stages) - 1:
            _arrow(ax, x + 1.84, 2.92, stages[idx + 1][0] - 0.06, 2.92, color=NAVY, lw=1.7)

    # Dynamic insertion arc
    _arrow(ax, 5.24, 2.20, 9.34, 2.20, color=TEAL, lw=1.8, rad=0.22)
    ax.text(7.29, 1.15, "Chèn đơn động sau điểm cam kết (Regret-2 + Pair-ALNS)\nTối đa 3 đơn song song/UAV · Không làm trễ đơn Khẩn",
            ha="center", va="center", fontsize=8.4, fontweight="bold", color=TEAL,
            bbox=dict(boxstyle="round,pad=0.25", fc=BG_TEAL, ec=TEAL, lw=0.9))

    # Recovery arc from Stage 4 back to Stage 3
    _arrow(ax, 7.25, 3.65, 5.25, 3.65, color=RED, lw=1.7, ls="--", rad=0.16)
    ax.text(6.25, 4.02, "Tự khôi phục (_requeue_orphaned_pickups) nếu đơn to_pickup bị rơi",
            ha="center", va="bottom", fontsize=8.2, fontweight="bold", color=RED,
            bbox=dict(boxstyle="round,pad=0.18", fc="#FEF2F2", ec="#FCA5A5", lw=0.7))

    # Expired note under stage 3
    _box(ax, 0.25, 0.35, 3.75, 0.96, "Quá hạn trước khi bay (expired)",
         "Nếu quá deadline_s vẫn chưa gán được chuyến:\nđưa vào thống kê đơn trễ/hết hạn khi đánh giá.",
         fc=BG_RED, ec=RED, title_color=RED, body_color="#7F1D1D", title_fs=9.0, body_fs=7.9)
    _arrow(ax, 4.65, 2.20, 3.95, 1.35, color=RED, lw=1.4, ls=":")

    fig.savefig(FIG_DIR / "fig3_order_lifecycle.png", dpi=300, bbox_inches="tight", pad_inches=0.18, facecolor="white")
    plt.close(fig)


def make_fig4_pdptw_example():
    fig = plt.figure(figsize=(12.4, 6.4))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 1.25], hspace=0.45, wspace=0.24)
    fig.suptitle("Minh họa trực quan: Chèn đơn động, Biến thiên tải trọng hai chiều & Ngưỡng pin 15%", fontsize=13.5, fontweight="bold", color=NAVY, y=0.98)

    # Top spanning route chain
    ax_top = fig.add_subplot(gs[0, :])
    ax_top.set_xlim(0, 12.6)
    ax_top.set_ylim(0, 2.8)
    ax_top.axis("off")
    ax_top.set_title("A. Chuỗi điểm dừng route_stops (Đặt P2 trước D2, bảo vệ đơn Khẩn D1)", fontsize=10.8, fontweight="bold", color=TEAL, loc="left", pad=4)

    stops = [
        (0.15, "Trạm H1\n(Xuất phát)", "Tải: 0,0 kg", "#F1F5F9", MUTED),
        (2.22, "Nhận P1\n(Đã cam kết)", "Tải: +1,2 kg", "#E2E8F0", NAVY),
        (4.29, "Nhận P2\n(Chèn động)", "+0,8 → 2,0 kg", BG_TEAL, TEAL),
        (6.36, "Giao D1 (Khẩn)\n(Ưu tiên trước)", "-1,2 → 0,8 kg", BG_AMBER, AMBER),
        (8.43, "Giao D2\n(Sau P2)", "-0,8 → 0,0 kg", BG_GREEN, GREEN),
        (10.50, "Về H1\n(Sạc pin)", "Pin ≥ 15%", "#EFF6FF", BLUE),
    ]
    for i, (x, t, sub, fc, ec) in enumerate(stops):
        _box(ax_top, x, 0.35, 1.72, 1.55, t, sub, fc=fc, ec=ec, title_color=ec if ec != MUTED else NAVY, title_fs=8.8, body_fs=8.2)
        if i < len(stops) - 1:
            _arrow(ax_top, x + 1.77, 1.12, stops[i + 1][0] - 0.05, 1.12, color=NAVY, lw=1.5)

    ax_top.text(2.04, 2.30, "Tiền tố đã khóa\n(Không quay đầu)", ha="center", va="center", fontsize=8.0, color=MUTED, style="italic")
    ax_top.text(7.25, 2.30, "Phần lộ trình mở — ghép cặp (P2 → D2) và ưu tiên thả kiện Khẩn/nặng sớm", ha="center", va="center", fontsize=8.4, fontweight="bold", color=TEAL)

    # Bottom-left: Bidirectional payload step chart
    ax_load = fig.add_subplot(gs[1, 0])
    t_pts = [0, 80, 180, 290, 390, 480]
    loads = [0.0, 1.2, 2.0, 0.8, 0.0, 0.0]
    ax_load.step(t_pts, loads, where="post", color=TEAL, lw=2.5, label="Khối lượng trên khoang m_e (kg)")
    ax_load.fill_between(t_pts, loads, step="post", color=TEAL, alpha=0.14)
    ax_load.axhline(3.0, color=RED, ls="--", lw=1.5, label="Giới hạn tải tối đa M_max = 3,0 kg")
    ax_load.annotate("Nhận P1 (+1,2)", xy=(80, 1.2), xytext=(15, 1.65), fontsize=8.0, color=NAVY, arrowprops=dict(arrowstyle="->", color=NAVY, lw=0.9))
    ax_load.annotate("Nhận P2 (+0,8)", xy=(180, 2.0), xytext=(120, 2.45), fontsize=8.0, color=TEAL, fontweight="bold", arrowprops=dict(arrowstyle="->", color=TEAL, lw=0.9))
    ax_load.annotate("Giao D1 (-1,2)", xy=(290, 0.8), xytext=(318, 1.38), fontsize=8.0, color=AMBER, fontweight="bold", arrowprops=dict(arrowstyle="->", color=AMBER, lw=0.9))
    ax_load.set_title("B. Biến thiên tải trọng hai chiều (kg)", fontsize=10.4, fontweight="bold", color=NAVY)
    ax_load.set_xlabel("Thời gian hành trình (giây)", fontsize=9)
    ax_load.set_ylabel("Khối lượng hàng m_e (kg)", fontsize=9)
    ax_load.set_ylim(0, 3.65)
    ax_load.set_xlim(0, 480)
    ax_load.grid(True, linestyle=":", alpha=0.5)
    ax_load.legend(loc="upper right", fontsize=8.0, frameon=True)

    # Bottom-right: Battery curve under P ~ (m_uav + m_e)^1.5
    ax_bat = fig.add_subplot(gs[1, 1])
    bat = [30.0, 26.8, 21.6, 16.5, 12.9, 9.8]
    ax_bat.plot(t_pts, bat, marker="o", color=BLUE, lw=2.5, markersize=5, label="Pin còn lại B_k(t) (Wh)")
    ax_bat.fill_between(t_pts, bat, 4.5, color=BLUE, alpha=0.10)
    ax_bat.axhline(4.5, color=RED, ls="--", lw=1.6, label="Ngưỡng dự phòng 15% (R_k = 4,5 Wh)")
    ax_bat.text(225, 22.8, "Độ dốc sụt pin tăng mạnh\nkhi mang 2,0 kg ($P \\propto m^{1.5}$)", fontsize=8.0, color="#92400E",
                bbox=dict(boxstyle="round,pad=0.22", fc=BG_AMBER, ec=AMBER, lw=0.8))
    ax_bat.text(255, 6.2, "Nếu pin về H1 < 4,5 Wh:\nEnergy Feedback đẩy sang UAV khác", fontsize=7.8, color=RED, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.18", fc="#FEF2F2", ec="#FCA5A5", lw=0.7))
    ax_bat.set_title("C. Suy giảm pin theo công suất phi tuyến", fontsize=10.4, fontweight="bold", color=NAVY)
    ax_bat.set_xlabel("Thời gian hành trình (giây)", fontsize=9)
    ax_bat.set_ylabel("Năng lượng còn lại (Wh)", fontsize=9)
    ax_bat.set_ylim(0, 33)
    ax_bat.set_xlim(0, 480)
    ax_bat.grid(True, linestyle=":", alpha=0.5)
    ax_bat.legend(loc="upper right", fontsize=8.0, frameon=True)

    fig.savefig(FIG_DIR / "fig4_pdptw_example.png", dpi=300, bbox_inches="tight", pad_inches=0.18, facecolor="white")
    plt.close(fig)


def make_fig5_graph_mappo():
    fig, ax = plt.subplots(figsize=(11.8, 5.7))
    ax.set_xlim(0, 11.8)
    ax.set_ylim(0, 5.7)
    ax.axis("off")

    ax.text(5.9, 5.38, "Kiến trúc điều phối chuyển động Graph-MAPPO kết hợp Joint Shield", ha="center", va="center", fontsize=13.5, fontweight="bold", color=NAVY)
    ax.text(5.9, 5.04, "Mỗi UAV tổng hợp thông tin lân cận từ đồ thị tương tác trước khi chọn hành động · Lá chắn an toàn kiểm tra cuối", ha="center", va="center", fontsize=9.1, color=MUTED)

    _box(ax, 0.5, 3.35, 3.8, 1.32, "Quan sát cục bộ từng UAV",
         "Vị trí nút, pin còn lại, mục tiêu kế tiếp\nvà trạng thái chờ tại nút/hành lang", fc=BG_SOFT, ec=NAVY)
    _box(ax, 5.2, 3.55, 6.1, 1.12, "Đồ thị tương tác động (UAV = Đỉnh, Giao cắt = Cạnh)",
         "Nối cạnh giữa các UAV có khả năng đi chung đoạn hoặc nhập bãi trong cùng cửa sổ", fc=BG_TEAL, ec=TEAL, title_color=TEAL)
    _box(ax, 5.2, 2.05, 6.1, 1.12, "Bộ mã hóa đồ thị (Graph Attention)",
         "Tổng hợp thời điểm đến nút & độ khẩn của các UAV lân cận theo bất biến hoán vị", fc=BG_TEAL, ec=TEAL, title_color=TEAL)
    _box(ax, 0.5, 1.75, 3.8, 1.25, "Mạng chính sách (Actor)",
         "Biến quan sát cục bộ + ngữ cảnh đồ thị\nthành xác suất chọn hành động bước kế tiếp", fc="#EFF6FF", ec=BLUE, title_color=BLUE)

    _box(ax, 0.5, 0.18, 4.4, 1.16, "Môi trường Campus 3D + Joint Shield",
         "Kiểm tra giãn cách ≥ 6 m trước khi thực thi\nGhi nhận phần thưởng & sự kiện can thiệp", fc=BG_GREEN, ec=GREEN, title_color=GREEN)
    _box(ax, 5.8, 0.18, 5.5, 1.16, "Bộ ước lượng giá trị tập trung (Critic)",
         "Dùng trạng thái chung toàn đội khi huấn luyện PPO\nKhi đánh giá giữ cố định trọng số (không cần Critic)", fc=BG_AMBER, ec=AMBER, title_color="#92400E")

    _arrow(ax, 2.4, 3.31, 2.4, 3.05, color=NAVY)
    _arrow(ax, 8.25, 3.50, 8.25, 3.22, color=TEAL)
    _arrow(ax, 5.14, 2.55, 4.36, 2.42, color=TEAL)
    _arrow(ax, 2.4, 1.70, 2.4, 1.40, color=BLUE)
    ax.text(2.55, 1.54, "Kiểm tra ràng buộc", ha="left", va="center", fontsize=8.0, fontweight="bold", color=GREEN)
    _arrow(ax, 4.96, 0.76, 5.74, 0.76, color=AMBER, ls="--")
    _arrow(ax, 6.45, 1.40, 4.36, 2.02, color=AMBER, ls="--")
    ax.text(5.40, 1.72, "Cập nhật PPO\nkhi huấn luyện", ha="center", va="center", fontsize=8.0, fontweight="bold", color="#B45309",
            bbox=dict(boxstyle="round,pad=0.18", fc="#FFFBEB", ec="#F59E0B", lw=0.8), zorder=5)

    fig.savefig(FIG_DIR / "fig5_graph_mappo.png", dpi=300, bbox_inches="tight", pad_inches=0.18, facecolor="white")
    plt.close(fig)


def make_fig6_baseline_ontime():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.4, 5.5), gridspec_kw={"wspace": 0.28})
    fig.suptitle("Mốc kết quả cơ sở (50 đơn, seed 85131): Tỷ lệ giao đúng hạn & Cơ cấu theo nhóm ưu tiên", fontsize=13.2, fontweight="bold", color=NAVY, y=0.98)

    methods = ["Greedy 1\n(1 kiện)", "ALNS 1\n(1 kiện)", "Greedy 2\n(Ghép 2 kiện)", "ALNS 2\n(Ghép 2 kiện)"]
    y = np.arange(len(methods))
    burst = [20, 20, 24, 22]
    waves = [32, 32, 33, 33]

    h = 0.34
    bars1 = ax1.barh(y + h / 2, burst, height=h, color=NAVY, label="50 đơn đến dồn (t = 0)")
    bars2 = ax1.barh(y - h / 2, waves, height=h, color=TEAL, label="5 đợt × 10 đơn")
    for b in bars1:
        v = int(b.get_width())
        ax1.text(v + 0.8, b.get_y() + b.get_height() / 2, f"{v}/50 ({v*2}%)", va="center", fontsize=8.4, fontweight="bold", color=NAVY)
    for b in bars2:
        v = int(b.get_width())
        ax1.text(v + 0.8, b.get_y() + b.get_height() / 2, f"{v}/50 ({v*2}%)", va="center", fontsize=8.4, fontweight="bold", color=TEAL)

    ax1.set_yticks(y)
    ax1.set_yticklabels(methods, fontsize=9)
    ax1.invert_yaxis()
    ax1.set_xlim(0, 48)
    ax1.set_xlabel("Số đơn giao đúng hạn (trên 50 đơn)", fontsize=9.2)
    ax1.set_title("A. So sánh theo hai kịch bản đến", fontsize=10.6, fontweight="bold", color=NAVY)
    ax1.grid(axis="x", linestyle=":", alpha=0.5)
    ax1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=2, fontsize=8.3, frameon=True)

    # Panel B: Priority breakdown in Burst
    urgent = np.array([10, 10, 10, 10])
    important = np.array([7, 7, 12, 9])
    normal = np.array([3, 3, 2, 3])

    ax2.barh(y, urgent, height=0.52, color=RED, label="Khẩn (/10)")
    ax2.barh(y, important, left=urgent, height=0.52, color=AMBER, label="Quan trọng (/15)")
    ax2.barh(y, normal, left=urgent + important, height=0.52, color=BLUE, label="Thường (/25)")

    for idx in range(len(methods)):
        ax2.text(urgent[idx] / 2, idx, f"{urgent[idx]}", ha="center", va="center", color="white", fontweight="bold", fontsize=8.8)
        ax2.text(urgent[idx] + important[idx] / 2, idx, f"{important[idx]}", ha="center", va="center", color="white", fontweight="bold", fontsize=8.8)
        ax2.text(urgent[idx] + important[idx] + normal[idx] / 2, idx, f"{normal[idx]}", ha="center", va="center", color="white", fontweight="bold", fontsize=8.5)
        tot = urgent[idx] + important[idx] + normal[idx]
        ax2.text(tot + 0.7, idx, f"Tổng: {tot}", ha="left", va="center", color=NAVY, fontweight="bold", fontsize=8.6)

    ax2.set_yticks(y)
    ax2.set_yticklabels(methods, fontsize=9)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 31)
    ax2.set_xlabel("Số đơn đúng hạn theo nhóm (Kịch bản Dồn)", fontsize=9.2)
    ax2.set_title("B. Biến động từng nhóm ưu tiên (Lịch Dồn)", fontsize=10.6, fontweight="bold", color=NAVY)
    ax2.grid(axis="x", linestyle=":", alpha=0.5)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=3, fontsize=8.2, frameon=True)

    fig.savefig(FIG_DIR / "fig6_baseline_ontime.png", dpi=300, bbox_inches="tight", pad_inches=0.18, facecolor="white")
    plt.close(fig)


def make_fig7_baseline_energy():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.4, 4.9), gridspec_kw={"wspace": 0.25})
    fig.suptitle("Mốc kết quả cơ sở (50 đơn, seed 85131): Điện năng trung bình & Độ trễ tính toán P95", fontsize=13.2, fontweight="bold", color=NAVY, y=0.99)

    methods = ["Greedy 1", "ALNS 1", "Greedy 2", "ALNS 2"]
    x = np.arange(len(methods))
    w = 0.34

    wh_burst = [1.92, 1.92, 1.63, 1.67]
    wh_waves = [2.21, 2.21, 2.13, 2.13]
    b1 = ax1.bar(x - w / 2, wh_burst, width=w, color=NAVY, label="50 đơn đến dồn")
    b2 = ax1.bar(x + w / 2, wh_waves, width=w, color=TEAL, label="5 đợt × 10 đơn")
    for b in [*b1, *b2]:
        v = b.get_height()
        ax1.text(b.get_x() + b.get_width() / 2, v + 0.04, f"{v:.2f}".replace(".", ","), ha="center", va="bottom", fontsize=8.3, fontweight="bold", color=NAVY)
    ax1.set_xticks(x)
    ax1.set_xticklabels(methods, fontsize=9.2)
    ax1.set_ylim(0, 2.65)
    ax1.set_ylabel("Điện năng / biên nhận (Wh)", fontsize=9.2)
    ax1.set_title("A. Điện năng trung bình mỗi biên nhận (thấp hơn là tốt hơn)", fontsize=10.3, fontweight="bold", color=NAVY)
    ax1.grid(axis="y", linestyle=":", alpha=0.5)
    ax1.legend(loc="upper right", fontsize=8.3)

    p95_burst = [2.68, 3.10, 2.88, 1.79]
    p95_waves = [0.52, 0.58, 1.00, 0.99]
    p1 = ax2.bar(x - w / 2, p95_burst, width=w, color=AMBER, label="50 đơn đến dồn")
    p2 = ax2.bar(x + w / 2, p95_waves, width=w, color=BLUE, label="5 đợt × 10 đơn")
    for b in [*p1, *p2]:
        v = b.get_height()
        ax2.text(b.get_x() + b.get_width() / 2, v + 0.06, f"{v:.2f}s".replace(".", ","), ha="center", va="bottom", fontsize=8.3, fontweight="bold", color=NAVY)
    ax2.set_xticks(x)
    ax2.set_xticklabels(methods, fontsize=9.2)
    ax2.set_ylim(0, 3.65)
    ax2.set_ylabel("Độ trễ phân đơn P95 (giây)", fontsize=9.2)
    ax2.set_title("B. Độ trễ phân đơn ở phân vị 95 (P95)", fontsize=10.3, fontweight="bold", color=NAVY)
    ax2.grid(axis="y", linestyle=":", alpha=0.5)
    ax2.legend(loc="upper right", fontsize=8.3)

    fig.savefig(FIG_DIR / "fig7_baseline_energy.png", dpi=300, bbox_inches="tight", pad_inches=0.18, facecolor="white")
    plt.close(fig)


def make_fig8_benchmark_comparison():
    bench_path = ROOT / "docs" / "project" / "benchmark_results.json"
    rows = json.loads(bench_path.read_text(encoding="utf-8"))
    by_key = {(r["scenario"], r["method"]): r for r in rows}

    scenarios = [
        ("01_priority_deadline", "01·Ưu tiên\n(5 đơn)"),
        ("05_mid_12_orders", "05·Trung bình\n(12 đơn)"),
        ("06_burst_30_a1", "06·Burst P-A1\n(30 đơn)"),
        ("07_shift_50_orders", "07·Hỗn hợp\n(50 đơn)"),
        ("dyn_midflight_urgent", "Chèn khẩn\ngiữa chuyến"),
    ]
    method_specs = [
        ("legacy_greedy", "Phương pháp cũ (Greedy + Sạc Hub)", MUTED),
        ("dpdptw_hub_charge", "D-PDPTW mới (Chỉ sạc Hub)", BLUE),
        ("dpdptw_battery_swap", "Hiện tại (D-PDPTW + Đổi pin 10 s)", TEAL),
    ]

    fig, axes = plt.subplots(2, 2, figsize=(12.8, 8.1), gridspec_kw={"hspace": 0.44, "wspace": 0.18})
    fig.suptitle(
        "Đối chứng định lượng 3 phương pháp qua 5 kịch bản vận hành Campus UTC (0 vi phạm phân cách)",
        fontsize=13.2,
        fontweight="bold",
        color=NAVY,
        y=0.985,
    )

    x = np.arange(len(scenarios))
    w = 0.25
    labels = [lbl for _, lbl in scenarios]

    panels = [
        (
            axes[0, 0],
            "A. Thời gian hoàn thành toàn bộ đơn Khẩn cấp (max_urgent_s)",
            "Thời gian (giây)",
            lambda r: r["max_urgent_s"],
            700,
            "{:.0f}s",
        ),
        (
            axes[0, 1],
            "B. Tổng số cặp đảo ngược ưu tiên (Khẩn + Quan trọng bị vượt)",
            "Số cặp đảo ngược",
            lambda r: r["inversions_urgent_vs_lower"] + r["inversions_important_vs_normal"],
            72,
            "{:.0f}",
        ),
        (
            axes[1, 0],
            "C. Makespan hoàn tất toàn bộ đơn trong ca (giây)",
            "Makespan (giây)",
            lambda r: r["makespan_s"],
            3050,
            "{:.0f}",
        ),
        (
            axes[1, 1],
            "D. Tổng thời gian UAV nằm chờ sạc tại bãi (charge_uav_s)",
            "UAV·giây nằm sạc",
            lambda r: r["charge_uav_s"],
            3050,
            "{:.0f}",
        ),
    ]

    handles = []
    for idx_panel, (ax, title, ylabel, getter, ymax, fmt) in enumerate(panels):
        for m_idx, (m_key, m_label, color) in enumerate(method_specs):
            vals = [getter(by_key[(sc, m_key)]) for sc, _ in scenarios]
            bars = ax.bar(x + (m_idx - 1) * w, vals, width=w, color=color, label=m_label, zorder=3)
            if idx_panel == 0:
                handles.append(bars[0])
            for bar, v in zip(bars, vals):
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    v + ymax * 0.015,
                    fmt.format(v),
                    ha="center",
                    va="bottom",
                    fontsize=7.3,
                    fontweight="bold",
                    color=color if color != MUTED else SLATE,
                )
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=8.4)
        ax.set_ylim(0, ymax)
        ax.set_ylabel(ylabel, fontsize=8.8)
        ax.set_title(title, fontsize=10.1, fontweight="bold", color=NAVY, pad=6)
        ax.grid(axis="y", linestyle=":", alpha=0.55, zorder=0)

    fig.legend(
        handles,
        [lbl for _, lbl, _ in method_specs],
        loc="upper center",
        bbox_to_anchor=(0.5, 0.942),
        ncol=3,
        frameon=True,
        facecolor="#F8FAFC",
        edgecolor="#CBD5E1",
        fontsize=9.1,
    )
    fig.subplots_adjust(top=0.84, bottom=0.08, left=0.06, right=0.98)
    fig.savefig(FIG_DIR / "fig8_benchmark_comparison.png", dpi=300, bbox_inches="tight", pad_inches=0.18, facecolor="white")
    plt.close(fig)


def generate_all_figures():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    _setup_plt()
    make_fig1_bilayer_flow()
    make_fig2_corridor_architecture()
    make_fig3_order_lifecycle()
    make_fig4_pdptw_example()
    make_fig5_graph_mappo()
    make_fig6_baseline_ontime()
    make_fig7_baseline_energy()
    make_fig8_benchmark_comparison()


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
    trPr = tbl.rows[0]._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))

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

    # Header row
    hdr_row = tbl.rows[0]
    hdr_trPr = hdr_row._tr.get_or_add_trPr()
    hdr_trPr.append(OxmlElement("w:tblHeader"))
    hdr_trPr.append(OxmlElement("w:cantSplit"))
    for j, text in enumerate(headers):
        cell = hdr_row.cells[j]
        cell.width = Cm(col_widths_cm[j])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        _set_cell_shading(cell, "132E49")
        _set_cell_margins(cell, top=100, bottom=100, left=100, right=100)
        p = cell.paragraphs[0]
        p.alignment = col_aligns[j] if col_aligns else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(text)
        r.bold = True
        r.font.name = "Times New Roman"
        r.font.size = Pt(10.5)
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
            _set_cell_margins(cell, top=85, bottom=85, left=100, right=100)
            p = cell.paragraphs[0]
            p.alignment = col_aligns[j] if col_aligns else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            r = p.add_run(val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(10.3)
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

    # Configure A4 page & margins
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.1)
    sec.bottom_margin = Cm(2.1)
    sec.left_margin = Cm(2.5)
    sec.right_margin = Cm(2.1)
    sec.different_first_page_header_footer = True

    # Running Header & Footer (page 2+)
    hp = sec.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hr = hp.add_run("Đề xuất nghiên cứu · Điều phối đội UAV giao hàng theo mô hình D-PDPTW hai tầng")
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

    # Default Normal style
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(11.5)

    # --- COVER / PAGE 1 ---
    p_eyebrow = doc.add_paragraph()
    p_eyebrow.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_eyebrow.paragraph_format.space_before = Pt(4)
    p_eyebrow.paragraph_format.space_after = Pt(6)
    re = p_eyebrow.add_run("ĐỀ XUẤT NGHIÊN CỨU KHOA HỌC (PHIÊN BẢN CẬP NHẬT)")
    re.bold = True
    re.font.name = "Times New Roman"
    re.font.size = Pt(11.5)
    re.font.color.rgb = RGBColor(14, 111, 115)

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(2)
    p_title.paragraph_format.space_after = Pt(6)
    rt = p_title.add_run(
        "Lập lịch, giám sát và điều phối đội UAV giao hàng\n"
        "theo mô hình D-PDPTW hai tầng trong mạng lưới hành lang bay"
    )
    rt.bold = True
    rt.font.name = "Times New Roman"
    rt.font.size = Pt(19)
    rt.font.color.rgb = RGBColor(19, 46, 73)

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_after = Pt(12)
    rs = p_sub.add_run("Trường Đại học Giao thông vận tải · Tháng 12 năm 2026\n(Cập nhật sau D-PDPTW Bi-Layer, Ưu tiên toàn cục, Trạm đổi pin 10 s & Benchmark 5 kịch bản)")
    rs.italic = True
    rs.font.name = "Times New Roman"
    rs.font.size = Pt(11)
    rs.font.color.rgb = RGBColor(71, 85, 105)

    _add_callout(
        doc,
        "Tóm tắt nghiên cứu",
        [
            "Khi nhiều đơn hàng cùng phát sinh tại một trạm giao hàng bằng máy bay không người lái (UAV) trong không phận khuôn viên hạn chế, việc ưu tiên đơn khẩn cấp hoặc ghép đơn thiếu ràng buộc chặt có thể khiến đơn thường hết hạn, gây nghẽn tại bãi đáp hoặc làm cạn pin dự phòng trên đường quay về.",
            "Từ kết quả mô phỏng sơ bộ ở đề xuất cơ sở trên bộ 50 đơn (seed 85131), việc ghép tối đa hai kiện giúp tăng tỷ lệ đúng hạn khi đơn đến dồn từ 40% (20/50) lên 48% (24/50), nhưng làm số đơn nhóm thường đúng hạn giảm từ 3/25 xuống 2/25. Đồng thời, bản cơ sở chỉ mới ghép tĩnh hai đơn trùng cả điểm lấy và điểm giao, chưa mô hình hóa đầy đủ lộ trình nhận–trả đa điểm dừng, biến thiên công suất theo khối lượng tức thời hay khóa bãi đáp độc chiếm.",
            "Để khắc phục triệt để các hạn chế đó, nghiên cứu đã nâng cấp hệ thống lên mô hình D-PDPTW (Dynamic Pickup and Delivery Problem with Time Windows) kết hợp mạng lưới hành lang bay phân tầng theo kiến trúc hai tầng cửa sổ trượt (Bi-Layer Rolling-Horizon). Tầng trên dùng Regret-2 Insertion + Pair-ALNS cùng khóa trần thời gian giao toàn cục (Khẩn cấp → Quan trọng → Bình thường); Tầng dưới dùng Prioritized Planning theo mức ưu tiên đặt chỗ hành lang, điều chỉnh vận tốc [1,8–3,0 m/s], khóa bãi độc chiếm, hậu kiểm ETA thực tế, Phản hồi năng lượng giữ dự phòng ≥ 15% và mạng lưới 11 trạm đổi pin nhanh 10 s (42 pin).",
            "Đến nay, toàn bộ 4 pha nâng cấp lõi D-PDPTW, khóa ưu tiên toàn cục tuyệt đối, mạng 11 trạm đổi pin 10 s, hệ thống giám sát Live Map 3D mật độ cao (Toàn cảnh lập lịch, tuyến bay cả đội nét đứt, Full màn 3D, bảng Trạm đổi pin, Đội UAV lên đầu cột phải), cùng 114 kiểm thử tự động (76 Python + 38 JS/contract) và benchmark đối chứng 5 kịch bản × 3 phương pháp (15 lượt chạy) đã hoàn thành. Giai đoạn tiếp theo tập trung mở rộng thống kê 30 bộ đơn độc lập (Bootstrap 95%) và đối chứng GA/Tabu/Graph-MAPPO.",
        ],
        bg="F4F8FB",
        accent="132E49",
        title_rgb=(19, 46, 73),
    )

    _p(
        doc,
        "Điều phối đa UAV · D-PDPTW · Cửa sổ trượt hai tầng (Bi-Layer Rolling-Horizon) · Regret-k Insertion · Pair-ALNS · Đặt chỗ không gian–thời gian · Khóa bãi độc chiếm · Graph-MAPPO.",
        bold_prefix="Từ khóa: ",
        after=8,
    )

    _add_callout(
        doc,
        "Tóm tắt nhanh: Những gì đã làm xong so với Proposal cũ",
        [
            "✓ Đã nâng cấp trọn vẹn lõi lập lịch sang D-PDPTW Bi-Layer Rolling-Horizon (cửa sổ trượt 10 s, Regret-2 + Pair-ALNS, tối đa 3 đơn/UAV) kèm khóa trần thời gian giao toàn cục (Khẩn cấp → Quan trọng → Bình thường).",
            "✓ Đã triển khai Tầng dưới đặt chỗ ≥ 6 m, Priority Tier Gate, hậu kiểm ETA ưu tiên, điều chỉnh 3 nấc vận tốc [1,8–3,0 m/s], khóa bãi độc chiếm, trì hoãn hub (15/30/60 s) và vòng Phản hồi pin P ∝ (m_UAV + m_e)^1,5.",
            "✓ Đã bổ sung mạng lưới 11 Trạm đổi pin tự động (P-HUB 8 pin + 10 bãi Campus 3–4 pin, tổng 42 pin), đổi nhanh 10 s tại Hub và ngay tại điểm giao/nhận khi pin ≤ 65%.",
            "✓ Đã hoàn thiện Live Map 3D & System: Toàn cảnh lập lịch, tuyến cả đội nét đứt mờ, Full màn 3D, bảng Trạm đổi pin & Tình trạng pin, biểu tượng ⚡ 3D, và tối ưu bố cục đưa Đội UAV lên đầu cột phải + nút thu gọn Cảnh báo.",
            "✓ Đã kiểm chứng tự động 114 test (76 Python OK, 12 skipped tùy chọn PyTorch/PG; 38/38 JS & hợp đồng OK) và hoàn tất Benchmark 5 kịch bản × 3 cấu hình (15 lượt chạy).",
            "→ Phần làm tiếp: Mở rộng thống kê 30 bộ đơn độc lập với Bootstrap 95% để đối chứng Greedy / D-PDPTW / GA / Tabu, tách 3 thành phần chờ và đánh giá Graph-MAPPO đa seed.",
        ],
        bg="ECFDF5",
        accent="15803D",
        title_rgb=(21, 128, 61),
    )

    # Progress comparison table
    _add_styled_table(
        doc,
        ["Thành phần", "Proposal cũ (Mốc cơ sở)", "Đã triển khai & kiểm chứng hiện tại", "Trạng thái"],
        [
            [
                "1. Đồ thị hành lang bay 3D",
                "Campus 3D chia 3 tầng (35 m, 65 m, 105 m), 3 bề rộng (6/12/18 m), giãn cách 6 m.",
                "Đồ thị kiểm định CAMPUS_CORE (2.045 nút, 3.991 cạnh, 7 bãi + 4 ô sạc H1..H4), bật phân tầng chiều bay directional_tier_bias và trục đứng riêng cho từng ô sạc.",
                "Đã xong",
            ],
            [
                "2. Tầng trên: Phân đơn & Ưu tiên toàn cục",
                "Greedy 1 kiện và ALNS 24 vòng ghép tối đa 2 kiện trùng cả bãi lấy & bãi giao; GA & Tabu dự kiến.",
                "Cửa sổ trượt ΔT = 10 s, điểm cam kết, Regret-2 + Pair-ALNS (12 vòng, ≤ 3 đơn/UAV), PRIORITY_LATENCY_WEIGHT = {20, 6, 1}, Priority Tier Gate và khóa trần thời gian giao chéo UAV (25 s / 1 s).",
                "Đã xong (trừ GA/Tabu để đối chứng)",
            ],
            [
                "3. Tầng dưới: Đặt chỗ & Hậu kiểm ETA",
                "Dijkstra cùng tuyến + lùi giờ xuất phát 0,5 s cho mỗi đơn; chưa khóa thời gian thao tác bãi cho chuỗi đa điểm.",
                "Prioritized Planning (prio_rank đầu bảng + chuyến dài trước), swept-XY ≥ 6 m + giữ 21 s, giảm tốc [1,8–3,0 m/s], Terminal Resource Locking, hậu kiểm ETA ưu tiên (+15 s), trì hoãn hub (15/30/60 s).",
                "Đã xong",
            ],
            [
                "4. Năng lượng hai chiều & Trạm đổi pin 10 s",
                "Tiêu hao tuyến tính; chỉ sạc chậm tại hub (0,05 Wh/s) gây chờ nạp lâu khi đơn đông.",
                "Công suất P ∝ (m_UAV + m_e)^1,5 + P_vertical; dự phòng 15% (4,5 Wh); Energy Feedback + khôi phục đơn to_pickup; 11 Trạm đổi pin tự động (42 pin, đổi 10 s tại Hub & điểm giao, sạc khay 0,08 Wh/s).",
                "Đã xong",
            ],
            [
                "5. Giám sát Live Map 3D & Mật độ UI",
                "Live Map xem vị trí UAV, cảnh báo và tuyến của một đơn đang chọn.",
                "Toàn cảnh lập lịch, tuyến cả đội nét đứt, Full màn 3D, bảng Trạm đổi pin + điểm ⚡ 3D, đưa Đội UAV lên đầu cột phải, nút thu gọn Cảnh báo & fallback chỉ số HUD.",
                "Đã xong",
            ],
            [
                "6. Kiểm thử & Benchmark 5 kịch bản",
                "8 lượt thử sơ bộ 50 đơn (seed 85131), chưa có bài kiểm tra áp lực burst & benchmark đối chứng.",
                "114 test đạt (76 Python OK, 38/38 JS OK); hoàn tất Benchmark 5 kịch bản × 3 cấu hình (15 lượt chạy, 0 vi phạm) chứng minh ưu tiên khẩn (-50,8%..68,3%) & giảm 84,5–100% thời gian chờ sạc.",
                "Đã xong",
            ],
            [
                "7. Mở rộng 30 seed, GA/Tabu & Graph-MAPPO",
                "Kế hoạch 6 tuần, chưa đối chứng Graph-MAPPO trên 8 lượt 50 đơn và 30 bộ đơn độc lập.",
                "Đã hoàn tất benchmark 5 kịch bản chuẩn; tiếp tục mở rộng chạy 30 bộ đơn độc lập (Bootstrap 95%) và đối chứng GA, Tabu, Graph-MAPPO đa seed.",
                "Kế hoạch tiếp theo",
            ],
        ],
        [3.1, 4.3, 6.6, 2.4],
        caption="Bảng 0. Đối chiếu chi tiết giữa Proposal cũ và trạng thái hoàn thiện hiện tại của hệ thống",
    )

    doc.add_page_break()

    # --- SECTION 1 ---
    _h1(doc, "1. Giới thiệu")

    _h2(doc, "1.1. Bối cảnh và tính cấp thiết")
    _p(
        doc,
        "Trong mô hình trạm giao hàng đa UAV tại khuôn viên đại học hoặc khu đô thị mật độ cao, các đơn hàng phát sinh rải rác theo thời gian với mức độ ưu tiên khác nhau (Khẩn, Quan trọng, Thường) và hạn giao chặt chẽ. Khi một UAV đang trên đường nhận hoặc giao một kiện hàng (ví dụ từ Tòa C đến A1), một đơn hàng mới có thể xuất hiện ở nút lân cận. Nếu bộ điều phối biết tận dụng quỹ đạo đang bay để chèn thêm điểm dừng dọc đường sau điểm cam kết, hệ thống sẽ tiết kiệm được lượt quay về trạm và rút ngắn quãng đường bay rỗng. Ngược lại, nếu chèn đơn thiếu kiểm soát, UAV có thể làm tắc nghẽn bãi đáp (nơi chỉ một UAV được phép hạ dây hoặc mở tủ tại một thời điểm), kéo trễ các đơn đang chở trên khoang hoặc tụt xuống dưới mức pin dự phòng an toàn khi bay ngược về ô sạc.",
    )
    _p(
        doc,
        "Trong thực tế công nghiệp (như cách triển khai của Antwork, Meituan và Wing), giải pháp chuẩn mực để giải quyết bài toán này là kết hợp D-PDPTW (Dynamic Pickup and Delivery Problem with Time Windows — bài toán nhận và giao hàng động có cửa sổ thời gian) trên một mạng lưới hành lang bay quy hoạch sẵn (Predefined Air Corridor Network). Thay vì để UAV tự do né tránh va chạm 3D ở mọi tọa độ — vốn rất tốn chi phí tính toán và khó đảm bảo an toàn khi mật độ bay tăng — việc chuẩn hóa không phận thành đồ thị hành lang phân tầng biến bài toán điều phối thành bài toán lập lịch, đặt chỗ khung thời gian và điều chỉnh tốc độ dọc hành lang.",
    )

    _add_callout(
        doc,
        "Giải thích dễ hiểu: Vì sao cần nâng cấp từ bài toán giao hàng cũ lên D-PDPTW trên hành lang bay?",
        [
            "• Proposal cũ chủ yếu xét: UAV xuất phát từ trạm, lấy tối đa 2 kiện trùng điểm đi và điểm đến, rồi quay về. Cách này giống như xe tải chỉ chở hàng đi cùng một tuyến cố định.",
            "• D-PDPTW cho phép linh hoạt hơn nhiều: một UAV có thể vừa giao xong kiện A rồi ghé qua điểm gần đó nhận kiện B đi giao tiếp (tối đa 3 đơn song song), miễn là luôn 'Nhận P_i trước Giao D_i', không vượt tải trọng 3,0 kg, không làm trễ đơn Khẩn và luôn đủ pin về trạm.",
            "• Kiến trúc hành lang bay giống như hệ thống đường một chiều nhiều tầng trên cao kết hợp thang máy lên xuống tại từng tòa nhà, giúp kiểm soát va chạm chính xác theo khung giờ.",
        ],
    )

    _h2(doc, "1.2. Tổng quan nghiên cứu")
    _bullet(
        doc,
        "Định tuyến động & Cửa sổ trượt [1]: ",
        "Pillac và cộng sự phân loại bài toán định tuyến động theo nhịp độ xuất hiện đơn hàng mới và cách cập nhật lời giải. Cơ chế cửa sổ trượt (Rolling-Horizon) đóng băng phần hành trình không thể quay đầu tại điểm cam kết và tái tối ưu phần lộ trình còn lại cho tập đơn mới.",
    )
    _bullet(
        doc,
        "ALNS & Regret-k cho PDPTW [2]: ",
        "Ropke và Pisinger đề xuất Tìm kiếm lân cận lớn thích nghi (ALNS) kết hợp toán tử phá hủy–sửa chữa theo cặp nhận–giao và hàm chèn Regret-k. Ý tưởng cốt lõi của Regret-k là ưu tiên gán sớm những đơn hàng 'kén UAV' (nếu lỡ mất UAV tốt nhất thì phương án tốt thứ hai sẽ đắt hơn hoặc trễ hơn rất nhiều).",
    )
    _bullet(
        doc,
        "Học tăng cường đa tác tử & Graph-MAPPO [3]–[5]: ",
        "Schulman và cộng sự đề xuất PPO cập nhật chính sách ổn định bằng vùng tin cậy cắt ngưỡng; Yu và cộng sự chứng minh hiệu quả của MAPPO trong phối hợp đa tác tử; Lin và Lee kết hợp mạng chú ý đồ thị (HGAP / Graph-MAPPO) để chính sách điều khiển bất biến theo thứ tự đánh số UAV và tự thích ứng khi quan hệ lân cận thay đổi dọc hành lang.",
    )

    _h2(doc, "1.3. Khoảng trống cần kiểm chứng")
    _p(
        doc,
        "Sau khi hoàn thiện phần mềm cho mô hình D-PDPTW hai tầng tại Campus UTC, ba câu hỏi định lượng cần được tách bạch rõ ràng trong thực nghiệm sắp tới: (1) Mức tăng tỷ lệ đúng hạn khi chuyển từ Greedy/ghép tĩnh 2 kiện sang D-PDPTW đa điểm dừng (Regret-2 + Pair-ALNS + Energy Feedback) là bao nhiêu trên các bộ đơn độc lập? (2) Trong tổng thời gian chờ của một ca, phần nào do chờ phân công, phần nào do chờ khóa bãi/ống đứng độc chiếm, và phần nào do nhường đường trên hành lang? (3) Khi giữ cố định tầng lập lịch D-PDPTW phía trên, Graph-MAPPO có giảm được thời gian chờ và số lần can thiệp an toàn so với bộ đặt chỗ theo quy tắc hoặc MAPPO thuần hay không?",
    )

    _h2(doc, "1.4. Phát biểu bài toán")
    _p(
        doc,
        "Tại mỗi chu kỳ cửa sổ trượt ΔT = 10 s (hoặc khi xuất hiện sự kiện đơn mới, UAV hoàn thành/về trạm, đóng mở cạnh hành lang), hệ thống ghi nhận trạng thái tức thời của đội bay K (vị trí, cạnh đang bay, mức pin, tải trọng trên khoang, điểm cam kết) cùng tập đơn đang chờ và các đơn đang phục vụ trên đồ thị hành lang phân tầng G = (V, E). Đầu ra là lịch dừng nhận–giao ghép cặp hợp lệ cho từng UAV, lộ trình nút–cạnh theo thời gian, mức vận tốc trên từng đoạn và bảng đặt chỗ khung thời gian bảo đảm không trùng bãi đáp, không vi phạm giãn cách 6 m và còn tối thiểu 15% pin dự phòng khi về tới ô sạc.",
    )

    _h2(doc, "1.5. Mục tiêu và câu hỏi nghiên cứu")
    _add_styled_table(
        doc,
        ["Câu hỏi nghiên cứu", "Yếu tố thay đổi khi đối chứng", "Đại lượng cần đo và so sánh"],
        [
            [
                "C1. Ghép chuỗi D-PDPTW đa điểm có vượt trội hơn đơn kiện và ghép tĩnh 2 kiện?",
                "Greedy 1 kiện, Greedy 2 kiện vs. D-PDPTW Bi-Layer (Regret-2 + Pair-ALNS)",
                "Chênh lệch tỷ lệ đúng hạn toàn ca theo hai kịch bản đến (Dồn / 5 đợt) và theo 3 nhóm ưu tiên (Khẩn, Quan trọng, Thường).",
            ],
            [
                "C2. Thuật toán tầng trên nào phù hợp nhất theo từng nhịp đến của đơn?",
                "Giữ cố định Tầng dưới D-PDPTW, thay Tầng trên: Greedy, Regret-2 + Pair-ALNS, GA, Tabu Search",
                "Tỷ lệ đúng hạn từng nhóm, điện năng trung bình Wh/biên nhận, độ trễ tính toán P95 và số lần kích hoạt Energy Feedback.",
            ],
            [
                "C3. Biểu diễn đồ thị trong Graph-MAPPO có giúp phối hợp hành lang tốt hơn?",
                "Giữ cố định tầng phân đơn, thay điều phối chuyển động: Quy tắc/Đặt chỗ, MAPPO, Graph-MAPPO",
                "Thời gian chờ (tách chờ bãi vs. chờ hành lang), tỷ lệ đúng hạn, khoảng cách nhỏ nhất và tỷ lệ can thiệp Joint Shield.",
            ],
        ],
        [4.8, 5.2, 6.4],
        caption="Bảng 1. Hệ thống câu hỏi nghiên cứu và tiêu chí đối chứng cập nhật",
    )

    _h2(doc, "1.6. Đối tượng, phạm vi và đóng góp")
    _p(
        doc,
        "Đối tượng nghiên cứu là các quyết định phân đơn, chèn đơn động, đặt chỗ hành lang, đổi pin nhanh tại trạm và điều phối chuyển động trong ca giao hàng tại Campus UTC mô phỏng với đội 4 UAV (UAV-01..UAV-04), 4 ô sạc (H1..H4) và 11 trạm đổi pin tự động (P-HUB: 8 pin + 10 bãi Campus mỗi trạm 3–4 pin, tổng 42 viên pin). Toàn bộ kết quả khoảng cách, pin và thời gian chỉ áp dụng trong phạm vi môi trường mô phỏng đã kiểm định hình học vật cản, chưa khẳng định là hành lang bay thương mại được cấp phép ngoài thực tế.",
    )
    _bullet(
        doc,
        "Đóng góp đã hoàn thành: ",
        "Xây dựng hoàn chỉnh kiến trúc D-PDPTW hai tầng theo cửa sổ trượt trên đồ thị Campus 3D (Regret-2, Pair-ALNS, khóa ưu tiên toàn cục, mô hình năng lượng hai chiều, Terminal Resource Locking, điều chỉnh vận tốc, Energy Feedback, khôi phục đơn treo, 11 trạm đổi pin 10 s), giao diện giám sát Live Map 3D tối ưu mật độ và hoàn tất bộ 114 kiểm thử tự động + benchmark 5 kịch bản (15 lượt chạy).",
    )
    _bullet(
        doc,
        "Đóng góp dự kiến tiếp theo: ",
        "Thực nghiệm đối chứng chuẩn hóa trên 30 bộ đơn độc lập kèm phân tích thống kê Bootstrap 95%, tách thành phần nút thắt cổ chai và đánh giá vai trò đồ thị tương tác trong Graph-MAPPO (công bố trung thực cả kết quả cải thiện lẫn trường hợp đánh đổi).",
    )

    # --- SECTION 2 ---
    _h1(doc, "2. Phương pháp thực hiện")

    _h2(doc, "2.1. Kiến trúc tổng thể Bi-Layer Rolling-Horizon")
    _p(
        doc,
        "Hệ thống được thiết kế theo kiến trúc tách lớp hai tầng chạy theo chu kỳ cửa sổ trượt ΔT = 10 s (hình 1). Tách biệt ranh giới giữa tiếp nhận đơn, lập lịch tầng trên, đặt chỗ tầng dưới và lá chắn thực thi giúp nhóm dễ dàng hoán đổi thuật toán (ví dụ thay Regret-2 + Pair-ALNS bằng GA hoặc Tabu) mà không làm sai lệch quy tắc an toàn bay hay hàm tính pin.",
    )
    _add_figure(doc, "fig1_bilayer_flow.png", "Hình 1. Luồng vận hành vòng lặp D-PDPTW hai tầng theo cửa sổ trượt (Bi-Layer Rolling-Horizon).")

    _h2(doc, "2.2. Môi trường Campus 3D và đồ thị hành lang bay G = (V, E)")
    _p(
        doc,
        "Không phận khuôn viên Campus UTC được rời rạc hóa thành đồ thị có hướng CAMPUS_CORE gồm 2.045 nút và 3.991 cạnh đã kiểm tra khoảng hở vật cản 3D (edge_clear). Bốn ô sạc H1..H4 đặt tách nhau tối thiểu 6 m quanh trạm chính P-HUB và kết nối lên mạng hành lang qua 4 nhánh tiếp cận riêng biệt. Bên cạnh đó, hệ thống tích hợp 11 trạm đổi pin tự động gồm P-HUB (8 pin) và 10 bãi giao/nhận tại Campus (P-A1, P-LIBRARY, P-MEDICAL, P-ENERGY mỗi trạm 4 pin; P-SPORTS, P-B, P-C, P-DORM, P-A8, P-LOGISTICS mỗi trạm 3 pin; tổng 42 viên pin), nạp lại ở 0,08 Wh/s và cho phép UAV đổi pin nhanh trong 10 s tại Hub (khi < 95%) hoặc ngay tại điểm giao/nhận (khi ≤ 65%).",
    )
    _add_figure(doc, "fig2_corridor_architecture.png", "Hình 2. Mặt cắt làn hành lang bay ngang, cụm 4 ô sạc P-HUB (A) và phân tầng độ cao kèm khóa bãi độc chiếm (B).")

    _p(
        doc,
        "Để giảm xung đột đối đầu ở các hành lang hai chiều, hệ thống bật cờ directional_tier_bias = True giúp ưu tiên tách chiều đi và chiều về sang hai tầng độ cao khác nhau (trong 3 tầng 35 m, 65 m và 105 m). Trục đứng nối từ mặt đất/mái nhà lên tầng 35 m và bãi đáp nhận/giao là tài nguyên dùng chung có nguy cơ ùn ứ cao nhất khi nhiều UAV hội tụ về cùng một tòa nhà.",
    )
    _add_figure(doc, "fig3_order_lifecycle.png", "Hình 3. Vòng đời đơn hàng hợp lệ trong mô hình D-PDPTW và cơ chế tự khôi phục đơn to_pickup bị rơi.")

    _h2(doc, "2.3. Mô hình toán học D-PDPTW trên hành lang bay")
    _p(
        doc,
        "Gọi I là tập đơn hàng hợp lệ đã nhận, K là tập 4 UAV (tải tối đa Q_k = 3,0 kg, dung lượng pin B_max = 30,0 Wh), và R_k là chuỗi điểm dừng route_stops có thứ tự của UAV k. Mỗi đơn i ∈ I có thời điểm đến a_i, hạn giao d_i, khối lượng m_i, trọng số ưu tiên PRIORITY_LATENCY_WEIGHT ∈ {20, 6, 1} (bậc ưu tiên L_i ∈ {2, 1, 0} tương ứng Khẩn, Quan trọng, Thường) và thời điểm hoàn tất giao c_i. Biến y_i = 1 nếu đơn i được giao hợp lệ không trễ hơn hạn (c_i ≤ d_i), bằng 0 trong mọi trường hợp còn lại.",
    )

    _h3(doc, "Hàm mục tiêu phân cấp & Ràng buộc thứ tự ưu tiên toàn cục")
    _add_equation(
        doc,
        "lex max ( U,  D,  −E,  −W ),        với   D = Σ_{i ∈ I} y_i",
        1,
        "Trong đó U là số đơn Khẩn đúng hạn, D là tổng số đơn đúng hạn, E là tổng điện năng toàn ca (Wh) và W là tổng thời gian chờ của đội UAV (s). Độ trễ được nhân trọng số PRIORITY_LATENCY_WEIGHT (Khẩn = 20, Quan trọng = 6, Thường = 1), kết hợp khóa trần thời gian giao toàn cục: đơn bậc thấp hơn phải có ETA muộn hơn đơn bậc cao cộng biên an toàn (25 s khác UAV, 1 s cùng UAV).",
    )

    _h3(doc, "Ràng buộc ghép cặp, thứ tự và tải trọng hai chiều")
    _add_equation(
        doc,
        "t_{p_i} + t_service + t_travel(p_i, d_i) ≤ t_{d_i}    và    0 ≤ m_e ≤ Q_k = 3,0 kg",
        2,
        "Với mỗi đơn i, điểm nhận p_i và điểm giao d_i bắt buộc nằm trên lộ trình của cùng một UAV k và p_i phải đứng trước d_i. Khác với bài toán giao một chiều, tải trọng trên khoang m_e tăng thêm +m_i khi đi qua p_i và giảm −m_i khi trả hàng tại d_i, luôn phải bảo đảm không vượt ngưỡng 3,0 kg trên bất kỳ đoạn nào.",
    )

    _h3(doc, "Mô hình công suất hai chiều và ngưỡng dự phòng pin")
    _add_equation(
        doc,
        "P(m_UAV + m_e, v_h, v_z) = c_hover · (m_UAV + m_e)^(3/2) + 0,2 · v_h² + P_vertical(m_UAV + m_e, v_z)",
        3,
        "Trong đó m_UAV = 4,0 kg, c_hover = 2,4 W/kg^1,5; thành phần thẳng đứng P_vertical dùng hệ số leo c_climb = 18,0 và hệ số hạ c_descent = 6,0. Điện năng tiêu hao trên cạnh e dài t_e giây là E_e = P · t_e / 3600 (Wh).",
    )
    _add_equation(
        doc,
        "B_k(t) ≥ F_k + H_k + R_k        (R_k = 0,15 · B_max = 4,5 Wh)",
        4,
        "Tại mọi thời điểm t, lượng pin còn lại B_k(t) phải đủ cho phần lộ trình còn lại F_k, đường về ô sạc H_k và ngưỡng dự phòng bắt buộc 15% (4,5 Wh).",
    )

    _h3(doc, "Giãn cách an toàn liên tục và Khóa bãi độc chiếm")
    _add_equation(
        doc,
        "min_{t ∈ [0, T]} ‖ p_k(t) − p_j(t) ‖₂ ≥ d_safe = 6,0 m    ∀ k ≠ j",
        5,
        "Khoảng cách Euclid giữa hai UAV bất kỳ phải đạt ít nhất 6 m trên toàn bộ quỹ đạo liên tục (kể cả nội suy giữa các giây). Đồng thời, mỗi bãi đáp nhận/giao bị khóa độc chiếm theo khung thời gian [t_arrive, t_arrive + t_service] để tại mỗi thời điểm chỉ phục vụ duy nhất một UAV.",
    )

    _add_callout(
        doc,
        "Ví dụ trực quan: Chèn đơn động, tải trọng hai chiều và ngưỡng pin 15% hoạt động ra sao?",
        [
            "Hãy xem Hình 4 bên dưới: UAV đang thực hiện đơn Khẩn 1 (nhận P1 = 1,2 kg, đã cam kết không quay đầu). Hệ thống chèn thêm đơn 2 (P2 = 0,8 kg) vào phần đuôi mở theo thứ tự: Nhận P2 → Giao D1 (Khẩn) → Giao D2 → Về H1.",
            "• Nhờ ưu tiên giao kiện Khẩn/nặng D1 trước, tải trọng trên khoang giảm nhanh từ 2,0 kg xuống 0,8 kg, qua đó giảm công suất P ∝ (4,0 + m_e)^1,5 cho các chặng còn lại.",
            "• Nếu Tầng dưới cộng thêm thời gian giảm tốc tránh xung đột khiến pin dự kiến khi về H1 tụt xuống dưới 4,5 Wh (15%), vòng Energy Feedback lập tức từ chối ghép cặp này và đẩy đơn 2 sang UAV khác.",
        ],
    )
    _add_figure(doc, "fig4_pdptw_example.png", "Hình 4. Minh họa chuỗi dừng route_stops chèn đơn động (A), biến thiên tải trọng hai chiều (B) và đường suy giảm pin (C).")

    _h2(doc, "2.4. Tầng trên: Cửa sổ trượt, Regret-2 Insertion và Pair-ALNS")
    _p(
        doc,
        "Để bảo đảm backend phản hồi mượt ngay cả khi nhận đồng loạt lô 30–50 đơn từ Excel, Tầng trên vận hành theo các bước có giới hạn thời gian rõ ràng (tổng ngân sách mỗi chu kỳ 1,2 s, trong đó Tầng trên ≤ 0,40 s):",
    )
    _bullet(
        doc,
        "Đóng băng điểm cam kết & giới hạn cửa sổ: ",
        "Giữ nguyên tiền tố đang phục vụ hoặc cạnh bay đang đi dở (locked_prefix_len); chỉ tái tối ưu phần đuôi chưa khóa với tối đa max_orders_per_uav = 3 đơn/UAV và max_window_orders = 16 đơn ưu tiên cao nhất trong cửa sổ xét.",
    )
    _bullet(
        doc,
        "Chèn đơn nhanh Regret-2 Insertion (0,25 s) & Priority Tier Gate: ",
        "Xét tuần tự Khẩn → Quan trọng → Thường kèm khóa trần thời gian giao toàn cục (khác UAV +25 s, cùng UAV +1 s). Tính độ tiếc nuối R_i = chi phí tốt thứ 2 − chi phí tốt thứ 1 để gán sớm đơn ít lựa chọn; chia đơn Khẩn/Quan trọng sang UAV rảnh trước, chặn đơn Thường cất cánh riêng khi còn đơn Khẩn và dùng Priority Tier Gate chặn tầng dưới chiếm chỗ khi đơn bậc cao khả thi còn chờ.",
    )
    _bullet(
        doc,
        "Tái tối ưu Pair-ALNS (ngân sách 0,15 s, tối đa 12 vòng): ",
        "Thực hiện tháo và chèn lại theo cặp (p_i, d_i) trên phần đuôi đơn Thường chưa khóa nhằm gộp tuyến lân cận và thả gói nặng sớm hơn, đồng thời giữ nguyên không đẩy lùi đơn Khẩn và Quan trọng.",
    )
    _bullet(
        doc,
        "Phương án đối chứng GA và Tabu Search (giai đoạn thực nghiệm tới): ",
        "Cùng chạy trong giới hạn thời gian và dùng chung Tầng dưới của D-PDPTW Bi-Layer để trả lời câu hỏi nghiên cứu C2.",
    )

    _h2(doc, "2.5. Tầng dưới: Đặt chỗ không gian–thời gian, điều chỉnh tốc độ & Phản hồi năng lượng")
    _p(
        doc,
        "Chuỗi route_stops từ Tầng trên được Tầng dưới chuyển hóa thành quỹ đạo có cam kết không va chạm trên đồ thị G qua 4 cơ chế nối tiếp:",
    )
    _bullet(
        doc,
        "1) Xếp hạng ưu tiên đặt chỗ (uav_priority): ",
        "Đặt bậc ưu tiên cao nhất (prio_rank: Khẩn → Quan trọng → Thường) lên tiêu chí số 1, tiếp đến trạng thái đang bay và chuyến có thời gian hoàn thành dài hơn đặt chỗ trước (-tier_eta), giúp đơn Khẩn dài không bị đơn ngắn đẩy lùi giờ đến.",
    )
    _bullet(
        doc,
        "2) Đặt chỗ swept-XY, Khóa bãi độc chiếm & Hậu kiểm ETA ưu tiên: ",
        "Kiểm tra va chạm liên tục ≥ 6 m kèm vùng giữ đầu cuối 21 s và khóa khung thời gian [t_arrive, t_arrive + t_service] tại bãi nhận/giao. Sau khi có quỹ đạo thực tế, hậu kiểm actual_tier_max_by_uav để gạt lại mọi đơn bậc thấp có nguy cơ về đích sớm hơn trần (+15 s khác UAV) so với đơn bậc cao.",
    )
    _bullet(
        doc,
        "3) Ba biện pháp giải quyết xung đột: ",
        "(i) Giảm tốc độ dọc hành lang theo hệ số [1,0; 0,8; 0,6] (tức 3,0 → 2,4 → 1,8 m/s); (ii) Đổi sang nhánh/tầng hành lang thay thế bằng tìm đường phạt mềm (_campus_penalized_route); (iii) Trì hoãn cất cánh tại hub theo các nấc (15, 30, 60) giây khi nhiều UAV trùng khung giờ rời P-HUB.",
    )
    _bullet(
        doc,
        "4) Phản hồi năng lượng, Mạng Trạm đổi pin 10 s & Joint Shield: ",
        "Tính lại tiêu hao pin theo công thức (3)–(4) sau khi cộng thời gian giảm tốc/chờ; nếu dưới 15%, đẩy ngược đơn về Tầng trên (tối đa min(4, |K|+1) vòng). Khi pin < 95% tại P-HUB hoặc ≤ 65% tại bãi giao, UAV đổi pin nhanh trong 10 s thay vì bay rỗng về chờ sạc chậm. Cuối cùng, Joint Shield vẫn giám sát từng giây mô phỏng.",
    )

    _h2(doc, "2.6. Điều phối chuyển động bằng Graph-MAPPO")
    _p(
        doc,
        "Để đánh giá liệu chính sách học tăng cường đa tác tử biết cấu trúc đồ thị có thể giảm thời gian chờ tốt hơn cơ chế đặt chỗ theo quy tắc ở những nút giao đông đúc hay không, đề tài tích hợp mô hình Graph-MAPPO (hình 5). Mỗi UAV đóng vai trò một đỉnh của đồ thị tương tác động; bộ mã hóa Graph Attention tổng hợp trạng thái pin, thời điểm đến nút và mức độ khẩn từ các UAV có khả năng giao cắt tuyến trong cửa sổ sắp tới.",
    )
    _add_figure(doc, "fig5_graph_mappo.png", "Hình 5. Kiến trúc học tăng cường đa tác tử Graph-MAPPO kết hợp kiểm tra an toàn Joint Shield.")

    _h2(doc, "2.7. Hệ thống giám sát và trực quan hóa vận hành thời gian thực")
    _p(
        doc,
        "Toàn bộ thuật toán điều phối được kết nối trực tiếp với dịch vụ FastAPI (backend/app.py, hỗ trợ PostgreSQL và chế độ JSON local -JsonOnly) cùng giao diện Cesium 3D tại /app/. Các tính năng giám sát đã hoàn thiện gồm: (1) Toàn cảnh lập lịch mọi đơn kèm nhãn Chèn động / Đổi tuyến / Giảm tốc / Phản hồi pin / Đổi pin; (2) Bảng Trạm đổi pin & Tình trạng pin theo dõi 11 trạm (42 pin) kèm biểu tượng ⚡ 3D trên bản đồ; (3) Hiển thị tuyến bay toàn đội nét đứt mờ (Tuyến cả đội / Xem toàn bộ đường) và chế độ Full màn 3D (Esc thoát); (4) Tối ưu mật độ hiển thị đưa Đội UAV lên đầu cột phải, bổ sung nút Thu gọn/Mở Cảnh báo và nhập lô Excel.",
    )

    _h2(doc, "2.8. Thiết kế thực nghiệm và bộ chỉ số đánh giá")
    _add_styled_table(
        doc,
        ["Nhóm tham số", "Cấu hình chuẩn Campus UTC"],
        [
            ["Đội bay & trạm", "4 UAV (UAV-01..UAV-04), P-HUB, 4 ô sạc H1..H4 (0,05 Wh/s) & 11 trạm đổi pin 10 s (42 pin, nạp 0,08 Wh/s)"],
            ["Khối lượng & pin", "UAV rỗng 4,0 kg · Tải tối đa 3,0 kg · Pin 30,0 Wh · Dự phòng 15% (4,5 Wh)"],
            ["Bộ đơn thực nghiệm", "Mốc 85131: 10 Khẩn, 15 Quan trọng, 25 Thường (hạn 1.200 s) · Benchmark mới: 5 kịch bản (5/12/30/50 đơn & chèn khẩn động)"],
            ["Hai kịch bản đến", "Lịch dồn (Burst): toàn bộ ở t = 0 s · Lịch đợt / Giữa chuyến: 5 đợt × 10 đơn hoặc chèn khẩn động tại t = 60 s"],
            ["Tham số D-PDPTW", "ΔT = 10 s (20 s ở ca 30/50 đơn) · max_orders_per_uav = 3 · Vận tốc [1,8; 3,0] m/s · d_safe = 6,0 m · Trần ưu tiên (25/1/15 s)"],
            ["Đối chứng mở rộng", "30 bộ đơn độc lập (seed riêng), Bootstrap 10.000 lần cho CI 95%; 3 seed học cho MAPPO vs. Graph-MAPPO"],
        ],
        [4.5, 11.9],
        caption="Bảng 2. Cấu hình mô phỏng chuẩn hóa và giao thức đối chứng đa seed dự kiến",
    )

    _add_equation(
        doc,
        "P = (D / |I|) × 100%        và        Ē = E / N    (N > 0)",
        6,
        "Trong đó P là tỷ lệ giao đúng hạn (báo cáo cả toàn ca và tách riêng Khẩn, Quan trọng, Thường), Ē là điện năng trung bình trên mỗi biên nhận hợp lệ N. Nếu N = 0, báo cáo Ē không xác định. Ngoài ra đo độ trễ tính toán P95 và tách tổng thời gian chờ thành 3 phần: chờ phân công, chờ khóa bãi/ống đứng và chờ xung đột hành lang.",
    )

    # --- SECTION 3 ---
    _h1(doc, "3. Kết quả đã đạt được, kết quả sơ bộ và phân tích")

    _h2(doc, "3.1. Những gì đã hoàn thiện và kiểm chứng trên hệ thống (12/2026)")
    _p(
        doc,
        "Đến thời điểm hiện tại, đề tài đã hoàn thành toàn bộ phần nâng cấp kiến trúc phần mềm cho bài toán D-PDPTW hai tầng, khóa ưu tiên toàn cục, mạng 11 trạm đổi pin tự động và giao diện Live Map mật độ cao, đồng thời vượt qua bộ kiểm thử tự động trong kho mã nguồn:",
    )
    _add_styled_table(
        doc,
        ["Hạng mục đã thực hiện", "Mô-đun chính", "Bằng chứng kiểm chứng đã chạy"],
        [
            [
                "4 pha D-PDPTW Bi-Layer & Ưu tiên toàn cục tuyệt đối",
                "core/online/pdptw.py, reservations.py, hub_workflow.py, campus.py",
                "Regret-2, Pair-ALNS, Prioritized Planning (prio_rank), khóa trần ETA toàn cục (25/1/15 s), Priority Tier Gate, Energy Feedback & Directional Tier Bias.",
            ],
            [
                "Mạng lưới 11 Trạm đổi pin tự động 10 s",
                "core/online/battery_stations.py, campus.py, hub_workflow.py",
                "42 pin (P-HUB 8 pin + 10 bãi Campus 3–4 pin), đổi nhanh 10 s tại hub (< 95%) & bãi giao (≤ 65%), tự sạc khay 0,08 Wh/s.",
            ],
            [
                "Live Map 3D tối ưu mật độ & Bảng điều hành",
                "web/index.html, HomeMonitor.js, BatteryStationsPanel.js, ScheduleOverview.js",
                "Đưa Đội UAV lên đầu cột phải, thu gọn Cảnh báo, bảng Trạm đổi pin + điểm ⚡ 3D, Toàn cảnh lịch, tuyến nét đứt cả đội & Full màn 3D.",
            ],
            [
                "Bộ kiểm thử tự động 114 test (Python & JS)",
                "tests/, scripts/checks/*.test.mjs",
                "76 test Python đạt (12 skipped tùy chọn PyTorch/PG, gồm test ưu tiên 50 đơn & đổi pin); 38/38 test JS & schema đạt; npm run build sạch.",
            ],
        ],
        [4.8, 5.2, 6.4],
        caption="Bảng 3. Tổng hợp các hạng mục phần mềm đã hoàn thiện và kết quả kiểm thử tính đến 2026-12-17",
    )

    _h2(doc, "3.2. Kết quả Benchmark đối chứng: Phương pháp cũ vs. Phương pháp hiện tại (5 kịch bản)")
    _p(
        doc,
        "Nhằm đánh giá định lượng cải thiện thực tế của kiến trúc mới, script scripts/benchmark_methods.py chạy đối chứng 3 cấu hình (Phương pháp cũ Greedy, D-PDPTW mới chỉ sạc Hub, và Phương pháp hiện tại D-PDPTW + Trạm đổi pin 10 s) trên 5 kịch bản vận hành (15 lượt chạy, d_safe = 6 m, lưu nguyên bản tại docs/project/benchmark_results.json):",
    )

    bench_rows_raw = json.loads((ROOT / "docs" / "project" / "benchmark_results.json").read_text(encoding="utf-8"))
    sc_names = {
        "01_priority_deadline": "01·Ưu tiên (5)",
        "05_mid_12_orders": "05·Trung (12)",
        "06_burst_30_a1": "06·Burst P-A1 (30)",
        "07_shift_50_orders": "07·Hỗn hợp (50)",
        "dyn_midflight_urgent": "Chèn khẩn động (19)",
    }
    m_names = {
        "legacy_greedy": "Cũ (Greedy)",
        "dpdptw_hub_charge": "D-PDPTW (Hub)",
        "dpdptw_battery_swap": "Hiện tại (+Đổi pin)",
    }
    bench_table_rows = []
    for r in bench_rows_raw:
        bench_table_rows.append([
            sc_names[r["scenario"]],
            m_names[r["method"]],
            f"{r['delivered']}/{r['total_orders']}",
            f"{r['makespan_s']}",
            f"{r['avg_delivery_s']}",
            f"{r['max_urgent_s']}",
            f"({r['inversions_urgent_vs_lower']}, {r['inversions_important_vs_normal']})",
            f"{r['charge_uav_s']}",
            f"{r['battery_swaps']} ({r['hub_swaps']}+{r['field_swaps']})",
            f"{r['dispatch_mean_ms']:.0f}",
        ])
    _add_styled_table(
        doc,
        ["Kịch bản", "Phương pháp", "Giao", "Make(s)", "TB(s)", "Khẩn(s)", "Đảo(K,Q)", "Sạc(s)", "Đổi pin", "Xử lý(ms)"],
        bench_table_rows,
        [2.6, 2.8, 1.2, 1.3, 1.3, 1.4, 1.5, 1.2, 1.6, 1.5],
        [WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT] + [WD_ALIGN_PARAGRAPH.CENTER] * 8,
        caption="Bảng 4. Đối chứng 3 phương pháp trên 5 kịch bản Campus UTC (0 vi phạm phân cách trên cả 15 lượt)",
    )
    _add_figure(doc, "fig8_benchmark_comparison.png", "Hình 8. Đối chứng 3 phương pháp: thời gian xong Khẩn cấp (A), đảo ngược ưu tiên (B), makespan (C) và nằm sạc (D).")

    _add_callout(
        doc,
        "Phân tích định lượng Benchmark: Cải thiện vượt trội & Đánh đổi trung thực",
        [
            "• Ưu tiên Khẩn cấp & Kỷ luật toàn cục: Khẩn cấp hoàn thành nhanh hơn 50,8% ở 01_priority_deadline (374 s → 184 s) và nhanh hơn 68,3% (3,16 lần) khi phát sinh khẩn giữa chuyến (578 s → 183 s, makespan giảm 42,1% từ 1264 s → 732 s). Tổng cặp đảo ngược ở ca 50 đơn giảm từ 60 cặp xuống còn 1 (ΔT = 20 s) và 0 (ΔT = 10 s).",
            "• Trạm đổi pin 10 s xóa nút thắt sạc chậm: Khi áp dụng mô hình pin 3D chặt, bản chỉ sạc Hub bị dội thời gian nằm sạc tới 1360 s (30 đơn) và 2640 s (50 đơn). Bật 11 trạm đổi pin 10 s cắt 84,5–100% thời gian nằm sạc (2640 s → 4 s), rút chuyến về hub từ 22 → 6, đưa makespan 50 đơn xuống 1656 s (nhanh hơn 14,2% so với Greedy 1930 s và 36,8% so với Hub Charge 2620 s).",
            "• Đánh đổi (Tradeoffs): Độ trễ lập lịch trung bình của D-PDPTW ở ca 30–50 đơn là 0,54–2,04 s (so với 24–200 ms của Greedy tĩnh); mô hình năng lượng 3D đo 2,81–5,62 Wh/đơn chặt hơn công thức tuyến tính cũ (1,28–2,10 Wh/đơn); và cơ chế chặn đơn thường cất cánh trước đơn khẩn khiến đơn thường hạn 120 s ở ca 01 bị hết hạn (4/5) để bảo vệ đơn khẩn (184 s).",
        ],
        bg="EDF6FA",
        accent="1D5E9B",
        title_rgb=(19, 46, 73),
    )

    _h2(doc, "3.3. Kết quả thực nghiệm cơ sở trước nâng cấp (Mốc đối chứng ban đầu seed 85131)")
    _add_callout(
        doc,
        "Lưu ý về dữ liệu cơ sở ban đầu",
        [
            "Các bảng 5, 6, 7 và Hình 6, 7 dưới đây giữ nguyên toàn bộ số liệu đã đo ở mốc đề xuất ban đầu (4 cấu hình Greedy 1, ALNS 1, Greedy 2, ALNS 2 trên bộ 50 đơn seed 85131) làm chuẩn lịch sử.",
            "Việc mở rộng chạy thống kê 30 bộ đơn độc lập kèm Bootstrap 95% trên cùng seed 85131 là nhiệm vụ trọng tâm ở Tuần 1–2 của kế hoạch tiếp theo (Mục 4.3).",
        ],
        bg="FEF3C7",
        accent="D97706",
        title_rgb=(146, 64, 14),
    )

    _add_styled_table(
        doc,
        ["Phương án cơ sở", "Dồn · Kịp hạn", "Dồn · Hết hạn", "5 đợt · Kịp hạn", "5 đợt · Hết hạn"],
        [
            ["Greedy 1 (1 kiện)", "40% (20)", "30", "64% (32)", "18"],
            ["ALNS 1 (1 kiện)", "40% (20)", "30", "64% (32)", "18"],
            ["Greedy 2 (ghép 2 kiện)", "48% (24)", "26", "66% (33)", "17"],
            ["ALNS 2 (ghép 2 kiện)", "44% (22)", "28", "66% (33)", "17"],
        ],
        [4.8, 2.9, 2.9, 2.9, 2.9],
        [WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER],
        caption="Bảng 5. Tỷ lệ đúng hạn và số đơn hết hạn — Mốc cơ sở trước nâng cấp (50 đơn, seed 85131)",
    )

    _add_styled_table(
        doc,
        ["Lịch và phương án", "Khẩn / 10", "Quan trọng / 15", "Thường / 25", "Tổng / 50"],
        [
            ["Dồn · Greedy 1", "10", "7", "3", "20"],
            ["Dồn · ALNS 1", "10", "7", "3", "20"],
            ["Dồn · Greedy 2", "10", "12", "2", "24"],
            ["Dồn · ALNS 2", "10", "9", "3", "22"],
            ["5 đợt · Greedy 1", "10", "15", "7", "32"],
            ["5 đợt · ALNS 1", "10", "15", "7", "32"],
            ["5 đợt · Greedy 2", "10", "15", "8", "33"],
            ["5 đợt · ALNS 2", "10", "15", "8", "33"],
        ],
        [5.2, 2.8, 3.0, 2.8, 2.6],
        [WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER],
        caption="Bảng 6. Số đơn đúng hạn theo nhóm ưu tiên — Mốc cơ sở",
    )
    _add_figure(doc, "fig6_baseline_ontime.png", "Hình 6. Số đơn giao đúng hạn trên 50 đơn (A) và cơ cấu theo mức ưu tiên ở kịch bản Dồn (B) — Mốc cơ sở.")

    _add_styled_table(
        doc,
        ["Phương án", "Dồn · Wh", "Dồn · Wh/đơn", "5 đợt · Wh", "5 đợt · Wh/đơn", "Dồn · P95 (s)", "5 đợt · P95 (s)"],
        [
            ["Greedy 1", "38,47", "1,92", "70,67", "2,21", "2,68", "0,52"],
            ["ALNS 1", "38,47", "1,92", "70,67", "2,21", "3,10", "0,58"],
            ["Greedy 2", "39,11", "1,63", "70,30", "2,13", "2,88", "1,00"],
            ["ALNS 2", "36,80", "1,67", "70,30", "2,13", "1,79", "0,99"],
        ],
        [3.2, 2.1, 2.4, 2.1, 2.4, 2.1, 2.1],
        [WD_ALIGN_PARAGRAPH.LEFT] + [WD_ALIGN_PARAGRAPH.CENTER] * 6,
        caption="Bảng 7. Điện năng toàn ca, điện năng mỗi biên nhận và độ trễ phân đơn P95 — Mốc cơ sở",
    )
    _add_figure(doc, "fig7_baseline_energy.png", "Hình 7. Điện năng trung bình mỗi biên nhận (A) và độ trễ phân đơn P95 (B) — Mốc cơ sở.")

    _p(
        doc,
        "Phân tích cho thấy tại kịch bản đến dồn ở mốc cơ sở, ghép 2 kiện cùng bãi nâng nhóm Quan trọng từ 7 lên 12 đơn đúng hạn (46,7% lên 80%) và giảm 15% điện năng mỗi biên nhận (1,92 xuống 1,63 Wh), nhưng nhóm Thường lại giảm từ 3/25 xuống 2/25 và vẫn còn 26/50 đơn hết hạn. Khi đơn rải theo 5 đợt, cả 4 phương án cơ sở phục vụ hết 10/10 đơn Khẩn và 15/15 đơn Quan trọng, nâng tổng lên 32–33/50 đơn. Trong cả 8 lượt cơ sở không xảy ra bế tắc hay vi phạm giãn cách (khoảng cách nhỏ nhất 11,18 m).",
    )

    _h2(doc, "3.4. Điểm nghẽn đã giải quyết và điểm nghẽn cần đo tiếp")
    _bullet(
        doc,
        "Các nút thắt kỹ thuật đã giải quyết trong mã nguồn: ",
        "(1) Khắc phục treo khóa tính toán khi nạp lô 30–50 đơn bằng ngân sách từng UAV và cache hành trình; (2) Giải quyết triệt để đảo ưu tiên toàn cục giữa các UAV; (3) Xóa nút thắt nằm sạc chậm tại hub (2640 s → 4 s ở ca 50 đơn) nhờ 11 trạm đổi pin 10 s; (4) Tối ưu mật độ hiển thị đưa Đội UAV lên đầu cột phải Live Map 3D.",
    )
    _bullet(
        doc,
        "Điểm nghẽn định lượng cần đo tiếp: ",
        "Cần tách tổng thời gian chờ wait_s thành 3 thành phần (chờ phân công, chờ khóa bãi/ống đứng, chờ hành lang) trên dữ liệu chạy 30 bộ đơn độc lập để đánh giá độ nhạy của giới hạn 3 đơn/UAV.",
    )

    # --- SECTION 4 ---
    _h1(doc, "4. Kết luận, hạn chế và kế hoạch tiếp theo")

    _h2(doc, "4.1. Đánh giá tiến độ theo câu hỏi nghiên cứu")
    _bullet(
        doc,
        "C1 & C2: ",
        "Đã hoàn thành benchmark 5 kịch bản đối chứng trực diện Greedy cũ vs. D-PDPTW Bi-Layer (+Trạm đổi pin 10 s), xác nhận ưu thế lớn về kỷ luật ưu tiên khẩn (-50,8%..68,3%), chèn đơn động và thông lượng tải cao (108,7 đơn/giờ). Giai đoạn tiếp theo mở rộng 30 bộ đơn độc lập kèm GA và Tabu Search.",
    )
    _bullet(
        doc,
        "C3: ",
        "Môi trường an toàn và kiến trúc Graph-MAPPO đã được chuẩn bị; bước đánh giá có kiểm soát (cố định tầng phân đơn D-PDPTW, huấn luyện đa seed trên cả kịch bản có sự cố đóng hành lang) sẽ cho kết luận dứt khoát về lợi ích của đồ thị tương tác.",
    )

    _h2(doc, "4.2. Hạn chế hiện tại và phạm vi diễn giải")
    _add_styled_table(
        doc,
        ["Hạn chế hiện tại", "Hệ quả khi diễn giải & hướng khắc phục"],
        [
            [
                "Đã xong benchmark 5 kịch bản (15 lượt), nhưng chưa chạy mở rộng 30 bộ đơn độc lập",
                "Cần bổ sung chạy 30 seed độc lập với khoảng tin cậy Bootstrap 95% để kết luận ý nghĩa thống kê tổng quát.",
            ],
            [
                "GA và Tabu Search chưa chạy đối chứng trong cùng harness đa seed",
                "Sẽ tích hợp GA và Tabu vào chính harness benchmark_methods.py ở Tuần 1–2.",
            ],
            [
                "Graph-MAPPO mới có các bài kiểm tra smoke/CPU",
                "Cần chạy đủ tối thiểu 3 seed huấn luyện độc lập cho MAPPO và Graph-MAPPO trước khi kết luận cho C3.",
            ],
            [
                "Chạy local dùng JSON store (-JsonOnly) và pin/khí động mô phỏng",
                "Cần đối chiếu lưu trữ PostgreSQL khi tổng hợp thí nghiệm lớn và hiệu chuẩn thông số bay/đổi pin thực tế.",
            ],
        ],
        [6.4, 10.0],
        caption="Bảng 8. Các hạn chế hiện tại và phạm vi diễn giải kết quả",
    )

    _h2(doc, "4.3. Kế hoạch thực nghiệm 6 tuần tiếp theo")
    _add_styled_table(
        doc,
        ["Thời gian", "Công việc trọng tâm", "Sản phẩm kiểm tra đầu ra"],
        [
            [
                "Tuần 1",
                "Chạy bổ sung D-PDPTW Bi-Layer (+Đổi pin) trên đúng bộ 50 đơn seed 85131 (dồn & 5 đợt) và tách 3 thành phần chờ.",
                "Bảng so sánh trực tiếp D-PDPTW Bi-Layer vs. Greedy 1/2 & ALNS 1/2; log tách chờ phân công/bãi/hành lang.",
            ],
            [
                "Tuần 2",
                "Chạy 30 bộ đơn độc lập qua Greedy, D-PDPTW Bi-Layer, GA và Tabu; tính khoảng tin cậy Bootstrap 95% (10.000 mẫu).",
                "Bộ dữ liệu CSV/JSON 30 seed × 2 lịch; biểu đồ chênh lệch đúng hạn theo nhóm ưu tiên & P95.",
            ],
            [
                "Tuần 3",
                "Đánh giá độ nhạy hành lang nhiều làn (6/12/18 m), phân tầng chiều bay và chèn sự cố đóng hành lang đột xuất.",
                "Số liệu nghẽn trục đứng, tần suất Energy Feedback, điều chỉnh tốc độ & độ phục hồi sau sự cố.",
            ],
            [
                "Tuần 4–5",
                "Huấn luyện & kiểm định MAPPO vs. Graph-MAPPO (tối thiểu 3 seed độc lập) trên cùng nền phân đơn D-PDPTW.",
                "Trọng số mô hình, đường cong học tập, log can thiệp Joint Shield & độ trễ suy luận.",
            ],
            [
                "Tuần 6",
                "Tổng hợp kiểm định C1–C3, rà soát gói tái lập kết quả (reproducibility) và hoàn thiện báo cáo nghiệm thu.",
                "Báo cáo nghiên cứu hoàn chỉnh, bộ dữ liệu đối chứng và bản trình diễn Live Map 3D.",
            ],
        ],
        [2.2, 7.6, 6.6],
        caption="Bảng 9. Tiến độ thực nghiệm và hoàn thiện đề tài trong 6 tuần tiếp theo",
    )

    _p(
        doc,
        "Chỉ đề xuất thay thế cấu hình mặc định khi khoảng tin cậy 95% của chênh lệch tỷ lệ đúng hạn toàn ca nằm hoàn toàn trên 0, số đơn Khẩn đúng hạn không suy giảm, không phát sinh lỗi vi phạm giãn cách hay tụt pin dự phòng, và phân tích rõ mức đánh đổi đối với nhóm đơn Thường.",
        bold_prefix="Quy tắc chốt phương án mặc định: ",
        after=10,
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
    generate_all_figures()
    build_docx()
    print(f"Generated figures in {FIG_DIR} and Word document at {DOCX_PATH}")
