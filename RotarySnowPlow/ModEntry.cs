using Railroader.Modding;

namespace RotarySnowPlow
{
    // Entry point for Railroader's built-in mod loader (0.6+).
    // Must not reference Harmony types directly until HarmonyResolver.Install runs.
    public sealed class ModEntry : IModEntryPoint
    {
        internal static IModLogger Log;

        public void OnModLoad(IModContext context)
        {
            Log = context.Log;
            HarmonyResolver.Install(context.ModDirectory);
            RotaryCar.Load(context.ModDirectory);
            RotaryEquipmentUI.Register();
            Patcher.Patch(context.ModIdentifier);
        }

        public void OnModUnload()
        {
            Patcher.Unpatch();
            RotaryCar.Unload();
            Log = null;
        }
    }
}
