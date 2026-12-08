# PCM10.6 isolated device pair

Local build 5bd1faa, user log PCM10_LOCAL_BUILD=PASS. Exact pair SHA256
pins in pcm10-device.py. Native ARM EABI5/soft-float, libc.so.0 only,
26 exports; Java 1389 classes, 2 changed + 1 encoder added, no changed
classes outside Libretro, PCM06 regression PASS.

Reuse the physically validated PCM08 staging/installer in an independent
module instance. New namespace J2ME/pcm10-video-v1, three games:
Bounce, Bounce Tales, Sims Bowling. 16 payload files, no ROM copies.
Live profile bytes copied with accepted resolution/audio conditions;
other baseline inputs verified against original PCM07 stage. New isolated
home/saves/states/logs. Both backend binaries verified before publishing
three new shortcuts; independent full readback. Dry-run default, explicit
--install required. Existing directories or files abort; no resume or
automatic rollback in this wrapper. Run console idle. No migration of RMS.

Test against current PCM Universal using similar game sections and volume,
check startup, graphics, performance, sound/dropouts and normal exit.
New saves may differ; comparison subjective until measured. Collect launcher
and Java stderr logs, verify handshake marker and absence of protocol errors.
Do not promote if meaningful regressions. No claim ARM performance yet.
