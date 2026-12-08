# PCM04 — scope freeze and qualification

Decision: freeze new codec implementation after current stereo IMA/G.711 checkpoint. The purpose is a viable RG35XX audio backend with frontend volume, not complete codec coverage. Keep verified dmix as independent fallback. No main merge, TF1/TF2 changes or hardware installation without explicit approval.

## Gates in order

1. Complete existing CI. At f9be411, 9/11 runs passed. Both IMA/G711 jobs passed native mono/stereo and G711 vectors, actual MIDI+PCM WAV, then failed compiling the C fixture due to misleading indentation. Fix the fixture only; keep -Werror and unchanged assertions. G711 is decoder-only evidence, not actual MMAPI acceptance.
2. Inventory actual user-owned JAR resources locally, read-only, no extraction or upload of game assets. Classify signatures, not just extensions; report archive and codec counts, unknown/custom resources, bounds and uncertainty. Static presence is not proof of runtime use. Do not infer absence from obfuscated resources. No per-game patches. MP3 integration prioritized only if inventory or practical tests justify; defer Yamaha, float WAV, SMAF/MLD and rare formats.
3. Host lifecycle/resource gates on the same current integrated build. Differential comparison against RGB565/exit baseline and synthetic PCM. Verify reset, unload/reload, failed load, repeated launch, child termination, descriptor counts, stable memory, audio callback timing and PCM drop/silence counts; avoid changing upstream behavior before observing failures. Measure RSS of Java child and native process, not just arrays. Start with 10 repeated sessions and a paced 60-second run; report measurements, don't extrapolate desktop CPU to ARM. Proposed incremental memory budget <=10 MiB relative to matched baseline, excluding pre-existing runtime; revise only from evidence.
4. Actual desktop RetroArch with mixed J2ME fixture, verify startup gain/mute and live changes if frontend control is available. Existing PCM01 proves only standalone probe.
5. ARM build and Zulu 8 runtime qualification (ABI, dependencies, Gervill openStream, memory and timing); no device writes before approval. Use fresh isolated TF2 namespace and ADB read-only inspection first. Small hardware matrix: Bounce, Diamond Rush, Sims Bowling, existing dmix regression; verify physical volume, performance, audio, exits, saves isolated. Stop and reassess after two bounded unsuccessful iterations.
6. Add formats only for demonstrated compatibility gaps; do not claim full compatibility. No speculative codec work.

Actual core lifecycle and resource measurements remain open at this checkpoint. CI fixture fix is not acceptance. Existing media format caps and Gervill voice count are provisional.
