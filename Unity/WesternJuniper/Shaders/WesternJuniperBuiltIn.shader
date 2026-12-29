// Built-in render pipeline only. Vertex colour: R sway, G branch phase, B leaf flutter, A baked occlusion.
Shader "Western Juniper/Tree (Built-in)"
{
    Properties
    {
        _Color ("Tint", Color) = (1,1,1,1)
        _MainTex ("Albedo (RGB) Alpha (A)", 2D) = "white" {}
        [Normal] _BumpMap ("Normal", 2D) = "bump" {}
        _Cutoff ("Alpha Cutoff", Range(0,1)) = 0.4
        _Smoothness ("Smoothness", Range(0,1)) = 0.12
        _Wind ("Wind Strength", Range(0,1)) = 0.25
        [Enum(UnityEngine.Rendering.CullMode)] _Cull ("Cull", Float) = 0
    }
    SubShader
    {
        Tags { "RenderType"="TransparentCutout" "Queue"="AlphaTest" }
        LOD 200
        Cull [_Cull]
        CGPROGRAM
        #pragma surface surf Standard vertex:vert fullforwardshadows addshadow dithercrossfade
        #pragma multi_compile_instancing
        #pragma target 3.0
        sampler2D _MainTex, _BumpMap;
        fixed4 _Color; half _Cutoff, _Smoothness, _Wind;
        struct Input { float2 uv_MainTex; float4 color : COLOR; };

        void vert (inout appdata_full v)
        {
            float3 w = mul(unity_ObjectToWorld, v.vertex).xyz;
            float3 o = float3(unity_ObjectToWorld[0].w, unity_ObjectToWorld[1].w, unity_ObjectToWorld[2].w);
            float t = _Time.y, p = dot(o.xz, float2(0.13, 0.17)), b = v.color.g * 6.283;
            float sway = (sin(t * 0.9 + p) + 0.5 * sin(t * 2.1 + p * 2 + b)) * v.color.r * 0.22;
            float flut = sin(t * 5.3 + b + dot(w, float3(1.7, 2.3, 1.1))) * v.color.b * 0.035;
            w += float3(0.8 * sway + flut, 0.5 * flut, 0.6 * sway - flut) * _Wind;
            v.vertex.xyz = mul(unity_WorldToObject, float4(w, 1)).xyz;
        }
        void surf (Input IN, inout SurfaceOutputStandard s)
        {
            fixed4 c = tex2D(_MainTex, IN.uv_MainTex) * _Color;
            clip(c.a - _Cutoff);
            s.Albedo = c.rgb * IN.color.a;
            s.Normal = UnpackNormal(tex2D(_BumpMap, IN.uv_MainTex));
            s.Smoothness = _Smoothness;
            s.Occlusion = IN.color.a;
            s.Alpha = 1;
        }
        ENDCG
    }
    FallBack "Legacy Shaders/Transparent/Cutout/Diffuse"
}
