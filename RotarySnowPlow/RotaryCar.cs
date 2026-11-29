using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Game.Mow;
using Game.State;
using HarmonyLib;
using KeyValue.Runtime;
using Model;
using Model.Ops;
using RollingStock;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;

namespace RotarySnowPlow
{
    // Fits the 1922 ALCO-Cooke Rotary Snow Plow (body + spinning 10-scoop rotor + pivoting snow chute)
    // and its matching riveted steel tender onto Railroader's base 40ft car chassis.
    internal static class RotaryCar
    {
        public const string RotaryId = "jamesplotts/up-rotary-900074";
        public const string TenderId = "jamesplotts/up-rotary-900074-tender";

        // Exact pivots exported by blender/rotary_up900074.py (Unity coords: +X right, +Y up, +Z forward)
        public static readonly Vector3 RotorPivot = new Vector3(0f, 1.8574f, 4.8882f);
        public static readonly Vector3 ChutePivot = new Vector3(0f, 3.4574f, 4.4310f);

        private readonly struct MaterialSpec
        {
            public readonly string StyleClass;
            public readonly Color Colour;
            public readonly string TexPrefix;
            public readonly float Smoothness;
            public readonly float Metallic;
            public readonly float BumpScale;
            public readonly Color? Emission;
            public readonly bool IsHeadlight;

            public MaterialSpec(string styleClass, Color colour, string texPrefix, float smoothness, float metallic, float bumpScale,
                Color? emission = null, bool isHeadlight = false)
            {
                StyleClass = styleClass;
                Colour = colour;
                TexPrefix = texPrefix;
                Smoothness = smoothness;
                Metallic = metallic;
                BumpScale = bumpScale;
                Emission = emission;
                IsHeadlight = isHeadlight;
            }
        }

        private static readonly Dictionary<string, MaterialSpec> Paints =
            new Dictionary<string, MaterialSpec>
            {
                ["paint_body"] = new MaterialSpec("body", new Color(0.08f, 0.08f, 0.09f), "wood_siding", 0.08f, 0.00f, 0.95f),
                ["wood_trim"] = new MaterialSpec("body", new Color(0.08f, 0.08f, 0.09f), "wood_trim", 0.10f, 0.00f, 0.80f),
                ["paint_steel"] = new MaterialSpec("steel", new Color(0.06f, 0.06f, 0.07f), "painted_steel", 0.16f, 0.24f, 0.85f),
                ["rotor_steel"] = new MaterialSpec(null, new Color(0.75f, 0.73f, 0.71f), "rotor_steel", 0.34f, 0.65f, 0.90f),
                ["roof"] = new MaterialSpec("roof", new Color(0.05f, 0.05f, 0.06f), "roof_canvas", 0.06f, 0.04f, 0.75f),
                ["brass"] = new MaterialSpec(null, new Color(0.95f, 0.88f, 0.70f), "brass_hw", 0.55f, 0.85f, 0.55f),
                ["glass"] = new MaterialSpec(null, new Color(0.613f, 0.613f, 0.613f, 0.0f), null, 0.97f, 1.00f, 0.00f),
                ["glass_lit"] = new MaterialSpec(null, new Color(1.00f, 0.92f, 0.70f), null, 0.60f, 0.00f, 0.00f,
                    emission: new Color(2.4f, 2.0f, 1.3f), isHeadlight: true),
                ["dark_int"] = new MaterialSpec(null, new Color(0.025f, 0.025f, 0.028f), null, 0.05f, 0.00f, 0.00f),
                ["cab_green"] = new MaterialSpec(null, new Color(0.24f, 0.56f, 0.34f), "wood_siding", 0.14f, 0.00f, 0.75f),
                ["red_lever"] = new MaterialSpec(null, new Color(0.62f, 0.10f, 0.08f), "painted_steel", 0.32f, 0.20f, 0.45f),
                ["fire_glow"] = new MaterialSpec(null, new Color(1.00f, 0.36f, 0.06f), null, 0.25f, 0.00f, 0.00f,
                    emission: new Color(3.2f, 0.95f, 0.14f)),
            };

        private static readonly AccessTools.FieldRef<Car, Renderer[]> BodyRenderers =
            AccessTools.FieldRefAccess<Car, Renderer[]>("_bodyRenderers");
        private static readonly PropertyInfo ComponentHostProperty =
            AccessTools.Property(typeof(Car), "ComponentHost");
        private static readonly MethodInfo LoadImage = Type.GetType("UnityEngine.ImageConversion, UnityEngine.ImageConversionModule")
            ?.GetMethod("LoadImage", new[] { typeof(Texture2D), typeof(byte[]), typeof(bool) });

        private static string _modelsDir;
        private static string _texturesDir;
        private static readonly Dictionary<string, ObjMesh> Meshes = new Dictionary<string, ObjMesh>();
        private static readonly Dictionary<string, Texture2D> Textures = new Dictionary<string, Texture2D>();

        public static bool IsManagedCar(string identifier) => identifier == RotaryId || identifier == TenderId;

        public static void Load(string modDirectory)
        {
            _modelsDir = Path.Combine(modDirectory, "Models");
            _texturesDir = Path.Combine(modDirectory, "Textures");
            if (Directory.Exists(_texturesDir))
            {
                int count = 0;
                foreach (var spec in Paints.Values)
                {
                    if (string.IsNullOrEmpty(spec.TexPrefix))
                        continue;
                    if (GetTexture(spec.TexPrefix + "_base.png", linear: false) != null)
                        count++;
                    if (GetTexture(spec.TexPrefix + "_normal.png", linear: true) != null)
                        count++;
                }
                ModEntry.Log?.Info($"RotarySnowPlow: loaded {count} surface textures.");
            }
        }

        public static void Unload()
        {
            foreach (Texture2D tex in Textures.Values)
                if (tex != null)
                    Object.Destroy(tex);
            Textures.Clear();
            foreach (ObjMesh mesh in Meshes.Values)
                if (mesh?.Mesh != null)
                    Object.Destroy(mesh.Mesh);
            Meshes.Clear();
        }

        private static ObjMesh GetMesh(string fileStem)
        {
            if (Meshes.TryGetValue(fileStem, out ObjMesh cached))
                return cached;
            string path = Path.Combine(_modelsDir, fileStem + ".obj");
            ObjMesh mesh = ObjMesh.Read(path, "Rotary " + fileStem);
            Meshes[fileStem] = mesh;
            ModEntry.Log?.Info($"RotarySnowPlow: loaded {fileStem}.obj ({mesh.Mesh.vertexCount} verts).");
            return mesh;
        }

        private static Texture2D GetTexture(string file, bool linear)
        {
            if (string.IsNullOrEmpty(_texturesDir))
                return null;
            if (Textures.TryGetValue(file, out Texture2D cached))
                return cached;
            string path = Path.Combine(_texturesDir, file);
            if (!File.Exists(path) || LoadImage == null)
            {
                Textures[file] = null;
                return null;
            }
            var tex = new Texture2D(2, 2, TextureFormat.RGBA32, true, linear)
            {
                name = "RotarySnowPlow " + file,
                wrapMode = TextureWrapMode.Repeat,
                filterMode = FilterMode.Trilinear,
                anisoLevel = 8,
            };
            if (!(bool)LoadImage.Invoke(null, new object[] { tex, File.ReadAllBytes(path), false }))
            {
                Object.Destroy(tex);
                ModEntry.Log?.Error("RotarySnowPlow: couldn't read texture " + path);
                Textures[file] = null;
                return null;
            }
            tex.Apply(true, true);
            Textures[file] = tex;
            return tex;
        }

        public static void EnsureTenderInitialized(Car tender)
        {
            if (tender == null || !StateManager.IsHost || tender.KeyValueObject == null)
                return;
            if (tender.KeyValueObject["rotary.tender.init"].BoolValueOrDefault(false))
                return;

            var slots = tender.Definition?.LoadSlots;
            if (slots != null)
            {
                for (int i = 0; i < slots.Count; i++)
                {
                    var existing = tender.GetLoadInfo(i);
                    if (!existing.HasValue || existing.Value.Quantity <= 0.01f)
                    {
                        string loadId = slots[i].RequiredLoadIdentifier;
                        if (!string.IsNullOrEmpty(loadId) && slots[i].MaximumCapacity > 0f)
                            tender.SetLoadInfo(i, new CarLoadInfo(loadId, slots[i].MaximumCapacity));
                    }
                }
            }
            tender.KeyValueObject["rotary.tender.init"] = Value.Bool(true);
        }

        public static void Fit(Car car)
        {
            string id = car.DefinitionInfo.Identifier;
            if (id == TenderId)
            {
                // Uses Railroader's native USRA riveted steel tender model (rr/lt-462-p43a) untouched!
                EnsureTenderInitialized(car);
                return;
            }

            Renderer[] baseRenderers = BodyRenderers(car) ?? new Renderer[0];
            Material template = baseRenderers.Select(r => r.sharedMaterial).FirstOrDefault(m => m != null && m.HasProperty("_BaseColor"));
            if (template == null)
            {
                ModEntry.Log?.Error("RotarySnowPlow: no template car material found on " + car.DisplayName);
                return;
            }
            int layer = baseRenderers.First(r => r.sharedMaterial == template).gameObject.layer;

            // Hide all base boxcar geometry (our rotary carries its own full underframe & flanger).
            foreach (Renderer r in baseRenderers)
                r.forceRenderingOff = true;

            var root = new GameObject("UP 900074 Rotary");
            root.SetActive(false);
            root.layer = layer;
            root.transform.SetParent(car.BodyTransform, false);

            var addedRenderers = new List<Renderer>();
            StyleSource styleSource = StyleSourceOf(car);
            StylePainter painter = styleSource != null ? root.AddComponent<StylePainter>() : null;
            painter?.Setup(styleSource);

            var bodyR = AttachPart(root.transform, "Body", GetMesh("up900074-body"), Vector3.zero, layer, template, painter, out Material litMat);
            addedRenderers.Add(bodyR);

            var rotorR = AttachPart(root.transform, "Rotor", GetMesh("up900074-rotor"), RotorPivot, layer, template, painter, out _);
            addedRenderers.Add(rotorR);

            var chuteR = AttachPart(root.transform, "Chute", GetMesh("up900074-chute"), ChutePivot, layer, template, painter, out _);
            addedRenderers.Add(chuteR);

            var controller = root.AddComponent<RotaryController>();
            controller.Setup(car, rotorR.transform, chuteR.transform, litMat);

            CarShaderHelper.ApplyCarLayer(addedRenderers.ToArray());
            BodyRenderers(car) = baseRenderers.Concat(addedRenderers).ToArray();
            root.SetActive(true);
        }

        private static MeshRenderer AttachPart(Transform parent, string partName, ObjMesh objMesh, Vector3 localPos,
            int layer, Material template, StylePainter painter, out Material litMaterial)
        {
            litMaterial = null;
            var go = new GameObject(partName);
            go.layer = layer;
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;
            go.AddComponent<MeshFilter>().sharedMesh = objMesh.Mesh;

            var materials = new Material[objMesh.Materials.Count];
            var classes = new string[materials.Length];
            for (int i = 0; i < materials.Length; i++)
            {
                string matName = objMesh.Materials[i];
                MaterialSpec spec = Paints.TryGetValue(matName, out var p)
                    ? p
                    : new MaterialSpec("body", Color.gray, null, 0.1f, 0f, 0.5f);

                Material m;
                if (matName == "glass")
                {
                    m = CreateTransparentGlassMaterial(template, spec);
                }
                else if (spec.Emission.HasValue)
                {
                    m = CreateEmissiveMaterial(template, matName, spec);
                    if (spec.IsHeadlight)
                        litMaterial = m;
                }
                else
                {
                    m = new Material(template) { name = "Rotary " + matName };
                    m.DisableKeyword("_PAINTMAP_ENABLE");
                    foreach (int propId in m.GetTexturePropertyNameIDs())
                        m.SetTexture(propId, null);

                    m.SetColor("_BaseColor", spec.Colour);
                    Weather(m, spec.Smoothness, spec.Metallic);

                    if (!string.IsNullOrEmpty(spec.TexPrefix))
                    {
                        Texture2D baseTex = GetTexture(spec.TexPrefix + "_base.png", linear: false);
                        if (baseTex != null)
                        {
                            if (m.HasProperty("_MainTex"))
                                m.SetTexture("_MainTex", baseTex);
                            if (m.HasProperty("_BaseMap"))
                                m.SetTexture("_BaseMap", baseTex);
                        }
                        Texture2D normalTex = GetTexture(spec.TexPrefix + "_normal.png", linear: true);
                        if (normalTex != null && m.HasProperty("_BumpMap"))
                        {
                            m.SetTexture("_BumpMap", normalTex);
                            if (m.HasProperty("_BumpScale"))
                                m.SetFloat("_BumpScale", spec.BumpScale);
                        }
                    }
                }

                materials[i] = m;
                classes[i] = spec.StyleClass;
            }

            var renderer = go.AddComponent<MeshRenderer>();
            renderer.sharedMaterials = materials;
            painter?.AddTarget(renderer, classes);
            return renderer;
        }

        private static Material CreateEmissiveMaterial(Material fallbackTemplate, string matName, MaterialSpec spec)
        {
            // Railroader's custom car paint shader does not emit HDR light; use URP Lit so
            // headlight lenses, illuminated number boards, markers, and firebox embers actually glow.
            Shader urpLit = Shader.Find("Universal Render Pipeline/Lit")
                            ?? Shader.Find("Universal Render Pipeline/Simple Lit");
            Material m = urpLit != null
                ? new Material(urpLit) { name = "Rotary " + matName }
                : new Material(fallbackTemplate) { name = "Rotary " + matName };

            if (urpLit == null)
            {
                m.DisableKeyword("_PAINTMAP_ENABLE");
                foreach (int propId in m.GetTexturePropertyNameIDs())
                    m.SetTexture(propId, null);
            }

            if (m.HasProperty("_BaseColor"))
                m.SetColor("_BaseColor", spec.Colour);
            if (m.HasProperty("_Color"))
                m.SetColor("_Color", spec.Colour);
            Weather(m, spec.Smoothness, spec.Metallic);

            if (spec.Emission.HasValue && m.HasProperty("_EmissionColor"))
            {
                m.EnableKeyword("_EMISSION");
                m.SetColor("_EmissionColor", spec.Emission.Value);
                m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
            }
            return m;
        }

        private static Material CreateTransparentGlassMaterial(Material fallbackTemplate, MaterialSpec spec)
        {
            // 1. Prefer cloning Railroader's exact native passenger-car window glass material if loaded!
            Material nativeGlass = Resources.FindObjectsOfTypeAll<Material>()
                .FirstOrDefault(m => m != null && m.name == "Railroader Window Glass (Shared)");
            if (nativeGlass != null)
                return new Material(nativeGlass) { name = "Rotary glass" };

            // 2. Otherwise build the exact same URP Premultiplied-Alpha neutral clear reflective glass
            //    used by Railroader's passenger cars (_BaseColor=(0.613,0.613,0.613,0), Metallic=1, Smoothness=0.97).
            Shader urpLit = Shader.Find("Universal Render Pipeline/Lit")
                            ?? Shader.Find("Universal Render Pipeline/Simple Lit");
            if (urpLit != null)
            {
                var gm = new Material(urpLit) { name = "Rotary glass" };
                gm.SetFloat("_Surface", 1f);
                gm.SetFloat("_Blend", 1f); // Premultiply -> crisp sky specular reflections with zero milky/blue tint!
                gm.SetFloat("_SrcBlend", (float)BlendMode.One);
                gm.SetFloat("_DstBlend", (float)BlendMode.OneMinusSrcAlpha);
                gm.SetFloat("_ZWrite", 0f);
                gm.SetFloat("_AlphaClip", 0f);
                gm.SetOverrideTag("RenderType", "Transparent");
                gm.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
                gm.EnableKeyword("_ALPHAPREMULTIPLY_ON");
                gm.renderQueue = (int)RenderQueue.Transparent;
                if (gm.HasProperty("_BaseColor"))
                    gm.SetColor("_BaseColor", spec.Colour);
                if (gm.HasProperty("_Color"))
                    gm.SetColor("_Color", spec.Colour);
                if (gm.HasProperty("_SpecColor"))
                    gm.SetColor("_SpecColor", new Color(0.2f, 0.2f, 0.2f, 1.0f));
                if (gm.HasProperty("_Smoothness"))
                    gm.SetFloat("_Smoothness", spec.Smoothness);
                if (gm.HasProperty("_Glossiness"))
                    gm.SetFloat("_Glossiness", 1.0f);
                if (gm.HasProperty("_Metallic"))
                    gm.SetFloat("_Metallic", spec.Metallic);
                return gm;
            }

            var fallback = new Material(fallbackTemplate) { name = "Rotary glass" };
            fallback.DisableKeyword("_PAINTMAP_ENABLE");
            fallback.SetColor("_BaseColor", new Color(0.20f, 0.20f, 0.20f));
            Weather(fallback, spec.Smoothness, spec.Metallic);
            return fallback;
        }

        private static void Weather(Material m, float smoothness, float metallic)
        {
            if (m.HasProperty("_Smoothness"))
                m.SetFloat("_Smoothness", smoothness);
            if (m.HasProperty("_Glossiness"))
                m.SetFloat("_Glossiness", smoothness);
            if (m.HasProperty("_Metallic"))
                m.SetFloat("_Metallic", metallic);
            if (m.HasProperty("_SpecColor"))
                m.SetColor("_SpecColor", new Color(0.05f, 0.05f, 0.05f));
            m.DisableKeyword("_METALLICSPECGLOSSMAP");
            m.DisableKeyword("_SPECGLOSSMAP");
        }

        private static StyleSource StyleSourceOf(Car car)
        {
            object host = ComponentHostProperty?.GetValue(car);
            return host == null ? null : AccessTools.Property(host.GetType(), "StyleSource")?.GetValue(host) as StyleSource;
        }
    }

    [HarmonyPatch(typeof(Car), "HandleModelsLoaded")]
    internal static class RotaryCarPatch
    {
        private static void Postfix(Car __instance)
        {
            if (__instance == null || __instance.BodyTransform == null
                || !RotaryCar.IsManagedCar(__instance.DefinitionInfo.Identifier))
                return;
            try
            {
                RotaryCar.Fit(__instance);
            }
            catch (Exception ex)
            {
                ModEntry.Log?.Error("RotarySnowPlow: failed to fit " + __instance.DisplayName + ": " + ex);
            }
        }
    }

    // Omit coupler, anglecock, and air hose on the rotary cutting-wheel end (End.F) while preserving End.R for tender coupling.
    [HarmonyPatch(typeof(Car), "WantsEndGear")]
    internal static class RotaryEndGearPatch
    {
        private static void Postfix(Car __instance, Car.End end, ref bool __result)
        {
            if (end == Car.End.F && __instance != null && __instance.DefinitionInfo.Identifier == RotaryCar.RotaryId)
                __result = false;
        }
    }

    // Do not show Railroader's track-maintenance MOW tab on the Rotary Snow Plow or its Tender.
    [HarmonyPatch(typeof(WorkCar), nameof(WorkCar.IsWorkCar))]
    internal static class RotaryNotWorkCarPatch
    {
        private static void Postfix(Car car, ref bool __result)
        {
            if (car != null && RotaryCar.IsManagedCar(car.DefinitionInfo.Identifier))
                __result = false;
        }
    }
}
