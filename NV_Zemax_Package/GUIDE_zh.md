# NV 荧光收集效率仿真 —— 详细指南

（配合 `README_启动说明.md` 使用；本文假定你从未用过 Zemax OpticStudio。）

---

## 1. 模型与物理假设（先读，知道自己在算什么）

**问题**：532 nm 从锥形光纤锥尖注入 1×1×0.4 mm 金刚石，NV 系综荧光由**同一根锥纤**收回。求两种取向的收集效率：

- **配置 A（face-on）**：光纤 ⊥ 1×1 mm 面，轴向光程 L = 0.4 mm；
- **配置 B（edge-on）**：光纤 ⊥ 1×0.4 mm 面，L = 1.0 mm，金刚石成薄板波导。

**荧光源建模**（不是点源、不是贴面朗伯源，而是体源）：

| 属性 | 模型 | 备注 |
|---|---|---|
| 发光区域 | 截锥抽运体 r(s) = r₀ + s·tanθ_d | r₀ = 锥尖半径 42.5 µm + 气隙发散 ≈ 45.1 µm；θ_d = asin(NA/n_diamond) = asin(0.46/2.426) ≈ **10.93°** |
| 轴向权重 | Beer–Lambert：每片功率 ∝ exp(−αs) | 默认 α = 0.1 /mm（= 1 /cm，弱吸收，可改） |
| 体元发射 | 各向同性 4π 自发辐射 | 非相干，光线方向均匀分布于全立体角 |
| 波长 | NV⁻ 室温谱（637 nm ZPL + 声子边带至 ~800 nm）逐光线随机采样 | 光谱格式 .SDF，可切单波长 |
| **配置 B 特有** | 截锥在 s ≈ 0.8 mm 处半径 238 µm > 薄板半厚 200 µm，泵浦光在侧壁**全反射折叠**（入射角 ≈ 79° ≫ 临界角 24.4°） | 采样点按镜像折叠回板内，不是截断 |

以上全部实现于预生成的光线文件 `NV_volume_A.sdf / NV_volume_B.sdf`（各 10⁶ 条，总功率归一 1 W）。分布已用独立脚本回读校验，并有自检图（`python/check_plots/`）证明与理论逐条吻合。

**收集效率定义**：进入 200 µm 纤芯、经锥段与直纤维段（3 mm，包层外为吸收护套 = 模式剥离器）后仍被导引、到达纤芯末端探测器的功率 ÷ 源总功率（1 W）。即**只统计真正被光纤导引带走的光**，包层光与泄漏光被剥离。

**其他假设**：金刚石六面抛光、无镀膜、周围空气；锥尖与金刚石间气隙 5 µm、无倾斜、共轴；折射率按附图2（芯 1.458 / 包层 1.353 / 锥体 1.458），金刚石用 Sellmeier 色散；追迹开启偏振（菲涅尔损耗、TIR 精确处理）与光线分裂；不考虑荧光再吸收与表面散射。

> ⚠ 两处与附图/正文的差异，均做成可改参数：
> 1. 锥尖端面：正文 85 µm，附图 90 µm（与 17.7891°、170 µm 自洽的是 ~91 µm）。**默认 85 µm**。
> 2. 由折射率算出的理论 NA = √(1.458²−1.353²) ≈ 0.543 > 标称 0.46。默认按折射率物理建模；若要严格 NA=0.46，把包层折射率改为 1.3838（见第 9 节）。

---

## 2. 文件安装

Zemax 数据文件夹默认在 `C:\Users\<你>\Documents\Zemax\`。
不确定时：OpticStudio → **Setup → Project Preferences → Folders**，看 "Objects"、"Macros"、"Glass" 各项路径。

| 复制内容 | 目标位置 | 作用 |
|---|---|---|
| `1_…\*.sdf`（5 个文件） | `Documents\Zemax\Objects\Sources\Source Files\` | 体荧光源 / 泵浦光线文件 |
| `2_…\NV_OPTICS.AGF` | `Documents\Zemax\Glasscat\` | 金刚石/石英/氟包层材料 |
| `3_…\*.ZPL`（4 个文件） | `Documents\Zemax\Macros\` | 一键搭建 / 追迹宏 |

> 路径里有中文用户名一般没问题；但 `.sdf` 文件名请勿改动（宏里按名字引用）。

---

## 3. 新建非序列文件

1. 打开 OpticStudio（Premium 授权包含非序列模式）。
2. **File → New**（新文件默认是序列模式）。
3. 功能区 **Setup 选项卡**，最左边 **Mode 组**，点 **Non-Sequential**；弹出确认对话框选 OK。
4. 确认界面出现 **Non-Sequential Component Editor**（NCE，对象编辑表格）——说明已在非序列模式。

---

## 4. 运行搭建宏

1. 功能区 **Programming 选项卡 → ZPL Macros 组 → Edit/Run**。
2. 在宏列表选 `NV_BUILD_A.ZPL`（看不到就点刷新，或确认宏已复制到 Macros 文件夹）。
3. 点 **Execute**。1–2 秒完成，文本窗口出现 "Config A built OK…"。

宏建立的对象表（NCE 中应看到）：

| # | 对象 | 类型 | 位置 z (mm) | 材料 | 关键参数 |
|---|---|---|---|---|---|
| 1 | 金刚石 | Rectangular Volume | 0 | DIAMOND_NV | A: 0.5/0.5 半宽 × 0.4 长；B: 0.5/0.2 × 1.0 |
| 2 | 体荧光源 | Source File（Comment=NV_volume_X.sdf） | 0 | —（Inside Of = 1） | 分析光线 10⁶，功率 1 W |
| 3 | 吸收护套 | Cylinder Volume | −3.175 | ABSORB | R0.135 × 3.0（模式剥离器） |
| 4 | 包层 | Cylinder Volume | −3.175 | FLUORO_CLAD | R0.115 × 3.0 |
| 5 | 纤芯 | Cylinder Volume | −3.175 | SILICA_CORE | R0.100 × 3.0 |
| 6 | 锥段 | Cylinder Volume | −0.175 | SILICA_CORE | 前 R0.100 → 后 R0.0425，长 0.17 |
| 7 | 主探测器 | Detector Rectangle | −3.174 | ABSORB（Inside Of = 5） | 半宽 0.1×0.1，61×61 像素 |

坐标系：z=0 为金刚石入射面，+z 指向金刚石内部；锥尖端面在 z=−0.005（气隙 5 µm）。
对象 3/4/5 同轴嵌套（后列对象优先），构成"护套包包层包纤芯"，护套吸收一切逸出包层的光。

宏同时自动完成：材料库挂载（NV_OPTICS）、波长、追迹上限（最大分节 8000、最小相对强度 1e-4）并**保存 `NV_collect_A_faceon.zmx`**——以后可直接 File → Open 这个文件，不必重跑宏。

---

## 5. 检查几何（强烈建议第一次做）

- **Analyze → NSC 3D Layout**（或 NSC Shaded Model）。
- 应看到：左侧长圆柱（光纤）→ 变细锥段 → 小气隙 → 右侧矩形块（金刚石）；金刚石内部一簇由 100 条示意光线组成的"毛球"（体源的 Layout 光线，各向同性所以四面八方）。
- 用鼠标滚轮放大锥尖处，确认锥尖与金刚石之间有微小间隙、无穿插。
- 若源"毛球"位置不在金刚石内：检查 `.sdf` 是否复制到位（见第 12 节故障 1）。

---

## 6. 追迹（两种方式，任选）

### 方式一：宏（推荐，自动打印效率）

**Programming → Edit/Run → `NV_TRACE_REPORT.ZPL` → Execute**。
10⁶ 条源光线 + 分裂，一般几分钟（取决于 CPU）。完成后打印收集功率与效率。

### 方式二：GUI 对话框

1. **Analyze 选项卡 → Ray Trace**（NSC Ray Trace 对话框）。
2. 勾选 ✅ **Split NSC Rays**（菲涅尔反射/透射分裂）、✅ **Use Polarization**（TIR 与菲涅尔准确计算）；**Scatter NSC Rays 不勾**。
3. 点 **Clear & Trace**，等进度条完成，关闭对话框。
4. 读数见第 7 节。

> 光线分裂 + 偏振是本仿真必需项：不开的话金刚石-空气界面的部分反射（单面 ~17%）与 TIR 统计全是错的。

---

## 7. 读取结果

1. **Analyze → Detector Viewer**。
2. 窗口左上 **Settings**（扳手图标）：Detector 选 **"7: collection detector (core end)"**；Show As 可选 Irradiance / False Color。
3. 图下方文本给出 **Total Power(总功率)** —— 因源归一 1 W，**该数值 = 收集效率**。
   - 例：Total Power = 8.5e-003 W → 收集效率 0.85%。
4. 统计误差 ≈ 1/√N（N = 打到探测器的光线数，Detector Viewer 文本里有 hits 数）。
   10⁶ 源光线、效率 ~1% 时约 ±1%（相对）。
5. **收敛性检查**：把对象 2 的 Par2（分析光线数）改成 500000 重追一次，效率变化应 < 统计误差；或改用 `NV_volume_X_txt.sdf`（另一独立随机流）对比。
6. 角度分布：Detector Viewer Settings → Data 选 "Angle Space"，可确认到达光线的角谱在光纤 NA 内。
7. 也可把 Text 标签页内容存成 `detector7.txt`，用 `python/postprocess_detector.py detector7.txt` 自动解析。

**A/B 对比**：对配置 B 重复第 3–7 步（宏换 `NV_BUILD_B.ZPL`）。两个效率之比即为你要的取向对比。

---

## 8. 泵浦正向验证（检验"截锥假设"）

荧光源的截锥体是**假设**（NA=0.46 全填充 + 几何光学锥角）。锥形光纤的锥段会把角谱上变换（半径缩小 2.35 倍 → 角度正弦放大约 2.35 倍），实际泵浦体积可能比假设更胖/更发散。验证方法：

1. File → New → 切非序列模式；
2. 运行 `NV_PUMP_VALID.ZPL`（宏文件顶部 `cfg = 1` 处可改 2 = 配置 B；改宏：Edit/Run 对话框里选中宏点 **Edit**，改完保存再 Execute）；
3. Analyze → Ray Trace → 勾 Split + Polarization → Clear & Trace；
4. **Analyze → Detector Viewer** → Detector 选 **"2: pumped-volume voxel detector"（Detector Volume）**；Data 选 **Incident Flux**，用 Settings 里的 **Z-Plane** 滑块逐层查看各深度的光斑；
5. 对比：光斑半径 r(s) 是否 ≈ 45 µm + s·tan(10.93°)；配置 B 在 s ≳ 0.8 mm 处是否出现侧壁折叠（光斑被压在 ±0.2 mm 内并变亮）。
6. 若实际发散明显更大：把 `python/params.py` 里 `PUMP_NA` 改为拟合值，重新生成荧光源（第 9 节），再跑收集仿真。

> 注：验证用泵浦模型为"纤芯内均匀填充 NA 的导引光"。真实激光耦合往往欠填充 NA（发散更小），你也可以把 `PUMP_NA` 改小做敏感性分析。

---

## 9. 修改参数的工作流

所有参数集中在 `python/params.py`（每项有中文注释）：

| 想改什么 | 改哪 | 之后做什么 |
|---|---|---|
| 锥尖 85 → 90 µm | `TIP_DIAMETER_MM = 0.090` | 重跑 3 个生成脚本 ①②③ |
| 气隙大小 | `AIR_GAP_MM` | ①②③ |
| 吸收系数 α | `ALPHA_532_PER_MM` | ①（只影响源）|
| 单波长/全谱 | `USE_NV_SPECTRUM` | ① |
| 泵浦 NA | `PUMP_NA` | ①② |
| 严格 NA=0.46 | `N_CLAD = 1.3838` | ③（改包层材料） |
| 光线数 | `N_RAYS_BINARY` | ① |

```bat
cd NV_Zemax_Package\python
python generate_fluorescence_source.py   ① 重新生成荧光源 + 自检图
python generate_pump_source.py           ② 重新生成泵浦源
python write_zemax_assets.py             ③ 重新生成宏与 AGF
python verify_sdf.py                     ④ 格式回读自检（应全 PASS）
```

然后把新 `.sdf`/`.ZPL`/`.AGF` 重新复制进 Zemax 目录（覆盖旧文件），重跑宏。
（需要 Python 3 + numpy + matplotlib：`pip install numpy matplotlib`。）

仅微调几何（气隙、长度）而不动源时，也可以直接在 NCE 表格里改对象位置/参数，或编辑宏顶部的变量块。

---

## 10. 附录一：完全手工 GUI 搭建（不用宏时）

<details>
<summary>展开：逐格填写对象表</summary>

1. 新建非序列文件（第 3 节）。
2. **System Explorer（左侧树）→ Material Catalogs**：点 "+"，添加 `NV_OPTICS`（AGF 需已复制）。
3. **System Explorer → Wavelengths**：设 1 个波长 0.66 µm。
4. **System Explorer → Non-Sequential**：Maximum Segments Per Ray = 8000；Minimum Relative Ray Intensity = 1e-4；Maximum Intersections = 400。
5. 在 NCE 中按 Insert 键插入 7 行，然后**双击每行 Object Type 单元格**打开 Object Properties → Type 页选类型，逐格输入下表（空格 = 留默认）：

| # | Type | Comment | Ref | Inside Of | Z Position | Material | Par1 | Par2 | Par3 | Par4 | Par5 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Rectangular Volume | diamond | 0 | 0 | 0 | DIAMOND_NV | 0.5 | 0.5(A)/0.2(B) | 0.4(A)/1.0(B) | 0.5 | 0.5(A)/0.2(B) |
| 2 | Source File | NV_volume_A.sdf（Type 页选文件） | 0 | **1** | 0 | — | 100 | 1000000 | 1 | | |
| 3 | Cylinder Volume | jacket | 0 | 0 | −3.175 | ABSORB | 0.135 | 3.0 | 0.135 | | |
| 4 | Cylinder Volume | cladding | 0 | 0 | −3.175 | FLUORO_CLAD | 0.115 | 3.0 | 0.115 | | |
| 5 | Cylinder Volume | core | 0 | 0 | −3.175 | SILICA_CORE | 0.1 | 3.0 | 0.1 | | |
| 6 | Cylinder Volume | taper | 0 | 0 | −0.175 | SILICA_CORE | 0.1 | 0.17 | 0.0425 | | |
| 7 | Detector Rectangle | detector | 0 | **5** | −3.174 | ABSORB | 0.1 | 0.1 | 61 | 61 | |

（Source File 的文件名出现在 Comment 列；配置 B 用 NV_volume_B.sdf 并按表中 (B) 值修改金刚石。）
</details>

## 11. 附录二：没有 Python 时的体源近似

<details>
<summary>展开：用 20 片 Source Volume Cylinder 堆叠近似截锥体源</summary>

若无法生成/使用 `.sdf`，可用 Zemax 原生体源近似（精度略低，无光谱逐线采样）：

1. 删除对象 2（Source File），改为插入 20 个 **Source Volume Cylinder**（Object Properties → Type → Sources 类）。
2. 第 k 片（k=0…19）：Δ = L/20；Z Position = k·Δ；Inside Of = 1；
   - X/Y Half Width（半径）= 0.0451 + (k+0.5)·Δ·tan(10.93°)（超过 0.2 时封顶 0.2，即配置 B 的近似折叠）；
   - Z Half Length = Δ/2（注意 Source Volume Cylinder 以中心定位时 Z Position 加 Δ/2）；
   - Power = exp(−α·k·Δ)（各片相对值即可，Zemax 用相对功率；α=0.1/mm）；
   - 分析光线数：每片 50000。
3. System Explorer → Wavelengths 设 0.69 µm 单波长（或对源用 Source Color → Spectrum File 加载 NV 光谱）。
4. 其余对象与追迹步骤不变；效率 = 探测器功率 ÷ 所有片总功率。
</details>

---

## 12. 故障排查

| 现象 | 原因与解决 |
|---|---|
| 运行宏时报 "Source file not found"、或对象 2 无光线 | `.sdf` 没复制到 `Objects\Sources\Source Files\`；文件名改动过；确认后双击对象 2 的 Type 属性页重新选择文件 |
| 材料报错 "glass not found DIAMOND_NV" | `NV_OPTICS.AGF` 没复制到 `Glasscat\`，或 System Explorer → Material Catalogs 里没有 NV_OPTICS（宏会自动加；手工时要自己加） |
| 打不开二进制 `NV_volume_X.sdf` | 改用同目录的 `NV_volume_X_txt.sdf`（文本格式 100% 兼容）：双击对象 2 → Type 页换文件，并把 Par2 分析光线数改为 300000 |
| 探测器功率为 0 | ① 追迹时没点 Clear & Trace；② 探测器对象号不是 7（用宏搭建则一定是 7）；③ 源 Inside Of 不是 1（光线折射错误全部散失） |
| 警告 "rays exceeded maximum segments" | 正常少量出现可忽略（<0.1% 能量）；大量出现则 System Explorer → Non-Sequential → Maximum Segments 再调大（如 20000） |
| 追迹极慢 | 把对象 2 的 Par2 改小（如 200000）先出粗值；正式出数再用 10⁶ |
| Layout 里看不清光线 | 对象 2 Par1（Layout Rays）改成 500；只影响显示不影响计算 |
| 效率对 85/90 µm、气隙等敏感性 | 见第 9 节参数工作流，逐项扫描 |

---

## 13. 物理解读与量级核对（拿到数后对照）

- 金刚石逃逸锥：θc = asin(1/2.41) ≈ 24.5°，各向同性发射穿过单面逃逸的份额 ≈ (1−cosθc)/2 ≈ 4.5%（未计菲涅尔）。收集效率必定明显低于此值。
- **配置 A**：平均发射深度 ≈ 0.20 mm（α 小近似均匀），锥尖（R 42.5 µm）对发射点的张角（金刚石内）≈ atan(0.0425/0.205) ≈ 11.7° → 立体角占比 ≈ 1.0%；乘金刚石出射菲涅尔 T ≈ 0.83 与锥段/纤维传输，**预期量级 0.3–1%**。
- **配置 B**：直接立体角小得多（平均距离 ~0.5 mm → ~0.2%），但 0.4 mm 薄板的侧壁 TIR 把大角度荧光**波导化**输运到入射面，部分补偿；同时 1×0.4 面上光纤端面的覆盖率高（Ø85 µm vs 400 µm 厚）。A/B 之比是本仿真要回答的核心问题，预期 B 低于 A 但差距小于纯立体角比 (~5×)。
- 若结果超出 0.01%–5% 范围，先查：源 Inside Of、追迹是否开分裂+偏振、探测器读数单位。

祝仿真顺利！有问题从第 12 节查起。
