# Audition floor study

## Visual references

The two source images are 1024 × 768 gameplay screenshots published on the Audition Online Steam store page. The listing credits **T3 Entertainment** as developer and **Redbana Corporation** as publisher. “Ballroom” describes the circular floor, twin staircases and Dance King / Dance Queen set visible in these frames. The Steam build and the Vietnamese VTC client are separate sources. [Publisher listing](https://store.steampowered.com/app/349720/Audition_Online/) · [Store reference metadata](https://store.steampowered.com/api/appdetails?appids=349720&l=english)

| Camera | Store screenshot ID | SHA-256 of the downloaded JPEG |
| --- | --- | --- |
| Wide | 11 | `c93bea59150c02cf46a38f20d14afad5358e7e0edfe5d386f8f8c7551edda7ca` |
| Close | 8 | `372f18e2c078df5ba9e646aa61d89a0d0a36ec810655287894c17145d53ab726` |

The recipe records the CDN URLs, camera geometry and occlusion masks. The atlas aligns the visible portions of the two frames in texture space. Screen lighting and resolution limit the recovered ornament. Its alpha channel identifies missing observations. The 9 m disk diameter and the new material properties are artistic choices. [Recipe](../recipes/audition-ballroom.json)

## Vietnamese PC client

The official VTC download page supplied the manual full client and the 6.29 update. Both were downloaded for this study. The full ZIP passed a CRC read of all ten entries. It contains one Inno Setup executable and nine data slices. The publisher’s Windows binaries were inspected as data. [VTC download page](https://au.vtc.vn/taigame)

| Download | Bytes | SHA-256 calculated locally |
| --- | ---: | --- |
| [VTC full client 6.26](https://cdn-aupc.vtcgame.vn/Full/NEW_AUDITION_FULL_6.26.zip) | 13,036,526,813 | `fe00d9792943436333a54ce8a5b41af12de011a01d8f09351261bbcf67899724` |
| [VTC manual update 6.29](https://cdn-aupc.vtcgame.vn/Manual/New_Audition_Version_6.29.exe) | 58,691,698 | `a3adfddb5c75d46c4c5ed0016f3a63f1559aac7c0346b08c186d2cc9d43ca07e` |

The full installer lists **428 ACV archives** and **61 loose DDS files**. Loose DDS names include blur, button, chat, IME, popup and user-interface assets. The setup inventory did not identify a loose ballroom floor texture. The extracted 6.26 `Audition.exe` has SHA-256 `1dd9bec85fe2c799c802e984a520b1bff961bd08b60b7ab5804aab214e1b43a7`. REA identified a 32-bit x86 PE importing `D3DXQuaternionSlerp` from `d3dx9_43.dll`. This establishes a DirectX utility dependency. An actual graphics capture is needed to establish the stage’s drawing pipeline.

For a read-only comparison, the published AyoDance texture reader was tried on local VTC archive copies. Its index decompression failed on nine samples from 6.26 with archive numbers 001, 002, 003, 008, 012, 020, 026, 039 and 050. It reported the 6.29 update archive `438.acv` as an unsupported variant. The floor's original material binding remains unidentified. [Reader revision](https://github.com/yudopr11/ayodance-texture-tools/tree/2378d9bb300bb68e27b3a4871af4e509e27dbbf8) · [Installer reader](https://constexpr.org/innoextract/)

## Verification

The build checks every pixel outside the computed floor mask and inside the manually marked occlusion polygons. Coverage is reported in texels of the reconstructed disk. For artistic review, inspect the projective registration, the edges of each silhouette and the foot markers in both cameras.

The external checks use the Khronos glTF Validator, Blender’s glTF importer, OpenUSD validation, REA’s static asset reader and a browser running the embedded before/after viewer with networking disabled. See the [verification receipt](../evidence/validation.json) for the measured results. The Windows client, game input latency and RTX Remix runtime integration have not been playtested. [Khronos glTF Validator](https://github.com/KhronosGroup/glTF-Validator) · [REA](https://github.com/morluto/rea) · [RTX Remix documentation](https://docs.omniverse.nvidia.com/kit/docs/rtx_remix/latest/)
