package net.sbeev.midgard;

import com.ferreusveritas.dynamictrees.api.TreeRegistry;
import com.ferreusveritas.dynamictrees.api.registry.RegistryHandler;
import com.ferreusveritas.dynamictrees.systems.SeedSaplingRecipe;
import net.minecraft.world.level.block.Block;
import net.minecraftforge.fml.common.Mod;
import net.minecraftforge.fml.event.lifecycle.FMLCommonSetupEvent;
import net.minecraftforge.fml.javafmlmod.FMLJavaModLoadingContext;
import net.sbeev.midgard.block.ModBlocks;

/** Separate DT namespace: Midgard already registers static pine_branch, maple_leaves, etc. */
@Mod("dtmidgard")
public final class LivingForests {
    public LivingForests(FMLJavaModLoadingContext context) {
        RegistryHandler.setup("dtmidgard");
        context.getModEventBus().addListener(this::setup);
        context.getModEventBus().addListener(VanillaTreeShapes::register);
    }

    private void setup(FMLCommonSetupEvent event) {
        event.enqueueWork(() -> {
            alias("oak", ModBlocks.REALISTIC_OAK_SAPLING.get());
            alias("birch", ModBlocks.REALISTIC_BIRCH_SAPLING.get());
            alias("spruce", ModBlocks.REALISTIC_SPRUCE_SAPLING.get());
            alias("dark_oak", ModBlocks.REALISTIC_DARK_OAK_SAPLING.get());
            alias("cherry", ModBlocks.REALISTIC_CHERRY_SAPLING.get());
            alias("acacia", ModBlocks.REALISTIC_ACACIA_SAPLING.get());
            alias("jungle", ModBlocks.REALISTIC_JUNGLE_SAPLING.get());
        });
    }

    private static void alias(String name, Block block) {
        var alias = new SeedSaplingRecipe(block, block.asItem());
        alias.setCanCraftSeedToSapling(false);
        alias.setCanCraftSaplingToSeed(false);
        TreeRegistry.findSpecies("dynamictrees:" + name).addPrimitiveSaplingRecipe(alias);
    }
}
