package org.recompile.freej2me.pcm;

import java.io.IOException;
import java.util.Arrays;

/** Pull mixer, one render worker; all inputs normalized to 44100 Hz S16 stereo. */
public final class PcmMixer implements AutoCloseable {
    public static final int FRAMES = 735, SAMPLES = FRAMES * 2, BYTES = SAMPLES * 2;
    public static final int MAX_SOURCES = 8, MAX_CLIP_BYTES = 4 * 1024 * 1024;
    public interface Source extends AutoCloseable {
        /** Fill up to FRAMES; return number of frames, zero for silence. */
        int pull(short[] dst) throws IOException;
        void close() throws IOException;
        default void afterRender() {}
    }
    private final Source[] sources = new Source[MAX_SOURCES];
    private final int[] ownedBytes = new int[MAX_SOURCES];
    private final int[] gains = new int[MAX_SOURCES];
    // Decoded software clips are registered independently of the eight live inputs.
    public static final int MAX_LOADED_CLIPS = 64;
    private final Source[] loaded = new Source[MAX_LOADED_CLIPS];
    private final int[] loadedBytes = new int[MAX_LOADED_CLIPS];
    private final short[] scratch = new short[SAMPLES];
    private final int[] sum = new int[SAMPLES];
    private int clipBytes;
    private boolean closed, paused;
    private long rendered, clipped, failures;

    private void requireOpen() {
        if (closed) throw new IllegalStateException("mixer closed");
    }
    private int freeSlot() {
        requireOpen();
        for (int i = 0; i < sources.length; i++) if (sources[i] == null) return i;
        throw new IllegalStateException("source limit");
    }
    private static int gain(int percent) {
        if (percent < 0 || percent > 100) throw new IllegalArgumentException("gain");
        return percent;
    }
    private Source source(int slot) {
        requireOpen();
        if (slot < 0 || slot >= sources.length || sources[slot] == null)
            throw new IllegalArgumentException("inactive slot");
        return sources[slot];
    }
    public synchronized int add(Source source, int percent) {
        if (source == null || source instanceof Clip) throw new IllegalArgumentException("source");
        int g = gain(percent), slot = freeSlot();
        if(loadedIndex(source)>=0)throw new IllegalArgumentException("registered clip");
        for (Source existing : sources) if (existing == source) throw new IllegalArgumentException("duplicate source");
        sources[slot] = source; gains[slot] = g; return slot;
    }
    /** Own a bounded copy of already-normalized PCM; repeats=-1 means infinite. */
    public synchronized int addClip(short[] stereo, int repeats, int percent) {
        int g = gain(percent), slot = freeSlot();
        if (stereo == null || stereo.length == 0 || stereo.length % 2 != 0 || repeats < -1
                || stereo.length > (MAX_CLIP_BYTES - clipBytes) / 2)
            throw new IllegalArgumentException("clip format or budget");
        Clip clip = new Clip(stereo.clone(), repeats);
        ownedBytes[slot] = stereo.length * 2;
        clipBytes += ownedBytes[slot];
        sources[slot] = clip; gains[slot] = g;
        return slot;
    }
    private int loadedIndex(Source s) {
        for (int i=0;i<loaded.length;i++) if(loaded[i]==s) return i;
        return -1;
    }
    /** Reserve decoded payload, not an active mixer input. */
    synchronized void attachOwned(Source s, int bytes) {
        requireOpen();
        if (s==null || loadedIndex(s)>=0) throw new IllegalArgumentException("duplicate clip");
        if (bytes<=0 || bytes>MAX_CLIP_BYTES-clipBytes) throw new IllegalArgumentException("clip budget");
        for (Source active:sources) if(active==s) throw new IllegalArgumentException("duplicate source");
        for(int i=0;i<loaded.length;i++) if(loaded[i]==null) {
            loaded[i]=s; loadedBytes[i]=bytes; clipBytes+=bytes; return;
        }
        throw new IllegalStateException("loaded clip limit");
    }
    synchronized void activateOwned(Source s) {
        requireOpen();
        if(s==null||loadedIndex(s)<0)throw new IllegalStateException("clip not registered");
        for(Source active:sources)if(active==s)return;
        int slot=freeSlot(); sources[slot]=s; gains[slot]=100;
    }
    synchronized void deactivateOwned(Source s) {
        for(int i=0;i<sources.length;i++)if(sources[i]==s){
            // Leave gain intact for the final samples of the current render call.
            sources[i]=null; return;
        }
    }
    synchronized void detachOwned(Source s) {
        if(s==null)return;
        int i=loadedIndex(s);
        if(i<0)return;
        deactivateOwned(s);
        loaded[i]=null;clipBytes-=loadedBytes[i];loadedBytes[i]=0;
        try{s.close();}catch(IOException|RuntimeException ex){failures++;}
    }
    /** Natural end callbacks must survive removal from the active input slots. */
    public void dispatchEvents() {
        for(int i=0;i<sources.length;i++){
            Source s;
            synchronized(this){s=sources[i];if(s!=null&&loadedIndex(s)>=0)s=null;}
            if(s!=null)s.afterRender();
        }
        for(int i=0;i<loaded.length;i++){
            Source s;
            synchronized(this){s=loaded[i];}
            if(s!=null)s.afterRender();
        }
    }
    public synchronized void setGain(int slot, int percent) { source(slot); gains[slot] = gain(percent); }
    public synchronized void pause(boolean value) { requireOpen(); paused = value; }
    public synchronized void startClip(int slot) { clip(slot).playing = true; }
    public synchronized void stopClip(int slot) { clip(slot).playing = false; }
    public synchronized void seekClip(int slot, int frame) {
        Clip c = clip(slot);
        if (frame < 0 || frame > c.data.length / 2) throw new IllegalArgumentException("frame");
        c.pos = frame * 2; c.remaining = c.repeats;
    }
    public synchronized int clipPosition(int slot) { return clip(slot).pos / 2; }
    public synchronized boolean clipPlaying(int slot) { return clip(slot).playing; }
    private Clip clip(int slot) {
        Source s = source(slot);
        if (!(s instanceof Clip)) throw new IllegalArgumentException("not clip");
        return (Clip)s;
    }
    private void release(int slot) {
        Source s = sources[slot];
        if(s!=null&&loadedIndex(s)>=0){detachOwned(s);return;}
        sources[slot] = null;
        clipBytes -= ownedBytes[slot];
        ownedBytes[slot] = 0;
        try { s.close(); } catch (IOException | RuntimeException ex) { failures++; }
    }
    public synchronized void remove(int slot) { source(slot); release(slot); }
    public synchronized int clipBytes() { return clipBytes; }
    public synchronized long clippedSamples() { return clipped; }
    public synchronized long failures() { return failures; }
    public synchronized long renderedBlocks() { return rendered; }

    /** Fixed output length; saturate once after summing; no per-block mixer allocation. */
    public synchronized void render(byte[] dst) {
        requireOpen();
        if (dst == null || dst.length != BYTES) throw new IllegalArgumentException("output block");
        Arrays.fill(sum, 0);
        if (!paused) for (int i = 0; i < sources.length; i++) {
            Source s = sources[i];
            if (s == null) continue;
            int count;
            try {
                count = s.pull(scratch);
                if (count < 0 || count > FRAMES) throw new IOException("invalid source count");
            } catch (IOException | RuntimeException ex) {
                failures++; release(i); continue;
            }
            for (int j = 0; j < count * 2; j++) sum[j] += scratch[j] * gains[i] / 100;
        }
        for (int i = 0; i < SAMPLES; i++) {
            int v = sum[i];
            if (v > 32767) { v = 32767; clipped++; }
            else if (v < -32768) { v = -32768; clipped++; }
            dst[2*i] = (byte)v; dst[2*i+1] = (byte)(v >> 8);
        }
        rendered++;
    }
    @Override public synchronized void close() {
        if (closed) return;
        for (int i = 0; i < sources.length; i++) if (sources[i] != null) release(i);
        for (Source s:loaded)if(s!=null)detachOwned(s);
        closed = true;
    }
    private static final class Clip implements Source {
        final short[] data;
        final int repeats;
        int pos, remaining;
        boolean playing;
        Clip(short[] pcm, int loops) { data = pcm; repeats = remaining = loops; }
        public int pull(short[] dst) {
            int n = 0;
            while (playing && n < SAMPLES) {
                if (pos == data.length) {
                    if (remaining == 0) { playing = false; break; }
                    if (remaining > 0) remaining--;
                    pos = 0;
                }
                int len = Math.min(SAMPLES - n, data.length - pos);
                System.arraycopy(data, pos, dst, n, len);
                pos += len; n += len;
            }
            if (pos == data.length && remaining == 0) playing = false;
            return n / 2;
        }
        public void close() { playing = false; }
    }
}
