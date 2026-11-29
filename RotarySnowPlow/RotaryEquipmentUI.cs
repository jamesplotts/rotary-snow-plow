using System.Collections.Generic;
using Effects;
using HarmonyLib;
using KeyValue.Runtime;
using Model;
using UI.Builder;
using UI.Extensions;
using UnityEngine;

namespace RotarySnowPlow
{
    // Adds native "Rotary Snow Plow" controls directly into the Car Inspector's Equipment tab
    // whenever the UP 900074 Rotary Snow Plow is selected.
    internal static class RotaryEquipmentUI
    {
        private const string ExtensionPoint = "carInspector.equipment";
        private const string ExtensionId = "jamesplotts.rotary.equipment";

        public static void Register()
        {
            var criteria = new List<Dictionary<string, string>>
            {
                new Dictionary<string, string> { { "identifier", RotaryCar.RotaryId } }
            };
            UIExtensionRegistry.RegisterExtension<Car>(ExtensionPoint, ExtensionId, criteria, 50, BuildPanel);
        }

        private static void BuildPanel(UIPanelBuilder builder, Car car)
        {
            if (car == null || car.KeyValueObject == null)
                return;

            KeyValueObject kvo = car.KeyValueObject;
            builder.Spacer(6f);
            builder.AddSection("Rotary Snow Plow", section =>
            {
                section.RebuildOnPropertyChange(kvo, RotaryController.KeyRunning);
                section.RebuildOnPropertyChange(kvo, RotaryController.KeyThrowLeft);
                section.RebuildOnPropertyChange(kvo, RotaryController.KeyNativeHeadlight);
                section.RebuildOnPropertyChange(kvo, RotaryController.KeyHeadlight);
                section.RebuildOnPropertyChange(kvo, RotaryController.KeyCabLight);

                bool throwLeft = kvo[RotaryController.KeyThrowLeft].BoolValueOrDefault(false);
                HeadlightController.State headlightState = RotaryController.GetHeadlightState(kvo);

                section.AddFieldToggle("Rotary Engine",
                    () => kvo[RotaryController.KeyRunning].BoolValueOrDefault(false),
                    on => kvo[RotaryController.KeyRunning] = Value.Bool(on))
                    .Tooltip("Rotary Engine", "Start or stop the steam rotary cutting wheel, smokestack exhaust, and snow ejection stream.");

                section.AddField("Rotary Power", section.AddSlider(
                    () => Mathf.Clamp(kvo[RotaryController.KeyPower].FloatValueOrDefault(0.85f), 0.25f, 1.0f),
                    () => Mathf.RoundToInt(Mathf.Clamp(kvo[RotaryController.KeyPower].FloatValueOrDefault(0.85f), 0.25f, 1.0f) * 100f) + "%",
                    val => kvo[RotaryController.KeyPower] = Value.Float(val),
                    0.25f, 1.0f))
                    .Tooltip("Rotary Power", "Controls cutting wheel RPM, smokestack smoke intensity, and snow-throw distance.");

                section.AddField("Snow Throw", section.ButtonStrip(strip =>
                {
                    strip.AddButtonSelectable("Left", throwLeft, () =>
                    {
                        kvo[RotaryController.KeyThrowLeft] = Value.Bool(true);
                    }).Tooltip("Throw Left", "Flip the discharge chute left and reverse the cutting wheel to throw snow to the left side of the track.");

                    strip.AddButtonSelectable("Right", !throwLeft, () =>
                    {
                        kvo[RotaryController.KeyThrowLeft] = Value.Bool(false);
                    }).Tooltip("Throw Right", "Flip the discharge chute right to throw snow to the right side of the track.");
                }));

                section.AddField("Headlight", section.ButtonStrip(strip =>
                {
                    strip.AddButtonSelectable("Off", headlightState == HeadlightController.State.Off, () =>
                    {
                        RotaryController.SetHeadlightState(kvo, HeadlightController.State.Off);
                    }).Tooltip("Headlight Off", "Turn off the front Pyle-National locomotive headlight.");

                    strip.AddButtonSelectable("Dim", headlightState == HeadlightController.State.Dim, () =>
                    {
                        RotaryController.SetHeadlightState(kvo, HeadlightController.State.Dim);
                    }).Tooltip("Headlight Dim", "Set the front Pyle-National locomotive headlight to dim.");

                    strip.AddButtonSelectable("Full", headlightState == HeadlightController.State.On, () =>
                    {
                        RotaryController.SetHeadlightState(kvo, HeadlightController.State.On);
                    }).Tooltip("Headlight Full", "Set the front Pyle-National locomotive headlight to full bright.");
                }));

                section.AddFieldToggle("Cab Light",
                    () => kvo[RotaryController.KeyCabLight].BoolValueOrDefault(true),
                    on => kvo[RotaryController.KeyCabLight] = Value.Bool(on))
                    .Tooltip("Cab Light", "Toggle the interior pilot-house ceiling lamp.");

                section.AddField("Tender Fuel", () => FormatTenderFuel(car), UIPanelBuilder.Frequency.Fast)
                    .Tooltip("Tender Fuel", "Coal and water remaining in the tender coupled to the rear of the rotary snow plow.");

                section.AddField("Status", () => FormatStatus(car), UIPanelBuilder.Frequency.Fast);
            });
        }

        private static string FormatTenderFuel(Car car)
        {
            if (!RotaryController.TryGetCoupledTenderFuel(car, out _, out _, out _, out float coalLbs, out float waterGal, out string fuelId))
                return "No tender coupled";
            string fuelName = fuelId == "rr/oil" ? "gal Oil" : "lb Coal";
            return $"{Mathf.RoundToInt(coalLbs):N0} {fuelName} · {Mathf.RoundToInt(waterGal):N0} gal Water";
        }

        private static string FormatStatus(Car car)
        {
            bool running = car.KeyValueObject[RotaryController.KeyRunning].BoolValueOrDefault(false);
            bool throwLeft = car.KeyValueObject[RotaryController.KeyThrowLeft].BoolValueOrDefault(false);
            if (!RotaryController.TryGetCoupledTenderFuel(car, out _, out _, out _, out float coalLbs, out float waterGal, out _))
                return running ? "Stopped — Couple Tender to Rear" : "Idle (No Tender)";
            if (coalLbs <= 0.05f)
                return "Out of Coal — Refill Tender";
            if (waterGal <= 0.05f)
                return "Out of Water — Refill Tender";
            return running ? (throwLeft ? "Running — Throwing Left" : "Running — Throwing Right") : "Idle";
        }
    }

    // UIExtensionRegistry is cleared when a save loads; re-register our Equipment tab extension each time.
    [HarmonyPatch(typeof(UI.Menu.GlobalGameManager), "ClearModRegistries")]
    internal static class ClearModRegistriesPatch
    {
        private static void Postfix() => RotaryEquipmentUI.Register();
    }
}
