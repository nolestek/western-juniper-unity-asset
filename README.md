# Western Juniper (Juniperus occidentalis) for GSPro course builds

Eleven western junipers for OPCD V4 projects (Unity 2018.2.8f1, Built-in pipeline).

![All eleven variants, rendered in Blender](preview_variants.png)

![Mixed stand, rendered in Blender](preview_stand.png)

## Install
1. If you imported a version older than the 11-tree one, delete its `WesternJuniper` folder first (the Full, Mature and Old trees are gone).
2. Copy `Unity/WesternJuniper` from this repository into your project's `Assets` folder.
3. Run **Tools > Western Juniper > Build Prefabs**. It writes `Materials/` and `Prefabs/`. Running it again overwrites edits to them.
4. Plant the prefabs **in Unity**, as terrain trees or by hand. Arborist can't load third-party trees; plant the rest there as usual.

## Updating
From the 11-tree version (`481242f`), overwrite `Models/` and `Textures/` with the new files and let Unity reimport. File names are the same and tree sizes barely change, so there is no need to delete the folder, rebuild the prefabs or replant. Keep your existing `.meta` files. Any changes you made to those models or textures yourself will be lost.

## Trees
| Prefab | Height x width | LOD0 / 1 / 2 / 3 triangles |
|---|---|---|
| WJ_Broad (wide jagged pyramid, foliage to the ground, heavy berries) | 8.9 x 9.4 m | 45.3k / 21.1k / 7.7k / 8 |
| WJ_Column (narrow and pointed, foliage to the ground) | 10.7 x 5.8 m | 29.2k / 13.3k / 4.8k / 8 |
| WJ_Twin (two main tops, foliage to the ground) | 10.1 x 8.5 m | 38.3k / 17.7k / 6.5k / 8 |
| WJ_Spire (tall, pointed, short bare trunk) | 11.8 x 7.3 m | 35.4k / 16.4k / 6.0k / 8 |
| WJ_Dome (dense rounded crown with a side spire) | 9.3 x 10.3 m | 47.9k / 22.8k / 8.3k / 8 |
| WJ_Round (irregular rounded crown) | 9.2 x 8.6 m | 40.9k / 12.0k / 4.5k / 8 |
| WJ_Umbrella (twisted trunk, flat-topped) | 8.1 x 8.8 m | 32.5k / 9.3k / 3.5k / 8 |
| WJ_Open (old, open crown, dead lower limbs) | 7.2 x 9.5 m | 26.9k / 8.2k / 2.9k / 8 |
| WJ_Mound (low and dense, foliage to the ground) | 5.8 x 8.8 m | 44.5k / 12.6k / 4.8k / 8 |
| WJ_Windswept (leaning, multi-stemmed) | 5.5 x 9.8 m | 24.4k / 7.2k / 2.6k / 8 |
| WJ_Snag (tall, tiered, dead top) | 11.8 x 8.4 m | 25.9k / 8.6k / 2.9k / 8 |

For a natural stand, plant mostly Column, Twin, Broad and Spire, and use the others as accents. Vary scale (0.8 to 1.15) and rotation.

Each has a trunk capsule collider. The trunk extends about 0.2 m below the pivot so it can sit on a slope.

## Matching the colour to your course
Post-processing changes foliage colour a lot, so tune it in the scene. On `WJ_Foliage` and each `WJ_*_Billboard` material:
- **Saturation**: lower it if the trees look too green
- **Brightness**
- **Tree-to-tree Colour Variation**: how much neighbouring trees differ
- **Winter Bronze**: shifts each tree by a different amount from grey-green towards bronze-olive. 0.6 suits winter; use about 0.2 for summer
- **Wind Strength**

Use the same values on all of them, or trees will change colour with distance.

## Rebuild
`pip install bpy pillow scipy` (bpy 5.3 needs Python 3.13), then from `generator/`:

    python make_bark.py
    python make_foliage.py
    python make_tree.py Round       # or any other name in the table above, without WJ_

Shape settings are in the `V = {...}` block at the top of `make_tree.py`: change `seed` for a new individual,
`c`/`rad` for crown position and size, `gap` for more sky between masses, `trunk` for lean and bends, `dead` for bare limbs.
The dense forms also use `prof` (outline), `leaders` (extra pointed tops), `skirt` (masses at ground level) and `berry` (share of sprays with berries).
Foliage colour is `green=[...]` in `make_foliage.py`; rebuild the trees afterwards so the billboards match.

`python loose.py Spire Dome` (any names) checks the exported models for foliage that isn't attached to the tree; every count should be 0.

Vertex colour: R = sway by height, G = tone and wind phase per foliage mass, B = leaf flutter, A = baked occlusion.
