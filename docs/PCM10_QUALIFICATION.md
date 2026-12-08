# PCM10.3: source isolation and paired compatibility

Host gate, no physical device changes. Reconstruct native reference at
e4b760bc216d8beb5c7acd0c618233ece9094a0f and Java reference at
2b2f307336eb08ef3006e8dd06d782852439cc3d, using pinned upstream 52b25f7
and the historical integration/lifecycle scripts. Compare all files under
src/libretro against the native reference, and all other src files and
build.xml against Java reference. Require exactly the known video delta
(4 native files + 1 Java file added; 2 native files + Libretro.java changed).
Deliberate native transport and Java mixer mutations must fail the gate.
This verifies source isolation, not binary identity or runtime timing.

Build actual host reference core/JAR and candidate core/JAR. Test both
mismatched pairs independently with real child launch and frontend callbacks.
Expect retro_load_game=false, no video/audio callbacks, bounded test exit,
and the applicable incompatibility diagnostic. Do not test with user ROMs;
dummy game path is never supposed to reach Java. Then run real matched
synthetic mixed audio/video smoke again. No change to integration code.

Still open: runtime geometry and rotation/pointer verification, reset/encoding
restart, frontend memory usage, performance measurement and ARM ABI. Do not
infer that source isolation implies no scheduling impact on audio. Do not
promote from host tests alone.
