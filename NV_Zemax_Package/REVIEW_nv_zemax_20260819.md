# 对 github.com/zhuziyang-ui/nv_zemax（用户迭代版）的代码评审

评审对象：commit `2a88fe8`（2026-08-19）。基线：本仓库 `NV_Zemax_Package/`。

## 用户新增内容摘要

| 新增 | 说明 |
|---|---|
| `EMISSION_MODEL="nv_dipole"` + `crystal_x/y/z` | 四个 ⟨111⟩ NV 取向电偶极辐射（拒绝采样 I∝sin²ψ），A/B 各配晶轴旋转 |
| `run_opticstudio_verify.py` | ZOS-API 自动建系统 + 追迹 + 读探测器（standalone/extension 双模式）|
| `generate_from_pump.py` | 真实泵浦追迹 → Detector Volume 体素 → 按体素通量重采样荧光位置（替代解析截锥）|
| `read_detector_hits.py` / `apply_collected_layout.py` / `fix_shaded_memory.py` / `restore_three_views.py` | 结果读取、H7/!H7 收集路径可视化、Shaded Model OOM 修复 |
| `NV_LAYOUT_COLLECTED.ZPL` | 安全布局宏（H7 滤波指导）|
| AGF：DIAMOND_NV 加 `IT 0.532 exp(−α·10) 10` | 把 532 nm 泵浦吸收写进材料，泵浦追迹自然呈现 Beer–Lambert ✓ |
| ZPL 宏：`SYSP 58/59`、NCE 清空逻辑、随机偏振 | 代码 58=Max Source File Rays In Memory、59=Simple Ray Splitting，均正确（已对官方文档核实）|
| `zos_runs/*.zos/.ZDA` | 已在 OpticStudio 实际运行过的证据 |

`verify_sdf.py` 在其仓库运行全部 PASS；已提交的 SDF 是泵浦加权版（B 的 <z>=0.384 mm < 解析值 0.492 mm——真实泵浦经锥段角谱上变换后发散更快、能量沉积更靠前，物理上合理）。

## 发现的问题与建议（按重要性排序）

### P1 关键认识：当前 nv_dipole 与 isotropic 统计上完全等价
四个 ⟨111⟩ 轴满足 Σᵢ nᵢnᵢᵀ = (4/3)I（且对任意旋转 R 不变：R(4/3 I)Rᵀ = 4/3 I）。
系综平均辐射图 ∝ ¼Σᵢ[1+(k·nᵢ)²]/2 = 2/3 = 常数 → **聚合分布严格各向同性**，与晶体切向无关。
因此：`crystal_x/y/z` 目前对结果零影响；`EMISSION_MODEL` 两档给出统计相同的 SDF。
取向效应只能通过**每条光线的偏振**进入（偶极辐射 E 在 k–p 平面内，Fresnel/TIR 偏振相关），
而 SDF 格式不携带逐光线偏振（源级 RandomPolarization=True → 非偏振）。
建议：
- 在 GUIDE 里明确写出这一点，避免误以为已经算了晶向差异；
- 若要估计偏振效应上界：用源级 Jones（SETNSCPROPERTY 103/104）分别跑全 X、全 Y 偏振
  两个极端，效率之差即偏振敏感度包络（预期是小量：TIR 无损耗、只有部分反射面 s/p 差异）。

### P2 generate_from_pump 建议用"吸收通量"而非"入射通量"加权
`read_voxels` 用 `GetDetectorData(det, i, 0, …)`（data=0 = incident flux）。
发光 ∝ 吸收功率；等厚体素沿直光路时两者近似成比例，但配置 B 侧壁 TIR 折叠后
光路斜穿体素、路径长度不等，入射≠吸收。DIAMOND_NV 已含 532 吸收（IT 行），
直接改 `data=1`（absorbed flux）即可，更物理且顺带验证 α 的实现。
同时建议把 `keep = w > 1e-3*peak` 的截断改为能量准则（如保留累计 99.9% 吸收能量的体素），
避免弱翼截断引入偏置。

### P3 数值/统计
- `run_opticstudio_verify.py` 默认 `--rays 20000`：效率 ~1% 时相对误差 ≈ 1/√200 ≈ 7%。
  正式出数用 1e6，并把 `read_detector_hits` 的 hits 数并入 SUMMARY 打印 ±1/√N 误差棒。
- 建议加"结果表"模式：对 A/B × {2e5, 5e5, 1e6} × 2~3 个随机种子循环，输出 CSV
  （效率、误差、耗时），一次跑完即得带收敛性证明的最终表格。
- 探测器方角超出纤芯圆（角上 r=0.141>0.1）：模式剥离器使污染极小，但可改
  Detector Surf（圆形）或在 ZRD 后处理中按半径过滤，彻底干净。

### P4 工程与可维护性
- **几何三处重复定义**（ZPL 宏 / build_collection / build_pump），已出现漂移苗头
  （探测器像素 31 vs 61、layout rays 50/200/400）。建议把对象表做成 params.py 里的
  单一数据结构，ZPL 生成器与 ZOS-API 构建器都从它读取。
- `trace_pump` 里 `while RayTrace.IsRunning: pass` 忙等占满一核，加 `time.sleep(0.2)`
  （其他脚本已这样做）。
- 体素逐个 `GetDetectorData` 5 万次 COM 调用较慢：ZOS-API 有批量接口
  `NCE.GetAllDetectorDataSafe(object, data)`（官方 e22 示例用法），一次取整块数组。
- 缺 `requirements.txt` / 环境说明：`numpy matplotlib pythonnet`，且 ZOS-API 脚本
  只能在装有 OpticStudio 的 Windows 上跑（README 里点明）。
- `zos_runs/*.zos/.ZDA` 与 108 MB 的 SDF 直接进 git：每次重跑都膨胀历史。建议
  （a）可再生成的产物入 .gitignore，或（b）上 git-lfs，或（c）SDF 用 Release 资产分发。
- `apply_collected_layout` 里 ModifySettings 键名（SHA_ROTX 等）是探测式尝试：
  官方帮助 "MODIFYSETTINGS keywords" 有 NSC Shaded Model / 3D Layout 的正式键表
  （N3S_*/N3D_* 前缀），照表填可去掉猜测逻辑。
- `read_detector_hits` 的负像素语义（-1/-2/-3…）建议对照帮助 NSDD 特殊像素表
  写成注释常量，避免误读。

### P5 物理细节（可选精化）
- NV 光谱表含 615–637 nm 弱尾（你的需求写 637–800）：能量占比极小，可在
  `NV_SPECTRUM_NM` 截去 <637 的行以严格符合波段定义。
- SILICA_CORE 用常数 1.458：真实熔石英 532→800 nm n 从 1.4607→1.4533，
  对 TIR 裕量/菲涅尔是小修正，可换 Sellmeier（可选）。
- 泵浦欠填充 NA：真实激光耦合常低于 0.46，建议对 `PUMP_NA` 做 0.22/0.34/0.46
  敏感性扫描（现在 generate_from_pump 已把这步自动化，改参数即可）。
- 荧光再吸收、表面粗糙散射仍未建模（对比 A/B 的相对结论影响小，绝对值会略降）。

## 结论
架构正确、验证链完整，泵浦加权体源是超越原版的实质改进。优先做 P1（文档澄清 +
可选偏振包络）与 P2（absorbed flux），其余按需。
