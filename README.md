# Western Juniper (Juniperus occidentalis) for Unity

## Install
1. Copy `Unity/WesternJuniper` from this repository into your project's `Assets` folder.
2. Run **Tools > Western Juniper > Build Prefabs**. It detects Built-in, URP or HDRP and writes `Materials/` and `Prefabs/`.
3. Paint the prefabs. If you switch render pipeline, run the menu item again. Running it again overwrites edits to these materials and prefabs.

![Full, Mature and Old, rendered in Blender](preview_variants.png)

## Contents
| Prefab | Height x width | LOD0 / 1 / 2 / 3 triangles |
|---|---|---|
| WJ_Full (young, foliage to the ground) | 7.4 x 7.5 m | 38.2k / 10.4k / 3.8k / 8 |
| WJ_Mature (exposed trunk) | 10.5 x 8.8 m | 41.0k / 10.4k / 3.9k / 8 |
| WJ_Old (flat top, dead lower limbs) | 7.1 x 8.3 m | 29.0k / 7.8k / 2.8k / 8 |

Two shared materials (bark, foliage atlas) plus one billboard material per tree. Each prefab has a trunk capsule collider.
The trunk extends about 0.2 m below the pivot so it can sit on a slope.

Vertex colour, for a wind shader: R = sway by height, G = random phase per branch, B = leaf flutter, A = baked occlusion.
Wind works only with the included Built-in shader; URP and HDRP use the stock Lit shader, which is static.

## Rebuild
`pip install bpy pillow scipy` (bpy 5.3 needs Python 3.13), then from `generator/`:

    python make_bark.py
    python make_foliage.py
    python make_tree.py Mature      # or Full, Old

Shape settings are in the `V = {...}` block at the top of `make_tree.py`. Change `seed` for a new individual,
`crown` for the silhouette, `upsweep` for how hard limbs turn up, `dead` for the number of bare limbs.
Foliage colour is `green=[...]` in `make_foliage.py`; rebuild the trees afterwards so the billboards match.
