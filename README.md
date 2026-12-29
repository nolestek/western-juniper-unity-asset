# Western Juniper (Juniperus occidentalis) for GSPro course builds

Six irregular, mature western junipers for OPCD V4 projects (Unity 2018.2.8f1, Built-in pipeline).

![All six variants, rendered in Blender](preview_variants.png)

## Install
1. If you imported an earlier version, delete its `WesternJuniper` folder first (the Full, Mature and Old trees are gone).
2. Copy `Unity/WesternJuniper` from this repository into your project's `Assets` folder.
3. Run **Tools > Western Juniper > Build Prefabs**. It writes `Materials/` and `Prefabs/`. Running it again overwrites edits to them.
4. Plant the prefabs **in Unity**, as terrain trees or by hand. Arborist can't load third-party trees; plant the rest there as usual.

## Trees
| Prefab | Height x width | LOD0 / 1 / 2 / 3 triangles |
|---|---|---|
| WJ_Round (irregular rounded crown) | 9.2 x 8.4 m | 40.7k / 10.8k / 4.2k / 8 |
| WJ_Umbrella (twisted trunk, flat-topped) | 8.1 x 8.9 m | 32.5k / 8.8k / 3.4k / 8 |
| WJ_Open (old, open crown, dead lower limbs) | 7.2 x 9.7 m | 27.0k / 7.8k / 2.8k / 8 |
| WJ_Mound (dense, foliage to the ground) | 5.9 x 8.9 m | 46.3k / 12.5k / 4.8k / 8 |
| WJ_Windswept (leaning, multi-stemmed) | 5.5 x 9.9 m | 24.2k / 6.9k / 2.5k / 8 |
| WJ_Snag (tall, tiered, dead top) | 11.8 x 8.8 m | 25.9k / 7.5k / 2.7k / 8 |

Each has a trunk capsule collider. The trunk extends about 0.2 m below the pivot so it can sit on a slope.

## Matching the colour to your course
Post-processing changes foliage colour a lot, so tune it in the scene. On `WJ_Foliage` and each `WJ_*_Billboard` material:
- **Saturation**: lower it if the trees look too green
- **Brightness**
- **Tree-to-tree Colour Variation**: how much neighbouring trees differ
- **Wind Strength**

Use the same values on all of them, or trees will change colour with distance.

## Rebuild
`pip install bpy pillow scipy` (bpy 5.3 needs Python 3.13), then from `generator/`:

    python make_bark.py
    python make_foliage.py
    python make_tree.py Round       # or Umbrella, Open, Mound, Windswept, Snag

Shape settings are in the `V = {...}` block at the top of `make_tree.py`: change `seed` for a new individual,
`c`/`rad` for crown position and size, `gap` for more sky between masses, `trunk` for lean and bends, `dead` for bare limbs.
Foliage colour is `green=[...]` in `make_foliage.py`; rebuild the trees afterwards so the billboards match.

Vertex colour: R = sway by height, G = tone and wind phase per foliage mass, B = leaf flutter, A = baked occlusion.
