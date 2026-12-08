# PCM10.5: paired ARM build

Host qualification db19e2d: both runtime CI runs passed, average per-run median
retro_run time 360x360 607.25 -> 472.25 us (22.2% lower), 128x128 176 ->
166.5 us. Synthetic x86 timing, not device FPS or sound proof.

Build on WSL with previously used local Miyoo GCC and Temurin Java8 Docker
images, using pinned upstream and accepted artifact SHA256 checks. Reconstruct
both historical sources and enforce exact video-only delta before building.
Reuse the PCM08 C-link driver fix. No docker image pull; native container
offline, Java container may install Ant using network. Run PCM06 Java audio
regression and reject missing wire argument. Static gates enforce ELF32 LE ARM
EABI5 soft-float, libc.so.0 only, no TEXTREL, identical exports, Java8 class
versions, exactly one added encoder class and no changed classes outside
Libretro. Fail closed if compiler differences produce other bytecode deltas.
Write matched pair, source marker and SHA256SUMS only in new Linux HOME output.
The script never touches ADB or TF2. Host preflight checks equivalent
source/link/class gates on x86, not ARM ABI. Real ARM build remains local.

Deployment is separate, both components must be installed together in an
isolated namespace. Device tests still need memory and actual audio/video
behavior; explicit reset passed, encoding-triggered restart not qualified.
No changes to runtime overlay or stable files in this commit.
