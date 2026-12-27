package net.sbeev.midgard.mixin;

import net.minecraft.world.entity.vehicle.Boat;
import net.minecraft.world.entity.vehicle.ChestBoat;
import net.minecraft.world.item.Item;
import net.sbeev.midgard.entity.ModBoatTypes;
import net.sbeev.midgard.item.ModItems;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin({Boat.class, ChestBoat.class})
abstract class BoatDropMixin {
    @Inject(method = "getDropItem", at = @At("HEAD"), cancellable = true)
    private void midgard$dropOwnItem(CallbackInfoReturnable<Item> callback) {
        Boat boat = (Boat) (Object) this;
        Boat.Type type = boat.getVariant();
        boolean chest = boat instanceof ChestBoat;
        if (type == ModBoatTypes.PINE) callback.setReturnValue((chest ? ModItems.PINE_CHEST_BOAT : ModItems.PINE_BOAT).get());
        else if (type == ModBoatTypes.ASPEN) callback.setReturnValue((chest ? ModItems.ASPEN_CHEST_BOAT : ModItems.ASPEN_BOAT).get());
        else if (type == ModBoatTypes.MAPLE) callback.setReturnValue((chest ? ModItems.MAPLE_CHEST_BOAT : ModItems.MAPLE_BOAT).get());
    }
}
