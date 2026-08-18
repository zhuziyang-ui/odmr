# NV 荧光收集效率仿真包 —— 启动说明（5 分钟上手）

适用：**Ansys Zemax OpticStudio 2024 R1 Premium**（非序列模式）。
目标：计算同一块 1×1×0.4 mm 金刚石在两种取向下，锥形光纤（端面 Ø85 µm，锥长 170 µm，NA 0.46）收集 NV 荧光的效率：

| 配置 | 光纤对准 | 沿光轴光程 | 系统文件（宏自动生成） |
|---|---|---|---|
| **A** face-on | 1×1 mm 面 | 0.4 mm | `NV_collect_A_faceon.zmx` |
| **B** edge-on | 1×0.4 mm 面 | 1.0 mm | `NV_collect_B_edgeon.zmx` |

荧光源为**沿泵浦轨迹分布的非相干体荧光源**：截锥抽运体 r(s)=r₀+s·tanθ_d（θ_d≈10.93°），轴向 Beer–Lambert exp(−αs)，体元 4π 各向同性发射，波长按 NV 室温谱采样——已预生成在 `.sdf` 光线文件中（配置 B 已按侧壁 TIR 物理折叠）。

---

## 第 0 步：把本文件夹整体复制到你的桌面

## 第 1 步：把三个子文件夹里的文件复制进 Zemax 数据目录

Zemax 数据目录一般是 `文档\Zemax\`（若不确定：OpticStudio 中 Setup → Project Preferences → Folders 可查看）。

| 本包子文件夹 | 复制到 |
|---|---|
| `1_复制到_SourceFiles文件夹\` 全部 `.sdf` | `文档\Zemax\Objects\Sources\Source Files\` |
| `2_复制到_Glasscat文件夹\NV_OPTICS.AGF` | `文档\Zemax\Glasscat\` |
| `3_复制到_Macros文件夹\` 全部 `.ZPL` | `文档\Zemax\Macros\` |

## 第 2 步：新建非序列文件

1. 打开 OpticStudio → **File → New**；
2. **Setup 选项卡 → Mode 组 → 点 "Non-Sequential"**，弹窗确认（界面切换为非序列模式，出现 Non-Sequential Component Editor）。

## 第 3 步：运行搭建宏（自动建好整个系统）

**Programming 选项卡 → Edit/Run（ZPL Macros 组）→ 选 `NV_BUILD_A.ZPL` → Execute**。

宏会自动完成：金刚石、锥形光纤（护套/包层/纤芯/锥段）、体荧光源、探测器、材料库、追迹设置，并保存 `NV_collect_A_faceon.zmx`（在 `文档\Zemax\Samples\` 或当前工作目录）。
运行后可打开 **Analyze → NSC 3D Layout** 查看几何。

## 第 4 步：追迹并读出收集效率

**Programming → Edit/Run → 选 `NV_TRACE_REPORT.ZPL` → Execute**。

等待数分钟（10⁶ 条源光线 + 光线分裂），文本窗口直接打印：

```
Collected power on core-end detector (W): 0.0xxxxx
Collection efficiency (source = 1 W)  :   x.xx %
```

因为源总功率归一为 1 W，**探测器功率数值 = 收集效率**。

## 第 5 步：换配置 B 重复

File → New → 切非序列模式 → 运行 `NV_BUILD_B.ZPL` → 运行 `NV_TRACE_REPORT.ZPL`。
两个数一比即得 A/B 取向的收集效率对比。

---

## 可选：532 nm 泵浦正向验证

运行 `NV_PUMP_VALID.ZPL`（宏顶部 `cfg = 1/2` 选 A/B），从纤芯正向发射 532 nm 泵浦，
用体素探测器（Detector Volume）查看**真实抽运体积**，与荧光源假设的截锥对比
（详见 GUIDE_zh.md 第 8 节）。

## 遇到问题 / 想改参数？

- 详细图文步骤、GUI 手工搭建方法、故障排查、物理解读：见 **GUIDE_zh.md**；
- 改锥尖直径（85↔90 µm）、气隙、吸收系数 α、光谱等：改 `python/params.py`
  后重新运行 `python/` 下的三个生成脚本（需要装有 numpy/matplotlib 的 Python）。

## 文件清单

```
NV_Zemax_Package/
├── README_启动说明.md              ← 本文件
├── GUIDE_zh.md                     ← 详细指南（强烈建议通读）
├── 1_复制到_SourceFiles文件夹/
│   ├── NV_volume_A.sdf             ← 配置 A 体荧光源（100 万条，二进制）
│   ├── NV_volume_A_txt.sdf         ← 配置 A 文本版（30 万条，保险用）
│   ├── NV_volume_B.sdf / NV_volume_B_txt.sdf
│   └── pump_532.sdf                ← 泵浦验证用 532 nm 光线文件
├── 2_复制到_Glasscat文件夹/
│   └── NV_OPTICS.AGF               ← 金刚石(Sellmeier)/石英芯/氟树脂包层
├── 3_复制到_Macros文件夹/
│   ├── NV_BUILD_A.ZPL / NV_BUILD_B.ZPL   ← 一键搭建
│   ├── NV_TRACE_REPORT.ZPL               ← 一键追迹+打印效率
│   └── NV_PUMP_VALID.ZPL                 ← 泵浦验证系统
└── python/                         ← 参数与生成脚本（改参数时才需要）
    ├── params.py                   ← 全部可调参数
    ├── generate_fluorescence_source.py / generate_pump_source.py
    ├── write_zemax_assets.py       ← 重新生成宏与 AGF
    ├── verify_sdf.py               ← 光线文件格式自检
    ├── postprocess_detector.py     ← 解析探测器文本导出
    └── check_plots/                ← 源分布自检图（已验证与理论一致）
```
