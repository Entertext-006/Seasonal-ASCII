"""Time-based seasonal changes for live playback."""

from .seasons import FIXED, PaletteWeights, Season

DEFAULT_TRANSITION_SECONDS = 10.0
DEFAULT_HOLD_SECONDS = 8.0
ORDER = tuple(FIXED)
GOLD_WEIGHTS = (0, 1, 0, 0, 0)

# Each pair marks the start and end of a track within the transition.
# Profiles also work when a user chooses a non-adjacent season.
WINDOWS = {
    "autumn": {
        "foliage_color": (.41, .93), "density": (.31, .96), "leaf_visibility": (.43, .99),
        "branches": (.24, .91), "branch_snow": (.02, .63), "ground_snow": (.08, .74),
        "ground_color": (.30, .97), "litter": (.46, 1), "water": (.17, .94),
        "light": (.08, .87), "leaves": (.26, .91), "flakes": (.01, .51),
        "petals": (.04, .66), "bloom": (.08, .69),
    },
    "winter": {
        "foliage_color": (.21, .92), "density": (.05, .86), "leaf_visibility": (.30, .97),
        "branches": (.04, .70), "branch_snow": (.32, .92), "ground_snow": (.23, .99),
        "ground_color": (.32, .93), "litter": (.57, .97), "water": (.23, .98),
        "light": (.14, .91), "leaves": (.37, .96), "flakes": (.19, .94),
        "petals": (.03, .48), "bloom": (.08, .58),
    },
    "spring": {
        "foliage_color": (.29, .89), "density": (.16, .95), "leaf_visibility": (.21, .93),
        "branches": (.42, .98), "branch_snow": (.03, .71), "ground_snow": (.07, .93),
        "ground_color": (.21, .90), "litter": (.11, .87), "water": (.23, .91),
        "light": (.07, .96), "leaves": (.05, .62), "flakes": (.01, .68),
        "petals": (.48, 1), "bloom": (.39, .97),
    },
    "summer": {
        "foliage_color": (.23, .96), "density": (.17, .98), "leaf_visibility": (.16, .77),
        "branches": (.34, .96), "branch_snow": (.02, .56), "ground_snow": (.06, .69),
        "ground_color": (.21, .94), "litter": (.05, .77), "water": (.18, .89),
        "light": (.11, .98), "leaves": (.05, .60), "flakes": (.01, .48),
        "petals": (.04, .71), "bloom": (.07, .76),
    },
}


def _ease(progress: float, start: float, end: float) -> float:
    value = min(1.0, max(0.0, (progress - start) / (end - start)))
    return value * value * (3.0 - 2.0 * value)


def _mix_weights(first: PaletteWeights, last: PaletteWeights, amount: float) -> PaletteWeights:
    return tuple(a + (b - a) * amount for a, b in zip(first, last))


def transition_at(source: Season, target: Season, progress: float) -> Season:
    if progress <= 0:
        return source
    if progress >= 1:
        return target

    def amount(track: str) -> float:
        return _ease(progress, *WINDOWS[target.name][track])

    def change(first: float, last: float, track: str) -> float:
        return first + (last - first) * amount(track)

    foliage = source.palette_weights("foliage_mid")
    if target.name == "autumn":
        green = foliage[0] + foliage[4]
        foliage = _mix_weights(foliage, GOLD_WEIGHTS, green * _ease(progress, .03, .45))

    leaves = change(source.leaves, target.leaves, "leaves")
    if target.name == "winter":
        shedding = _ease(progress, .05, .32) * (1 - _ease(progress, .56, .95))
        leaves += (1 - leaves) * source.foliage * shedding * .74

    melt = change(source.snow_melt, target.snow_melt, "ground_snow")
    if source.snow > target.snow:
        thaw = _ease(progress, .06, .42) * (1 - _ease(progress, .67, .98))
        melt += (1 - melt) * (source.snow - target.snow) * thaw

    return Season(
        name=target.name,
        warmth=change(source.warmth, target.warmth, "light"),
        foliage=change(source.foliage, target.foliage, "density"),
        snow=change(source.snow, target.snow, "ground_snow"),
        flakes=change(source.flakes, target.flakes, "flakes"),
        leaves=leaves,
        petals=change(source.petals, target.petals, "petals"),
        bloom=change(source.bloom, target.bloom, "bloom"),
        weights=_mix_weights(source.weights, target.weights, amount("light")),
        foliage_weights=_mix_weights(foliage, target.palette_weights("foliage_mid"), amount("foliage_color")),
        ground_weights=_mix_weights(source.palette_weights("meadow"), target.palette_weights("meadow"),
                                    amount("ground_color")),
        water_weights=_mix_weights(source.palette_weights("water"), target.palette_weights("water"), amount("water")),
        leaf_visibility=change(source.leaf_visibility, target.leaf_visibility, "leaf_visibility"),
        branch_visibility=change(source.exposed_branches, target.exposed_branches, "branches"),
        branch_snow=change(source.snow_on_branches, target.snow_on_branches, "branch_snow"),
        snow_melt=melt,
        leaf_litter=change(source.litter_on_ground, target.litter_on_ground, "litter"),
    )


class SeasonalCycle:
    def __init__(self, initial: str | None = None, *, transition_seconds=DEFAULT_TRANSITION_SECONDS,
                 hold_seconds=DEFAULT_HOLD_SECONDS):
        self.transition_seconds = transition_seconds
        self.hold_seconds = hold_seconds
        self._selected = initial
        self._anchor = initial or ORDER[0]
        self._source = FIXED[self._anchor]
        self._started_at = 0.0
        self._arrival = 0.0
        self._auto_from = 0.0

    def select(self, requested: str | None, elapsed: float) -> None:
        if requested == self._selected:
            return
        if requested is None:
            # Finish any transition already underway, then hold its destination.
            self._auto_from = max(elapsed, self._arrival)
        else:
            self._source = self.at(elapsed)
            self._anchor = requested
            self._started_at = elapsed
            length = 0 if self._source is FIXED[requested] else self.transition_seconds
            self._arrival = elapsed + length
        self._selected = requested

    def at(self, elapsed: float) -> Season:
        if elapsed < self._arrival:
            progress = (elapsed - self._started_at) / self.transition_seconds
            return transition_at(self._source, FIXED[self._anchor], progress)
        if self._selected is not None:
            return FIXED[self._selected]

        slot, offset = divmod(max(0.0, elapsed - self._auto_from), self.hold_seconds + self.transition_seconds)
        index = (ORDER.index(self._anchor) + int(slot)) % len(ORDER)
        current = FIXED[ORDER[index]]
        if offset <= self.hold_seconds:
            return current
        target = FIXED[ORDER[(index + 1) % len(ORDER)]]
        return transition_at(current, target, (offset - self.hold_seconds) / self.transition_seconds)
