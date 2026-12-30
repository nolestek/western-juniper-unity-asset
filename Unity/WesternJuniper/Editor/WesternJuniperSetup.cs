// Import settings + one-click prefab builder for the Western Juniper pack.
// Menu: Tools > Western Juniper > Build Prefabs
// Written for GSPro / OPCD V4 projects (Unity 2018.2.8f1, Built-in pipeline). Newer Unity and URP/HDRP also handled.
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

public class WesternJuniperImport : AssetPostprocessor
{
    bool Mine { get { return System.IO.Path.GetFileName(assetPath).StartsWith("WJ_"); } }

    void OnPreprocessTexture()
    {
        if (!Mine) return;
        var ti = (TextureImporter)assetImporter;
        ti.maxTextureSize = 2048;
        ti.anisoLevel = 4;
        if (assetPath.Contains("_Normal")) ti.textureType = TextureImporterType.NormalMap;
        else if (assetPath.Contains("_Mask")) ti.sRGBTexture = false;
        else if (assetPath.Contains("Foliage") || assetPath.Contains("Billboard"))
        {
            ti.alphaIsTransparency = true;
            ti.mipMapsPreserveCoverage = true;          // stops foliage dissolving at distance
            ti.alphaTestReferenceValue = WesternJuniperSetup.Cutoff;
            ti.wrapMode = TextureWrapMode.Clamp;
        }
    }

    void OnPreprocessModel()
    {
        if (!Mine) return;
        var mi = (ModelImporter)assetImporter;
        mi.importNormals = ModelImporterNormals.Import;  // custom volume normals: never recalculate
        mi.importTangents = ModelImporterTangents.CalculateMikk;
        mi.importAnimation = false;
        mi.animationType = ModelImporterAnimationType.None;
#if UNITY_2019_3_OR_NEWER
        mi.materialImportMode = ModelImporterMaterialImportMode.None;
#else
        mi.importMaterials = false;
#endif
        mi.isReadable = false;
        mi.importCameras = mi.importLights = false;
    }
}

public static class WesternJuniperSetup
{
    public const float Cutoff = 0.4f;
    // name, trunk collider radius, trunk collider height (metres)
    static readonly object[][] Variants = {
        new object[] { "Broad",     0.31f, 2.0f },
        new object[] { "Dome",      0.37f, 3.0f },
        new object[] { "Spire",     0.37f, 6.0f },
        new object[] { "Column",    0.31f, 2.0f },
        new object[] { "Twin",      0.37f, 2.0f },
        new object[] { "Round",     0.34f, 3.0f },
        new object[] { "Umbrella",  0.38f, 2.6f },
        new object[] { "Open",      0.39f, 2.6f },
        new object[] { "Mound",     0.28f, 1.6f },
        new object[] { "Windswept", 0.30f, 1.2f },
        new object[] { "Snag",      0.38f, 5.0f },
    };
    static readonly float[] LodHeights = { 0.40f, 0.18f, 0.06f, 0.005f };   // screen-height switch points

    enum Pipe { BuiltIn, URP, HDRP }

    [MenuItem("Tools/Western Juniper/Build Prefabs")]
    static void Build()
    {
        var guid = AssetDatabase.FindAssets("WesternJuniperSetup t:MonoScript").FirstOrDefault();
        if (guid == null) { Debug.LogError("Western Juniper: can't find WesternJuniperSetup.cs"); return; }
        var editorDir = System.IO.Path.GetDirectoryName(AssetDatabase.GUIDToAssetPath(guid)).Replace('\\', '/');
        var root = editorDir.Substring(0, editorDir.LastIndexOf('/'));
        foreach (var d in new[] { "Materials", "Prefabs" })
            if (!AssetDatabase.IsValidFolder(root + "/" + d)) AssetDatabase.CreateFolder(root, d);

#if UNITY_2019_3_OR_NEWER
        var rp = GraphicsSettings.currentRenderPipeline;
#else
        var rp = GraphicsSettings.renderPipelineAsset;
#endif
        var rpName = rp == null ? "" : rp.GetType().Name;
        var pipe = rp == null ? Pipe.BuiltIn : rpName.Contains("HD") ? Pipe.HDRP : Pipe.URP;

        var bark = MakeMaterial(root, pipe, "WJ_Bark", "WJ_Bark", false, false);
        var foliage = MakeMaterial(root, pipe, "WJ_Foliage", "WJ_Foliage", true, true);
        if (bark == null || foliage == null) return;

        foreach (var v in Variants)
        {
            var name = "WJ_" + (string)v[0];
            var bill = MakeMaterial(root, pipe, name + "_Billboard", name + "_Billboard", true, false);
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(root + "/Models/" + name + ".fbx");
            if (model == null) { Debug.LogError("Western Juniper: missing model " + name); continue; }

            var go = (GameObject)Object.Instantiate(model);
            go.name = name;
            var rs = go.GetComponentsInChildren<MeshRenderer>();
            var lods = new LOD[4];
            for (int i = 0; i < 4; i++)
            {
                var r = rs.FirstOrDefault(x => x.name.EndsWith("_LOD" + i));
                if (r == null) { Debug.LogError(name + ": LOD" + i + " not found"); continue; }
                r.sharedMaterials = i == 3 ? new[] { bill } : new[] { bark, foliage };
                if (i == 3)
                {
                    // Crossed quads must not shadow each other. HDRP ignores receiveShadows, so stop casting there.
                    r.receiveShadows = false;
                    if (pipe == Pipe.HDRP) r.shadowCastingMode = ShadowCastingMode.Off;
                }
                lods[i] = new LOD(LodHeights[i], new Renderer[] { r }) { fadeTransitionWidth = 0.15f };
            }
            var lg = go.GetComponent<LODGroup>();
            if (lg == null) lg = go.AddComponent<LODGroup>();
            lg.fadeMode = LODFadeMode.CrossFade;
            lg.animateCrossFading = true;
            lg.SetLODs(lods);
            lg.RecalculateBounds();

            var cc = go.AddComponent<CapsuleCollider>();
            cc.radius = (float)v[1]; cc.height = (float)v[2]; cc.center = new Vector3(0, cc.height * 0.5f, 0);

            var prefabPath = root + "/Prefabs/" + name + ".prefab";
#if UNITY_2018_3_OR_NEWER
            PrefabUtility.SaveAsPrefabAsset(go, prefabPath);
#else
            var old = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPath);
            if (old != null) PrefabUtility.ReplacePrefab(go, old, ReplacePrefabOptions.ReplaceNameBased);   // keeps planted trees linked
            else PrefabUtility.CreatePrefab(prefabPath, go);
#endif
            Object.DestroyImmediate(go);
        }
        AssetDatabase.SaveAssets();
        Debug.Log("Western Juniper: prefabs built for " + pipe + " in " + root + "/Prefabs");
    }

    static Material MakeMaterial(string root, Pipe pipe, string matName, string tex, bool cutout, bool twoSided)
    {
        var shaderName = pipe == Pipe.HDRP ? "HDRP/Lit" : pipe == Pipe.URP ? "Universal Render Pipeline/Lit" : "Western Juniper/Tree (Built-in)";
        var shader = Shader.Find(shaderName);
        if (shader == null) { Debug.LogError("Western Juniper: shader not found: " + shaderName); return null; }
        var path = root + "/Materials/" + matName + ".mat";
        var m = AssetDatabase.LoadAssetAtPath<Material>(path);
        if (m == null) { m = new Material(shader); AssetDatabase.CreateAsset(m, path); }
        m.shader = shader;
        m.enableInstancing = true;

        var alb = AssetDatabase.LoadAssetAtPath<Texture2D>(root + "/Textures/" + tex + "_Albedo.png");
        var nrm = AssetDatabase.LoadAssetAtPath<Texture2D>(root + "/Textures/" + tex + "_Normal.png");
        var mask = AssetDatabase.LoadAssetAtPath<Texture2D>(root + "/Textures/" + tex + "_Mask.png");
        // Stock URP/HDRP Lit ignores the baked vertex AO, so darken foliage slightly to match the billboard.
        var tint = twoSided ? new Color(0.92f, 0.92f, 0.92f, 1) : Color.white;
        int queue = cutout ? (int)RenderQueue.AlphaTest : (int)RenderQueue.Geometry;
        m.SetOverrideTag("RenderType", cutout ? "TransparentCutout" : "Opaque");

        if (pipe == Pipe.HDRP)
        {
            m.SetTexture("_BaseColorMap", alb); if (nrm != null) m.SetTexture("_NormalMap", nrm); m.SetColor("_BaseColor", tint);
            m.SetFloat("_Smoothness", 0.12f);
            Key(m, "_NORMALMAP", nrm != null); Key(m, "_NORMALMAP_TANGENT_SPACE", nrm != null);
            if (mask != null) { m.SetTexture("_MaskMap", mask); Key(m, "_MASKMAP", true); }
            m.SetFloat("_AlphaCutoffEnable", cutout ? 1 : 0); m.SetFloat("_AlphaCutoff", Cutoff); Key(m, "_ALPHATEST_ON", cutout);
            m.SetFloat("_DoubleSidedEnable", twoSided ? 1 : 0); m.SetFloat("_DoubleSidedNormalMode", 2);   // 2 = None
            m.SetVector("_DoubleSidedConstants", new Vector4(1, 1, 1, 0)); Key(m, "_DOUBLESIDED_ON", twoSided);
            m.SetFloat("_CullMode", twoSided ? 0 : 2); m.SetFloat("_CullModeForward", twoSided ? 0 : 2);
            m.doubleSidedGI = twoSided;
            m.renderQueue = queue;
            ValidateHDRP(m);
        }
        else if (pipe == Pipe.URP)
        {
            m.SetTexture("_BaseMap", alb); m.SetTexture("_BumpMap", nrm); m.SetColor("_BaseColor", tint);
            m.SetFloat("_Smoothness", 0.12f); Key(m, "_NORMALMAP", nrm != null);
            m.SetFloat("_AlphaClip", cutout ? 1 : 0); m.SetFloat("_Cutoff", Cutoff); Key(m, "_ALPHATEST_ON", cutout);
            m.SetFloat("_Cull", twoSided ? 0 : 2);
            m.renderQueue = queue;
        }
        else
        {
            m.SetTexture("_MainTex", alb); m.SetTexture("_BumpMap", nrm);
            m.SetFloat("_Cutoff", cutout ? Cutoff : 0f);
            m.SetFloat("_Cull", twoSided ? 0 : 2);
            m.SetFloat("_Variation", twoSided ? 1 : 0);
            if (!cutout) m.SetFloat("_Bronze", 0);   // foliage only, never bark
            m.renderQueue = queue;
        }
        EditorUtility.SetDirty(m);
        return m;
    }

    static void Key(Material m, string k, bool on) { if (on) m.EnableKeyword(k); else m.DisableKeyword(k); }

    // HDRP derives stencil/pass state from material properties; call its validator if this version has one.
    static void ValidateHDRP(Material m)
    {
        foreach (var asm in System.AppDomain.CurrentDomain.GetAssemblies())
            foreach (var tn in new[] { "UnityEngine.Rendering.HighDefinition.HDMaterial", "UnityEditor.Rendering.HighDefinition.HDShaderUtils" })
            {
                var t = asm.GetType(tn); if (t == null) continue;
                var f = System.Reflection.BindingFlags.Static | System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic;
                foreach (var mn in new[] { "ValidateMaterial", "ResetMaterialKeywords" })
                {
                    var mi = t.GetMethod(mn, f, null, new[] { typeof(Material) }, null);
                    if (mi != null) { mi.Invoke(null, new object[] { m }); return; }
                }
            }
    }
}
