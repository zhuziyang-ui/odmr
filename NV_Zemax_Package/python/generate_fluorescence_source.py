# -*- coding: utf-8 -*-
"""
生成 Zemax OpticStudio 非序列 "Source File" 光线文件（.SDF）：
沿泵浦轨迹分布的非相干体荧光源（incoherent volumetric fluorescent source）。

物理模型（按用户要求）：
  * 发光区域 = 光纤 NA 在金刚石内张开的截锥形抽运体积：
        r(s) = r0 + s·tan(θ_d)，θ_d = asin(NA / n_diamond)
  * 轴向按 Beer–Lambert 衰减：每片发光功率 ∝ exp(−α·s)
  * 每个体元内为各向同性 4π 自发辐射（isotropic luminescence）
  * 波长按 NV- 室温发射谱（637 ZPL + 声子边带）随机采样（光谱格式 SDF）
  * 配置 B：截锥半径超出 0.4 mm 薄板半厚(0.2 mm)的部分，按泵浦光在
    侧壁全反射(TIR)的物理事实做镜像折叠（而非截断）。

输出（每个配置 A / B 各一组）：
  * NV_volume_X.sdf        —— 二进制光谱格式，N_RAYS_BINARY 条（主文件）
  * NV_volume_X_txt.sdf    —— 文本光谱格式，N_RAYS_TEXT 条（保险文件）
  * check_plots/NV_volume_X_check.png —— 采样分布 vs 理论曲线自检图

用法： python generate_fluorescence_source.py
"""

import os
import struct

import numpy as np

import params as P


# ------------------------------------------------------------------
# 采样函数
# ------------------------------------------------------------------
def sample_axial_beer_lambert(n, alpha, length, rng):
    """截断指数分布：pdf(s) ∝ exp(-alpha*s), s ∈ [0, L]（逆变换采样）。"""
    u = rng.random(n)
    if alpha * length < 1e-9:          # α→0 退化为均匀分布
        return u * length
    return -np.log(1.0 - u * (1.0 - np.exp(-alpha * length))) / alpha


def sample_disk(n, radius, rng):
    """半径 radius 的圆盘内均匀采样（面积加权）。"""
    r = radius * np.sqrt(rng.random(n))
    phi = 2.0 * np.pi * rng.random(n)
    return r * np.cos(phi), r * np.sin(phi)


def sample_isotropic(n, rng):
    """4π 各向同性方向余弦。"""
    cos_t = 2.0 * rng.random(n) - 1.0
    sin_t = np.sqrt(np.maximum(0.0, 1.0 - cos_t ** 2))
    phi = 2.0 * np.pi * rng.random(n)
    return sin_t * np.cos(phi), sin_t * np.sin(phi), cos_t


def fold_into_slab(y, half, n_max_folds=8):
    """把超出 |y| > half 的坐标按镜面反射折叠回 [-half, half]。
    物理依据：泵浦光在金刚石-空气侧壁发生 TIR（入射角 ≈ 79° ≫ 临界角 24.6°），
    抽运体积被侧壁折叠而非损失。"""
    y = np.asarray(y, dtype=float).copy()
    for _ in range(n_max_folds):
        over = y > half
        under = y < -half
        if not (over.any() or under.any()):
            break
        y[over] = 2.0 * half - y[over]
        y[under] = -2.0 * half - y[under]
    return np.clip(y, -half, half)


def build_spectrum_sampler():
    """由 NV 光谱表构建逆 CDF 采样器，返回 sample(n, rng) -> 波长 µm。"""
    tbl = np.array(P.NV_SPECTRUM_NM, dtype=float)
    grid_nm = np.arange(tbl[0, 0], tbl[-1, 0] + 0.25, 0.25)
    pdf = np.interp(grid_nm, tbl[:, 0], tbl[:, 1])
    pdf = np.maximum(pdf, 0.0)
    cdf = np.cumsum(pdf)
    cdf = cdf / cdf[-1]

    def sample(n, rng):
        u = rng.random(n)
        wl_nm = np.interp(u, cdf, grid_nm)
        return wl_nm / 1000.0  # µm

    return sample, grid_nm, pdf


# ------------------------------------------------------------------
# 光线集生成
# ------------------------------------------------------------------
def generate_rays(cfg_key, n_rays, rng, spectrum_sampler):
    cfg = P.CONFIGS[cfg_key]
    L = cfg["path_mm"]
    eps = P.EDGE_MARGIN_MM
    tan_td = np.tan(P.THETA_D_RAD)

    # 轴向位置（避开两端面 eps）
    s = sample_axial_beer_lambert(n_rays, P.ALPHA_532_PER_MM, L - 2 * eps, rng) + eps

    # 横向位置：半径随 s 增大的圆盘
    r_s = P.R0_MM + s * tan_td
    x, y = sample_disk(n_rays, 1.0, rng)
    x, y = x * r_s, y * r_s

    # 侧壁折叠 / 防越界（配置 B 的 0.4 mm 薄板方向需要折叠）
    hx = cfg["half_x_mm"] - eps
    hy = cfg["half_y_mm"] - eps
    if r_s.max() > hy:
        y = fold_into_slab(y, hy)
    if r_s.max() > hx:
        x = fold_into_slab(x, hx)

    # 各向同性方向
    l, m, n = sample_isotropic(n_rays, rng)

    # 波长
    if P.USE_NV_SPECTRUM:
        wl_um = spectrum_sampler(n_rays, rng)
    else:
        wl_um = np.full(n_rays, P.SINGLE_WL_UM)

    flux = np.full(n_rays, P.TOTAL_FLUX_W / n_rays)
    return dict(x=x, y=y, z=s, l=l, m=m, n=n, flux=flux, wl_um=wl_um, cfg=cfg)


# ------------------------------------------------------------------
# 写出 .SDF
# ------------------------------------------------------------------
def write_text_sdf(path, rays):
    """文本光谱格式：首行 'NbrRays 4'（4 = 单位 mm），随后每行
    x y z l m n intensity wavelength_um。"""
    n = len(rays["x"])
    cols = np.column_stack([
        rays["x"], rays["y"], rays["z"],
        rays["l"], rays["m"], rays["n"],
        rays["flux"], rays["wl_um"],
    ])
    with open(path, "w", newline="\r\n") as f:
        f.write(f"{n} 4\n")
        np.savetxt(f, cols,
                   fmt=["%.6f", "%.6f", "%.6f",
                        "%.7f", "%.7f", "%.7f",
                        "%.6e", "%.4f"])
    return os.path.getsize(path)


def write_binary_sdf(path, rays, description):
    """二进制光谱格式（ray_format_type=2）。
    头部 208 字节，布局按官方帮助 "Binary Source File format"：
      int Identifier(=1010); uint NbrRays; char Description[100];
      float SourceFlux, RaySetFlux, Wavelength;
      float InclinationBeg, InclinationEnd, AzimuthBeg, AzimuthEnd;
      long DimensionUnits(4=mm); float LocXYZ[3], RotXYZ[3], ScaleXYZ[3];
      float unused[4]; int ray_format_type(=2), flux_type(=0);
      int reserved1, reserved2;
    随后每条光线 8×float32: x y z l m n flux wavelength_um。
    OpticStudio 实际只读 NbrRays / DimensionUnits / ray_format_type / flux_type。"""
    n = len(rays["x"])
    desc = description.encode("ascii", "replace")[:99]
    desc += b"\x00" * (100 - len(desc))

    header = struct.pack("<i I", 1010, n)
    header += desc
    header += struct.pack("<3f", float(P.TOTAL_FLUX_W), float(P.TOTAL_FLUX_W), 0.0)
    header += struct.pack("<4f", 0.0, 180.0, 0.0, 360.0)   # Inclination/Azimuth（仅参考）
    header += struct.pack("<i", 4)                          # DimensionUnits = MM
    header += struct.pack("<3f", 0.0, 0.0, 0.0)             # Loc
    header += struct.pack("<3f", 0.0, 0.0, 0.0)             # Rot
    header += struct.pack("<3f", 1.0, 1.0, 1.0)             # Scale
    header += struct.pack("<4f", 0.0, 0.0, 0.0, 0.0)        # unused
    header += struct.pack("<2i", 2, 0)                      # ray_format_type=2, flux_type=0
    header += struct.pack("<2i", 0, 0)                      # reserved
    assert len(header) == 208, f"header size {len(header)} != 208"

    body = np.column_stack([
        rays["x"], rays["y"], rays["z"],
        rays["l"], rays["m"], rays["n"],
        rays["flux"], rays["wl_um"],
    ]).astype("<f4")

    with open(path, "wb") as f:
        f.write(header)
        f.write(body.tobytes())
    return os.path.getsize(path)


# ------------------------------------------------------------------
# 自检图
# ------------------------------------------------------------------
def make_check_plot(cfg_key, rays, grid_nm, pdf_nm, out_png):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    cfg = rays["cfg"]
    L = cfg["path_mm"]
    fig, axes = plt.subplots(2, 2, figsize=(11, 8.5))
    fig.suptitle(
        f"Config {cfg_key} ({cfg['label']})  —  self-check of generated source rays",
        fontsize=12)

    # (1) 轴向分布 vs Beer–Lambert 理论
    ax = axes[0, 0]
    hist, edges = np.histogram(rays["z"], bins=60, range=(0, L), density=True)
    centers = 0.5 * (edges[:-1] + edges[1:])
    ax.plot(centers, hist, "b.", ms=4, label="sampled")
    a = P.ALPHA_532_PER_MM
    theory = a * np.exp(-a * centers) / (1 - np.exp(-a * L))
    ax.plot(centers, theory, "r-", lw=1.2, label=r"$\alpha e^{-\alpha s}/(1-e^{-\alpha L})$")
    ax.set_xlabel("s along axis (mm)"); ax.set_ylabel("pdf (1/mm)")
    ax.set_title(f"axial Beer–Lambert  (alpha={a}/mm)"); ax.legend()

    # (2) r–s 散点 vs 截锥包络（+ 折叠边界）
    ax = axes[0, 1]
    idx = np.random.default_rng(0).choice(len(rays["z"]), size=min(6000, len(rays["z"])),
                                          replace=False)
    ax.plot(rays["z"][idx], rays["y"][idx], ".", ms=1.5, alpha=0.4, label="sampled y(s)")
    ss = np.linspace(0, L, 200)
    env = P.R0_MM + ss * np.tan(P.THETA_D_RAD)
    ax.plot(ss, env, "r-", lw=1.2, label=r"$\pm(r_0+s\tan\theta_d)$")
    ax.plot(ss, -env, "r-", lw=1.2)
    ax.axhline(cfg["half_y_mm"], color="g", ls="--", lw=1, label="slab wall (fold)")
    ax.axhline(-cfg["half_y_mm"], color="g", ls="--", lw=1)
    ax.set_xlabel("s (mm)"); ax.set_ylabel("y (mm)")
    ax.set_title("frustum envelope & TIR folding"); ax.legend(fontsize=8)

    # (3) 方向余弦各向同性检查
    ax = axes[1, 0]
    hist, edges = np.histogram(rays["n"], bins=40, range=(-1, 1), density=True)
    centers = 0.5 * (edges[:-1] + edges[1:])
    ax.plot(centers, hist, "b.-", ms=3, lw=0.8, label="pdf of n (=cos$\\theta$)")
    ax.axhline(0.5, color="r", lw=1.2, label="isotropic = 0.5")
    ax.set_ylim(0, 0.7); ax.set_xlabel("direction cosine n"); ax.set_ylabel("pdf")
    ax.set_title("isotropy (4$\\pi$) check"); ax.legend()

    # (4) 波长分布 vs NV 光谱
    ax = axes[1, 1]
    hist, edges = np.histogram(rays["wl_um"] * 1000, bins=80,
                               range=(grid_nm[0], grid_nm[-1]), density=True)
    centers = 0.5 * (edges[:-1] + edges[1:])
    ax.plot(centers, hist, "b.", ms=3, label="sampled")
    pdf_norm = pdf_nm / np.trapezoid(pdf_nm, grid_nm)
    ax.plot(grid_nm, pdf_norm, "r-", lw=1.2, label="NV spectrum model")
    ax.set_xlabel("wavelength (nm)"); ax.set_ylabel("pdf (1/nm)")
    ax.set_title("NV emission spectrum sampling"); ax.legend()

    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(out_png, dpi=130)
    plt.close(fig)


# ------------------------------------------------------------------
def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.path.normpath(os.path.join(here, P.OUTPUT_DIR))
    plot_dir = os.path.join(here, P.PLOT_DIR)
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(plot_dir, exist_ok=True)

    spectrum_sampler, grid_nm, pdf_nm = build_spectrum_sampler()

    print("=== 参数概要 ===")
    print(f"  锥尖直径      : {P.TIP_DIAMETER_MM*1000:.0f} um")
    print(f"  气隙          : {P.AIR_GAP_MM*1000:.0f} um")
    print(f"  r0 (入射面)   : {P.R0_MM*1000:.1f} um")
    print(f"  theta_d       : {np.degrees(P.THETA_D_RAD):.2f} deg (NA={P.PUMP_NA}, n={P.N_DIAMOND_532})")
    print(f"  alpha(532)    : {P.ALPHA_532_PER_MM}/mm")
    print(f"  光谱          : {'NV 全谱' if P.USE_NV_SPECTRUM else f'{P.SINGLE_WL_UM} um 单波长'}")

    for cfg_key in ("A", "B"):
        cfg = P.CONFIGS[cfg_key]
        L = cfg["path_mm"]
        r_end = (P.R0_MM + L * np.tan(P.THETA_D_RAD)) * 1000
        print(f"\n=== 配置 {cfg_key}: {cfg['label']} ===")
        print(f"  光程 L = {L} mm, 出射端泵浦半径 r(L) = {r_end:.0f} um"
              f"  (薄板半厚 {cfg['half_y_mm']*1000:.0f} um"
              f"{' -> 侧壁 TIR 折叠' if r_end > cfg['half_y_mm']*1000 else ''})")

        # 二进制主文件
        rng = np.random.default_rng(P.RANDOM_SEED)
        rays = generate_rays(cfg_key, P.N_RAYS_BINARY, rng, spectrum_sampler)
        fbin = os.path.join(out_dir, f"NV_volume_{cfg_key}.sdf")
        size = write_binary_sdf(fbin, rays,
                                f"NV volumetric source cfg {cfg_key} {cfg['label']}")
        print(f"  已写出 {os.path.basename(fbin)}  ({P.N_RAYS_BINARY:,} rays, "
              f"{size/1e6:.1f} MB, binary spectral)")

        make_check_plot(cfg_key, rays, grid_nm, pdf_nm,
                        os.path.join(plot_dir, f"NV_volume_{cfg_key}_check.png"))

        # 文本保险文件（独立随机流）
        rng2 = np.random.default_rng(P.RANDOM_SEED + 1)
        rays_t = generate_rays(cfg_key, P.N_RAYS_TEXT, rng2, spectrum_sampler)
        ftxt = os.path.join(out_dir, f"NV_volume_{cfg_key}_txt.sdf")
        size = write_text_sdf(ftxt, rays_t)
        print(f"  已写出 {os.path.basename(ftxt)}  ({P.N_RAYS_TEXT:,} rays, "
              f"{size/1e6:.1f} MB, text spectral)")

        # 能量守恒自检
        assert abs(rays["flux"].sum() - P.TOTAL_FLUX_W) < 1e-6
        assert abs(rays_t["flux"].sum() - P.TOTAL_FLUX_W) < 1e-6

    print("\n完成。自检图见 python/check_plots/，请确认分布与理论一致。")


if __name__ == "__main__":
    main()
