---
license: cc-by-4.0
tags: [gaussian-splatting, beta-splatting, 3d-reconstruction]
---
# beta-splatting-showcase models

Splat models for [beta-splatting-showcase](https://github.com/neelgajera/beta-splatting-showcase), trained with
[video-to-splat](https://github.com/neelgajera/video-to-splat) from phone walk-around videos. Licence plates were
replaced in 3D before training.

| File | Scene |
|---|---|
| `chevy.ply` | Chevy Colorado, 70 s walk-around, 261k Deformable Beta Splatting primitives |
| `toyota-camry.ply` | Toyota Camry, 84 s walk-around, front and rear plates replaced |
| `dodge-durango.ply` | Dodge Durango, 56 s walk-around |
| `studio/*_3dgs.ply` | Cut-out cars as standard 3DGS (SH3, upright, ground at y = 0) for the PlayCanvas studio |
| `studio/*_proxy.glb` | Proxy meshes (Poisson from rendered depth) used for solid shadows and reflections |

[Live demo](https://neelgajera.github.io/beta-splatting-showcase/)
