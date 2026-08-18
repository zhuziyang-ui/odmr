# -*- coding: utf-8 -*-
"""
生成 532 nm 正向泵浦验证用光线文件 pump_532.sdf（二进制光谱格式）。

模型：直纤维段内（锥段前 0.5 mm 处，由 NV_PUMP_VALID.ZPL 定位）的导引泵浦光：
  * 位置：半径 ≤ 纤芯半径的圆盘内均匀分布（z=0 局部平面）；
  * 方向：+z 圆锥内立体角均匀分布，半角 = asin(NA / n_core)
          （玻璃内与光纤 NA 对应的最大导引角）；
  * 波长：0.532 µm；总功率 1 W。

用法： python generate_pump_source.py
"""
import os

import numpy as np

import params as P
from generate_fluorescence_source import write_binary_sdf, sample_disk

N_RAYS = 200_000


def main():
    rng = np.random.default_rng(P.RANDOM_SEED + 42)
    r_core = P.CORE_DIAMETER_MM / 2

    x, y = sample_disk(N_RAYS, r_core * 0.995, rng)
    z = np.zeros(N_RAYS)

    # 圆锥内立体角均匀: cosθ ∈ [cosθmax, 1] 均匀
    theta_max = np.arcsin(P.PUMP_NA / P.N_CORE)
    cos_t = 1.0 - rng.random(N_RAYS) * (1.0 - np.cos(theta_max))
    sin_t = np.sqrt(1.0 - cos_t ** 2)
    phi = 2.0 * np.pi * rng.random(N_RAYS)
    l, m, n = sin_t * np.cos(phi), sin_t * np.sin(phi), cos_t

    rays = dict(x=x, y=y, z=z, l=l, m=m, n=n,
                flux=np.full(N_RAYS, 1.0 / N_RAYS),
                wl_um=np.full(N_RAYS, 0.532))

    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.path.normpath(os.path.join(here, P.OUTPUT_DIR))
    path = os.path.join(out_dir, "pump_532.sdf")
    size = write_binary_sdf(path, rays, "532nm guided pump inside 200um core, NA0.46")
    print(f"已写出 pump_532.sdf ({N_RAYS:,} rays, {size/1e6:.1f} MB), "
          f"锥半角(玻璃内) = {np.degrees(theta_max):.2f} deg")


if __name__ == "__main__":
    main()
