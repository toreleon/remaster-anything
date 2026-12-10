"""Export a portable USD Preview Surface material for a UV-mapped floor."""


def write_material(path):
    maps = [
        ("BaseColor", "base-color", "sRGB", "float3", "rgb"),
        ("Normal", "normal", "raw", "float3", "rgb"),
        ("MetalRough", "metallic-roughness", "raw", "float", "g"),
        ("Emission", "emissive", "sRGB", "float3", "rgb"),
    ]
    shaders = []
    for name, file, space, value_type, channel in maps:
        extra = ""
        outputs = f"{value_type} outputs:{channel}"
        if name == "MetalRough":
            outputs += "\n        float outputs:b"
        if name == "Normal":
            extra = "float4 inputs:scale = (2, 2, 2, 1)\n        float4 inputs:bias = (-1, -1, -1, 0)"
        if name == "Emission":
            extra = "float4 inputs:scale = (0.45, 0.45, 0.45, 1)"
        shaders.append(f'''    def Shader "{name}"
    {{
        uniform token info:id = "UsdUVTexture"
        asset inputs:file = @maps/{file}.png@
        token inputs:sourceColorSpace = "{space}"
        token inputs:wrapS = "clamp"
        token inputs:wrapT = "clamp"
        float2 inputs:st.connect = </NocturneInlay/UV.outputs:result>
        {extra}
        {outputs}
    }}''')
    layer = '''#usda 1.0
(
    defaultPrim = "NocturneInlay"
    metersPerUnit = 1
    upAxis = "Y"
)

def Material "NocturneInlay"
{
    token outputs:surface.connect = </NocturneInlay/Surface.outputs:surface>
    def Shader "UV"
    {
        uniform token info:id = "UsdPrimvarReader_float2"
        string inputs:varname = "st"
        float2 outputs:result
    }
    def Shader "Surface"
    {
        uniform token info:id = "UsdPreviewSurface"
        color3f inputs:diffuseColor.connect = </NocturneInlay/BaseColor.outputs:rgb>
        normal3f inputs:normal.connect = </NocturneInlay/Normal.outputs:rgb>
        float inputs:roughness.connect = </NocturneInlay/MetalRough.outputs:g>
        float inputs:metallic.connect = </NocturneInlay/MetalRough.outputs:b>
        color3f inputs:emissiveColor.connect = </NocturneInlay/Emission.outputs:rgb>
        token outputs:surface
    }
'''
    path.write_text(layer + "\n".join(shaders) + "\n}\n", encoding="utf-8")
