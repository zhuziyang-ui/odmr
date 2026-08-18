! ============================================================
! NV_PUMP_VALID.ZPL
! Forward 532 nm pump validation: launch the pump from inside
! the fiber core through the taper into the diamond, record the
! real pumped volume on a voxel Detector Volume, and compare it
! with the analytic frustum assumed by the fluorescence source
! (r(s) = r0 + s*tan(theta_d), Beer-Lambert axial decay).
!
! Set cfg = 1 for config A (face-on), cfg = 2 for config B.
! Requires pump_532.sdf in Objects\Sources\Source Files.
! ============================================================

cfg = 1        ! <<<< 1 = config A , 2 = config B <<<<

gap    = 0.005000
rtip   = 0.042500
rcore  = 0.100000
rclad  = 0.115000
rjack  = 0.135000
taplen = 0.170000
fiblen = 3.000000

IF (cfg == 1)
    diaL  = 0.400000
    diahx = 0.500000
    diahy = 0.500000
ELSE
    diaL  = 1.000000
    diahx = 0.500000
    diahy = 0.200000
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
