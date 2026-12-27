"""Compile the upstream trees to DT data without editing the reference artwork."""
import json
import shutil
import tempfile
from pathlib import Path
from land import land_ranges
from shapes import library

SOURCE = Path('src/main/resources')
OUT = Path('build/forests')
DT = 'trees/dtmidgard'
ASSETS = 'assets/dtmidgard'
LOOT = 'data/dtmidgard/loot_tables'
TREES = SOURCE / 'data/ohthetreesyoullgrow/structures/features/trees'
VANILLA = ('oak', 'birch', 'spruce', 'cherry', 'dark_oak', 'acacia')
# Every DT thick branch exposes states 1..24, even on a narrower family.
# Inner pairs are (largest DT radius, texture), ordered from twig to trunk.
BARK = {
    'aspen': ((3, 'aspen_log_0'), (6, 'aspen_log_1'), (7, 'rough_aspen_log'), (24, 'furrowed_aspen_log')),
    'maple': ((3, 'maple_log_0'), (6, 'maple_log_1'), (24, 'maple_log_2')),
}
# Family, primitive foliage, energy, first limb height, upward weight, taper.
SPECIES = {
    'pine': ('pine', 'pine', 18, 3, 7, .37),
    'white_pine': ('pine', 'light_pine', 30, 7, 5, .31),
    'aspen': ('aspen', 'aspen', 20, 7, 14, .22),
    'yellow_aspen': ('aspen', 'yellow_aspen', 20, 7, 14, .22),
    'maple': ('maple', 'maple', 23, 5, 3, .27),
    'red_maple': ('maple', 'red_maple', 23, 4, 2, .27),
    'orange_maple': ('maple', 'orange_maple', 22, 5, 4, .28),
    'yellow_maple': ('maple', 'yellow_maple', 23, 6, 4, .25),
}
# Eight radius units per block of diameter. The two pine species share a
# branch block, but not a trunk ceiling or a surface-root threshold.
BASE_RADIUS = {'aspen':12, 'maple':20, 'pine':14, 'white_pine':24}


def anatomy(kind):
    # bottom_flare reads block 3 and writes +1/+2 directly to blocks 2/1,
    # bypassing the species clamp. Leave room for it, then size roots last.
    flare, roots, scale, reach = {
        'aspen': (8, 11, 32, 1),
        'pine': (7, 13, 26, 2),
        'white_pine': (7, 17, 24, 3),
        'maple': (6, 13, 20, 3),
    }[kind]
    return [
        {'name':'bottom_flare', 'properties':{'min_radius':flare}},
        {'name':'roots', 'properties':{'min_trunk_radius':roots, 'scale_factor':scale, 'level_limit':reach}},
    ]


def write(name, obj):
    path = OUT / (name + '.json')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2) + '\n')


def read(path):
    return json.loads(path.read_text())


def table(*entries):
    return {'type':'minecraft:block', 'pools':[{'rolls':1, 'entries':[entry]} for entry in entries]}


def loot(name, family, foliage):
    seed = {'type':'dynamictrees:seed_item', 'conditions':[
        {'condition':'minecraft:survives_explosion'}, {'condition':'dynamictrees:seasonal_seed_drop_chance'},
        {'condition':'minecraft:table_bonus','enchantment':'minecraft:fortune','chances':[.015625,.03125,.046875,.0625]}]}
    sheared = {'type':'minecraft:item','name':f'midgard:{foliage}_leaves','conditions':[
        {'condition':'minecraft:any_of','terms':[
            {'condition':'forge:can_tool_perform_action','action':'shears_dig'},
            {'condition':'minecraft:match_tool','predicate':{'enchantments':[
                {'enchantment':'minecraft:silk_touch','levels':{'min':1}}]}}]}]}
    write(f'{LOOT}/blocks/{name}_leaves', table({'type':'minecraft:alternatives','children':[sheared,seed]}))
    write(f'{LOOT}/trees/leaves/{name}', table(seed))
    write(f'{LOOT}/trees/voluntary/{name}', table({'type':'minecraft:item','name':f'dtmidgard:{name}_seed',
          'conditions':[{'condition':'dynamictrees:voluntary_seed_drop_chance','rarity':1.0}]}))
    if family == name:
        for prefix in ('','stripped_'):
            write(f'{LOOT}/trees/branches/{prefix}{name}', table(*[
                {'type':'minecraft:item','name':item,'functions':[
                    {'function':f'dynamictrees:multiply_{kind}_count'},{'function':'minecraft:explosion_decay'}]}
                for item,kind in [(f'midgard:{prefix}{name}_log','logs'),('minecraft:stick','sticks')]]))


def family_data(name, lang):
    write(f'{DT}/families/{name}', {'common_species':f'dtmidgard:{name}', 'common_leaves':f'dtmidgard:{name}',
        'primitive_log':f'midgard:{name}_log', 'primitive_stripped_log':f'midgard:stripped_{name}_log',
        'max_branch_radius':BASE_RADIUS['white_pine' if name == 'pine' else name],
        'generate_surface_root':True, 'max_signal_depth':64})
    root = name+'_root'
    root_bark = BARK[name][-1][1] if name in BARK else name+'_log'
    write(f'{ASSETS}/blockstates/{root}', {'variants':{'':{'model':'dtmidgard:block/'+root}}})
    write(f'{ASSETS}/models/block/{root}', {'loader':'dynamictrees:surface_root',
          'textures':{'bark':'midgard:block/'+root_bark}})
    lang['block.dtmidgard.'+root] = name.title()+' Root'
    for prefix in ('','stripped_'):
        branch = f'{prefix}{name}_branch'
        log = f'{prefix}{name}_log'
        bands = BARK.get(prefix+name, ((24, log),))
        variants = {}
        for index, (last, bark) in enumerate(bands):
            model = branch if index == 0 else f'{branch}_{last}'
            textures = {'bark':'midgard:block/'+bark, 'rings':f'midgard:block/{log}_top'}
            write(f'{ASSETS}/models/block/{model}', {'loader':'dynamictrees:branch',
                  'family':'dtmidgard:'+name, 'textures':textures})
            variant = {'model':'dtmidgard:block/'+model}
            if len(bands) == 1:
                variants[''] = variant
            else:
                for radius in range(len(variants)+1, last+1):
                    variants[f'radius={radius}'] = variant
            if not prefix and index == 0:
                write(f'{ASSETS}/models/item/{branch}', {'parent':'dynamictrees:item/branch', 'textures':textures})
        write(f'{ASSETS}/blockstates/{branch}', {'variants':variants})
        lang['block.dtmidgard.'+branch] = branch.replace('_',' ').title()


def species_data(name, lang):
    family, foliage, energy, clear, up, taper = SPECIES[name]
    if name == family:
        family_data(name, lang)
    profile = {'family':'dtmidgard:'+family,'leaves_properties':'dtmidgard:'+name,
        'primitive_sapling':f'midgard:{name}_sapling', 'generate_sapling':True,'generate_seed':True,
        'acceptable_soils':['dirt_like'],'world_gen_acceptable_soils':['snow_like'],
        'signal_energy':energy,'tapering':taper,'lowest_branch_height':clear,'up_probability':up,
        'world_gen_leaf_map_height':48, 'growth_rate':.9, 'perfect_biomes':{'name':f'midgard:.*{family}.*'}}
    kind = 'white_pine' if name == 'white_pine' else family
    profile['max_branch_radius'] = BASE_RADIUS[kind] - 2
    profile['features'] = anatomy(kind)
    leaves = {'primitive_leaves':f'midgard:{foliage}_leaves'}
    if family == 'pine':
        white = name == 'white_pine'
        profile['growth_logic_kit'] = {'name':'dynamictrees:conifer', 'properties':{
            'energy_divisor':2.5 if white else 3.5, 'horizontal_limiter':8 if white else 4,
            'height_variation':5 if white else 4, 'variate_lowest_branch':True}}
        profile['features'].append('conifer_topper')
        leaves.update(cell_kit='dynamictrees:conifer',smother=12 if white else 8,light_requirement=11)
    elif family == 'maple':
        profile['features'].append('bee_nest')
        # DT's broad 7x5x7 cluster supports overlapping crowns. Yellow maple
        # uses the smaller deciduous cluster for gaps between the boughs.
        kit = 'deciduous' if name == 'yellow_maple' else 'dark_oak'
        depth = {'maple':5, 'red_maple':4, 'orange_maple':6, 'yellow_maple':4}[name]
        leaves.update(cell_kit='dynamictrees:'+kit,smother=depth,light_requirement=12)
    else:
        leaves.update(cell_kit='dynamictrees:deciduous',smother=3,light_requirement=13)
    write(f'{DT}/species/{name}', profile)
    write(f'{DT}/leaves_properties/{name}', leaves)
    # Existing palette variants carry the artist's leaf transparency and needle shapes.
    write(f'{ASSETS}/blockstates/{name}_leaves', {'variants':{'':[
        {'model':f'midgard:block/{family}/{foliage}_leaves_{i}'} for i in range(4)]}})
    write(f'{ASSETS}/blockstates/{name}_sapling', {'variants':{'':{'model':f'midgard:block/{family}/{name}_sapling'}}})
    write(f'{ASSETS}/models/item/{name}_seed', {'parent':'minecraft:item/generated',
          'textures':{'layer0':f'midgard:block/{name}_sapling'}})
    title = name.replace('_',' ').title()
    lang['species.dtmidgard.'+name] = title
    lang[f'item.dtmidgard.{name}_seed'] = title + (' Cone' if family == 'pine' else ' Seed')
    for suffix in ('leaves','sapling'):
        lang[f'block.dtmidgard.{name}_{suffix}'] = title + ' ' + suffix.title()
    loot(name, family, foliage)


def migrate_biomes():
    world = OUT / 'data/midgard/worldgen'
    # Remove only placed static trees. Keep native shrubs, bamboo, carpets and debris.
    removed = set()
    for p in (world/'placed_feature').rglob('*.json'):
        key = read(p)['feature']
        if not key.startswith('midgard:'):
            continue
        feature = read(world / 'configured_feature' / (key.split(':')[1]+'.json'))
        if feature['type'] != 'ohthetreesyoullgrow:tree_from_nbt_v1' and key != 'midgard:monsoon_forest_trees':
            continue
        if key.startswith(('midgard:ground_bushes/', 'midgard:bamboo/', 'midgard:acacia/shrub_acacia_')):
            continue
        removed.add('midgard:'+p.relative_to(world/'placed_feature').with_suffix('').as_posix())
        p.unlink()
    rules = read(Path('forest/stands.json'))
    affected = set()
    biomes = set()
    for p in (OUT/'data').glob('*/worldgen/biome/*.json'):
        biome = read(p)
        name = p.parents[2].name + ':' + p.stem
        biomes.add(name)
        for step in biome['features']:
            if removed.intersection(step):
                affected.add(name)
                step[:] = [id for id in step if id not in removed]
        write(str(p.relative_to(OUT).with_suffix('')),biome)
    if affected - rules.keys() or rules.keys() - biomes:
        raise ValueError((affected - rules.keys(), rules.keys() - biomes))
    placements = []
    for name,(density,chance,blend) in rules.items():
        weights = {('dtmidgard:' if k in SPECIES else 'dynamictrees:')+k:w for k,w in blend.items()}
        placements.append({'select':{'name':name},'apply':{'species':{'random':weights},
            'density':[density], 'chance':chance, 'forestness':min(1,density*chance)}})
    write(f'{DT}/world_gen/default',placements)
    # Keep the Midgard surface rules but preserve the pack's existing Tectonic
    # router, broad temperature zones and geology ownership.
    settings = read(world/'noise_settings/midgard_noise_settings.json')
    settings['ore_veins_enabled'] = False
    for channel in ('temperature','vegetation'):
        settings['noise_router'][channel] = {'type':'minecraft:shifted_noise','noise':'minecraft:'+channel,
            'shift_x':'minecraft:shift_x','shift_y':0.0,'shift_z':'minecraft:shift_z','xz_scale':0.025,'y_scale':0.0}
    write('data/midgard/worldgen/noise_settings/midgard_noise_settings',settings)

    preset = read(world/'world_preset/midgard.json')
    source = preset['dimensions']['minecraft:overworld']['generator']['biome_source']
    source['biomes'] = [part for row in source['biomes'] for part in land_ranges(row)]
    write('data/midgard/worldgen/world_preset/midgard', preset)


def generate():
    global OUT
    target = OUT
    target.parent.mkdir(parents=True, exist_ok=True)
    owned = Path(tempfile.mkdtemp(prefix='.forests-stage-', dir=target.parent))
    staged, prior = owned/'staged', owned/'prior'
    promoted = False
    try:
        OUT = staged
        try:
            compile_into_output()
        finally:
            OUT = target
        if target.exists():
            target.rename(prior)
        try:
            staged.rename(target)
            promoted = True
        except BaseException:
            if prior.exists():
                prior.rename(target)
            raise
    finally:
        # If even restoration failed, leave the previous-good directory for recovery.
        if promoted or not prior.exists():
            shutil.rmtree(owned)


def compile_into_output():
    shutil.copytree(SOURCE,OUT)
    shutil.rmtree(OUT/'data/treeplacer')
    pack = OUT/'pack.mcmeta'
    pack.write_text(pack.read_text().replace('${mod_id}', 'Better Midgard'))
    # These upstream data files refer to unregistered prototypes, not live blocks.
    for key in ('recipes/malachite_block', 'recipes/malachite_from_block',
                'loot_tables/blocks/autumnal_maple_leaves', 'loot_tables/blocks/autumnal_aspen_leaves'):
        (OUT/'data/midgard'/(key + '.json')).unlink()
    path = OUT/'data/midgard/recipes/white_sandstone_from_sand.json'
    path.write_text(path.read_text().replace('minecraft:white_sandstone', 'midgard:white_sandstone'))
    # The upstream light-pine loot points at two unregistered sapling IDs.
    path = OUT/'data/midgard/loot_tables/blocks/light_pine_leaves.json'
    path.write_text(path.read_text().replace('light_pine_sapling', 'pine_sapling'))
    migrate_biomes()
    lang = {}
    for species in SPECIES:
        species_data(species, lang)
    write(f'{ASSETS}/lang/en_us', lang)
    # Contribute through DT's aggregate tags so Minecraft's logs, leaves and
    # saplings and pack tool/physics consumers see the living blocks too.
    branches = sorted({family for family,*_ in SPECIES.values()})
    for tag, suffix, keys in [('blocks/leaves','leaves',SPECIES),
                              ('blocks/saplings','sapling',SPECIES),
                              ('items/seeds','seed',SPECIES),
                              ('blocks/branches_that_burn','branch',branches),
                              ('items/branches_that_burn','branch',branches),
                              ('blocks/stripped_branches_that_burn','branch',['stripped_'+b for b in branches])]:
        write('data/dynamictrees/tags/'+tag, {'values':[f'dtmidgard:{k}_{suffix}' for k in keys]})
    write('data/minecraft/tags/worldgen/biome/is_overworld', {
        'values':read(SOURCE/'data/minecraft/tags/worldgen/biome/is_overworld.json')['values']
            + ['midgard:subtropical_pine_forest']})
    # DT takes only one resource per path. Keep supplements out of its base pool.
    for species in [*SPECIES, *VANILLA]:
        folder = 'midgard_shapes' if species in VANILLA else 'jo_codes'
        source = SPECIES[species][0] if species in SPECIES and species != 'white_pine' else species
        dest = OUT/DT/f'{folder}/{species}.txt'
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text(library(TREES,source))


if __name__ == '__main__':
    generate()
