# -*- coding: utf-8 -*-
"""F16 timeline 2026-11-29: GPU-hour re-estimate for the D10 design. Planning only, no model run.
Base: adm_q2_r3/recost_r3_stdout.txt G4 (pre-registered confirmatory grid) = 60,980 calls, 147.8 GPU-h at 8.73 s/call, cap 160 GPU-h.
D10 change: F1b' becomes a confirmatory restorer arm on ALL 4 models at {O0, OFULL}, like F1b.
s/call is NOT measured (P0b measures it). Throughput assumptions are the round-3 ones; prompt-eval tokens for the no-cache case are
updated with the MEASURED C6 prompt length (mean over 4 tokenizers, 3 sample rows, F0, OFULL, T1_all1034)."""
NT, M, CAP = 1284, 4, 160.0
G4 = 60980
f1bp = NT * M * 2
d10 = G4 + f1bp
dup = NT * M * 2 * 1
print(f"G4 calls={G4}; D10 adds F1b' x 4 models x {{O0,OFULL}} x {NT} items = {f1bp}; G4+D10 = {d10}")
print(f"Note: under D7 the restorer input at O0 equals OFULL (asserted 200/200). If the O0 restorer cells reuse the OFULL generation "
      f"(greedy, deterministic) for F1b and F1b', {dup} calls are saved -> {d10-dup}. This is an OPTION needing a logged deviation, not assumed.")
c6_mean = (872.6 + 872.6 + 876.6 + 796.2) / 4
prompt_old = 554
gen_pess, ovh = 110 / 18, 0.4
s = {"optimistic (round 3)": 2.13, "central (round 3)": 3.58, "pessimistic-cache (round 3)": 6.66,
     "pessimistic-nocache (round 3)": 8.73,
     "pessimistic-nocache, C6 prompt": c6_mean / 250 + gen_pess + ovh}
print(f"C6 measured mean prompt tokens (F0, OFULL, 1034 items, 4 tokenizers) = {c6_mean:.1f} vs round-3 assumption {prompt_old}")
for name, calls in (("G4 (round 3)", G4), ("G4+D10", d10), ("G4+D10 dedup-O0 option", d10 - dup)):
    be = CAP * 3600 / calls
    row = " ".join(f"{k}={calls*v/3600:.1f}h{'(OVER)' if calls*v/3600 > CAP else ''}" for k, v in s.items())
    print(f"{name}: calls={calls} break-even={be:.2f} s/call | {row}")
for k, v in s.items():
    print(f"s/call {k} = {v:.2f}")
p0b = 2 * 200 * 2 * 4 + 200 * 3
print(f"P0b pilot (M1,M4 x 200 T1 x {{O0,OFULL}} x {{F0,F2,F1b,F1b'}} + M1 k=3 at O0/F0) = {p0b} calls: "
      + " ".join(f"{k}={p0b*v/3600:.1f}h" for k, v in s.items()))
cpu_items = NT * 2
print(f"CPU restorer passes for the grid input set: F1b {cpu_items} + F1b' {cpu_items} items; at P0a-measured mean wall "
      f"F1b D7 0.894 s, F1b' D7 1.336 s -> {cpu_items*(0.894+1.336)/3600:.2f} CPU-h (4 threads); F1c MT {cpu_items} at 0.770 s -> {cpu_items*0.770/3600:.2f} CPU-h")
