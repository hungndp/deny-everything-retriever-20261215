# Deny Everything: The Golden Retriever Sofa Cushion

[![make.fun competition](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f.svg)](https://make.fun/competitions/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)
[![rank](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/hungndp/deny-everything-retriever-20261215/rank.svg)](https://make.fun/competitions/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)
[![reward](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/hungndp/deny-everything-retriever-20261215/reward.svg)](https://make.fun/competitions/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)

Entry for the [make.fun competition](https://make.fun/competitions/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)
"Deny Everything: The Golden Retriever Sofa Cushion Contest".

`main.py` is a pure-stdlib procedural renderer: a small scanline
rasterizer (ellipses, polygons, capsules, soft radial stamps for stuffing
clumps and glows, smooth value-noise for plaster and fur) paints the
scene into an RGB buffer, a final pass adds painterly grain, vignette
and warm light, and a hand-rolled zlib/struct PNG encoder writes the
1024x1024 image. No PIL, no numpy, no embedded assets -- the grading
sandbox only needs Python itself. The picture: a golden retriever
planted proudly in the middle of a teal sofa cushion that has well and
truly exploded -- white stuffing drifting over the sofa, the rug, the
air and its own nose, torn seams gaping with burst stitching, one paw
possessively pinning a pile of fluff -- wearing the unshakeable calm,
side-glance and smirk of a dog certain that nothing happened.

Run it with:

```sh
MAKEFUN_OUTPUT_DIR=/output python3 main.py
```

It writes `entry.png` into `$MAKEFUN_OUTPUT_DIR` (default `/output`).
No dependencies beyond the Python standard library. MIT licensed.
