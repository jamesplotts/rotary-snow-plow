using System;
using HarmonyLib;

namespace RotarySnowPlow
{
    internal static class Patcher
    {
        private static Harmony _harmony;

        public static void Patch(string id)
        {
            _harmony = new Harmony(id);
            try
            {
                _harmony.PatchAll(typeof(Patcher).Assembly);
                ModEntry.Log?.Info("RotarySnowPlow: patched Car.HandleModelsLoaded and Equipment UI registration.");
            }
            catch (Exception ex)
            {
                _harmony.UnpatchAll(id);
                _harmony = null;
                ModEntry.Log?.Error("RotarySnowPlow: patching failed, mod inactive: " + ex.Message);
            }
        }

        public static void Unpatch()
        {
            _harmony?.UnpatchAll(_harmony.Id);
            _harmony = null;
        }
    }
}
