"""Measure two aligned PNG views. No alignment, cropping, or score-based approval."""
import argparse
import base64
import io
import json
import sys
from html import escape
from pathlib import Path

import numpy as np
from PIL import Image


def load_png(path):
    with Image.open(path, formats=["PNG"]) as image:
        if getattr(image, "is_animated", False):
            raise ValueError(f"{path}: expected a single PNG frame")
        return np.asarray(image.convert("RGBA"))


def read_mask(path, shape):
    with Image.open(path, formats=["PNG"]) as image:
        if image.mode not in ("L", "1") or getattr(image, "is_animated", False):
            raise ValueError(f"{path}: expected a single grayscale mask, white on black")
        if image.size != shape[::-1]:
            raise ValueError(f"{path}: mask and view sizes differ")
        return np.asarray(image.convert("L"))


def silhouette(view, mask, threshold):
    channel = view[..., 3] if mask is None else read_mask(mask, view.shape[:2])
    inside = channel >= threshold
    if not inside.any() or inside.all():
        raise ValueError("empty or full-frame silhouette: check alpha, masks and threshold")
    return inside


def color_stats(a, b, valid):
    count = int(valid.sum())
    if not count:
        return {"pixels": 0, "mean_abs_rgb": None}
    diff = a[..., :3][valid].astype(np.int16) - b[..., :3][valid]
    return {"pixels": count, "mean_abs_rgb": np.abs(diff).mean(axis=0).round(3).tolist()}


def measure(ref, model, masks=(None, None), threshold=128, regions=()):
    if ref.shape != model.shape:
        raise ValueError("view sizes differ: match the camera and canvas first")
    if not 1 <= threshold <= 255:
        raise ValueError("threshold must be between 1 and 255")
    a, b = (silhouette(v, m, threshold) for v, m in zip((ref, model), masks))
    common, union = a & b, a | b
    stats = {
        "size_px": list(ref.shape[1::-1]),
        "threshold": threshold,
        "intersection_px": int(common.sum()),
        "union_px": int(union.sum()),
        "iou": float(common.sum() / union.sum()),
        "extra_px": int((b & ~a).sum()),
        "missing_px": int((a & ~b).sum()),
        "common_rgb": color_stats(ref, model, common),
        "regions": {},
    }
    for name, path in regions:
        if not name or name in stats["regions"]:
            raise ValueError("region names must be nonempty and unique")
        area = read_mask(path, a.shape) >= threshold
        selected = area & union
        stats["regions"][name] = {
            "union_px": int(selected.sum()),
            **color_stats(ref, model, common & area),
        }
    return stats, a, b


def data_url(array):
    buf = io.BytesIO()
    Image.fromarray(array).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def report(ref, model, stats, a, b):
    # Label the four states of the two binary masks with a categorical palette.
    palette = np.array([[240, 243, 248], [35, 96, 210], [224, 56, 50], [46, 54, 68]], dtype="u1")
    diagram = palette[a.astype("u1") + 2 * b.astype("u1")]
    panels = "".join(
        f'<figure><figcaption>{label}</figcaption><img alt="{label}" src="{data_url(pic)}"></figure>'
        for label, pic in (("参考", ref), ("模型", model), ("轮廓差异", diagram))
    )
    raw = escape(json.dumps(stats, ensure_ascii=False, indent=2))
    return f"""<!doctype html><html lang="zh"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>模型视图对照</title><style>
body{{margin:4vw auto;padding:0 3vw;max-width:1400px;color:#243246;font:16px/1.6 system-ui}}
section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr));gap:1rem}}
figure{{margin:0}} figcaption{{font-weight:600;margin-bottom:.6rem}}
img{{width:100%;background:#dce1ea}}pre{{overflow:auto;background:#f0f3f8;padding:1rem}}
</style><h1>模型视图对照</h1><p>交并比 <b>{stats["iou"]:.2%}</b> ·
<span style="color:#bf251f">红色多出 {stats["extra_px"]:,} px</span> ·
<span style="color:#235bc0">蓝色缺少 {stats["missing_px"]:,} px</span> · 深灰为重合</p>
<section>{panels}</section>
<p>颜色只统计共同前景。mean_abs_rgb 为各通道平均绝对差（0–255）。无共同像素时为 null。
请结合镜头、姿态、光照与局部造型判断。</p><pre>{raw}</pre></html>"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference", type=Path)
    p.add_argument("model", type=Path)
    p.add_argument("--masks", type=Path, nargs=2, default=(None, None), metavar=("REF", "MODEL"))
    p.add_argument("--region", nargs=2, action="append", default=[], metavar=("NAME", "MASK"))
    p.add_argument("--threshold", type=int, default=128)
    p.add_argument("--html", type=Path, help="new HTML file with embedded previews and measurements")
    args = p.parse_args()
    try:
        ref, model = load_png(args.reference), load_png(args.model)
        stats, a, b = measure(ref, model, args.masks, args.threshold, args.region)
        if args.html:
            page = report(ref, model, stats, a, b)
            with args.html.open("x", encoding="utf-8") as f:
                f.write(page)
        print(json.dumps(stats, indent=2))
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        print(f"compare_views: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
