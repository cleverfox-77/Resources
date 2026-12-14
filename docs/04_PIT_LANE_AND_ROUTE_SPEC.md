# 04. Pit Lane, Starting Grid & Route JSON Specification

To make a circuit raceable by the player and 19 AI cars, your GLB must be paired with a **Route JSON** and a **Pit Lane JSON**. Reference working files from `SingaporeGP` and `AustinGP` are in `schemas_and_examples/`.

---

## 1. Route Definition JSON (`Routes/<Circuit>.json`)

Look at `schemas_and_examples/route_example_SingaporeGP.json` for a complete real example.

### Required Fields
```json
{
  "sourceAsset": "Assets/Models/Circuits/<Circuit>/<file>.glb",
  "routePoints": [
    { "x": 0.6789, "y": 6.5, "z": -5.8514 }
  ],
  "gridPosition": { "x": 0.6789, "y": 6.5, "z": -5.8514 },
  "gridForward": { "x": -0.1181, "y": 0.0, "z": 0.993 },
  "gridSlotSpacing": 8.0,
  "gridHalfWidth": 2.3,
  "roadNodes": [],
  "groundNodes": [],
  "barrierNodes": [],
  "ignoreNodes": [],
  "roadMaterials": [ "<Prefix>_Asphalt", "<Prefix>_Kerb" ],
  "groundMaterials": [ "<Prefix>_PitLane", "<Prefix>_RunOff", "<Prefix>_Grass", "<Prefix>_Concrete" ],
  "barrierMaterials": [ "<Prefix>_Armco", "<Prefix>_ConcreteBarrier", "<Prefix>_Tyres" ],
  "ignoreMaterials": [ "<Prefix>_Fence", "<Prefix>_Banner", "<Prefix>_VegFoliage" ],
  "turnApexes": [
    { "x": -45.885, "y": 3.582, "z": 288.785 }
  ]
}
```

### Exact Route & Grid Rules
- **`routePoints`**:
  - World-space Unity metres (`1 unit = 1 m`, `+X` East, `+Y` Up, `+Z` North).
  - Must have **at least 20 points** (standard: **8.0 m spacing** around the closed loop).
  - Total track length must be **500 m to 15,000 m**.
  - Must be ordered in **forward racing direction** starting from `routePoints[0]` (start/finish timing anchor) toward Turn 1. **Do not** repeat `routePoints[0]` at the end of the array.
  - Every 5 m sample along the loop must lie above `Road` asphalt (`hit.normal.y >= 0.6`) with zero barriers crossing the loop (`|hit.normal.y| <= 0.5`).
- **`gridPosition` & `gridForward`**:
  - `gridPosition`: World position of P1 pole position (~6.0 m behind the Start/Finish line).
  - `gridForward`: Unit vector pointing toward Turn 1 (`sqrMagnitude >= 0.5`).
  - `gridSlotSpacing`: `8.0` m longitudinal gap per slot (20 cars span ~152 m).
  - `gridHalfWidth`: `2.3` m (`+2.3` puts P1 on the left; `-2.3` puts P1 on the right).
  - All 20 grid slots' four wheel probes (`+/- 0.95 m` lateral, `+/- 1.8 m` forward) must hit `Road` surface (`80 / 80` tyres on `Road`), with zero overlapping slots and dot-product forward alignment `>= 0.85`.
- **`turnApexes`** *(optional but recommended)*: Ordered list of world corner apex coordinates in race order (`index k` renders as Turn `k + 1` on the lobby track card and race HUD).
- **Classification Lists**: List **every** material name in your GLB cleanly into `roadMaterials`, `groundMaterials`, `barrierMaterials`, or `ignoreMaterials` (or populate the `*Nodes` lists if classifying by object name).

---

## 2. Pit Lane Definition JSON (`Pits/<Circuit>.json`)

Schema version: **`ApexFormula.PitLane/1`** (see `schemas_and_examples/pit_lane_example_SingaporeGP.json`).
All string fields (`circuit`, `country`, `mode`, `source`, `notes`, `openingMaterials`) must be **strictly ASCII** (`c <= 127`).

### Top-Level Schema
```json
{
  "schema": "ApexFormula.PitLane/1",
  "circuit": "<ExactEnumName>",
  "country": "<Country>",
  "mode": "mesh",
  "source": "<short description of pit ribbon & line source>",
  "speedLimitKmh": 80.0,
  "pitLossTargetSeconds": 22.0,
  "garageSide": 1,
  "laneWidth": 8.2,
  "fastLaneWidth": 3.5,
  "path": [ { "x": 10.0, "y": 5.0, "z": -140.0 } ],
  "entryLineIndex": 41,
  "exitLineIndex": 145,
  "approachLeadMeters": 160.0,
  "boxLateral": 3.9,
  "boxYawDegrees": 8.0,
  "queueBackMeters": 6.5,
  "queueSpot": false,
  "crossSlopeWaiver": 0.0,
  "boxes": [ { "lane": 112.0, "x": -10.3, "y": 6.5, "z": -31.0, "yaw": 345.35 } ],
  "openings": [],
  "openingMaterials": [],
  "surfaces": [],
  "generate": {
    "laneSurface": false,
    "pitWall": false,
    "garages": false,
    "lines": true,
    "signs": true,
    "exitLight": true
  },
  "notes": "ASCII validation summary",
  "probe": {
    "tool": "pit_lane_extract_nov05.py",
    "model": "<file>.glb",
    "groundTolerance": 0.1,
    "groundY": [ 5.0 ],
    "boxGroundY": [ 6.5, 6.5, 6.5, 6.5 ],
    "obstacleSamples": 0,
    "blockedBoxes": 0,
    "coverage": 1.0
  }
}
```

### Mandatory Geometric & Safety Invariants (`F1PitLaneValidation`)

If your track's pit lane violates **any** of these rules, the Unity pit validator fails:

| Rule | Exact Requirement |
|---|---|
| **`mode`** | `"mesh"` |
| **`speedLimitKmh`** | `80.0` (`60.0` is reserved for Monaco) |
| **`path` Length & Spacing** | Total length **250 to 2,000 m** (`>= 20` points); sample spacing **1.5 to 2.5 m** (target **2.0 m**) |
| **Entry & Exit Roads** | `0 < entryLineIndex < exitLineIndex < len(path) - 1`; Entry road (diverge -> speed line) **`>= 80 m`**; Exit road (end speed line -> merge) **`>= 60 m`** |
| **Vertical Steps** | Consecutive sample height delta `|dy| <= 0.25 m` |
| **Longitudinal Grade** | **`<= 6%`** inside speed-limit zone `(entryLineIndex, exitLineIndex]`; **`<= 12%`** on entry and exit roads |
| **Turn Radius in Limit Zone** | Minimum 3-sample circumcircle radius inside `[entryLineIndex, exitLineIndex]` **`>= 15 m`** |
| **Pit Boxes Count & Placement** | Exactly **`8` or `12`** boxes; all box `lane` positions within `[entryDist + 30 m, exitDist - 30 m]`; consecutive box pitch **`>= 12 m`** (**`>= 17 m` practical minimum** to clear `9 m` box-out curve radius; ~`21 m` for 8 boxes) |
| **Lateral Offset & Fit** | `garageSide`: `+1` (garages left of travel) or `-1` (right); `boxLateral + 1.3 m <= laneWidth - fastLaneWidth * 0.5`; `boxYawDegrees = 8.0` |
| **Box Cross-Slope & Twist** | Across the 4 wheels (`FL, FR, RL, RR` at `+/- 0.8 m` x `+/- 1.8 m`): cross-slope **`<= 4%`**, wheel ground error **`<= 0.20 m`**, planar twist **`<= 0.10 m`**; **`crossSlopeWaiver` MUST be `0.0`** |
| **Ground Probe Coverage** | `probe.coverage >= 0.999` (`100%`), `obstacleSamples == 0`, `blockedBoxes == 0` |
| **Swept Turn Clearances** | Hermite curve radius `>= 9.0 m`; ideal curve clearance `>= 0.30 m`; kinematic pure-pursuit (`3.6 m` wheelbase, `24 deg` lock) clearance `>= 0.50 m` |
| **Wall Openings** | **Best practice (Singapore & Baku style)**: model the pit entry/exit openings and full flat `8.2 m` asphalt apron directly in your GLB so `openings = []` and `surfaces = []` (`0` runtime barrier cuts). Otherwise list exact bounding boxes in `openings` + readable material names in `openingMaterials` |

---

## 3. Recommended 2-Pass Workflow for Your Track Pit Lane
1. Author your track GLB with a flat, unobstructed `8.2 m+` pit lane (`3.5 m` fast lane + working apron), clean entry (`>= 80 m`) and exit (`>= 60 m`) merge roads, nose-to-nose pit wall with attenuator cones at the ends, and pit building garages `~6.5 m` back from the working apron edge.
2. Provide a `pit_design.json` (like `schemas_and_examples/pit_design_example_SingaporeGP.json`) or exact centerline coordinates of your pit path so `tools/core/pit_lane_extract_nov05.py` can extract, probe, sweep-test, and emit `Pits/<Circuit>.json`.
3. (Optional Pass 2) Align your painted pit box markings and garage doors to the exact `boxes[]` coordinates output by `Pits/<Circuit>.json`.
