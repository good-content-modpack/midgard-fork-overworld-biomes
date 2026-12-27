package net.sbeev.midgard;

import com.ferreusveritas.dynamictrees.api.TreeRegistry;
import com.ferreusveritas.dynamictrees.api.event.AddResourceLoadersEvent;
import com.ferreusveritas.dynamictrees.api.resource.ResourceAccessor;
import com.ferreusveritas.dynamictrees.api.resource.loading.AbstractResourceLoader;
import com.ferreusveritas.dynamictrees.resources.Resources;
import com.ferreusveritas.dynamictrees.resources.loader.JoCodeResourcePreparer;
import com.ferreusveritas.dynamictrees.worldgen.JoCode;
import com.ferreusveritas.dynamictrees.worldgen.JoCodeRegistry;
import com.mojang.logging.LogUtils;
import net.minecraft.core.Direction;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.packs.resources.ResourceManager;

import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.function.Function;
import java.util.regex.Pattern;

/** DT rebuilds the registry on reload. Append to the winning tree pack instead of shadowing it. */
final class VanillaTreeShapes extends AbstractResourceLoader<List<String>> {
    private static final Pattern ROW = Pattern.compile("([2-8]):([A-Za-z0-9+/]+)");
    private static final org.slf4j.Logger LOG = LogUtils.getLogger();
    private static final Set<String> SPECIES = Set.of("oak", "birch", "spruce", "cherry", "dark_oak", "acacia");

    private VanillaTreeShapes() {
        super(new JoCodeResourcePreparer("midgard_shapes"));
    }

    static void register(AddResourceLoadersEvent event) {
        event.getResourceManager().addLoaderAfter(new VanillaTreeShapes(), Resources.JO_CODE_LOADER);
    }

    @Override
    public void applyOnReload(ResourceAccessor<List<String>> resources, ResourceManager manager) {
        for (var resource : resources.getAllResources()) {
            var source = resource.getLocation();
            if (!source.getNamespace().equals("dtmidgard") || !SPECIES.contains(source.getPath())) continue;
            var id = ResourceLocation.fromNamespaceAndPath("dynamictrees", source.getPath());
            append(id, resource.getResource(), TreeRegistry.findSpecies(id)::getJoCode);
        }
    }

    static void append(ResourceLocation id, List<String> lines, Function<String, JoCode> decode) {
        var seen = new HashMap<Integer, Set<String>>();
        for (int index = 0; index < lines.size(); index++) {
            String line = lines.get(index);
            var row = ROW.matcher(line);
            if (!row.matches()) {
                LOG.warn("Skipping invalid Midgard shape supplement for {} on line {}", id, index + 1);
                continue;
            }
            int radius = Integer.parseInt(row.group(1));
            JoCode candidate;
            String key;
            try {
                candidate = decode.apply(row.group(2)).setCareful(false);
                key = rotationKey(candidate);
            } catch (RuntimeException invalid) {
                LOG.warn("Skipping unreadable Midgard shape supplement for {} on line {}", id, index + 1, invalid);
                continue;
            }
            var keys = seen.computeIfAbsent(radius, r -> {
                var existing = new HashSet<String>();
                for (var code : JoCodeRegistry.getCodes(id, r)) existing.add(rotationKey(code));
                return existing;
            });
            if (keys.add(key)) JoCodeRegistry.register(id, radius, candidate);
        }
    }

    // rotate mutates its receiver; never turn a live DT template while comparing it.
    private static String rotationKey(JoCode code) {
        String key = code.toString();
        var copy = new JoCode(key);
        for (int turn = 1; turn < 4; turn++) {
            String rotated = copy.rotate(Direction.WEST).toString();
            if (rotated.compareTo(key) < 0) key = rotated;
        }
        return key;
    }
}
