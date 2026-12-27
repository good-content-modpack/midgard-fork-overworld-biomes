package net.sbeev.midgard;

import com.ferreusveritas.dynamictrees.worldgen.JoCode;
import com.ferreusveritas.dynamictrees.worldgen.JoCodeRegistry;
import net.minecraft.core.Direction;
import net.minecraft.resources.ResourceLocation;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

class VanillaTreeShapesTest {
    @AfterEach
    void clear() {
        JoCodeRegistry.clear();
    }

    private static List<String> lines(String path) throws IOException {
        var stream = VanillaTreeShapesTest.class.getResourceAsStream(path);
        assertNotNull(stream, path);
        try (var reader = new BufferedReader(new InputStreamReader(stream, StandardCharsets.UTF_8))) {
            return reader.lines().toList();
        }
    }

    @Test
    void supplementsKeepEveryStockEntryIncludingRepeatedWeights() throws IOException {
        var counts = Map.of("oak",112, "birch",112, "spruce",106, "cherry",140, "dark_oak",136, "acacia",112);
        for (var name : counts.keySet()) {
            var id = ResourceLocation.fromNamespaceAndPath("dynamictrees", name);
            var stock = lines("/trees/dynamictrees/jo_codes/" + name + ".txt");
            var additions = lines("/trees/dtmidgard/midgard_shapes/" + name + ".txt");
            assertEquals(counts.get(name), stock.size(), name);
            for (var line : stock) {
                JoCodeRegistry.register(id, Integer.parseInt(line.substring(0,1)), new JoCode(line.substring(2)));
            }
            VanillaTreeShapes.append(id, additions, JoCode::new);
            for (int radius = 2; radius <= 8; radius++) {
                String prefix = radius + ":";
                var original = stock.stream().filter(s -> s.startsWith(prefix)).map(s -> s.substring(2)).toList();
                var pool = JoCodeRegistry.getCodes(id, radius).stream().map(JoCode::toString).toList();
                assertEquals(original, pool.subList(0, original.size()), name + prefix);
                var extra = additions.stream().filter(s -> s.startsWith(prefix)).map(s -> s.substring(2)).toList();
                assertFalse(extra.isEmpty(), name + prefix);
                assertEquals(extra, pool.subList(original.size(), pool.size()), name + prefix);
            }
        }
    }

    @Test
    void malformedRowsAndDecoderFailuresLeaveStockAndLaterSupplementsIntact() {
        var id = ResourceLocation.fromNamespaceAndPath("dynamictrees", "oak");
        var stock = new JoCode("JJJK");
        JoCodeRegistry.register(id, 3, stock);
        VanillaTreeShapes.append(id, List.of("3:JJJK", "9:JJJJ", "3", "3:", "3:???", "3:JKJK", "3:JJJJ"), code -> {
            if (code.equals("JKJK")) throw new IllegalArgumentException("bad optional template");
            return new JoCode(code);
        });
        assertEquals(List.of("JJJK", "JJJJ"), JoCodeRegistry.getCodes(id,3).stream().map(JoCode::toString).toList());
        assertSame(stock, JoCodeRegistry.getCodes(id,3).get(0));
    }

    @Test
    void rotationAndRepeatAreIgnoredOnlyInTheSameBucket() {
        var id = ResourceLocation.fromNamespaceAndPath("dynamictrees", "oak");
        var original = new JoCode("JJJK");
        JoCodeRegistry.register(id, 3, original);
        var rotated = new JoCode("JJJK").rotate(Direction.EAST).toString();
        assertNotEquals("JJJK", rotated);
        var additions = List.of("3:" + rotated, "4:" + rotated, "3:JJJJ", "3:JJJJ");
        VanillaTreeShapes.append(id, additions, JoCode::new);
        VanillaTreeShapes.append(id, additions, JoCode::new);
        assertEquals(List.of("JJJK", "JJJJ"), JoCodeRegistry.getCodes(id,3).stream().map(JoCode::toString).toList());
        assertSame(original, JoCodeRegistry.getCodes(id,3).get(0));
        assertEquals(List.of(rotated), JoCodeRegistry.getCodes(id,4).stream().map(JoCode::toString).toList());
        assertTrue(JoCodeRegistry.getCodes(id,true).isEmpty());
    }
}
