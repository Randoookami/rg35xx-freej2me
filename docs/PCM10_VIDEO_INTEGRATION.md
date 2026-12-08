# PCM10.2: paired RGB565LE host integration (experimental)

The new core supplies an extra command-line argument PCM10-RGB565LE-1;
new Java refuses legacy native arguments before logging or creating runtime
state. The native parent expects exact +PCM10:RGB565LE:1 LF startup bytes and
rejects a legacy +READY or any unexpected bytes. No automatic fallback.
Only matched pairs may be deployed. Host-only build, Linux target.

The native reader uses poll and an absolute monotonic deadline (30 s startup,
5 s frame marker/header/payload combined), exact byte counts and bounded
chunk size. These are failure guards, not real-time scheduling deadlines.
Input writes and other legacy paths are still synchronous. Native geometry is
limited to 854 per axis and 409920 pixels, including rotated landscape.
Frontend maxima now report 854 x 854 to cover both orientations; actual memory
impact on RG35XX is unmeasured. No new frame allocations in the loop.

Java converts to RGB565LE on repaint and writes the full payload under the
existing frontbuffer monitor. Encoding-restart path uses the same payload
length and valid dimensions. Native decoder preserves rotations and converts
pointer colors using the accepted RGB565 formula, with pixel and coordinate
bounds. No second full color conversion. Retain PCM transport/mixer, audio
callback thread, request/ACK, intentional pause and input logic; do not ACK a
new Java process for a frame that caused reset. Invalid/truncated frame
requests frontend shutdown and closes the owned child and PCM session.

Unit tests cover exact reads, split records, EOF, timeout, legacy greeting,
shape bounds, bit-exact pixels. Integrated host smoke is the existing
synthetic mixed MIDI/WAV and RGB565 stripe test. It does not qualify runtime
resolution switches, pointer edges, encoding restart or sustained
performance yet. No physical build or changes to TF2.

Future steps: compare full source delta against historical native/Java
overlays, add actual mismatched pair integration, rotation/resize/restart
and pointer tests, measure end-to-end costs versus accepted implementation.
Do not promote or build ARM for the user until integration gates pass.
