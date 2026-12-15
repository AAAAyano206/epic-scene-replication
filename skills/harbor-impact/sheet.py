"""Frame review sheet, optional numeric indexing for editorial review only."""

import sys
from PIL import Image, ImageDraw
from sequence import BASE, OUT


def build(folder, out, nums, cols=3, width=450):
    height = round(width * 0.45)
    sheet = Image.new(
        "RGB",
        (width * cols, (height + 3) * ((len(nums) + cols - 1) // cols)),
        (15, 18, 22),
    )
    for j, n in enumerate(nums):
        file = folder / f"{n:04d}.png"
        if not file.is_file():
            continue
        tile = (
            Image.open(file)
            .convert("RGB")
            .resize((width - 2, height), Image.Resampling.LANCZOS)
        )
        draw = ImageDraw.Draw(tile)
        draw.rectangle((0, 0, 36, 15), fill=(28, 31, 34))
        draw.text((5, 1), f"{n:03d}", fill=(238, 232, 219))
        sheet.paste(tile, ((j % cols) * width, (j // cols) * (height + 3)))
    sheet.save(out, quality=93, subsampling=0)


if __name__ == "__main__":
    folder = OUT / sys.argv[1]
    build(
        folder,
        BASE / "shots" / (sys.argv[2] + ".jpg"),
        [int(k) for k in sys.argv[3:]]
        or sorted(int(p.stem) for p in folder.glob("*.png")),
    )
