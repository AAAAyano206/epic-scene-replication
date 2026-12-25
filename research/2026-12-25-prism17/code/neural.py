"""PRISM17 neural: prediction-stage, part-level denoising for tyre, leather and disc.

The public entry point is exactly the previous one::

    python code/neural.py JOB INPUT VIEW rubber SEED

It composes the round-16 `carrier.py` chain (rubber.py -> surface.py -> photo.py)
in memory, so all of its locks and its current backend stay in force.  The only
edit to the composed denoiser is inside the diffusion model-function wrapper:

* the round-16 arm now also admits original leather (material 10) and the brake
  friction surface (material 12), next to rubber (material 7);
* the brake drill mouths (material 15) are explicitly excluded from the room;
* the fixed 3/9 window tyre residual is replaced by a bounded, zero-DC, three
  scale (3/9/17) residual;
* local energy and local fine/mid-band coherence gate that residual, and a
  relative gradient guard from the physical latent protects edges.

No input, depth, prompt, seed, sampler schedule, decode or output path differs.
The input is the same brstamp layout already read by photo.py.
"""
from pathlib import Path
import builtins
import sys

_HERE = Path(__file__).resolve().parent
_REAL_EXEC = builtins.exec
_DEPTH = 0


def _find(name):
    """Find an upstream file: sibling first, then the three consulted rounds."""
    p = _HERE / name
    if p.is_file():
        return p
    root = _HERE.parent.parent
    for sibling in ("2026-12-25-braid", "2026-12-25-helios", "2026-12-25-parallax"):
        p = root / sibling / "code" / name
        if p.is_file():
            return p
    raise FileNotFoundError("neural.py needs upstream " + name)


_CARRIER = _find("carrier.py")
_RUBBER = _find("rubber.py")
_SURFACE = _find("surface.py")
_PHOTO = _find("photo.py")


def _once(text, old, new):
    assert text.count(old) == 1, "neural.py: upstream anchor changed: " + old[:80]
    return text.replace(old, new)


# Material masks are evaluated once, next to the existing tyre/seat masks, at
# the same latent stride as brstamp.  `spread`+`band`+`grid` is the existing
# projection vocabulary: a small boundary feather, no new geometry.
_MASKS = (
    "\n    leather=grid(band(spread(mask(ma==10),3),7))"
    "\n    disc=grid(band(spread(mask(ma==12),3),7))"
    "\n    holes=grid(band(spread(mask(ma==15),3),7))"
)

# Replaces the single round-16 return in the optics branch.  base_estimate is
# untouched (it already carries the carrier/round-16 marks and paints lock).
# Every term below is evaluated on the model prediction `delta`; there is no
# image-space work and no write of any kind.
_NEURAL = "\n".join((
    "                # PRISM17 neural: prediction-stage part-level detail, latent only.",
    "                # Tyre (7), leather (10) and brake disc (12); drill mouth (15) stays locked.",
    "                n_room=(obj*torch.maximum(torch.maximum(tyre,leather),disc)",
    "                        *(1-torch.maximum(anchor,holes))*(1-slot)).clamp(0,1).to(delta)",
    "                yy=delta.reshape(-1,1,*delta.shape[-2:])",
    "                q3=F.avg_pool2d(yy,3,1,1,count_include_pad=False)",
    "                q9=F.avg_pool2d(yy,9,1,4,count_include_pad=False)",
    "                q17=F.avg_pool2d(yy,17,1,8,count_include_pad=False)",
    "                f0=yy-q3",
    "                f1=q3-q9",
    "                f2=q9-q17",
    "                det=.69*f0+.36*f1+.16*f2",
    "                # Local energy relative to the current prediction, soft-capped.",
    "                en=F.avg_pool2d(det*det,3,1,1,count_include_pad=False)",
    "                eg=(en/en.mean().clamp_min(1e-8)).clamp(0,1).sqrt()",
    "                # Local agreement of the fine and middle bands, bounded to [.35,1].",
    "                v0=F.avg_pool2d(f0*f0,3,1,1,count_include_pad=False)",
    "                v1=F.avg_pool2d(f1*f1,3,1,1,count_include_pad=False)",
    "                cr=F.avg_pool2d(f0*f1,3,1,1,count_include_pad=False)",
    "                co=(cr/(v0*v1).sqrt().clamp_min(1e-8)).abs().clamp(0,1)",
    "                cg=.35+.65*co",
    "                # Edge guard: relative gradient of the physical latent, not of the image.",
    "                rr=ref.float().reshape(-1,1,*ref.shape[-2:])",
    "                gx=torch.zeros_like(rr);gy=torch.zeros_like(rr)",
    "                gx[..., :, :-1]=rr[..., :, 1:]-rr[..., :, :-1]",
    "                gy[..., :-1, :]=rr[..., 1:, :]-rr[..., :-1, :]",
    "                gm=F.avg_pool2d(gx*gx+gy*gy,3,1,1,count_include_pad=False)",
    "                egd=1.0/(1.0+gm/(6.0*gm.mean().clamp_min(1e-8)))",
    "                # /.62 keeps the round-16 strength at coherent mid-energy pixels.",
    "                gain=(eg*cg*egd/0.62).clamp(0,1)",
    "                det=(.78*torch.tanh(det/.78)*gain).reshape_as(delta)",
    "                return (base_estimate+fraction*n_room*det).to(pred)",
))

_OLD_RETURN = (
    "                return (base_estimate+fraction*support*.78*torch.tanh(residual/.78)).to(pred)"
)
_OLD_SEAT = "    seat=grid(band(spread(mask(np.isin(ma,[37,38])),11),9))"
_OLD_SAMPLER = "sampler='carrier.py'"


def _enhance(program):
    """Apply the neural edit to the already-composed round-16 photo program."""
    program = _once(program, _OLD_SEAT, _OLD_SEAT + _MASKS)
    program = _once(program, _OLD_RETURN, _NEURAL)
    program = _once(program, _OLD_SAMPLER, "sampler='neural.py'")
    return program


# The chain wrappers call `exec` as a global name.  Shadowing it in this
# namespace lets us read the pending source at each boundary, keep the whole
# carrier/rubber/surface rewrite semantics, and patch only the final program.
_NS = {
    "__name__": "__main__",
    "__file__": str(_CARRIER),
    "Path": Path,
    "sys": sys,
    "builtins": builtins,
}


def _stage_exec(code, globs=None, locs=None):
    global _DEPTH
    depth = _DEPTH
    _DEPTH += 1

    if depth == 0:  # carrier.py just asked to run its edited rubber source
        assert "code" in _NS and "before" in _NS and "after" in _NS
        rubber = _NS["code"].replace(_NS["before"], _NS["after"])
        rubber = rubber.replace("sampler='rubber.py'", "sampler='carrier.py'")
        rubber = _once(
            rubber,
            "Path(__file__).with_name('surface.py')",
            "Path(" + repr(str(_SURFACE)) + ")",
        )
        return _REAL_EXEC(compile(rubber, str(_RUBBER), "exec"), _NS)

    if depth == 1:  # rubber.py just asked to run its edited surface source
        surface = _once(
            _NS["program"],
            "Path(__file__).with_name('photo.py')",
            "Path(" + repr(str(_PHOTO)) + ")",
        )
        return _REAL_EXEC(compile(surface, str(_SURFACE), "exec"), _NS)

    if depth == 2:  # surface.py just asked to run the composed photo program
        return _REAL_EXEC(compile(_enhance(_NS["program"]), str(_PHOTO), "exec"), _NS)

    # The composed program is not expected to call exec.  Keep any later use sane.
    if globs is None:
        return _REAL_EXEC(code, _NS, _NS if locs is None else locs)
    return _REAL_EXEC(code, globs, globs if locs is None else locs)


_NS["exec"] = _stage_exec

_REAL_EXEC(compile(_CARRIER.read_text(), str(_CARRIER), "exec"), _NS)
