# SPDX-License-Identifier: Apache-2.0
"""Deterministic guillotine layout for rectangular steel blanks."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Rectangle:
    x: int
    y: int
    length: int
    width: int

    @property
    def area(self) -> int:
        return self.length * self.width

    def cut(self, length: int, width: int) -> tuple["Rectangle", ...]:
        """Split the open stock along two lines and keep the larger free span."""
        dx, dy = self.length - length, self.width - width
        if dx * self.width >= self.length * dy:
            rest = (Rectangle(self.x + length, self.y, dx, self.width),
                    Rectangle(self.x, self.y + width, length, dy))
        else:
            rest = (Rectangle(self.x + length, self.y, dx, width),
                    Rectangle(self.x, self.y + width, self.length, dy))
        return tuple(row for row in rest if row.area)


def place_blanks(demand: list, free: dict[str, tuple[Rectangle, ...]], pieces: dict[str, tuple[int, int, bool]],
                 arrivals: dict[str, int], opened: set[str], gap: int) -> tuple[list, dict, str | None]:
    """Try a full block kit with copies of the free lists. No optimality claim."""
    spaces = free.copy()
    used = set(opened)
    placements = []
    for sheet_ids, key in demand:
        length, width, rotate = pieces[key]
        orientations = [(length, width, False)]
        if rotate and length != width:
            orientations.append((width, length, True))
        fits = [
            (sheet not in used, arrivals[sheet], min(rect.length - a - gap, rect.width - b - gap),
             rect.area - (a + gap) * (b + gap), sheet, i, turned, a, b)
            for sheet in sheet_ids for i, rect in enumerate(spaces[sheet])
            for a, b, turned in orientations if a + gap <= rect.length and b + gap <= rect.width
        ]
        if not fits:
            return [], free, key
        _, _, _, _, sheet, index, turned, a, b = min(fits)
        rect = spaces[sheet][index]
        remaining = spaces[sheet]
        spaces[sheet] = remaining[:index] + remaining[index + 1:] + rect.cut(a + gap, b + gap)
        used.add(sheet)
        placements.append({"blank": key, "sheet": sheet, "x_mm": rect.x, "y_mm": rect.y,
                           "length_mm": a, "width_mm": b, "rotated": turned})
    return placements, spaces, None
