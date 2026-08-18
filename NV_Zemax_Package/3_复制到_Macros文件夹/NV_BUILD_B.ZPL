! ============================================================
! NV_BUILD_B.ZPL
! NV fluorescence collection - config B (edge-on 1x0.4mm face, path 1.0mm)
! Diamond 1 x 1 x 0.4 mm, tapered fiber, volumetric NV source.
!
! BEFORE RUNNING (see README):
!   1) File -> New, switch to Non-Sequential mode (Setup tab -> Mode).
!   2) Copy NV_volume_B.sdf (and *_txt.sdf) into
!      ...\Documents\Zemax\Objects\Sources\Source Files\
!   3) Copy NV_OPTICS.AGF into ...\Documents\Zemax\Glasscat\
!   4) Run this macro: Programming tab -> Edit/Run.
! It builds all objects, then saves NV_collect_B_edgeon.zmx.
! ============================================================

! ---------- adjustable geometry (mm), keep in sync with params.py ----------
gap    = 0.005000      ! air gap tip <-> diamond
rtip   = 0.042500    ! taper tip radius (85 um dia)
rcore  = 0.100000   ! core radius (200 um dia)
rclad  = 0.115000   ! cladding radius (230 um dia)
rjack  = 0.135000 ! absorbing jacket radius (mode stripper)
taplen = 0.170000    ! taper length
fiblen = 3.000000    ! straight fiber length
diaL   = 1.000000        ! optical path in diamond (config B)
diahx  = 0.500000       ! diamond entrance-face half width X
diahy  = 0.200000       ! diamond entrance-face half width Y

ztap = 0 - gap - taplen        ! taper front (wide) face z
zfib = ztap - fiblen           ! straight fiber front z
zdet = zfib + 0.001            ! main detector z (1 um inside core end)

! ---------- system settings ----------
SYSP 16, "NV collect B edge-on 1x0.4mm face, path 1.0mm"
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
SETNSCPROPERTY 1, 1, 1, 0, "diamond B: entrance 1x0.4mm, path 1mm"
SETNSCPROPERTY 1, 1, 4, 0, "DIAMOND_NV"
SETNSCPOSITION 1, 1, 3, 0
SETNSCPARAMETER 1, 1, 1, diahx
SETNSCPARAMETER 1, 1, 2, diahy
SETNSCPARAMETER 1, 1, 3, diaL
SETNSCPARAMETER 1, 1, 4, diahx
SETNSCPARAMETER 1, 1, 5, diahy

! ---------- object 2: volumetric NV fluorescence source (ray file) ----------
SETNSCPROPERTY 1, 2, 0, 0, "NSC_SFIL"
SETNSCPROPERTY 1, 2, 1, 0, "NV_volume_B.sdf"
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
SETNSCPROPERTY 1, 4, 1, 0, "cladding 230um n=1.353"
SETNSCPROPERTY 1, 4, 4, 0, "FLUORO_CLAD"
SETNSCPOSITION 1, 4, 3, zfib
SETNSCPARAMETER 1, 4, 1, rclad
SETNSCPARAMETER 1, 4, 2, fiblen
SETNSCPARAMETER 1, 4, 3, rclad

! ---------- object 5: fiber core n=1.458 ----------
SETNSCPROPERTY 1, 5, 0, 0, "NSC_CBLK"
SETNSCPROPERTY 1, 5, 1, 0, "core 200um n=1.458"
SETNSCPROPERTY 1, 5, 4, 0, "SILICA_CORE"
SETNSCPOSITION 1, 5, 3, zfib
SETNSCPARAMETER 1, 5, 1, rcore
SETNSCPARAMETER 1, 5, 2, fiblen
SETNSCPARAMETER 1, 5, 3, rcore

! ---------- object 6: taper (bare silica cone in air) ----------
SETNSCPROPERTY 1, 6, 0, 0, "NSC_CBLK"
SETNSCPROPERTY 1, 6, 1, 0, "taper 200->85um, len 170um"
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
SAVELENS "NV_collect_B_edgeon.zmx"

PRINT "============================================="
PRINT "Config B built OK and saved as NV_collect_B_edgeon.zmx"
PRINT "Next: run macro NV_TRACE_REPORT.ZPL to trace"
PRINT "1,000,000 rays and print collection efficiency."
PRINT "(Or GUI: Analyze -> NSC Ray Trace, check Split"
PRINT "Rays + Use Polarization, then Clear & Trace.)"
PRINT "============================================="
