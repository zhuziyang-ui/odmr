# -*- coding: utf-8 -*-
"""
解析 OpticStudio Detector Viewer 导出的文本文件，计算收集效率与统计误差。

用法：
  1. 在 OpticStudio 中：Analyze → Detector Viewer，Settings 里 Detector
     选 "7: collection detector (core end)"；
  2. 窗口左上角 → Text 标签页（或右键 → Copy Text / Save Text As），
     把文本保存为 detector7.txt；
  3. 运行： python postprocess_detector.py detector7.txt

说明：源文件总功率归一为 1 W，因此探测器总通量（W）在数值上等于收集效率。
脚本兼容中英文界面导出的常见字段（Total Power / Total flux / 总功率）。
"""
import re
import sys


PATTERNS = [
    r"Total\s+flux\s*(?:in\s+position\s+space)?\s*[:：]\s*([0-9.eE+-]+)\s*W",
    r"Total\s+Power\s*[:：]\s*([0-9.eE+-]+)\s*W",
    r"总功率\s*[:：]\s*([0-9.eE+-]+)",
    r"Peak\s+Irradiance",  # 哨兵：说明确实是 Detector Viewer 文本
]

HIT_PATTERNS = [
    r"Total\s+(?:number\s+of\s+)?(?:hits|rays)\s*[:：]\s*([0-9,]+)",
    r"击中光线总数\s*[:：]\s*([0-9,]+)",
]


def main(path):
    text = open(path, encoding="utf-8", errors="replace").read()

    power = None
    for pat in PATTERNS[:3]:
        m = re.search(pat, text, flags=re.I)
        if m:
            power = float(m.group(1))
            break
    if power is None:
        print("未找到总功率字段。请确认这是 Detector Viewer 的文本导出；")
        print("也可以直接读取 Detector Viewer 窗口下方标注的 Total Power。")
        return 1

    print(f"探测器总通量  : {power:.6e} W")
    print(f"收集效率      : {power*100:.4f} %   （源总功率 = 1 W）")

    for pat in HIT_PATTERNS:
        m = re.search(pat, text, flags=re.I)
        if m:
            n = int(m.group(1).replace(",", ""))
            if n > 0:
                rel = 100.0 / n ** 0.5
                print(f"击中光线数    : {n:,} → 统计相对误差 ≈ ±{rel:.2f}%")
            break
    else:
        print("（未找到击中光线数；统计误差可按 1/√N_hits 估算）")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        raise SystemExit(2)
    raise SystemExit(main(sys.argv[1]))
