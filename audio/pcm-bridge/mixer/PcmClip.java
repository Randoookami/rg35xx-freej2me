package org.recompile.freej2me.pcm;

import javax.sound.sampled.*;
import java.io.*;
import java.util.concurrent.CopyOnWriteArrayList;

/** Experimental software Clip; subset needed by FreeJ2ME WAVPlayer.
 * State is guarded by the mixer monitor; no listener is called in pull().
 */
public final class PcmClip implements Clip {
    private static final AudioFormat FORMAT=new AudioFormat(44100,16,2,true,false);
    private final PcmMixer mixer;
    private final CopyOnWriteArrayList<LineListener> listeners=new CopyOnWriteArrayList<>();
    private short[] data;
    private int pos, end, first, loops, scale=32768;
    private boolean playing, ended;
    private final FloatControl gain=new FloatControl(FloatControl.Type.MASTER_GAIN,-80f,0f,.1f,0,0f,"dB"){
        @Override public void setValue(float value){
            synchronized(mixer){super.setValue(value);scale=value<=-80f?0:(int)Math.round(32768*Math.pow(10,value/20.0));}
        }
    };
    private final PcmMixer.Source source=new PcmMixer.Source(){
        public int pull(short[] out){
            // Mixer monitor is already held.
            if(data==null||!playing)return 0;
            int n=0;
            while(n<PcmMixer.FRAMES && playing){
                int boundary=loops!=0?end+1:data.length/2;
                if(pos>=boundary){
                    if(loops!=0){if(loops>0)loops--;pos=first;continue;}
                    playing=false;ended=true;break;
                }
                int count=Math.min(PcmMixer.FRAMES-n,boundary-pos);
                for(int j=0;j<count*2;j++)out[2*n+j]=(short)(data[2*pos+j]*scale/32768);
                n+=count;pos+=count;
            }
            if(loops==0 && pos>=data.length/2){playing=false;ended=true;}
            if(!playing)mixer.deactivateOwned(this);
            return n;
        }
        public void afterRender(){dispatchEnd();}
        public void close(){data=null;playing=false;ended=false;pos=0;loops=0;}
    };
    public PcmClip(PcmMixer mixer){if(mixer==null)throw new NullPointerException("mixer");this.mixer=mixer;}
    private void requireOpen(){if(data==null)throw new IllegalStateException("clip not open");}
    private void fire(LineEvent.Type type,long frame){
        LineEvent event=new LineEvent(this,type,frame);
        for(LineListener listener:listeners)try{listener.update(event);}catch(RuntimeException ex){
            System.err.println("PCM03 clip listener: "+ex.getClass().getSimpleName());
        }
    }
    private void dispatchEnd(){
        int frame;
        synchronized(mixer){if(!ended||playing||data==null)return;ended=false;frame=pos;}
        fire(LineEvent.Type.STOP,frame);
    }
    @Override public void open(AudioInputStream stream)throws LineUnavailableException,IOException{
        synchronized(mixer){if(data!=null)throw new IllegalStateException("already open");}
        short[] pcm=PcmNormalize.read(stream,PcmMixer.MAX_CLIP_BYTES-mixer.clipBytes());
        synchronized(mixer){
            if(data!=null)throw new IllegalStateException("already open");
            try{mixer.attachOwned(source,pcm.length*2);}
            catch(IllegalArgumentException|IllegalStateException ex){throw new LineUnavailableException(ex.getMessage());}
            data=pcm;pos=first=0;end=pcm.length/2-1;loops=0;playing=ended=false;
        }
        fire(LineEvent.Type.OPEN,0);
    }
    @Override public void open(AudioFormat f,byte[] bytes,int offset,int length)throws LineUnavailableException{
        if(f.getFrameSize()<=0 || length<0 || length%f.getFrameSize()!=0)throw new IllegalArgumentException("frame alignment");
        try(AudioInputStream s=new AudioInputStream(new ByteArrayInputStream(bytes,offset,length),f,length/f.getFrameSize())){
            open(s);
        }catch(IOException ex){throw new IllegalArgumentException(ex);}
    }
    @Override public void open()throws LineUnavailableException{throw new LineUnavailableException("PCM data required");}
    @Override public void start(){begin(0);}
    @Override public void loop(int count){if(count< -1)throw new IllegalArgumentException("loops");begin(count);}
    private void begin(int count){
        int frame;
        synchronized(mixer){
            requireOpen();if(playing)return;
            if(pos<data.length/2)mixer.activateOwned(source);
            loops=count;ended=false;playing=pos<data.length/2;frame=pos;
        }
        if(isRunning())fire(LineEvent.Type.START,frame);
    }
    @Override public void stop(){
        int frame;
        synchronized(mixer){if(data==null||!playing){ended=false;return;}playing=false;ended=false;frame=pos;mixer.deactivateOwned(source);}
        fire(LineEvent.Type.STOP,frame);
    }
    @Override public void close(){
        int frame;boolean running;
        synchronized(mixer){if(data==null)return;frame=pos;running=playing;mixer.detachOwned(source);}
        if(running)fire(LineEvent.Type.STOP,frame);
        fire(LineEvent.Type.CLOSE,frame);
    }
    @Override public void setLoopPoints(int start,int finish){
        synchronized(mixer){requireOpen();if(finish==-1)finish=data.length/2-1;
            if(start<0||finish<start||finish>=data.length/2)throw new IllegalArgumentException("loop points");
            first=start;end=finish;}
    }
    @Override public void setFramePosition(int frame){
        synchronized(mixer){requireOpen();if(frame<0||frame>data.length/2)throw new IllegalArgumentException("position");pos=frame;ended=false;}
    }
    @Override public void setMicrosecondPosition(long us){
        synchronized(mixer){requireOpen();long duration=(long)(data.length/2)*1000000/44100;
            if(us<0||us>duration)throw new IllegalArgumentException("position");
            setFramePosition(us==duration?data.length/2:(int)(us*44100/1000000));}
    }
    @Override public int getFrameLength(){synchronized(mixer){return data==null?0:data.length/2;}}
    @Override public long getMicrosecondLength(){return (long)getFrameLength()*1000000/44100;}
    @Override public int getFramePosition(){synchronized(mixer){return pos;}}
    @Override public long getLongFramePosition(){return getFramePosition();}
    @Override public long getMicrosecondPosition(){return getLongFramePosition()*1000000/44100;}
    @Override public boolean isRunning(){synchronized(mixer){return playing;}}
    @Override public boolean isActive(){return isRunning();}
    @Override public boolean isOpen(){synchronized(mixer){return data!=null;}}
    @Override public AudioFormat getFormat(){return FORMAT;}
    @Override public int getBufferSize(){return getFrameLength()*4;}
    @Override public int available(){return 0;}
    @Override public float getLevel(){return AudioSystem.NOT_SPECIFIED;}
    @Override public void drain(){} // No hardware queue, nonblocking.
    @Override public void flush(){}
    @Override public Line.Info getLineInfo(){return new DataLine.Info(Clip.class,FORMAT);}
    @Override public Control[] getControls(){return new Control[]{gain};}
    @Override public boolean isControlSupported(Control.Type type){return FloatControl.Type.MASTER_GAIN.equals(type);}
    @Override public Control getControl(Control.Type type){if(!isControlSupported(type))throw new IllegalArgumentException("control");return gain;}
    @Override public void addLineListener(LineListener l){if(l!=null)listeners.addIfAbsent(l);}
    @Override public void removeLineListener(LineListener l){listeners.remove(l);}
}
