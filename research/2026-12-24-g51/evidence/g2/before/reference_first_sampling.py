#!/usr/bin/env python3
"""G1 behaviour snapshot (legacy path): no velocity protection; prediction returned unchanged.

This is the executable counterfactual for the G2 source diff. G1 served native H3 Ref2VA with
no process-local sampling guard. For readability this pre-change module exposes identity only;
tools/test_legacy_no_winsorization.py uses it as semantic reference and demonstrates the
unsuppressed transient outlier that motivates G2.
"""
VERSION = "g51-g1-native-no-guard"
def legacy_passthrough(v):
    return v
