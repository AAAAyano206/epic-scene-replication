"""Market variant: divided avenue with independent cycle track, same lane coordinates."""

import street


def boulevard():
    batch = street.Batch()
    granite = street.mat("Tram island", "807D75", 0.63)
    track = street.mat("Cycle asphalt", "99483B", 0.53)
    rail = street.mat("Refuge posts", "1D3837", 0.24, 0.62)
    band = street.mat("Refuge reflectors", "E6C584", 0.22, 0.52, 0.32)
    white = street.mat("Cycle paint", "C6BCB0", 0.5)
    for a, b in [(-146, -48), (-24, 40), (64, 151)]:
        y = (a + b) / 2
        length = b - a
        batch.box((0, y, 0.073), (0.72, length, 0.145), granite)
        batch.box((-8.96, y, 0.002), (3.05, length, 0.004), track)
        batch.box((-7.36, y, 0.04), (0.18, length, 0.08), granite)
        for m in range(0, length - 3, 4):
            cy = a + m + 0.5
            batch.box((-8.96, cy + 0.82, 0.006), (0.09, 1.83, 0.003), white)
            batch.tube((0, cy, 0.12), (0, cy, 0.92), 0.057, rail, 12)
            batch.tube((0, cy, 0.7), (0, cy, 0.78), 0.061, band, 12)
            if m + 4 < length - 3:
                for z in [0.54, 0.86]:
                    batch.tube((0, cy, z), (0, cy + 4, z), 0.034, rail)
        for val in [a + 0.54, b - 0.54]:
            batch.tube((0, val, 0.13), (0, val, 1.04), 0.123, band, 16)
            batch.tube((0, val, 0.13), (0, val, 0.6), 0.135, rail, 16)
    batch.finish("Markt • refuge and cycleway", 0.014)
