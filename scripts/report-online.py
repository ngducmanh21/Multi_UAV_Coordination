"""Re-evaluate saved policies and publish a reproducible, explicitly limited report."""

import csv
import hashlib
import json
from pathlib import Path
import statistics
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    import torch
    from core.online.learning import evaluate, load_policy

    torch.set_num_threads(1)
    output = ROOT / "docs/online/results"
    output.mkdir(parents=True, exist_ok=True)
    configs = [("ippo", "mlp"), ("mappo", "mlp"), ("mappo", "gnn")]
    rows, provenance = [], []
    evaluation_hash = hashlib.sha256(
        (ROOT / "core/online/environment.py").read_bytes()
    ).hexdigest()
    for dynamic in (False, True):
        for result in evaluate(None, [20001, 20002, 20003], 12, dynamic):
            rows.append(dict(method="heuristic", training_seed=0, **result))
    curves = []
    for algorithm, model in configs:
        for seed in (1, 2, 3):
            name = f"{algorithm}-{model}-seed{seed}"
            folder = ROOT / "runs/training" / name
            config = json.loads((folder / "config.json").read_text())
            history = list(csv.DictReader((folder / "learning.csv").open()))
            if "--wait" in sys.argv:
                deadline = time.monotonic() + 1800
                while (
                    len(history) != config["updates"] or "source_sha256" not in config
                ):
                    if time.monotonic() > deadline:
                        raise TimeoutError(f"Training did not finish: {name}")
                    time.sleep(5)
                    config = json.loads((folder / "config.json").read_text())
                    history = list(csv.DictReader((folder / "learning.csv").open()))
            assert len(history) == config["updates"] == 30, (
                f"Incomplete training: {name}"
            )
            policy, checkpoint = load_policy(folder / "best.pt")
            digest = hashlib.sha256((folder / "best.pt").read_bytes()).hexdigest()
            provenance.append(
                dict(
                    name=name,
                    checkpoint_sha256=digest,
                    selected_env_steps=checkpoint["env_steps"],
                    config=config,
                )
            )
            for dynamic in (False, True):
                for result in evaluate(policy, [20001, 20002, 20003], 12, dynamic):
                    rows.append(
                        dict(
                            method=f"{algorithm}-{model}", training_seed=seed, **result
                        )
                    )
            for row in history:
                if row["validation_completion"]:
                    curves.append(
                        (
                            f"{algorithm}-{model}",
                            seed,
                            int(row["env_steps"]),
                            float(row["validation_completion"]),
                        )
                    )
            print(f"Evaluated {name}", flush=True)
    payload = dict(
        evaluation_environment_sha256=evaluation_hash,
        provenance=provenance,
        results=rows,
    )
    (output / "smoke.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    with (output / "smoke.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    lines = [
        "# Kiểm chứng pipeline local — chưa phải kết quả nghiên cứu",
        "",
        "Ngày 04/12/2026. CPU, 4 UAV, 12 đơn ban đầu, lưới 4×4, horizon 240 giây. Mỗi cấu hình học chạy 3 seed; mỗi seed 30 updates × 128 = 3.840 bước môi trường (11.520 bước/phương pháp). Checkpoint chọn bằng validation 10001–10003, đánh giá riêng test 20001–20003. Kịch bản động thêm đơn ở giây 15, đóng cạnh 5–6 ở giây 25 và giảm tốc UAV-01 ở giây 35.",
        "",
        "Bảng lấy trung bình 3 test seed trong từng training seed, sau đó mean ± sample SD của 3 training seed. Heuristic chỉ chạy 3 test seed một lần; SD ghi là độ phân tán giữa test seed, không tương đương SD của mô hình học. Đúng hạn chia cho toàn bộ đơn. Vi phạm là tổng cặp-UAV/bước; can thiệp chia trên tất cả agent-step kể cả bước buộc WAIT.",
        "",
        "| Kịch bản | Phương pháp | Giao được (%) | Đúng hạn (%) | Can thiệp (%) | Vi phạm | Run hoàn tất / tổng |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for dynamic in (False, True):
        for method in ("heuristic", "ippo-mlp", "mappo-mlp", "mappo-gnn"):
            selected = [
                r for r in rows if r["dynamic"] == dynamic and r["method"] == method
            ]
            cells = []
            for metric in ("completion_rate", "on_time_rate", "intervention_rate"):
                values = (
                    [r[metric] for r in selected]
                    if method == "heuristic"
                    else [
                        statistics.mean(
                            r[metric] for r in selected if r["training_seed"] == s
                        )
                        for s in (1, 2, 3)
                    ]
                )
                cells.append(
                    f"{100 * statistics.mean(values):.1f} ± {100 * statistics.stdev(values):.1f}"
                )
            lines.append(
                f"| {'Động' if dynamic else 'Tĩnh'} | {method} | {' | '.join(cells)} | {sum(r['separation_violation_steps'] for r in selected)} | {sum(r['status'] == 'completed' for r in selected)} / {len(selected)} |"
            )
    lines += [
        "",
        "Mô hình học chưa vượt heuristic trong lượt thử ngắn. Không dùng kết quả này để tuyên bố hội tụ, an toàn tuyệt đối hoặc Graph-MAPPO tốt hơn MAPPO. Tỷ lệ can thiệp cao cho thấy policy còn phụ thuộc reservation; failed/truncated đều giữ trong thống kê. Heuristic cũng có thể hết năng lượng hoặc không phục vụ hết đơn.",
        "",
        "![Validation completion](results/validation.svg)",
        "",
        "Đường validation chỉ có 2 mốc/seed; không phải learning curve đủ dài để kết luận. CSV đầy đủ reward/loss/entropy nằm trong gói checkpoint. JSON/CSV kết quả giữ status, năng lượng, elapsed, makespan, khoảng cách và latency; latency CPU trong lúc máy làm nhiều việc chỉ có giá trị tham khảo.",
        "",
        "Provenance trong `results/smoke.json` lưu commit/hash mã training theo từng lượt và hash environment dùng đánh giá lại. Bản đánh giá đã sửa tiêu hao năng lượng khi giảm tốc giữa cạnh: cạnh đang bay giữ tốc độ cũ. Training tĩnh không có sự kiện này. Checkpoint và token không đưa lên Git.",
        "",
        "Tái tạo báo cáo sau khi có đủ 9 folder: `.venv/Scripts/python.exe scripts/report-online.py`. Chạy NVIDIA theo `IMPLEMENTATION.md`; cần tăng ngân sách, cải thiện reward/dispatch và đánh giá đa bản đồ trước nghiệm thu.",
    ]
    (ROOT / "docs/online/SMOKE_BENCHMARK.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="900" height="370" viewBox="0 0 900 370"><rect width="900" height="370" fill="#f8fafc"/><g font-family="sans-serif" fill="#17243b"><text x="30" y="30" font-size="18">Validation completion — short CPU pilot (0–100%)</text>'
    ]
    for i, method in enumerate(("ippo-mlp", "mappo-mlp", "mappo-gnn")):
        x = 55 + i * 290
        svg.append(
            f'<text x="{x}" y="65">{method}</text><path d="M{x} 90V290H{x + 220}" fill="none" stroke="#94a3b8"/>'
        )
        for seed, color in ((1, "#2563eb"), (2, "#059669"), (3, "#ea580c")):
            pts = [
                (x + steps / 3840 * 220, 290 - value * 200)
                for m, s, steps, value in curves
                if m == method and s == seed
            ]
            points = " ".join(f"{a:.1f},{b:.1f}" for a, b in pts)
            svg.append(
                f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2"/>'
            )
            for a, b in pts:
                svg.append(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="4" fill="{color}"/>')
            svg.append(
                f'<text x="{x + (seed - 1) * 75}" y="340" font-size="12" fill="{color}">Seed {seed}</text>'
            )
        svg.append(
            f'<text x="{x}" y="310" font-size="12">0</text><text x="{x + 140}" y="310" font-size="12">3,840 steps</text>'
        )
    svg.append("</g></svg>")
    (output / "validation.svg").write_text("".join(svg), encoding="utf-8")
    with zipfile.ZipFile(
        ROOT / "runs/graph-mappo-local-handoff.zip", "w", zipfile.ZIP_DEFLATED
    ) as z:
        for algorithm, model in configs:
            for seed in (1, 2, 3):
                folder = ROOT / "runs/training" / f"{algorithm}-{model}-seed{seed}"
                for filename in ("best.pt", "last.pt", "config.json", "learning.csv"):
                    path = folder / filename
                    z.write(path, path.relative_to(ROOT))
        for path in (ROOT / "docs/online").rglob("*"):
            if path.is_file():
                z.write(path, path.relative_to(ROOT))
    print("Report and checkpoint bundle ready.")


if __name__ == "__main__":
    main()
