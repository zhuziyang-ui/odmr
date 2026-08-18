# -*- coding: utf-8 -*-
"""
独立回读校验 .SDF 光线文件（与生成器解耦，用于确认文件格式正确）。
检查项：
  1. 二进制头 208 字节、Identifier=1010、单位=mm、ray_format_type=2；
  2. 光线数、总通量=1 W；
  3. 位置在金刚石体内（0<z<L，|x|<hx，|y|<hy）；
  4. 方向余弦归一 |(l,m,n)|=1；
  5. 波长在 0.61–0.84 µm；
  6. 文本文件首行头部与行数一致、且与二进制统计矩一致（<1% 偏差）。

用法： python verify_sdf.py
"""
import os
import struct

import numpy as np

import params as P


def read_binary_sdf(path):
    with open(path, "rb") as f:
        head = f.read(208)
        ident, nrays = struct.unpack_from("<i I", head, 0)
        units, = struct.unpack_from("<i", head, 136)
        fmt, flux_type = struct.unpack_from("<2i", head, 192)
        body = np.frombuffer(f.read(), dtype="<f4").reshape(-1, 8)
    return dict(ident=ident, nrays=nrays, units=units, fmt=fmt,
                flux_type=flux_type, rays=body)


def read_text_sdf(path):
    with open(path) as f:
        first = f.readline().split()
        nrays, units = int(first[0]), int(first[1])
        body = np.loadtxt(f)
    return dict(nrays=nrays, units=units, rays=body)


def check_rays(tag, rays, cfg, nrays_declared):
    x, y, z = rays[:, 0], rays[:, 1], rays[:, 2]
    l, m, n = rays[:, 3], rays[:, 4], rays[:, 5]
    flux, wl = rays[:, 6], rays[:, 7]
    L, hx, hy = cfg["path_mm"], cfg["half_x_mm"], cfg["half_y_mm"]

    ok = True
    def req(cond, msg):
        nonlocal ok
        status = "PASS" if cond else "FAIL"
        if not cond:
            ok = False
        print(f"    [{status}] {msg}")

    req(len(rays) == nrays_declared, f"光线数 {len(rays):,} == 头部声明 {nrays_declared:,}")
    req(abs(flux.sum() - P.TOTAL_FLUX_W) < 1e-3, f"总通量 = {flux.sum():.6f} W (应为 1)")
    req(z.min() > 0 and z.max() < L, f"z ∈ ({z.min():.4f}, {z.max():.4f}) ⊂ (0, {L})")
    req(np.abs(x).max() < hx and np.abs(y).max() < hy,
        f"|x|max={np.abs(x).max():.4f}<{hx}, |y|max={np.abs(y).max():.4f}<{hy}")
    norm = np.sqrt(l**2 + m**2 + n**2)
    req(np.abs(norm - 1).max() < 1e-3, f"方向余弦归一，最大偏差 {np.abs(norm-1).max():.2e}")
    req(0.61 < wl.min() and wl.max() < 0.84,
        f"波长 ∈ ({wl.min():.4f}, {wl.max():.4f}) µm")
    # 各向同性：<n> ≈ 0，<n²> ≈ 1/3
    req(abs(n.mean()) < 0.005 and abs((n**2).mean() - 1/3) < 0.005,
        f"各向同性: <n>={n.mean():+.4f}, <n²>={(n**2).mean():.4f} (理论 0, 0.3333)")
    # Beer–Lambert 一阶矩
    a, Le = P.ALPHA_532_PER_MM, L
    mean_theory = (1/a) - Le*np.exp(-a*Le)/(1-np.exp(-a*Le))
    req(abs(z.mean() - mean_theory) < 0.01 * Le,
        f"<z>={z.mean():.4f} mm vs Beer–Lambert 理论 {mean_theory:.4f} mm")
    return ok


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.path.normpath(os.path.join(here, P.OUTPUT_DIR))
    all_ok = True

    for cfg_key in ("A", "B"):
        cfg = P.CONFIGS[cfg_key]
        print(f"\n=== 配置 {cfg_key} ===")

        fbin = os.path.join(out_dir, f"NV_volume_{cfg_key}.sdf")
        d = read_binary_sdf(fbin)
        print(f"  二进制 {os.path.basename(fbin)}: Identifier={d['ident']}, "
              f"NbrRays={d['nrays']:,}, Units={d['units']}(4=mm), "
              f"format={d['fmt']}(2=spectral), flux_type={d['flux_type']}")
        hdr_ok = (d["ident"] == 1010 and d["units"] == 4 and d["fmt"] == 2
                  and d["flux_type"] == 0)
        print(f"    [{'PASS' if hdr_ok else 'FAIL'}] 头部字段")
        all_ok &= hdr_ok
        all_ok &= check_rays("bin", d["rays"], cfg, d["nrays"])

        ftxt = os.path.join(out_dir, f"NV_volume_{cfg_key}_txt.sdf")
        t = read_text_sdf(ftxt)
        print(f"  文本 {os.path.basename(ftxt)}: 首行 = {t['nrays']} {t['units']}")
        txt_ok = t["units"] == 4
        print(f"    [{'PASS' if txt_ok else 'FAIL'}] 单位标志 = 4 (mm)")
        all_ok &= txt_ok
        all_ok &= check_rays("txt", t["rays"], cfg, t["nrays"])

        # 二进制与文本的统计矩一致性
        for col, name in [(2, "<z>"), (6, "总通量")]:
            b, tt = d["rays"][:, col], t["rays"][:, col]
            vb = b.sum() if col == 6 else b.mean()
            vt = tt.sum() if col == 6 else tt.mean()
            rel = abs(vb - vt) / max(abs(vb), 1e-12)
            status = "PASS" if rel < 0.01 else "FAIL"
            all_ok &= rel < 0.01
            print(f"    [{status}] 二进制/文本 {name} 一致: {vb:.5f} vs {vt:.5f}")

    print("\n" + ("全部校验通过 ✔" if all_ok else "存在 FAIL 项，请检查！"))
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
