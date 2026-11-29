"""Writes Definitions.json for the 1922 ALCO-Cooke Rotary Snow Plow (UP 03005 / 074 / 900074)
and its matching USRA riveted steel coal/water tender (using Railroader's native rr/lt-462-p43
model with animated coal pile, clickable water hatch, and coaling-tower / water-column load targets),
plus Union Pacific Black and MOW Gray paint schemes."""
import copy
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DEFS = os.path.join(HERE, "..", "RotarySnowPlow", "Definitions.json")
P43_DEFS = "/home/jamesp/.local/share/Steam/steamapps/common/Railroader/Railroader_Data/StreamingAssets/AssetPacks/ls-462-p43/Definitions.json"

RIGHT = [0, 0.707106769, 0, -0.707106769]  # facing +X
LEFT = [0, 0.707106769, 0, 0.707106769]    # facing -X

ROTARY_ID = "jamesplotts/up-rotary-900074"
TENDER_ID = "jamesplotts/up-rotary-900074-tender"

STYLES_BLACK = {
    "Renderer.body": {"color": "18181A", "customize-color": "Carbody / Tank"},
    "Renderer.body.deck": {"color": "141416", "customize-color": "Tank Deck"},
    "Renderer.steel": {"color": "141416", "customize-color": "Hood & Frame"},
    "Renderer.roof": {"color": "111113", "customize-color": "Roof"},
    "Renderer.pilot.beam": {"color": "141416", "customize-color": "Pilot Beam"},
    "Renderer.handrails": {"color": "18181A", "customize-color": "Railings"},
    "Renderer.runningBoard": {"color": "141416", "customize-color": "Running Board"},
    "Renderer.headlight": {"color": "141416", "customize-color": "Headlight"},
    "Renderer.truck": {"color": "141416", "customize-color": "Trucks"},
    "Renderer.tires": {"color": "18181A", "customize-color": "Tires"},
    "Decal.lettering": {"color": "F2F2F2", "font-family": "serif", "customize-color": "Lettering"},
    "Decal.roadNumber": {"color": "F2F2F2", "customize-color": "Number Color"},
    "Decal.numberBoard": {"color": "FFFFFF", "customize-color": "Number Board"},
    "Decal.railroadName": {"color": "F2F2F2", "text": "UNION PACIFIC", "customize-color": "Railroad Color", "customize-text": "Railroad Name"},
    "Decal.rotaryRoad": {"text": "UNION PACIFIC", "customize-text": "Railroad Name"},
}

STYLES_GRAY = {
    "Renderer.body": {"color": "8E9499", "customize-color": "Carbody / Tank"},
    "Renderer.body.deck": {"color": "565B60", "customize-color": "Tank Deck"},
    "Renderer.steel": {"color": "757B80", "customize-color": "Hood & Frame"},
    "Renderer.roof": {"color": "565B60", "customize-color": "Roof"},
    "Renderer.pilot.beam": {"color": "565B60", "customize-color": "Pilot Beam"},
    "Renderer.handrails": {"color": "383C40", "customize-color": "Railings"},
    "Renderer.runningBoard": {"color": "565B60", "customize-color": "Running Board"},
    "Renderer.headlight": {"color": "383C40", "customize-color": "Headlight"},
    "Renderer.truck": {"color": "222426", "customize-color": "Trucks"},
    "Renderer.tires": {"color": "222426", "customize-color": "Tires"},
    "Decal.lettering": {"color": "141416", "font-family": "serif", "customize-color": "Lettering"},
    "Decal.roadNumber": {"color": "141416", "customize-color": "Number Color"},
    "Decal.numberBoard": {"color": "FFFFFF", "customize-color": "Number Board"},
    "Decal.railroadName": {"color": "141416", "text": "D & R G W", "customize-color": "Railroad Color", "customize-text": "Railroad Name"},
    "Decal.rotaryRoad": {"text": "D & R G W", "customize-text": "Railroad Name"},
}


def resolve_rr_refs(obj):
    """Rewrites relative './foo' asset identifiers from Railroader's rr namespace to global 'rr/foo'."""
    if isinstance(obj, dict):
        return {k: resolve_rr_refs(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [resolve_rr_refs(v) for v in obj]
    if isinstance(obj, str) and obj.startswith("./"):
        return "rr/" + obj[2:]
    return obj


def build_native_tender_def():
    """Clones Railroader's native USRA riveted steel tender (rr/lt-462-p43) as a standalone MW
    rotary tender with front & rear couplers, animated coal pile, clickable water hatch, and
    native coaling-tower / water-column load targets (30,000 lb coal, 9,000 gal water)."""
    with open(P43_DEFS) as f:
        p43 = json.load(f)
    base = next(o["definition"] for o in p43["objects"] if o["identifier"] == "rr/lt-462-p43")
    tdef = resolve_rr_refs(copy.deepcopy(base))
    tdef["carType"] = "MW"
    tdef["visibleInPlacer"] = True
    tdef["basePrice"] = 1500
    tdef["baseRoadNumber"] = "900074"
    tdef["styles"] = STYLES_BLACK
    tdef["defaultProperties"] = {
        "style": {"id": "jamesplotts/up-rotary-black"}
    }
    return tdef


def decal(name, content, style_class, pos, size, rot):
    return {
        "kind": "Decal",
        "size": [size[0], size[1], 0.35],
        "content": content,
        "styleClass": style_class,
        "name": name,
        "transform": {"position": pos, "rotation": rot, "scale": [1, 1, 1]},
        "parent": None,
        "enabled": True,
    }


def rotary_components():
    # Lettering board sits on the wooden boiler house between the 3-window & 2-window groups:
    # Blender Y(15.4) = (15.4 - 20.8125)*0.3048 = -1.650 m; Z(8.95) = 2.728 m; X = ±1.495 m.
    # Number below board: Z(7.95) = 2.423 m.
    # Pyle-National front headlight lens sits at (0, 3.909, 5.593) inside visor ending at Z=5.668.
    x = 1.495
    z_y = -1.650
    return {
        "headlight": {
            "kind": "Headlight",
            "driver": "Headlight",
            "forward": True,
            "lighting": "ShadowCasting",
            "name": "Headlight",
            "transform": {
                "position": [0.0, 3.909, 5.605],
                "rotation": [0.0, 0.0, 0.0, 1.0],
                "scale": [0.92, 0.92, 0.6],
            },
            "parent": None,
            "enabled": True,
        },
        "rotary-road-1": decal("Rotary Road Name 1", "Text", "lettering, rotaryRoad", [x, 2.73, z_y], [1.32, 0.22], RIGHT),
        "rotary-road-2": decal("Rotary Road Name 2", "Text", "lettering, rotaryRoad", [-x, 2.73, z_y], [1.32, 0.22], LEFT),
        "rotary-num-1": decal("Rotary Number 1", "RoadNumber", "lettering, roadNumber", [x, 2.38, z_y], [0.95, 0.18], RIGHT),
        "rotary-num-2": decal("Rotary Number 2", "RoadNumber", "lettering, roadNumber", [-x, 2.38, z_y], [0.95, 0.18], LEFT),
    }


def tender_components():
    # Tender tank sides: X = ±1.473 m, Y(height) = 2.55 m (road name) and 2.15 m (number), Z = -0.35 m.
    x = 1.475
    return {
        "tender-road-1": decal("Tender Road Name 1", "Text", "lettering, rotaryRoad", [x, 2.62, -0.20], [4.20, 0.38], RIGHT),
        "tender-road-2": decal("Tender Road Name 2", "Text", "lettering, rotaryRoad", [-x, 2.62, -0.20], [4.20, 0.38], LEFT),
        "tender-num-1": decal("Tender Number 1", "RoadNumber", "lettering, roadNumber", [x, 2.12, -0.20], [1.60, 0.24], RIGHT),
        "tender-num-2": decal("Tender Number 2", "RoadNumber", "lettering, roadNumber", [-x, 2.12, -0.20], [1.60, 0.24], LEFT),
    }


def main():
    defs = {
        "objects": [
            {
                "identifier": ROTARY_ID,
                "metadata": {
                    "name": "UP 900074 Rotary Snow Plow",
                    "description": "1922 ALCO-Cooke Leslie-type 10-scoop steam rotary snow plow (UP 03005 / 074 / 900074). Open the Equipment tab to run the rotary engine, throw snow left or right, and control the headlight.",
                    "tags": ["mow", "rotary", "snowplow"],
                    "credits": "Modelled from UtahRails UP #074 diagram and ALCO-Cooke prototypes by jamesplotts",
                },
                "definition": {
                    "kind": "Car",
                    "modelIdentifier": "rr/xm-1937-aar-40ft-boxcar",
                    "carType": "MW",
                    "visibleInPlacer": True,
                    "basePrice": 4500,
                    "baseRoadNumber": "900074",
                    "weightEmpty": 203000,
                    "truckIdentifier": "rr/truck.bettendorf.conventional",
                    "loadSlots": [],
                    "truckSeparation": 5.334,
                    "length": 12.86,
                    "couplerHeight": 0.88,
                    "airHosePosition": [-0.3465, 0.9282, 0.06],
                    "brakeAnimations": [],
                    "maximumCurveDegrees": 35.0,
                    "defaultProperties": {},
                    "styles": STYLES_BLACK,
                    "components": rotary_components(),
                },
            },
            {
                "identifier": TENDER_ID,
                "metadata": {
                    "name": "UP 900074 Rotary Tender",
                    "description": "USRA riveted steel coal & water tender for the 1922 ALCO-Cooke Rotary Snow Plow (30,000 lb coal, 9,000 gal water; refills at coaling towers & water columns).",
                    "tags": ["mow", "rotary", "tender"],
                    "credits": "Uses Railroader native USRA P-43 tender model; configured by jamesplotts",
                },
                "definition": build_native_tender_def(),
            },
            {
                "identifier": "jamesplotts/up-rotary-black",
                "metadata": {
                    "name": "Union Pacific Black",
                    "description": "Steam-era utilitarian black with white lettering, as UP 03005 / 074 / 900074.",
                    "tags": [],
                    "credits": "jamesplotts",
                },
                "definition": {
                    "kind": "CarStyle",
                    "name": "Union Pacific Black",
                    "carIdentifiers": [ROTARY_ID, TENDER_ID],
                    "styles": STYLES_BLACK,
                },
            },
            {
                "identifier": "jamesplotts/up-rotary-mow-gray",
                "metadata": {
                    "name": "MOW Gray",
                    "description": "Classic Rio Grande / C&TS Maintenance-of-Way light gray with black lettering.",
                    "tags": [],
                    "credits": "jamesplotts",
                },
                "definition": {
                    "kind": "CarStyle",
                    "name": "MOW Gray",
                    "carIdentifiers": [ROTARY_ID, TENDER_ID],
                    "styles": STYLES_GRAY,
                },
            },
        ]
    }
    os.makedirs(os.path.dirname(DEFS), exist_ok=True)
    with open(DEFS, "w") as f:
        json.dump(defs, f, indent=2)
        f.write("\n")
    print("Wrote", DEFS, "with", len(defs["objects"]), "objects")


if __name__ == "__main__":
    main()
