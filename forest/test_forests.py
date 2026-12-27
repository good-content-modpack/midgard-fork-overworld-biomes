"""Check the actual resources going into the JAR, not only the source templates."""
import math
import sys
import struct
import unittest
from generate import SOURCE, OUT, DT, SPECIES, TREES, ASSETS, read
from shapes import STEP, ALPHABET, plus, skeleton, encode


if sys.flags.optimize:
    raise RuntimeError('forest contracts require Python without -O/PYTHONOPTIMIZE')


def branches(code):
    p = (0,0,0)
    stack, seen = [], set()
    for index,c in enumerate(code):
        for shift in (3,0):
            instruction = (ALPHABET.index(c) >> shift) & 7
            if instruction == 6:
                stack.append(p)
            elif instruction == 7:
                if not stack:
                    assert index == len(code)-1 and not shift, 'early termination'
                    continue
                p = stack.pop()
            else:
                p = plus(p,STEP[instruction])
                assert p not in seen and p[1] > 0, p
                assert sum(plus(p,d) in seen for d in STEP) == int(bool(seen)), ('loop',p)
                seen.add(p)
    assert not stack
    return seen


def projected_base(wood, species):
    """DT 1.4.11 InflatorNode on an unobstructed skeleton, not a worldgen test."""
    radii = {}
    def inflate(pos, parent):
        # Direction order matters: DT keeps the last child's fractional radius
        # on the return path, reading the others from integer block states.
        children = [inflate(q, pos) for q in (plus(pos, step) for step in STEP)
                    if q in wood and q != parent]
        radius = 1
        if children:
            area = children[-1]**2 + sum(int(r)**2 for r in children[:-1])
            cap = species['max_branch_radius'] if pos[0] == pos[2] == 0 else 8
            radius = min(cap, max(2, math.sqrt(area) + 1.5 * species['tapering']))
        radii[pos] = int(radius)
        return radius
    inflate((0,1,0), None)
    third = radii[0,3,0]
    minimum = species['features'][0]['properties']['min_radius']
    return third + 2 if third > minimum else radii[0,1,0]


class ForestTest(unittest.TestCase):
    def test_living_shapes(self):
        for file in [*(OUT/'trees').glob('*/jo_codes/*.txt'), *(OUT/DT/'midgard_shapes').glob('*.txt')]:
            with self.subTest(file=file.name):
                heights, widths, radii = [], [], set()
                mature = []
                for line in file.read_text().splitlines():
                    radius,code = line.split(':')
                    radii.add(int(radius))
                    graph = branches(code)
                    heights.append(max(y for x,y,z in graph))
                    if int(radius) == 8:
                        mature.append(heights[-1])
                    widths.append(max(max(abs(x),abs(z)) for x,y,z in graph))
                    self.assertLessEqual(widths[-1],int(radius))
                self.assertEqual(set(range(2,9)),radii)
                if file.stem in ('pine','spruce'):
                    self.assertGreaterEqual(min(mature), 17)
                    self.assertGreater(len(mature), 1)
                if file.stem not in SPECIES:
                    self.assertLessEqual(max(heights),28)
                if file.stem in SPECIES:
                    self.assertLess(max(heights),46)
                    self.assertGreaterEqual(max(heights), {'white_pine':29, 'maple':22, 'aspen':18}.get(file.stem, 10))

    def test_vanilla_supplements_never_shadow_dt(self):
        self.assertFalse((OUT/'trees/dynamictrees/jo_codes').exists())
        self.assertEqual({'oak','birch','spruce','cherry','dark_oak','acacia'},
                         {p.stem for p in (OUT/DT/'midgard_shapes').glob('*.txt')})
        self.assertEqual(set(SPECIES), {p.stem for p in (OUT/DT/'jo_codes').glob('*.txt')})

    def test_original_crowns(self):
        def pool(name, radius):
            lines = (OUT/DT/f'jo_codes/{name}.txt').read_text().splitlines()
            entries = [line.split(':')[1] for line in lines if line.startswith(f'{radius}:')]
            self.assertEqual(len(entries),len(set(entries)))
            return set(entries)
        huge = {encode(skeleton(f)[0], 8) for f in (TREES/'aspen_tree').glob('huge*canopy*.nbt')}
        self.assertEqual(2, len(huge))
        for name in ('aspen','yellow_aspen'):
            for radius in (6,7,8):
                self.assertTrue(huge <= pool(name, radius))
        maples = {encode(skeleton(f)[0], 8) for f in (TREES/'maple_tree').glob('big_maple_tree_canopy*.nbt')}
        self.assertEqual(4, len(maples))
        for name in ('maple','red_maple','orange_maple','yellow_maple'):
            self.assertTrue(maples <= pool(name,8))
        crowns = {encode(skeleton(f)[0], 8, 1) for f in (TREES/'pine_tree').glob('white_pine_tree_canopy*.nbt')}
        self.assertEqual(4, len(crowns))
        self.assertTrue(crowns <= pool('white_pine',8))
        for radius in range(2,6):
            forms = pool('white_pine',radius)
            self.assertGreaterEqual(len(forms),2)
            self.assertTrue(all(max(y for x,y,z in branches(code)) <= 21 for code in forms))

    def test_bark_palette(self):
        for family, palette in [('maple', ['maple_log_0']*3 + ['maple_log_1']*3 + ['maple_log_2']*2),
                                ('aspen', ['aspen_log_0']*3 + ['aspen_log_1']*3 + ['rough_aspen_log','furrowed_aspen_log'])]:
            states = read(OUT/ASSETS/f'blockstates/{family}_branch.json')['variants']
            palette.extend([palette[-1]] * 16)
            self.assertEqual({f'radius={i}' for i in range(1,25)}, set(states))
            for radius, bark in enumerate(palette,1):
                path = states[f'radius={radius}']['model'].split(':')[1]
                model = read(OUT/ASSETS/f'models/{path}.json')
                self.assertEqual('dynamictrees:branch', model['loader'])
                self.assertEqual('dtmidgard:'+family, model['family'])
                self.assertEqual({'bark':'midgard:block/'+bark, 'rings':f'midgard:block/{family}_log_top'}, model['textures'])
            stripped = read(OUT/ASSETS/f'models/block/stripped_{family}_branch.json')
            self.assertEqual(f'midgard:block/stripped_{family}_log', stripped['textures']['bark'])

    def test_thick_wood_resources(self):
        for family, ceiling, bark in [('aspen',12,'furrowed_aspen_log'), ('maple',20,'maple_log_2'), ('pine',24,'pine_log')]:
            data = read(OUT/DT/f'families/{family}.json')
            self.assertEqual(ceiling, data['max_branch_radius'])
            self.assertIs(True, data['generate_surface_root'])
            state = read(OUT/ASSETS/f'blockstates/{family}_root.json')
            self.assertEqual(f'dtmidgard:block/{family}_root', state['variants']['']['model'])
            model = read(OUT/ASSETS/f'models/block/{family}_root.json')
            self.assertEqual('dynamictrees:surface_root', model['loader'])
            self.assertEqual('midgard:block/'+bark, model['textures']['bark'])
            for prefix in ('','stripped_'):
                model = read(OUT/ASSETS/f'models/block/{prefix}{family}_branch.json')
                self.assertEqual('dtmidgard:'+family, model['family'])
                self.assertEqual('dynamictrees:branch', model['loader'])
                rings = model['textures']['rings']
                self.assertEqual(f'midgard:block/{prefix}{family}_log_top', rings)
                png = (OUT/f'assets/midgard/textures/block/{prefix}{family}_log_top_thick.png').read_bytes()
                self.assertEqual(b'\x89PNG\r\n\x1a\n', png[:8])
                self.assertEqual((48,48), struct.unpack('>II', png[16:24]))

    def test_flare_limits_and_root_eligibility(self):
        for name in SPECIES:
            with self.subTest(species=name):
                profile = read(OUT/DT/f'species/{name}.json')
                family = profile['family'].split(':')[1]
                cap = {'aspen':12, 'maple':20, 'pine':14, 'white_pine':24}[name if name == 'white_pine' else family]
                self.assertEqual(cap, profile['max_branch_radius'] + 2)
                self.assertLessEqual(cap, read(OUT/DT/f'families/{family}.json')['max_branch_radius'])
                flare, roots = profile['features'][:2]
                self.assertEqual(('bottom_flare','roots'), (flare['name'],roots['name']))
                props = roots['properties']
                threshold = props['min_trunk_radius']
                self.assertGreater(threshold, 8)
                self.assertIn(props['level_limit'], (1,2,3))
                self.assertGreaterEqual(8 * threshold / props['scale_factor'], 1)
                by_size = {i:[] for i in range(2,9)}
                for line in (OUT/DT/f'jo_codes/{name}.txt').read_text().splitlines():
                    size, code = line.split(':')
                    wood = branches(code)
                    self.assertTrue({(0,h,0) for h in (1,2,3)} <= wood)
                    for _ in range(4):
                        base = projected_base(wood, profile)
                        self.assertLessEqual(base, cap)
                        by_size[int(size)].append(base)
                        wood = {(-z,y,x) for x,y,z in wood}
                self.assertLess(max(by_size[2]), threshold)
                self.assertGreaterEqual(max(by_size[8]), threshold)
                if name == 'pine' or family == 'aspen':
                    self.assertLess(min(by_size[8]), threshold)

    def test_crown_profiles(self):
        profiles = {s:read(OUT/DT/f'species/{s}.json') for s in SPECIES}
        for name, profile in profiles.items():
            leaves = read(OUT/DT/f'leaves_properties/{name}.json')
            self.assertEqual('dtmidgard:'+name, profile['leaves_properties'])
            family = profile['family'].split(':')[1]
            if family == 'pine':
                self.assertIn('conifer_topper', profile['features'])
                self.assertEqual('dynamictrees:conifer', profile['growth_logic_kit']['name'])
                logic = profile['growth_logic_kit']['properties']
                self.assertGreater(logic['height_variation'], 0)
                self.assertTrue(logic['variate_lowest_branch'])
                self.assertEqual('dynamictrees:conifer', leaves['cell_kit'])
            elif family == 'maple':
                self.assertIn('bee_nest', profile['features'])
                kit = 'deciduous' if name == 'yellow_maple' else 'dark_oak'
                self.assertEqual('dynamictrees:'+kit, leaves['cell_kit'])
                self.assertGreater(leaves['smother'], 3)
            else:
                self.assertEqual('dynamictrees:deciduous', leaves['cell_kit'])
                self.assertEqual(3, leaves['smother'])
                self.assertGreater(profile['up_probability'], profiles['maple']['up_probability'])
        pine, white = (profiles[s]['growth_logic_kit']['properties'] for s in ('pine','white_pine'))
        self.assertLess(pine['horizontal_limiter'], white['horizontal_limiter'])
        self.assertGreater(pine['energy_divisor'], white['energy_divisor'])
        self.assertLess(profiles['pine']['lowest_branch_height'], profiles['white_pine']['lowest_branch_height'])

    def test_species_resources(self):
        for species in SPECIES:
            d = read(OUT/DT/f'species/{species}.json')
            self.assertTrue((OUT/DT/f'jo_codes/{species}.txt').is_file())
            for field,folder in [('family','families'),('leaves_properties','leaves_properties')]:
                key = d[field].split(':')[1]
                self.assertTrue((OUT/DT/f'{folder}/{key}.json').is_file())
        for file in (OUT/ASSETS/'blockstates').glob('*.json'):
            states = read(file)['variants']
            if file.stem not in ('aspen_branch','maple_branch'):
                self.assertIn('', states)
            for variants in states.values():
                for variant in variants if isinstance(variants,list) else [variants]:
                    namespace,path = variant['model'].split(':')
                    self.assertTrue((OUT/f'assets/{namespace}/models/{path}.json').is_file(),variant)
        for file in (OUT/ASSETS/'models').rglob('*.json'):
            for texture in read(file)['textures'].values():
                namespace,path = texture.split(':')
                self.assertTrue((OUT/f'assets/{namespace}/textures/{path}.png').is_file(),texture)

    def test_dt_tags(self):
        tags = OUT/'data/dynamictrees/tags'
        for folder,plural,suffix in [('blocks','leaves','leaves'),('blocks','saplings','sapling'),('items','seeds','seed')]:
            self.assertCountEqual(read(tags/folder/(plural+'.json'))['values'],
                                  [f'dtmidgard:{name}_{suffix}' for name in SPECIES])
        for folder,prefix in [('blocks',''),('blocks','stripped_'),('items','')]:
            self.assertCountEqual(read(tags/folder/(prefix+'branches_that_burn.json'))['values'],
                                  [f'dtmidgard:{prefix}{name}_branch' for name in ('pine','maple','aspen')])

    def test_land_partitions(self):
        path = 'data/midgard/worldgen/world_preset/midgard.json'
        original, generated = read(SOURCE/path), read(OUT/path)
        def take_rows(preset):
            return preset['dimensions']['minecraft:overworld']['generator']['biome_source'].pop('biomes')
        before, after = take_rows(original), take_rows(generated)
        self.assertEqual(original, generated)  # settings, other dimensions, source type
        self.assertEqual({r['biome'] for r in before}, {r['biome'] for r in after})
        ridges = {'plains', 'forest', 'birch_forest', 'dark_forest', 'meadow', 'taiga',
                  'old_growth_pine_taiga', 'windswept_hills', 'windswept_forest', 'savanna',
                  'savanna_plateau', 'windswept_savanna', 'desert', 'badlands'}
        peaks = {'jagged_peaks', 'stony_peaks'}
        rows = iter(after)
        for row in before:
            name = row['biome'].removeprefix('minecraft:')
            if name not in ridges | peaks:
                self.assertEqual(next(rows), row)  # includes water, cave and existing Midgard rows
                continue
            axis = 'erosion' if name in peaks else 'weirdness'
            params = row['parameters']
            start, end = params[axis]
            pieces = []
            while start < end:
                part = next(rows)
                low, high = part['parameters'][axis]
                self.assertEqual(low, start)
                self.assertLess(low, high)
                self.assertLessEqual(high, end)
                self.assertEqual(part['parameters'], {**params, axis: [low, high]})
                if part['biome'] != row['biome']:
                    self.assertTrue(part['biome'].startswith('midgard:'))
                    if name in peaks:
                        self.assertGreaterEqual(low, -.65)
                    else:
                        self.assertTrue(high <= -.06 or low >= .06)
                pieces.append(part['biome'])
                start = high
            self.assertIn(row['biome'], pieces)
            self.assertGreater(len(set(pieces)), 1)
        self.assertIsNone(next(rows, None))

    def test_land_habitats(self):
        # Interior climate points, before regional providers. A split into one
        # ubiquitous Midgard biome would satisfy the partition check alone.
        preset = read(OUT/'data/midgard/worldgen/world_preset/midgard.json')
        rows = preset['dimensions']['minecraft:overworld']['generator']['biome_source']['biomes']
        for temp, humidity, left, center, right in [
            (-.4, .2, 'autumnal_maple_forest', 'taiga', 'boreal_forest'),
            (0, .2, 'maple_forest', 'forest', 'aspen_forest'),
            (0, .5, 'aspen_forest', 'dark_forest', 'autumnal_aspen_forest'),
            (.4, .4, 'steppe', 'savanna', 'monsoon_forest'),
            (.7, -.4, 'xeric_shrubland', 'desert', 'xeric_shrubland'),
        ]:
            for w, expected in [(-.2, 'midgard:'+left), (.1, 'minecraft:'+center), (.2, 'midgard:'+right)]:
                point = dict(temperature=temp, humidity=humidity, weirdness=w,
                             continentalness=.4, erosion=.2, depth=-.002)
                matches = [row['biome'] for row in rows if all(
                    row['parameters'][k][0] <= v <= row['parameters'][k][1] for k,v in point.items())]
                self.assertEqual(matches, [expected], point)

    def test_placement_ownership(self):
        world = OUT/'data/midgard/worldgen'
        for path in (OUT/'data').glob('*/worldgen/biome/*.json'):
            for step in read(path)['features']:
                for key in step:
                    if key.startswith('midgard:'):
                        feature = read(world/'placed_feature'/(key.split(':')[1]+'.json'))['feature']
                        if not feature.startswith('midgard:'):
                            continue
                        self.assertNotEqual(feature,'midgard:monsoon_forest_trees')
                        config = read(world/'configured_feature'/(feature.split(':')[1]+'.json'))
                        if config['type'] == 'ohthetreesyoullgrow:tree_from_nbt_v1':
                            self.assertTrue(feature.startswith(('midgard:ground_bushes/','midgard:bamboo/','midgard:acacia/shrub_acacia_')),key)
        settings = read(world/'noise_settings/midgard_noise_settings.json')
        self.assertIs(settings['ore_veins_enabled'],False)
        for channel in ('temperature','vegetation'):
            self.assertEqual(settings['noise_router'][channel]['xz_scale'],.025)


if __name__ == '__main__':
    unittest.main()
