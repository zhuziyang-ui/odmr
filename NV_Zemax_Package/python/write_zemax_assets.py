# -*- coding: utf-8 -*-
"""
由 params.py 生成 Windows 友好（CRLF、ASCII/GBK 安全）的 Zemax 资产：
  * 2_复制到_Glasscat文件夹/NV_OPTICS.AGF      —— 自定义玻璃库
  * 3_复制到_Macros文件夹/NV_BUILD_A.ZPL       —— 配置 A 系统自动搭建宏
  * 3_复制到_Macros文件夹/NV_BUILD_B.ZPL       —— 配置 B 系统自动搭建宏
  * 3_复制到_Macros文件夹/NV_TRACE_REPORT.ZPL  —— 一键追迹并打印收集效率
  * 3_复制到_Macros文件夹/NV_PUMP_VALID.ZPL    —— 532nm 正向泵浦验证系统搭建宏

宏内几何数字全部由 params.py 推导，保证与 .SDF 光线文件一致。
修改 params.py 后请依次重跑 generate_fluorescence_source.py、
generate_pump_source.py 与本脚本。
"""

import os

import params as P

HERE = os.path.dirname(os.path.abspath(__file__))
GLASS_DIR = os.path.normpath(os.path.join(HERE, "..", "2_复制到_Glasscat文件夹"))
MACRO_DIR = os.path.normpath(os.path.join(HERE, "..", "3_复制到_Macros文件夹"))

N_CORE2 = P.N_CORE ** 2
N_CLAD2 = P.N_CLAD ** 2

# ---------------- 几何（与 SDF 坐标系一致，z=0 为金刚石入射面） ----------------
GAP = P.AIR_GAP_MM
TAPER = P.TAPER_LENGTH_MM
FIBER = P.FIBER_STRAIGHT_MM
R_CORE = P.CORE_DIAMETER_MM / 2
R_CLAD = P.CLAD_DIAMETER_MM / 2
R_TIP = P.R_TIP_MM
R_JACKET = 0.135                    # 吸收护套外半径（模式剥离器）
Z_TAPER = -(GAP + TAPER)            # 锥段前端（宽端）z
Z_FIBER = Z_TAPER - FIBER           # 直纤维段前端 z
Z_DET = Z_FIBER + 0.001             # 主探测器 z（纤芯末端内 1 µm）
DET_OBJ = 7                         # 主探测器对象号（NV_TRACE_REPORT 会用）
PUMP_Z = Z_TAPER - 0.5              # 泵浦源平面（锥段前 0.5 mm 的纤芯内）


def crlf_write(path, text):
    with open(path, "w", encoding="ascii", newline="") as f:
        f.write(text.replace("\n", "\r\n"))
    print("wrote", path)


# ------------------------------------------------------------------
# 1. AGF 玻璃库
# ------------------------------------------------------------------
def make_agf():
    txt = f"""NM DIAMOND_NV 2 0 2.417506 55.37 0 0 0
GC Diamond Sellmeier (F. Peter 1923). n(532nm)=2.4260 n(690nm)=2.4070
ED 1.0 1.0 3.52 0.0 0
CD 0.3306 0.030625 4.3356 0.011236 0 0 0 0 0 0
TD 0 0 0 0 0 0 20
OD - 1 1 1 1 1
LD 0.3 2.5
IT 0.3 1 10
IT 1.0 1 10
IT 2.5 1 10
NM SILICA_CORE 1 0 1.458 90.0 0 0 0
GC Constant-index pure silica core per datasheet n=1.458 (fig.2)
ED 0.5 0.5 2.2 0.0 0
CD {N_CORE2:.6f} 0 0 0 0 0 0 0 0 0
TD 0 0 0 0 0 0 20
OD - 1 1 1 1 1
LD 0.3 2.5
IT 0.3 1 10
IT 1.0 1 10
IT 2.5 1 10
NM FLUORO_CLAD 1 0 1.353 90.0 0 0 0
GC Constant-index fluoroacrylate cladding n=1.353 (fig.2). For strict NA=0.46 use 1.3838
ED 0.5 0.5 1.4 0.0 0
CD {N_CLAD2:.6f} 0 0 0 0 0 0 0 0 0
TD 0 0 0 0 0 0 20
OD - 1 1 1 1 1
LD 0.3 2.5
IT 0.3 1 10
IT 1.0 1 10
IT 2.5 1 10
"""
    crlf_write(os.path.join(GLASS_DIR, "NV_OPTICS.AGF"), txt)


# ------------------------------------------------------------------
# 2. 系统搭建宏（A / B）
# ------------------------------------------------------------------
def build_macro(cfg_key):
    cfg = P.CONFIGS[cfg_key]
    L = cfg["path_mm"]
    hx = cfg["half_x_mm"]
    hy = cfg["half_y_mm"]
    zmx_name = "NV_collect_A_faceon.zmx" if cfg_key == "A" else "NV_collect_B_edgeon.zmx"
    sdf_name = f"NV_volume_{cfg_key}.sdf"

    txt = f"""! ============================================================
! NV_BUILD_{cfg_key}.ZPL
! NV fluorescence collection - config {cfg_key} ({cfg['label']})
! Diamond 1 x 1 x 0.4 mm, tapered fiber, volumetric NV source.
!
! BEFORE RUNNING (see README):
!   1) File -> New, switch to Non-Sequential mode (Setup tab -> Mode).
!   2) Copy {sdf_name} (and *_txt.sdf) into
!      ...\\Documents\\Zemax\\Objects\\Sources\\Source Files\\
!   3) Copy NV_OPTICS.AGF into ...\\Documents\\Zemax\\Glasscat\\
!   4) Run this macro: Programming tab -> Edit/Run.
! It builds all objects, then saves {zmx_name}.
! ============================================================

! ---------- adjustable geometry (mm), keep in sync with params.py ----------
gap    = {GAP:.6f}      ! air gap tip <-> diamond
rtip   = {R_TIP:.6f}    ! taper tip radius ({P.TIP_DIAMETER_MM*1000:.0f} um dia)
rcore  = {R_CORE:.6f}   ! core radius (200 um dia)
rclad  = {R_CLAD:.6f}   ! cladding radius (230 um dia)
rjack  = {R_JACKET:.6f} ! absorbing jacket radius (mode stripper)
taplen = {TAPER:.6f}    ! taper length
fiblen = {FIBER:.6f}    ! straight fiber length
diaL   = {L:.6f}        ! optical path in diamond (config {cfg_key})
diahx  = {hx:.6f}       ! diamond entrance-face half width X
diahy  = {hy:.6f}       ! diamond entrance-face half width Y

ztap = 0 - gap - taplen        ! taper front (wide) face z
zfib = ztap - fiblen           ! straight fiber front z
zdet = zfib + 0.001            ! main detector z (1 um inside core end)

! ---------- system settings ----------
SYSP 16, "NV collect {cfg_key} {cfg['label']}"
SYSP 23, "NV_OPTICS"
SYSP 201, 1
SYSP 202, 1, 0.66
SYSP 203, 1, 1.0
SYSP 200, 1
SYSP 50, 400        ! NSC max intersections per ray
SYSP 51, 8000       ! NSC max segments per ray (many TIR bounces + splitting)
SYSP 52, 12         ! NSC max nested/touching objects
SYSP 53, 1E-4       ! NSC minimum relative ray intensity

! ---------- insert 7 objects ----------
FOR i, 1, 7, 1
    INSERTOBJECT 1, 1
NEXT

! ---------- object 1: diamond block ----------
SETNSCPROPERTY 1, 1, 0, 0, "NSC_RBLK"
SETNSCPROPERTY 1, 1, 1, 0, "diamond {cfg_key}: entrance {2*hx:g}x{2*hy:g}mm, path {L:g}mm"
SETNSCPROPERTY 1, 1, 4, 0, "DIAMOND_NV"
SETNSCPOSITION 1, 1, 3, 0
SETNSCPARAMETER 1, 1, 1, diahx
SETNSCPARAMETER 1, 1, 2, diahy
SETNSCPARAMETER 1, 1, 3, diaL
SETNSCPARAMETER 1, 1, 4, diahx
SETNSCPARAMETER 1, 1, 5, diahy

! ---------- object 2: volumetric NV fluorescence source (ray file) ----------
SETNSCPROPERTY 1, 2, 0, 0, "NSC_SFIL"
SETNSCPROPERTY 1, 2, 1, 0, "{sdf_name}"
SETNSCPROPERTY 1, 2, 3, 0, 1          ! inside of object 1 (diamond)
SETNSCPOSITION 1, 2, 3, 0
SETNSCPARAMETER 1, 2, 1, 100          ! layout rays
SETNSCPARAMETER 1, 2, 2, 1000000      ! analysis rays (<= rays in file)
SETNSCPARAMETER 1, 2, 3, 1.0          ! power 1 W -> detector reading = efficiency

! ---------- object 3: absorbing jacket (mode stripper) ----------
SETNSCPROPERTY 1, 3, 0, 0, "NSC_CBLK"
SETNSCPROPERTY 1, 3, 1, 0, "absorbing jacket / mode stripper"
SETNSCPROPERTY 1, 3, 4, 0, "ABSORB"
SETNSCPOSITION 1, 3, 3, zfib
SETNSCPARAMETER 1, 3, 1, rjack
SETNSCPARAMETER 1, 3, 2, fiblen
SETNSCPARAMETER 1, 3, 3, rjack

! ---------- object 4: fiber cladding n=1.353 ----------
SETNSCPROPERTY 1, 4, 0, 0, "NSC_CBLK"
SETNSCPROPERTY 1, 4, 1, 0, "cladding 230um n={P.N_CLAD:g}"
SETNSCPROPERTY 1, 4, 4, 0, "FLUORO_CLAD"
SETNSCPOSITION 1, 4, 3, zfib
SETNSCPARAMETER 1, 4, 1, rclad
SETNSCPARAMETER 1, 4, 2, fiblen
SETNSCPARAMETER 1, 4, 3, rclad

! ---------- object 5: fiber core n=1.458 ----------
SETNSCPROPERTY 1, 5, 0, 0, "NSC_CBLK"
SETNSCPROPERTY 1, 5, 1, 0, "core 200um n={P.N_CORE:g}"
SETNSCPROPERTY 1, 5, 4, 0, "SILICA_CORE"
SETNSCPOSITION 1, 5, 3, zfib
SETNSCPARAMETER 1, 5, 1, rcore
SETNSCPARAMETER 1, 5, 2, fiblen
SETNSCPARAMETER 1, 5, 3, rcore

! ---------- object 6: taper (bare silica cone in air) ----------
SETNSCPROPERTY 1, 6, 0, 0, "NSC_CBLK"
SETNSCPROPERTY 1, 6, 1, 0, "taper 200->{P.TIP_DIAMETER_MM*1000:.0f}um, len {TAPER*1000:.0f}um"
SETNSCPROPERTY 1, 6, 4, 0, "SILICA_CORE"
SETNSCPOSITION 1, 6, 3, ztap
SETNSCPARAMETER 1, 6, 1, rcore
SETNSCPARAMETER 1, 6, 2, taplen
SETNSCPARAMETER 1, 6, 3, rtip

! ---------- object 7: main detector (collected = guided into core) ----------
SETNSCPROPERTY 1, 7, 0, 0, "NSC_DETE"
SETNSCPROPERTY 1, 7, 1, 0, "collection detector (core end)"
SETNSCPROPERTY 1, 7, 3, 0, 5          ! inside of object 5 (core)
SETNSCPROPERTY 1, 7, 4, 0, "ABSORB"
SETNSCPOSITION 1, 7, 3, zdet
SETNSCPARAMETER 1, 7, 1, rcore
SETNSCPARAMETER 1, 7, 2, rcore
SETNSCPARAMETER 1, 7, 3, 61
SETNSCPARAMETER 1, 7, 4, 61

UPDATE
SAVELENS "{zmx_name}"

PRINT "============================================="
PRINT "Config {cfg_key} built OK and saved as {zmx_name}"
PRINT "Next: run macro NV_TRACE_REPORT.ZPL to trace"
PRINT "1,000,000 rays and print collection efficiency."
PRINT "(Or GUI: Analyze -> NSC Ray Trace, check Split"
PRINT "Rays + Use Polarization, then Clear & Trace.)"
PRINT "============================================="
"""
    crlf_write(os.path.join(MACRO_DIR, f"NV_BUILD_{cfg_key}.ZPL"), txt)


# ------------------------------------------------------------------
# 3. 追迹 + 效率报告宏
# ------------------------------------------------------------------
def trace_macro():
    txt = f"""! ============================================================
! NV_TRACE_REPORT.ZPL
! Clear detectors, trace all sources with ray splitting +
! polarization (Fresnel/TIR), then print collection efficiency.
! Works for systems built by NV_BUILD_A / NV_BUILD_B
! (main detector = object {DET_OBJ}, source power = 1 W).
! NOTE: 1e6 rays with splitting may take several minutes.
! ============================================================

det = {DET_OBJ}

PRINT "Tracing... (1e6 source rays with splitting, please wait)"

dummy = NSDD(1, 0, 0, 0)          ! clear all detectors
NSTR 1, 0, 1, 0, 1, 1, 0, 0       ! split=on, scatter=off, polarization=on

p = NSDD(1, det, 0, 0)            ! total flux on detector (W)

FORMAT 12.6
PRINT "---------------------------------------------"
PRINT "Collected power on core-end detector (W): ", p
FORMAT 8.4
PRINT "Collection efficiency (source = 1 W)  : ", 100*p, " %"
PRINT "---------------------------------------------"
PRINT "Statistical rel. error ~ 1/sqrt(N_detected)."
PRINT "View map: Analyze -> Detector Viewer (object ", det, ")"
"""
    crlf_write(os.path.join(MACRO_DIR, "NV_TRACE_REPORT.ZPL"), txt)


# ------------------------------------------------------------------
# 4. 泵浦正向验证宏
# ------------------------------------------------------------------
def pump_macro():
    a = P.CONFIGS["A"]
    b = P.CONFIGS["B"]
    txt = f"""! ============================================================
! NV_PUMP_VALID.ZPL
! Forward 532 nm pump validation: launch the pump from inside
! the fiber core through the taper into the diamond, record the
! real pumped volume on a voxel Detector Volume, and compare it
! with the analytic frustum assumed by the fluorescence source
! (r(s) = r0 + s*tan(theta_d), Beer-Lambert axial decay).
!
! Set cfg = 1 for config A (face-on), cfg = 2 for config B.
! Requires pump_532.sdf in Objects\\Sources\\Source Files.
! ============================================================

cfg = 1        ! <<<< 1 = config A , 2 = config B <<<<

gap    = {GAP:.6f}
rtip   = {R_TIP:.6f}
rcore  = {R_CORE:.6f}
rclad  = {R_CLAD:.6f}
rjack  = {R_JACKET:.6f}
taplen = {TAPER:.6f}
fiblen = {FIBER:.6f}

IF (cfg == 1)
    diaL  = {a['path_mm']:.6f}
    diahx = {a['half_x_mm']:.6f}
    diahy = {a['half_y_mm']:.6f}
ELSE
    diaL  = {b['path_mm']:.6f}
    diahx = {b['half_x_mm']:.6f}
    diahy = {b['half_y_mm']:.6f}
ENDIF

ztap  = 0 - gap - taplen
zfib  = ztap - fiblen
zpump = ztap - 0.5             ! pump source plane, 0.5 mm before taper

SYSP 16, "NV pump validation 532nm"
SYSP 23, "NV_OPTICS"
SYSP 201, 1
SYSP 202, 1, 0.532
SYSP 203, 1, 1.0
SYSP 200, 1
SYSP 50, 400
SYSP 51, 8000
SYSP 52, 12
SYSP 53, 1E-4

FOR i, 1, 7, 1
    INSERTOBJECT 1, 1
NEXT

! ---------- object 1: diamond ----------
SETNSCPROPERTY 1, 1, 0, 0, "NSC_RBLK"
SETNSCPROPERTY 1, 1, 1, 0, "diamond"
SETNSCPROPERTY 1, 1, 4, 0, "DIAMOND_NV"
SETNSCPOSITION 1, 1, 3, 0
SETNSCPARAMETER 1, 1, 1, diahx
SETNSCPARAMETER 1, 1, 2, diahy
SETNSCPARAMETER 1, 1, 3, diaL
SETNSCPARAMETER 1, 1, 4, diahx
SETNSCPARAMETER 1, 1, 5, diahy

! ---------- object 2: voxel detector volume covering the diamond ----------
SETNSCPROPERTY 1, 2, 0, 0, "NSC_DETV"
SETNSCPROPERTY 1, 2, 1, 0, "pumped-volume voxel detector"
SETNSCPOSITION 1, 2, 3, diaL/2
SETNSCPARAMETER 1, 2, 1, diahx
SETNSCPARAMETER 1, 2, 2, diahy
SETNSCPARAMETER 1, 2, 3, diaL/2
SETNSCPARAMETER 1, 2, 4, 50
SETNSCPARAMETER 1, 2, 5, 50
SETNSCPARAMETER 1, 2, 6, 40

! ---------- objects 3-6: fiber (same as collection system) ----------
SETNSCPROPERTY 1, 3, 0, 0, "NSC_CBLK"
SETNSCPROPERTY 1, 3, 1, 0, "absorbing jacket"
SETNSCPROPERTY 1, 3, 4, 0, "ABSORB"
SETNSCPOSITION 1, 3, 3, zfib
SETNSCPARAMETER 1, 3, 1, rjack
SETNSCPARAMETER 1, 3, 2, fiblen
SETNSCPARAMETER 1, 3, 3, rjack

SETNSCPROPERTY 1, 4, 0, 0, "NSC_CBLK"
SETNSCPROPERTY 1, 4, 1, 0, "cladding"
SETNSCPROPERTY 1, 4, 4, 0, "FLUORO_CLAD"
SETNSCPOSITION 1, 4, 3, zfib
SETNSCPARAMETER 1, 4, 1, rclad
SETNSCPARAMETER 1, 4, 2, fiblen
SETNSCPARAMETER 1, 4, 3, rclad

SETNSCPROPERTY 1, 5, 0, 0, "NSC_CBLK"
SETNSCPROPERTY 1, 5, 1, 0, "core"
SETNSCPROPERTY 1, 5, 4, 0, "SILICA_CORE"
SETNSCPOSITION 1, 5, 3, zfib
SETNSCPARAMETER 1, 5, 1, rcore
SETNSCPARAMETER 1, 5, 2, fiblen
SETNSCPARAMETER 1, 5, 3, rcore

SETNSCPROPERTY 1, 6, 0, 0, "NSC_CBLK"
SETNSCPROPERTY 1, 6, 1, 0, "taper"
SETNSCPROPERTY 1, 6, 4, 0, "SILICA_CORE"
SETNSCPOSITION 1, 6, 3, ztap
SETNSCPARAMETER 1, 6, 1, rcore
SETNSCPARAMETER 1, 6, 2, taplen
SETNSCPARAMETER 1, 6, 3, rtip

! ---------- object 7: 532 nm pump source file (inside core) ----------
SETNSCPROPERTY 1, 7, 0, 0, "NSC_SFIL"
SETNSCPROPERTY 1, 7, 1, 0, "pump_532.sdf"
SETNSCPROPERTY 1, 7, 3, 0, 5
SETNSCPOSITION 1, 7, 3, zpump
SETNSCPARAMETER 1, 7, 1, 100
SETNSCPARAMETER 1, 7, 2, 200000
SETNSCPARAMETER 1, 7, 3, 1.0

UPDATE
IF (cfg == 1)
    SAVELENS "NV_pump_valid_A.zmx"
ELSE
    SAVELENS "NV_pump_valid_B.zmx"
ENDIF

PRINT "============================================="
PRINT "Pump validation system built and saved."
PRINT "Now: Analyze -> NSC Ray Trace, check Split Rays"
PRINT "+ Use Polarization, Clear & Trace; then open"
PRINT "Analyze -> Detector Viewer, select the Detector"
PRINT "Volume (object 2) and step through Z planes to"
PRINT "see the real pumped volume (compare with the"
PRINT "frustum r(s)=r0+s*tan(theta_d) and, for config"
PRINT "B, the TIR folding at the 0.4 mm slab walls)."
PRINT "============================================="
"""
    crlf_write(os.path.join(MACRO_DIR, "NV_PUMP_VALID.ZPL"), txt)


if __name__ == "__main__":
    os.makedirs(GLASS_DIR, exist_ok=True)
    os.makedirs(MACRO_DIR, exist_ok=True)
    make_agf()
    build_macro("A")
    build_macro("B")
    trace_macro()
    pump_macro()
    print("done.")
