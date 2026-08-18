! ============================================================
! NV_TRACE_REPORT.ZPL
! Clear detectors, trace all sources with ray splitting +
! polarization (Fresnel/TIR), then print collection efficiency.
! Works for systems built by NV_BUILD_A / NV_BUILD_B
! (main detector = object 7, source power = 1 W).
! NOTE: 1e6 rays with splitting may take several minutes.
! ============================================================

det = 7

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
