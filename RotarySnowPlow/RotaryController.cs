using System;
using System.Linq;
using Effects;
using Game;
using Game.State;
using KeyValue.Runtime;
using Model;
using Model.Ops;
using RollingStock.Steam;
using UnityEngine;
using UnityEngine.VFX;
using Object = UnityEngine.Object;

namespace RotarySnowPlow
{
    // Runtime controller for the UP 900074 Rotary Snow Plow:
    //  - Smoothly spins the 10-scoop cutting wheel up/down & reverses for Left/Right snow throw
    //  - Smoothly rotates the top snow discharge chute between Throw Right (+X) and Throw Left (-X)
    //  - Drives native Railroader volumetric VFX (SmokeEffectWrapper + SmokeEmitterMotion) for:
    //      1) Dark coal smoke rising from the locomotive smokestack
    //      2) High-velocity bright-white snow-throw stream blasting out the ejection chute
    //      3) Swirling front rotor-mouth snow mist
    //    (with automatic Unity ParticleSystem fallback if no VFX asset is loaded)
    //  - Syncs the Pyle-National front headlight (native Railroader HeadlightController + emissive lens/number boards)
    //    and interior pilot-house cab & firebox lights.
    internal sealed class RotaryController : MonoBehaviour
    {
        public const string KeyRunning = "rotary.running";
        public const string KeyThrowLeft = "rotary.throwLeft";
        public const string KeyPower = "rotary.power";
        public const string KeyNativeHeadlight = "headlight";
        public const string KeyHeadlight = "rotary.headlight"; // legacy v0.1.0 key
        public const string KeyCabLight = "rotary.cabLight";

        private static readonly int BaseColorProp = Shader.PropertyToID("_BaseColor");
        private static readonly int EmissionColorProp = Shader.PropertyToID("_EmissionColor");

        private Car _car;
        private Transform _rotor;
        private Transform _chute;
        private Material _headlightLensMat;
        private Light _headlightSpot;
        private Light _cabLamp;
        private Light _fireboxLight;

        // Native Railroader volumetric VFX emitters (primary)
        private VisualEffect _stackVfx;
        private SmokeEffectWrapper _stackSmoke;
        private VisualEffect _snowVfx;
        private SmokeEffectWrapper _snowPlume;
        private VisualEffect _mistVfx;
        private SmokeEffectWrapper _rotorMist;

        // Fallback ParticleSystems (only built if no VisualEffectAsset can be located)
        private ParticleSystem _stackPs;
        private ParticleSystem _snowPs;

        // Realistic steam-rotary boiler consumption at 100% power (~60% of a working Consolidation steam loco):
        //   Water: 0.45 gal/sec (27 gal/min, 1,620 gal/hr)
        //   Coal:  0.55 lb/sec  (33 lb/min,  ~1.0 ton/hr)
        private const float MaxWaterGalPerSec = 0.45f;
        private const float MaxCoalLbsPerSec = 0.55f;
        private const float FuelCommitIntervalSec = 0.5f;

        private bool _vfxPlaying;
        private float _spinFactor;   // 0..1 smooth engine spin-up/coast-down
        private float _chuteAngleZ;  // +48 deg = throw Right (+X), -48 deg = throw Left (-X) (flips over horizontal pin!)
        private float _rotorAngleZ;
        private float _fuelCommitTimer;
        private float _pendingCoal;
        private float _pendingWater;

        private static VisualEffectAsset _cachedSmokeAsset;
        private static Texture2D _fallbackCloudTex;

        private static bool ParticlesEnabled => Preferences.GraphicsParticleLevel > Preferences.ParticleLevel.Off;

        public bool IsRunning => _car != null && _car.KeyValueObject[KeyRunning].BoolValueOrDefault(false);
        public bool ThrowLeft => _car != null && _car.KeyValueObject[KeyThrowLeft].BoolValueOrDefault(false);
        public float Power => _car != null ? Mathf.Clamp(_car.KeyValueObject[KeyPower].FloatValueOrDefault(0.85f), 0.25f, 1.0f) : 0.85f;
        public HeadlightController.State HeadlightState => _car != null ? GetHeadlightState(_car.KeyValueObject) : HeadlightController.State.Off;
        public bool CabLightOn => _car != null && _car.KeyValueObject[KeyCabLight].BoolValueOrDefault(true);

        public static HeadlightController.State GetHeadlightState(KeyValueObject kvo)
        {
            if (kvo == null)
                return HeadlightController.State.Off;
            Value nativeVal = kvo[KeyNativeHeadlight];
            if (nativeVal.Type != KeyValue.Runtime.ValueType.Null)
                return HeadlightStateLogic.StatesFromInt(nativeVal.IntValue).Item1;
            Value legacyVal = kvo[KeyHeadlight];
            if (legacyVal.Type != KeyValue.Runtime.ValueType.Null)
                return legacyVal.BoolValue ? HeadlightController.State.On : HeadlightController.State.Off;
            return HeadlightController.State.Off;
        }

        public static void SetHeadlightState(KeyValueObject kvo, HeadlightController.State forwardState)
        {
            if (kvo == null)
                return;
            var current = kvo[KeyNativeHeadlight].Type != KeyValue.Runtime.ValueType.Null
                ? HeadlightStateLogic.StatesFromInt(kvo[KeyNativeHeadlight].IntValue)
                : (HeadlightController.State.Off, HeadlightController.State.Off);
            int encoded = HeadlightStateLogic.IntFromStates(forwardState, current.Item2);
            kvo[KeyNativeHeadlight] = Value.Int(encoded);
            kvo[KeyHeadlight] = Value.Bool(forwardState != HeadlightController.State.Off);
        }

        public void Setup(Car car, Transform rotor, Transform chute, Material headlightLensMat)
        {
            _car = car;
            _rotor = rotor;
            _chute = chute;
            _headlightLensMat = headlightLensMat;
            _chuteAngleZ = ThrowLeft ? -48f : 48f;
            if (_chute != null)
                _chute.localRotation = Quaternion.Euler(0f, 0f, _chuteAngleZ);

            // Migrate legacy v0.1.0 boolean headlight saves into Railroader's native "headlight" key.
            if (StateManager.IsHost && _car?.KeyValueObject != null)
            {
                KeyValueObject kvo = _car.KeyValueObject;
                if (kvo[KeyNativeHeadlight].Type == KeyValue.Runtime.ValueType.Null
                    && kvo[KeyHeadlight].Type != KeyValue.Runtime.ValueType.Null)
                {
                    SetHeadlightState(kvo, kvo[KeyHeadlight].BoolValue
                        ? HeadlightController.State.On
                        : HeadlightController.State.Off);
                }
            }

            BuildHeadlight();
            BuildSmokeAndSnowEmitters();
            UpdateSnowEmitterTransform();
            ApplyHeadlightState();
        }

        private void BuildHeadlight()
        {
            // Prefer Railroader's native Headlight component (from Definitions.json), which provides the
            // full shadow-casting URP SpotLight (1000..6000 intensity), volumetric light beam, occlusion,
            // and glowing reflector flare driven automatically by LocomotiveLightingController.
            bool hasNativeHeadlight = _car != null && _car.BodyTransform != null
                && _car.BodyTransform.GetComponentInChildren<HeadlightController>(true) != null;

            if (hasNativeHeadlight)
            {
                ModEntry.Log?.Info("RotarySnowPlow: using native Railroader HeadlightController on " + _car.DisplayName);
            }
            else
            {
                ModEntry.Log?.Warning("RotarySnowPlow: native HeadlightController not found; creating fallback SpotLight.");
                var go = new GameObject("RotaryHeadlight");
                go.transform.SetParent(transform, false);
                go.transform.localPosition = new Vector3(0f, 3.909f, 5.62f);
                go.transform.localRotation = Quaternion.Euler(2f, 0f, 0f);
                _headlightSpot = go.AddComponent<Light>();
                _headlightSpot.type = LightType.Spot;
                _headlightSpot.color = new Color(1.0f, 0.90f, 0.72f);
                _headlightSpot.intensity = 4500f;
                _headlightSpot.range = 200f;
                _headlightSpot.spotAngle = 36f;
                _headlightSpot.innerSpotAngle = 14f;
                _headlightSpot.shadows = LightShadows.None;
            }

            // Warm interior pilot-house ceiling lamp illuminating the seafoam-green cab & gear machinery
            var cabGo = new GameObject("RotaryCabLamp");
            cabGo.transform.SetParent(transform, false);
            cabGo.transform.localPosition = new Vector3(0f, 4.35f, 2.95f);
            _cabLamp = cabGo.AddComponent<Light>();
            _cabLamp.type = LightType.Point;
            _cabLamp.color = new Color(1.0f, 0.89f, 0.68f);
            _cabLamp.intensity = 1.8f;
            _cabLamp.range = 5.5f;
            _cabLamp.shadows = LightShadows.None;

            // Warm coal-firebox glow inside the boiler room near the rear gangway
            var fireGo = new GameObject("RotaryFireboxGlow");
            fireGo.transform.SetParent(transform, false);
            fireGo.transform.localPosition = new Vector3(0f, 2.05f, -5.05f);
            _fireboxLight = fireGo.AddComponent<Light>();
            _fireboxLight.type = LightType.Point;
            _fireboxLight.color = new Color(1.0f, 0.45f, 0.14f);
            _fireboxLight.intensity = 1.4f;
            _fireboxLight.range = 4.5f;
            _fireboxLight.shadows = LightShadows.None;
        }

        private VisualEffectAsset FindRailroaderSmokeVfxAsset()
        {
            if (_cachedSmokeAsset != null)
                return _cachedSmokeAsset;

            // 1. Prefer any loaded steam locomotive's chuff smoke VisualEffectAsset.
            try
            {
                var chuff = Object.FindObjectsByType<SteamChuffParticleController>(FindObjectsInactive.Include, FindObjectsSortMode.None)
                    .FirstOrDefault(c => c != null && c.visualEffect != null && c.visualEffect.visualEffectAsset != null);
                if (chuff != null)
                {
                    _cachedSmokeAsset = chuff.visualEffect.visualEffectAsset;
                    ModEntry.Log?.Info("RotarySnowPlow: using SteamChuff VFX asset: " + _cachedSmokeAsset.name);
                    return _cachedSmokeAsset;
                }
            }
            catch { }

            // 2. Next check any VisualEffect on this car itself (DerailedParticleController uses the same SmokeEffectWrapper graph!).
            try
            {
                var ownVfx = _car.GetComponentsInChildren<VisualEffect>(true)
                    .FirstOrDefault(v => v != null && v.visualEffectAsset != null);
                if (ownVfx != null)
                {
                    _cachedSmokeAsset = ownVfx.visualEffectAsset;
                    ModEntry.Log?.Info("RotarySnowPlow: using car VisualEffect asset: " + _cachedSmokeAsset.name);
                    return _cachedSmokeAsset;
                }
            }
            catch { }

            // 3. Finally scan all loaded VisualEffectAssets in memory.
            try
            {
                var all = Resources.FindObjectsOfTypeAll<VisualEffectAsset>();
                _cachedSmokeAsset = all.FirstOrDefault(a => a != null && (a.name.IndexOf("Smoke", StringComparison.OrdinalIgnoreCase) >= 0
                                                                       || a.name.IndexOf("Steam", StringComparison.OrdinalIgnoreCase) >= 0))
                                    ?? all.FirstOrDefault(a => a != null);
                if (_cachedSmokeAsset != null)
                    ModEntry.Log?.Info("RotarySnowPlow: using discovered VisualEffect asset: " + _cachedSmokeAsset.name);
            }
            catch { }

            return _cachedSmokeAsset;
        }

        private VisualEffect CreateSmokeVfx(Transform parent, string goName, Vector3 localPos, Quaternion localRot, VisualEffectAsset asset)
        {
            var go = new GameObject(goName);
            go.SetActive(false);
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;
            go.transform.localRotation = localRot;
            var vfx = go.AddComponent<VisualEffect>();
            vfx.visualEffectAsset = asset;
            go.AddComponent<SmokeEmitterMotion>();
            go.SetActive(true);
            vfx.Stop();
            return vfx;
        }

        private void BuildSmokeAndSnowEmitters()
        {
            VisualEffectAsset asset = FindRailroaderSmokeVfxAsset();
            if (asset != null)
            {
                // 1. Smokestack coal smoke emitter: top bore of flared smokestack, shooting straight UP (+Y)
                _stackVfx = CreateSmokeVfx(transform, "RotaryStackSmoke",
                    new Vector3(0f, 4.94f, 1.063f), Quaternion.identity, asset);
                _stackSmoke = new SmokeEffectWrapper(_stackVfx);
                _stackSmoke.Rate = 0f;

                // 2. High-velocity white snow ejection jet emerging from the open side mouth of the flip-over chute!
                //    UpdateSnowEmitterTransform() places & aims it to Throw Right (+X) or Throw Left (-X) as the hood flips.
                _snowVfx = CreateSmokeVfx(transform, "RotarySnowPlume",
                    new Vector3(0.52f, 4.10f, 4.4310f), Quaternion.Euler(0f, 0f, -50f), asset);
                _snowPlume = new SmokeEffectWrapper(_snowVfx);
                _snowPlume.Rate = 0f;

                // 3. Swirling front snow mist kicked up right ahead of the spinning 10-scoop wheel
                _mistVfx = CreateSmokeVfx(transform, "RotaryFrontMist",
                    new Vector3(0f, 1.50f, 5.52f), Quaternion.Euler(22f, 0f, 0f), asset);
                _rotorMist = new SmokeEffectWrapper(_mistVfx);
                _rotorMist.Rate = 0f;
            }
            else
            {
                ModEntry.Log?.Warning("RotarySnowPlow: no VisualEffectAsset found; using ParticleSystem fallback.");
                _stackPs = CreateFallbackParticleSystem(transform, "RotaryStackSmokePS",
                    new Vector3(0f, 4.94f, 1.063f), Quaternion.Euler(-90f, 0f, 0f),
                    new Color(0.20f, 0.20f, 0.22f, 0.65f), 6.5f, 3.8f, 0.45f, -0.3f, 28f);
                _snowPs = CreateFallbackParticleSystem(transform, "RotarySnowPlumePS",
                    new Vector3(0.52f, 4.10f, 4.4310f), Quaternion.Euler(-40f, 90f, 0f),
                    new Color(0.96f, 0.98f, 1.0f, 0.85f), 20f, 2.4f, 0.65f, 0.85f, 65f);
            }
        }

        private void UpdateSnowEmitterTransform()
        {
            // When _chuteAngleZ >= 0 (hood tilted left, open mouth on right): throw Right (+X, side = +1).
            // When _chuteAngleZ <  0 (hood tilted right, open mouth on left): throw Left (-X, side = -1).
            float side = _chuteAngleZ < 0f ? -1f : 1f;
            if (_snowVfx != null)
            {
                _snowVfx.transform.localPosition = new Vector3(side * 0.52f, 4.10f, 4.4310f);
                _snowVfx.transform.localRotation = Quaternion.Euler(0f, 0f, -side * 50f);
            }
            if (_snowPs != null)
            {
                _snowPs.transform.localPosition = new Vector3(side * 0.52f, 4.10f, 4.4310f);
                _snowPs.transform.localRotation = Quaternion.Euler(-40f, side > 0f ? 90f : -90f, 0f);
            }
        }

        private static ParticleSystem CreateFallbackParticleSystem(Transform parent, string name, Vector3 pos, Quaternion rot,
            Color color, float speed, float lifetime, float startSize, float gravity, float rate)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.localPosition = pos;
            go.transform.localRotation = rot;
            var ps = go.AddComponent<ParticleSystem>();
            var main = ps.main;
            main.playOnAwake = false;
            main.loop = true;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.startLifetime = lifetime;
            main.startSpeed = speed;
            main.startSize = startSize;
            main.startColor = color;
            main.gravityModifier = gravity;
            main.maxParticles = 600;

            var emission = ps.emission;
            emission.rateOverTime = rate;

            var shape = ps.shape;
            shape.shapeType = ParticleSystemShapeType.Cone;
            shape.angle = 12f;
            shape.radius = 0.22f;

            var sizeOverLife = ps.sizeOverLifetime;
            sizeOverLife.enabled = true;
            sizeOverLife.size = new ParticleSystem.MinMaxCurve(1f, AnimationCurve.Linear(0f, 0.7f, 1f, 5.5f));

            var ren = go.GetComponent<ParticleSystemRenderer>();
            Shader sh = Shader.Find("Universal Render Pipeline/Particles/Unlit") ?? Shader.Find("Particles/Standard Unlit");
            if (sh != null)
            {
                var mat = new Material(sh) { mainTexture = GetFallbackCloudTexture() };
                if (mat.HasProperty("_BaseColor"))
                    mat.SetColor("_BaseColor", Color.white);
                ren.sharedMaterial = mat;
            }
            ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            return ps;
        }

        private static Texture2D GetFallbackCloudTexture()
        {
            if (_fallbackCloudTex != null)
                return _fallbackCloudTex;
            const int N = 64;
            var tex = new Texture2D(N, N, TextureFormat.RGBA32, false);
            var pixels = new Color[N * N];
            for (int y = 0; y < N; y++)
            {
                for (int x = 0; x < N; x++)
                {
                    float dx = (x + 0.5f) / N * 2f - 1f;
                    float dy = (y + 0.5f) / N * 2f - 1f;
                    float d = Mathf.Clamp01(1f - Mathf.Sqrt(dx * dx + dy * dy));
                    float a = d * d * (3f - 2f * d);
                    pixels[y * N + x] = new Color(1f, 1f, 1f, a);
                }
            }
            tex.SetPixels(pixels);
            tex.Apply(false, true);
            _fallbackCloudTex = tex;
            return tex;
        }

        private void ApplyHeadlightState()
        {
            HeadlightController.State state = HeadlightState;
            bool on = state != HeadlightController.State.Off;
            if (_headlightSpot != null)
            {
                _headlightSpot.enabled = on;
                _headlightSpot.intensity = state == HeadlightController.State.Dim ? 1800f : 4500f;
            }
            if (_headlightLensMat != null)
            {
                Color baseCol = state == HeadlightController.State.On
                    ? new Color(1.00f, 0.94f, 0.78f)
                    : state == HeadlightController.State.Dim
                        ? new Color(0.95f, 0.85f, 0.62f)
                        : new Color(0.18f, 0.17f, 0.15f);
                Color emitCol = state == HeadlightController.State.On
                    ? new Color(3.4f, 2.7f, 1.5f)
                    : state == HeadlightController.State.Dim
                        ? new Color(1.2f, 0.95f, 0.50f)
                        : Color.black;

                if (_headlightLensMat.HasProperty(BaseColorProp))
                    _headlightLensMat.SetColor(BaseColorProp, baseCol);
                if (_headlightLensMat.HasProperty(EmissionColorProp))
                    _headlightLensMat.SetColor(EmissionColorProp, emitCol);
            }
            if (_cabLamp != null)
                _cabLamp.enabled = CabLightOn;
            if (_fireboxLight != null)
                _fireboxLight.intensity = Mathf.Lerp(0.8f, 2.2f, _spinFactor);
        }

        public static bool TryGetCoupledTenderFuel(Car rotary, out Car tender, out int coalSlot, out int waterSlot,
            out float coalLbs, out float waterGal, out string coalLoadId)
        {
            tender = null;
            coalSlot = -1;
            waterSlot = -1;
            coalLbs = 0f;
            waterGal = 0f;
            coalLoadId = "rr/coal";

            if (rotary == null || rotary.set == null)
                return false;

            Car rear = rotary.CoupledTo(rotary.EndToLogical(Car.End.R));
            if (rear == null || rear.Definition?.LoadSlots == null)
                return false;

            var slots = rear.Definition.LoadSlots;
            for (int i = 0; i < slots.Count; i++)
            {
                string req = slots[i].RequiredLoadIdentifier;
                if (req == "rr/coal" || req == "rr/oil")
                {
                    coalSlot = i;
                    coalLoadId = req;
                }
                else if (req == "rr/water")
                {
                    waterSlot = i;
                }
            }

            if (coalSlot < 0 || waterSlot < 0)
                return false;

            tender = rear;
            coalLbs = rear.GetLoadInfo(coalSlot)?.Quantity ?? 0f;
            waterGal = rear.GetLoadInfo(waterSlot)?.Quantity ?? 0f;
            return true;
        }

        private void Update()
        {
            if (_car == null)
                return;
            float dt = Time.deltaTime;
            if (dt <= 0f)
                return;

            bool wantsRun = IsRunning;
            bool left = ThrowLeft;
            float power = Power;

            // Check coupled rear tender for coal & water (required to steam the rotary engine!)
            bool hasTender = TryGetCoupledTenderFuel(_car, out Car tender, out int coalSlot, out int waterSlot,
                out float coalLbs, out float waterGal, out string coalLoadId);
            bool hasFuel = hasTender && coalLbs > 0.05f && waterGal > 0.05f;
            bool running = wantsRun && hasFuel;

            // 1. Smoothly spin rotor up (or coast down) with realistic steam-engine inertia
            float targetSpin = running ? power : 0f;
            float accel = running ? 0.65f : 0.45f;
            _spinFactor = Mathf.MoveTowards(_spinFactor, targetSpin, dt * accel);

            // 1b. Consume coal & water steadily from the coupled rear tender while the rotary boiler is working
            if (StateManager.IsHost && hasFuel && _spinFactor > 0.02f)
            {
                float loadScale = Mathf.Lerp(0.30f, 1.0f, power) * _spinFactor;
                _pendingCoal += MaxCoalLbsPerSec * loadScale * dt;
                _pendingWater += MaxWaterGalPerSec * loadScale * dt;
                _fuelCommitTimer += dt;

                if (_fuelCommitTimer >= FuelCommitIntervalSec)
                {
                    float nextCoal = Mathf.Max(0f, coalLbs - _pendingCoal);
                    float nextWater = Mathf.Max(0f, waterGal - _pendingWater);
                    tender.SetLoadInfo(coalSlot, new CarLoadInfo(coalLoadId, nextCoal));
                    tender.SetLoadInfo(waterSlot, new CarLoadInfo("rr/water", nextWater));
                    _pendingCoal = 0f;
                    _pendingWater = 0f;
                    _fuelCommitTimer = 0f;
                }
            }
            else if (!hasFuel || _spinFactor <= 0.02f)
            {
                _pendingCoal = 0f;
                _pendingWater = 0f;
                _fuelCommitTimer = 0f;
            }

            if (_rotor != null && _spinFactor > 0.001f)
            {
                // Reverses wheel rotation direction when throwing snow left vs right (true to Leslie prototype!)
                float dir = left ? 1f : -1f;
                float degPerSec = 260f * _spinFactor;
                _rotorAngleZ = (_rotorAngleZ + dir * degPerSec * dt) % 360f;
                _rotor.localRotation = Quaternion.Euler(0f, 0f, _rotorAngleZ);
            }

            // 2. Smoothly flip the triangular deflector hood over its horizontal pivot pin between Throw Right (+48 deg) and Throw Left (-48 deg)
            if (_chute != null)
            {
                float targetChuteZ = left ? -48f : 48f;
                if (!Mathf.Approximately(_chuteAngleZ, targetChuteZ))
                {
                    _chuteAngleZ = Mathf.MoveTowards(_chuteAngleZ, targetChuteZ, dt * 110f);
                    _chute.localRotation = Quaternion.Euler(0f, 0f, _chuteAngleZ);
                    UpdateSnowEmitterTransform();
                }
            }

            // 3. Update Headlight
            ApplyHeadlightState();

            // 4. Update Smokestack Coal Smoke & High-Velocity White Snow-Throw Plume
            UpdateParticles(_spinFactor);
        }

        private void UpdateParticles(float intensity)
        {
            bool shouldPlay = intensity > 0.02f && ParticlesEnabled;

            if (_stackVfx != null && _snowVfx != null)
            {
                if (shouldPlay != _vfxPlaying)
                {
                    if (shouldPlay)
                    {
                        _stackVfx.Play();
                        _snowVfx.Play();
                        _mistVfx?.Play();
                    }
                    else
                    {
                        _stackSmoke.Rate = 0f;
                        _snowPlume.Rate = 0f;
                        if (_mistVfx != null) _rotorMist.Rate = 0f;
                        _stackVfx.Stop();
                        _snowVfx.Stop();
                        _mistVfx?.Stop();
                    }
                    _vfxPlaying = shouldPlay;
                }

                if (shouldPlay)
                {
                    // Smokestack: dark billowing coal smoke rising steadily from the boiler stack
                    _stackSmoke.Rate = Mathf.Lerp(10f, 38f, intensity);
                    _stackSmoke.Velocity = Mathf.Lerp(3.5f, 9.5f, intensity);
                    _stackSmoke.Lifetime = Mathf.Lerp(3.2f, 5.4f, intensity);
                    _stackSmoke.Size0 = Mathf.Lerp(0.28f, 0.42f, intensity);
                    _stackSmoke.Size1 = Mathf.Lerp(2.8f, 5.0f, intensity);
                    _stackSmoke.TurbulenceIntensity = Mathf.Lerp(16f, 45f, intensity);
                    _stackSmoke.Shape = 0.25f;
                    float smokeShade = Mathf.Lerp(0.32f, 0.14f, intensity);
                    _stackSmoke.Color = new Vector4(smokeShade, smokeShade, smokeShade + 0.01f, Mathf.Lerp(0.45f, 0.82f, intensity));

                    // Snow Ejection Port: massive high-velocity snow-white stream shooting out the chute!
                    _snowPlume.Rate = Mathf.Lerp(25f, 85f, intensity);
                    _snowPlume.Velocity = Mathf.Lerp(11f, 27f, intensity);
                    _snowPlume.Lifetime = Mathf.Lerp(1.3f, 2.8f, intensity);
                    _snowPlume.Size0 = Mathf.Lerp(0.42f, 0.68f, intensity);
                    _snowPlume.Size1 = Mathf.Lerp(3.8f, 6.8f, intensity);
                    _snowPlume.TurbulenceIntensity = Mathf.Lerp(40f, 95f, intensity);
                    _snowPlume.Shape = 0.35f;
                    _snowPlume.Color = new Vector4(0.96f, 0.98f, 1.0f, Mathf.Lerp(0.55f, 0.90f, intensity));

                    // Front Rotor Swirl Mist: snow blowing around the spinning cutting wheel
                    if (_mistVfx != null)
                    {
                        _rotorMist.Rate = Mathf.Lerp(8f, 26f, intensity);
                        _rotorMist.Velocity = Mathf.Lerp(1.5f, 4.5f, intensity);
                        _rotorMist.Lifetime = Mathf.Lerp(0.8f, 1.5f, intensity);
                        _rotorMist.Size0 = 0.45f;
                        _rotorMist.Size1 = 2.6f;
                        _rotorMist.TurbulenceIntensity = 65f;
                        _rotorMist.Shape = 1.1f;
                        _rotorMist.Color = new Vector4(0.95f, 0.97f, 1.0f, Mathf.Lerp(0.20f, 0.48f, intensity));
                    }
                }
            }
            else if (_stackPs != null && _snowPs != null)
            {
                if (shouldPlay && !_stackPs.isPlaying)
                {
                    _stackPs.Play();
                    _snowPs.Play();
                }
                else if (!shouldPlay && _stackPs.isPlaying)
                {
                    _stackPs.Stop(true, ParticleSystemStopBehavior.StopEmitting);
                    _snowPs.Stop(true, ParticleSystemStopBehavior.StopEmitting);
                }
            }
        }
    }
}
