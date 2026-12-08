# PCM10.1 — video transport audit and host prototype

Stable checkpoint: physical PORTS archive 20/20; eight accepted library
entries, 953 files per independent TF2 backup, identical SHA256 manifests,
accepted PCM06 core and Java pins, 21 RMS directories. No private assets
in repository. Backup restore not tested. Keep stable runtime untouched.

## Observations from pinned upstream 52b25f7 and accepted overlay

- Libretro.java case 15 converts int[] LCD pixels to RGB24 only when
  hasRepainted, but sends the entire RGB24 payload on every request. The
  write/flush occurs while holding the frontbuffer monitor. There is also a
  separate frame write in the case 10 encoding-restart path.
- Native retro_run calls PCM at entry, requests a frame, handles input and
  reads marker/header/payload through blocking pipe calls. Payload chunks
  are first copied to frameBuffer, then converted/rotated to XRGB8888 frame.
  The accepted RG35XX patch converts the full frame again to RGB565 for Video.
- The native header read is not an exact-read loop; short header or payload
  is not robustly handled, payload reads are not capped to remaining bytes.
  Pointer bounds compare a pixel index with sizeof(frame) in bytes.
  These are code-review findings, not proven causes of physical glitches.
- Startup currently accepts any first byte as readiness (Java prints +READY).
  A new wire format must not rely on accidentally matching JAR/core versions.
  Explicit protocol negotiation/version gate and bounded complete reads are
  mandatory before integrating. Preserve 0xFD exit, restart/encoding, rotation,
  geometry, vibration, pointer, options, input, ACK/auto-pause and fast-forward.
- 360x360 RGB24 = 388800 B/frame, RGB565 = 259200 B/frame;
  23.328 vs 15.552 MB/s at nominal 60 Hz, 33.33% smaller payload.
  Java now must pack RGB565 on repaint; shifting work to Java may offset gains.
  No measured ARM performance improvement. PCM08 inter-call gaps do not
  establish the share attributable to pipe read, Java lock or frontend.

## Prototype (not connected to emulator)

RGB565LE Java encoder, native-endian C decoder with LE memcpy fast path for
unrotated frames, four rotations, exact byte count and capacity checks.
Test compares Java-produced bytes + C output against upstream RGB24 traversal
and accepted RGB565 formula on deterministic patterned images, including
asymmetric and maximum-size portrait/landscape fixtures. Tests portable
decoder path separately. No JNI, no native or Java production overlay edits.

Next integration should preserve blocking request/ACK semantics first, use
explicit version agreement, reject mismatched pair, exact bounded reads and
validate geometry before any output. Exercise real video pattern, runtime
resolution changes, rotations, pointer edges, restart and MMAPI smoke;
compare end-to-end timing on host with identical synthetic workload, but
do not extrapolate x86 timing to ARM. Only then build and test isolated
hardware pair. If no useful end-to-end improvement, assess lock scope and
bounded nonblocking frame reception rather than blindly increasing buffers.
No async callbacks from arbitrary threads; frontend callbacks stay on
retro_run thread. No GC or pause threshold changes.
