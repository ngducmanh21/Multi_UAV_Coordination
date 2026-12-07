"""Publish measured results and fixed inference weights, never synthetic metrics."""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import statistics
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    import torch
    from core.online.learning import load_policy, evaluate
    from core.online.environment import ENGINE_VERSION
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    torch.set_num_threads(1)
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=Path("runs/acceptance-training"))
    opts = parser.parse_args()
    output = Path("docs/online/acceptance-results")
    output.mkdir(parents=True, exist_ok=True)
    Path("models").mkdir(exist_ok=True)
    methods = ("ippo-mlp", "mappo-mlp", "mappo-gnn")
    results, provenance = [], []
    figure, axes = plt.subplots(1, 3, figsize=(12, 3.6), sharey=True)
    for method_index, method in enumerate(methods):
        for seed in (1, 2, 3):
            folder = opts.input / f"{method}-seed{seed}"
            config = json.loads((folder / "config.json").read_text())
            report = json.loads((folder / "benchmark.json").read_text())
            if (
                config["engine_version"] != ENGINE_VERSION
                or report["engine_version"] != ENGINE_VERSION
            ):
                raise ValueError("Refuse to publish stale engine benchmark")
            history = list(csv.DictReader((folder / "learning.csv").open()))
            assert int(history[-1]["update"]) == config["updates"]
            digest = hashlib.sha256((folder / "best.pt").read_bytes()).hexdigest()
            assert digest == report["checkpoint_sha256"]
            provenance.append(
                dict(
                    method=method,
                    training_seed=seed,
                    checkpoint_sha256=digest,
                    config=config,
                )
            )
            for dynamic in (False, True):
                for row in report["policy_dynamic" if dynamic else "policy"]:
                    results.append(
                        dict(
                            experiment="primary",
                            method=method,
                            training_seed=seed,
                            **row,
                        )
                    )
                if method_index == 0 and seed == 1:
                    for row in report["heuristic_dynamic" if dynamic else "heuristic"]:
                        results.append(
                            dict(
                                experiment="primary",
                                method="heuristic",
                                training_seed=0,
                                **row,
                            )
                        )
            points = [r for r in history if r["validation_completion"]]
            axes[method_index].plot(
                [int(r["env_steps"]) for r in points],
                [float(r["validation_completion"]) * 100 for r in points],
                marker="o",
                label=f"seed {seed}",
            )
        axes[method_index].set(title=method, xlabel="Environment steps", ylim=(0, 100))
        axes[method_index].grid(alpha=0.25)
        axes[method_index].legend(fontsize=8)
    axes[0].set_ylabel("Validation delivery (%)")
    figure.suptitle("CPU pilot: curriculum 2 → 4 UAVs; no convergence claim")
    figure.tight_layout()
    figure.savefig(output / "learning-curves.png", dpi=160)
    plt.close(figure)
    # Predeclared seed 1, not selected using test outcomes. This is exploratory.
    for name, map_id, uavs, orders, dispatcher in (
        ("alns", "grid", 4, 12, "alns"),
        ("unseen-map", "detour", 4, 12, "greedy"),
        ("scale-8", "grid", 8, 50, "greedy"),
    ):
        for method in ("heuristic", *methods):
            model = (
                None
                if method == "heuristic"
                else load_policy(opts.input / f"{method}-seed1/best.pt")[0]
            )
            for row in evaluate(
                model,
                [30001, 30002, 30003],
                orders,
                True,
                uavs=uavs,
                map_id=map_id,
                dispatcher=dispatcher,
            ):
                results.append(
                    dict(
                        experiment=name,
                        method=method,
                        training_seed=0 if model is None else 1,
                        **row,
                    )
                )
            print(f"Evaluated {name}: {method}", flush=True)
    payload = dict(
        created_at=datetime.now(timezone.utc).isoformat(),
        engine_version=ENGINE_VERSION,
        provenance=provenance,
        results=results,
    )
    (output / "results.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )
    with (output / "results.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)
    lines = [
        "# Kết quả nghiệm thu phần mềm",
        "",
        "Đây là lượt CPU nhỏ để kiểm chứng pipeline, không phải bằng chứng hội tụ. Mỗi phương pháp có 3 seed training, cùng dispatcher greedy, model năng lượng và safety shield. Cấu hình đầy đủ, hash và mọi run thất bại nằm trong JSON/CSV bên cạnh.",
        "",
        f"Engine: `{ENGINE_VERSION}`. Khởi tạo actor bằng behavior cloning nếu config có `warmstart`; ngân sách và seed riêng được lưu trong provenance. Sau đó chạy PPO thực; inference không thay bằng heuristic.",
        "",
        "Primary: validation 10001–10003 chọn checkpoint, test cố định 40001–40003 chỉ dùng đánh giá. Bảng primary lấy mean ± sample SD của trung bình từng training seed; heuristic dùng mean ± SD giữa ba test seed. Bộ thăm dò ALNS/map khác/8 UAV dùng training seed 1 cố định và test 30001–30003; chưa đủ kết luận tổng quát hóa.",
        "",
        "Đội 8 UAV giới hạn tối đa 4 chuyến hoạt động đồng thời trên lưới; không phải 8 UAV bay cùng lúc. Xem [thiết kế core](CORE_V4.md) về giới hạn admission, pin và reservation.",
        "",
        "| Nhóm | Policy | Giao được (%) | Hoàn tất / số run | Bế tắc | Vi phạm | Can thiệp (%) |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for experiment in ("primary", "alns", "unseen-map", "scale-8"):
        for dynamic in (False, True) if experiment == "primary" else (True,):
            for method in ("heuristic", *methods):
                selected = [
                    r
                    for r in results
                    if r["experiment"] == experiment
                    and r["dynamic"] == dynamic
                    and r["method"] == method
                ]
                values = (
                    [
                        statistics.mean(
                            r["completion_rate"]
                            for r in selected
                            if r["training_seed"] == s
                        )
                        for s in (1, 2, 3)
                    ]
                    if experiment == "primary" and method != "heuristic"
                    else [r["completion_rate"] for r in selected]
                )
                label = experiment + (" động" if dynamic else " tĩnh")
                lines.append(
                    f"| {label} | {method} | {100 * statistics.mean(values):.1f} ± {100 * statistics.stdev(values):.1f} | {sum(r['status'] == 'completed' for r in selected)} / {len(selected)} | {sum(r['deadlock_count'] for r in selected)} | {sum(r['separation_violation_steps'] for r in selected)} | {100 * statistics.mean(r['intervention_rate'] for r in selected):.1f} |"
                )
    lines += [
        "",
        "![Validation curves](acceptance-results/learning-curves.png)",
        "",
        "Đường validation ngắn không đủ suy ra hội tụ. Learning CSV còn lưu reward, loss, entropy, throughput, thời gian update và bộ nhớ GPU (0 trong lượt CPU). Resume giữ optimizer/RNG nhưng tạo rollout mới; không tuyên bố tiếp tục bitwise.",
        "",
        "Chạy mở rộng giữ shield bật: số vi phạm bằng 0 không chứng minh policy tự an toàn. Bế tắc là 30 giây không di chuyển/phục vụ khi còn UAV có đích. Tỷ lệ can thiệp chia cho mọi agent-step. KPI năng lượng, chờ, makespan (chỉ khi completed), unserved, inference và replan latency có trong CSV; không loại các run failed/truncated.",
        "",
        "Bản cũ `SMOKE_BENCHMARK.md` thuộc engine/observation cũ và ngân sách khác; không so trực tiếp để tuyên bố cải thiện. NVIDIA chưa được truy cập nên chưa có số đo CUDA.",
    ]
    Path("docs/online/ACCEPTANCE_RESULTS.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    manifest = {}
    for name, method in (("mappo", "mappo-mlp"), ("gnn-mappo", "mappo-gnn")):
        source = opts.input / f"{method}-seed1/best.pt"
        checkpoint = torch.load(source, map_location="cpu", weights_only=True)
        compact = {
            k: checkpoint[k]
            for k in (
                "state_dict",
                "spec",
                "observation_version",
                "env_steps",
                "seed",
                "commit",
                "training_config",
            )
        }
        target = Path("models") / (name + ".pt")
        torch.save(compact, target)
        manifest[name] = dict(
            file=target.name,
            sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
            source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
            seed=1,
            env_steps=checkpoint["env_steps"],
            experimental=True,
            engine_version=ENGINE_VERSION,
            warmstart=checkpoint["training_config"].get("warmstart"),
        )
    Path("models/manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("Report and fixed inference checkpoints ready", flush=True)


if __name__ == "__main__":
    main()
