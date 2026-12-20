"""Extract living branch graphs from the original artist's NBT, offline only."""
from collections import deque, defaultdict
from gzip import decompress
from io import BytesIO
from struct import unpack

# Direction ordinals in JoCode: DOWN UP NORTH SOUTH WEST EAST FORK RETURN.
STEP = [(0,-1,0), (0,1,0), (0,0,-1), (0,0,1), (-1,0,0), (1,0,0)]
ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'


def structure(file):
    """Minimal reader for trusted, checked-in Java structure block palettes."""
    stream = BytesIO(decompress(file.read_bytes()))
    def number(fmt, size):
        return unpack('>' + fmt, stream.read(size))[0]
    def text():
        return stream.read(number('H', 2)).decode()
    def payload(kind):
        if 1 <= kind <= 6:
            return number('bhiqfd'[kind-1], (1,2,4,8,4,8)[kind-1])
        if kind == 8:
            return text()
        if kind == 9:
            element = number('B', 1)
            return [payload(element) for _ in range(number('i', 4))]
        if kind == 10:
            result = {}
            while child := number('B', 1):
                name = text()
                result[name] = payload(child)
            return result
        if kind in (7, 11, 12):
            return stream.read(number('i', 4) * {7:1, 11:4, 12:8}[kind])
        raise ValueError((file, kind))
    if number('B', 1) != 10:
        raise ValueError(file)
    text()
    root = payload(10)
    palette = [i['Name'].split(':')[1] for i in root['palette']]
    return {tuple(b['pos']): palette[b['state']] for b in root['blocks']}


def plus(a, b):
    return tuple(x+y for x,y in zip(a,b))


def skeleton(file):
    blocks = structure(file)
    marker = next((p for p,v in blocks.items() if v == 'red_wool'), None)
    if marker is None:
        # Three conifer tops omit the lower marker. Both markers share an axis.
        x, _, z = next(p for p,v in blocks.items() if v == 'white_wool')
        marker = (x, -1, z)
    ox, oy, oz = marker
    wood = {(x-ox,y-oy,z-oz) for (x,y,z),v in blocks.items()
            if y > oy and v.endswith(('_branch','_trunk','_log','_wood'))}
    root = (0,1,0)
    wood.add(root)
    # Conifer art can hide empty trunk cells inside the needles. Bridge only
    # the central leader, up to actual wood, never out to floating side twigs.
    if file.parent.name in ('pine_tree', 'spruce_tree'):
        tip = max(y for x,y,z in wood if x == z == 0)
        wood.update((0,y,0) for y in range(1,tip+1))
    # A trunk may occupy several adjacent voxels. DT inflates its own single
    # center line. Keep the longest ascending path first, then attach side limbs
    # only where they have exactly one face neighbour (no DT analysis loops).
    parents = {root: None}
    queue = deque([root])
    while queue:
        p = queue.popleft()
        for direction in (1,2,3,4,5,0):
            q = plus(p, STEP[direction])
            if q in wood and q not in parents:
                parents[q] = p
                queue.append(q)
    top = max(parents, key=lambda p: (p[1], -abs(p[0])-abs(p[2])))
    path = []
    while top:
        path.append(top)
        top = parents[top]
    if len(path) < 2:
        raise ValueError(f'No connected stem in {file}')
    graph = defaultdict(list)
    for p,q in zip(path[1:],path):
        graph[p].append(q)
    seen = set(path)
    queue = deque(path)
    while queue:
        p = queue.popleft()
        for step in STEP:
            q = plus(p,step)
            if q not in wood or q in seen or q[1] < 2:
                continue
            if sum(plus(q,d) in seen for d in STEP) == 1:
                seen.add(q)
                graph[p].append(q)
                queue.append(q)
    return graph, max(max(abs(x),abs(z)) for x,y,z in seen), max(y for x,y,z in seen)


def encode(graph, radius, extension=0, max_depth=62):
    instructions = [1] * (1 + extension)
    def emit(p, depth):
        if depth >= max_depth:
            return
        children = [q for q in graph.get(p,[]) if max(abs(q[0]),abs(q[2])) <= radius]
        for index,q in enumerate(children):
            fork = index < len(children)-1
            if fork:
                instructions.append(6)
            instructions.append(STEP.index(tuple(b-a for a,b in zip(p,q))))
            emit(q, depth + 1)
            if fork:
                instructions.append(7)
    emit((0,1,0), 1 + extension)
    if len(instructions) % 2:
        instructions.append(7)
    return ''.join(ALPHABET[a*8+b] for a,b in zip(instructions[::2], instructions[1::2]))


def library(source, species):
    family = 'pine' if species == 'white_pine' else species
    forms = []
    for file in sorted((source / (family + '_tree')).glob('*canopy*.nbt')):
        if family == 'pine' and ('white_pine' in file.name) != (species == 'white_pine'):
            continue
        # The huge yellow aspen is a mirror, not a rotation. Keep both;
        # the bucket set below already collapses actual palette duplicates.
        if file.name.startswith(('tiny_pine_', 'shrub_acacia_')):
            continue  # no supportable mature trunk
        graph, width, height = skeleton(file)
        # Ordinary pines in Midgard are placed on a separate trunk template.
        extension = 4 if file.name.startswith('pine_tree_canopy') else 0
        # DT's conifer topper ends one block below the large white-pine art.
        if file.name.startswith('white_pine_tree_canopy'):
            extension = 1
        # Narrow mature conifers have short limbs. Width alone would assign
        # almost every pine to radius 2 and repeat one shape at radii 4–8.
        target = width + 1
        if species in ('pine', 'spruce'):
            target = 6 if height + extension >= 17 else min(5, max(target, (height + extension) // 3))
        # Keep the author's explicit old-growth classes available at large
        # radii even when a tall crown happens to be narrower than its peers.
        large = file.name.startswith(('big_maple_tree_canopy', 'white_pine_tree_canopy'))
        forms.append((graph, max(2,min(8,target)), width, extension, large))
    codes = []
    for radius in range(2,9):
        distance = min(abs(target-radius) for _,target,_,_,_ in forms)
        # Native families allow a 32-step signal and 32-high leaf map; avoid
        # truncating analysis mid-branch. Midgard families have 64/48 instead.
        limit = 44 if family in ('aspen','maple','pine') else 28
        bucket = set()
        for graph,target,width,extra,large in forms:
            match = abs(target-radius) == distance
            if species == 'white_pine':
                # Width alone assigned the tallest source to the smallest
                # clearings. Only prune the two short forms for tight sites.
                match = (not large) if radius < 6 else width <= radius
            elif species == 'maple' and radius == 8:
                match = match or large
            if match:
                bucket.add(encode(graph,radius,extra,limit))
        if not bucket:
            raise ValueError((species, radius))
        codes.extend(f'{radius}:{code}' for code in sorted(bucket))
    return '\n'.join(codes) + '\n'
