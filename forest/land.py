"""Partition existing inland climate ranges for the fresh-world Midgard preset."""

# Keep a vanilla corridor on either side of the river range (weirdness ±0.06).
# Outside it, use the sign of the ridge noise for neighboring forest variants.
# Hills cluster near ±0.5 in Tectonic, so retain a wider corridor there. These
# are noise coordinates, not probabilities; TerraBlender still owns its regions.
INLAND = {
    # vanilla biome                limit  negative ridge             positive ridge
    'plains':                       (.12, 'forest_edge',              'sparse_aspen_forest'),
    'forest':                       (.12, 'maple_forest',             'aspen_forest'),
    'birch_forest':                 (.32, 'aspen_forest',             'aspen_forest'),
    'dark_forest':                  (.12, 'aspen_forest',             'autumnal_aspen_forest'),
    'meadow':                       (.27, 'sparse_aspen_forest',      'sparse_autumnal_aspen_forest'),
    'taiga':                        (.12, 'autumnal_maple_forest',    'boreal_forest'),
    'old_growth_pine_taiga':        (.16, 'boreal_forest',            'pine_forest'),
    'windswept_hills':              (.36, 'sparse_pine_forest',       'pine_forest'),
    'windswept_forest':             (.39, 'sparse_pine_forest',       'pine_forest'),
    'savanna':                      (.14, 'steppe',                   'monsoon_forest'),
    'savanna_plateau':              (.27, 'steppe',                   'monsoon_forest'),
    'windswept_savanna':            (.16, 'steppe',                   'monsoon_forest'),
    'desert':                       (.18, 'xeric_shrubland',          'xeric_shrubland'),
    'badlands':                     (.20, 'xeric_shrubland',          'xeric_shrubland'),
}


def land_ranges(row):
    """Split on one axis only. Never expand a range into a neighboring habitat."""
    biome = row['biome']
    p = row['parameters']
    if biome in ('minecraft:jagged_peaks', 'minecraft:stony_peaks'):
        # Leave high summits intact; the less rugged flanks are often near sea level.
        if biome == 'minecraft:jagged_peaks':
            flank = 'snowy_windswept_hills'
        else:
            flank = 'arid_peaks' if p['temperature'][0] >= .35 else 'sparse_aspen_forest'
        axis = 'erosion'
        bands = [(-1, -.65, biome), (-.65, 1, 'midgard:' + flank)]
    elif biome.removeprefix('minecraft:') in INLAND:
        limit, negative, positive = INLAND[biome.removeprefix('minecraft:')]
        axis = 'weirdness'
        # Desert spans [-2, 2], wider than the other inland ranges.
        low, high = p[axis]
        bands = [(low, -limit, 'midgard:' + negative), (-limit, limit, biome),
                 (limit, high, 'midgard:' + positive)]
    else:
        yield row
        return

    low, high = p[axis]
    for start, end, name in bands:
        lower, upper = max(low, start), min(high, end)
        if lower < upper:
            yield {'biome': name, 'parameters': {**p, axis: [lower, upper]}}
