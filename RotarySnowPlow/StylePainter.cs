using System;
using System.Collections.Generic;
using Helpers;
using KeyValue.Runtime;
using Model;
using RollingStock;
using UnityEngine;

namespace RotarySnowPlow
{
    // Paints all custom renderers on a car from its active CarStyle ("Renderer.body", "Renderer.steel", "Renderer.roof").
    internal sealed class StylePainter : MonoBehaviour
    {
        private static readonly int BaseColor = Shader.PropertyToID("_BaseColor");
        private static readonly int ParamsBase = Shader.PropertyToID("_PaintParamsBase");

        private StyleSource _source;
        private readonly List<(Renderer renderer, string[] classes)> _targets = new List<(Renderer, string[])>();
        private IDisposable _subscription;

        public void Setup(StyleSource source)
        {
            _source = source;
        }

        public void AddTarget(Renderer renderer, string[] classes)
        {
            _targets.Add((renderer, classes));
        }

        private void OnEnable()
        {
            if (_source != null)
                _subscription = _source.Observe(Paint, callInitial: true);
        }

        private void OnDisable()
        {
            _subscription?.Dispose();
            _subscription = null;
        }

        private void Paint(CarStyle style)
        {
            if (style == null)
                return;
            foreach (var (renderer, classes) in _targets)
            {
                if (renderer == null)
                    continue;
                Material[] materials = renderer.sharedMaterials;
                for (int i = 0; i < materials.Length && i < classes.Length; i++)
                {
                    string cls = classes[i];
                    Material m = materials[i];
                    if (m == null || string.IsNullOrEmpty(cls))
                        continue;
                    Value value = style.ResolveProperty("Renderer", cls, null, "color");
                    string text = value.Type == KeyValue.Runtime.ValueType.Null ? null : value.StringValue;
                    if (text == null || !PaintMaterial.TryParse(text, out var paint))
                        continue;
                    m.SetColor(BaseColor, paint.Color);
                    if (m.HasProperty(ParamsBase))
                        m.SetVector(ParamsBase, paint.ShaderParams);
                }
            }
        }
    }
}
