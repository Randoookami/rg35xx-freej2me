#!/usr/bin/env python3
"""Stage PCM06 hardware candidate in a NEW host-only folder; never write a card."""
import hashlib
import importlib.util
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
BASE="/mnt/SDCARD/J2ME/pcm06-hardware-01"
REL="J2ME/pcm06-hardware-01"
BIN="system/freej2me_plus_runtime/linux-arm/bin"
CORE="freej2me_plus_libretro.so"
JAR="freej2me_plus-lr.jar"
PINS={CORE:"26bf63483394bc89ddc380cf2f9101a52e856f69d43e267e162ad403f36a37b1",
      }
WRAPPER="""#!/bin/sh
BASE=/mnt/SDCARD/J2ME/pcm06-hardware-01
JRE=/mnt/SDCARD/J2ME/runtime/java8/jre
GLIBC=/mnt/SDCARD/J2ME/runtime/glibc/lib/arm-linux-gnueabihf
export LD_LIBRARY_PATH="$JRE/lib/aarch32/client:$JRE/lib/aarch32:$JRE/lib/aarch32/jli:$GLIBC"
export FREEJ2ME_PCM03_MODE=mixed
unset ALSA_CONFIG_PATH ALSA_CONFIG_DIR
[ -n "$FREEJ2ME_PCM02_PORT" ] && [ -n "$FREEJ2ME_PCM02_TOKEN" ] || exit 4
[ "$1" = "-jar" ] && [ "$#" -ge 3 ] || exit 2
shift
ENC="$1"; shift
JAR="$1"; shift
exec "$JRE/bin/java" -Xms16m -Xmx96m -Djava.awt.headless=true -Dsun.java2d.fontpath="$JRE/lib/fonts" -Duser.home="$BASE/home" "$ENC" -jar "$JAR" "$@" 2>>"$BASE/logs/java-stderr.log"
"""
def require(ok,msg):
    if not ok: raise RuntimeError(msg)
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,s):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("x",encoding="ascii",newline="\n") as f:f.write(s)
def main(art,out):
    require(not out.exists() and out.is_relative_to(Path.home().resolve()),"new host HOME staging path required")
    require((art/"PCM06_SOURCE").read_text("ascii").strip()=="2b2f307336eb08ef3006e8dd06d782852439cc3d","missing accepted-source marker")
    subprocess.run(["sha256sum","-c","SHA256SUMS"],cwd=art,check=True)
    for name,h in PINS.items():require((art/name).is_file() and sha(art/name)==h,"artifact pin mismatch "+name)
    # Match the freshly built JAR against the local build manifest.
    rows=(art/"SHA256SUMS").read_text("ascii").splitlines()
    require(len(rows)==3 and sum(row==sha(art/JAR)+"  "+JAR for row in rows)==1,"JAR not in build manifest")
    spec=importlib.util.spec_from_file_location("universal",ROOT/"scripts/stage-universal-launcher.py")
    g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
    games=g.read_profiles()
    require({x["id"] for x in games}=={"bounce","diamond-rush"},"unexpected profile set")
    out.mkdir()
    base=out/REL
    for d in (BIN,"core","logs","home","saves","states","options","launcher-config","config/FreeJ2ME-Plus"):
        (base/d).mkdir(parents=True,exist_ok=True)
    shutil.copyfile(art/CORE,base/"core"/CORE)
    shutil.copyfile(art/JAR,base/BIN/JAR)
    write(base/BIN/"java",WRAPPER)
    dispatch=g.DISPATCHER.replace("/J2ME/universal-v1","/J2ME/pcm06-hardware-01").replace(
        'CORE="$CARD/J2ME/core/freej2me_plus_exit_test_libretro.so"','CORE="$BASE/core/freej2me_plus_libretro.so"').replace(
        'JAVA_BIN="$CARD/J2ME/test-system/freej2me_plus_runtime/linux-arm/bin"','JAVA_BIN="$BASE/system/freej2me_plus_runtime/linux-arm/bin"').replace(
        'LOGDIR="$CARD/J2ME/logs"','LOGDIR="$BASE/logs"')
    # Keep GarlicOS's proven frontend HOME/driver configuration, disable config saves.
    write(base/"dispatch.sh",dispatch)
    for game in games:
        game=dict(game,sound="on")
        ident=game["id"]
        opt,cfg=g.make_config(game)
        opt+='freej2me_numsynths = "1"\nfreej2me_midifont = "off"\nfreej2me_fps = "60"\n'
        cfg=cfg.replace("/J2ME/test-system","/J2ME/pcm06-hardware-01/system").replace(
            "/J2ME/test-saves","/J2ME/pcm06-hardware-01/saves").replace(
            'savestate_directory = "'+BASE+'/saves"','savestate_directory = "'+BASE+'/states"').replace(
            "/J2ME/universal-v1","/J2ME/pcm06-hardware-01")
        cfg+='audio_enable = "true"\naudio_mute_enable = "false"\naudio_volume = "-12.0"\naudio_sync = "true"\naudio_out_rate = "44100"\nauto_overrides_enable = "false"\nauto_remaps_enable = "false"\nsavestate_auto_save = "false"\nsavestate_auto_load = "false"\n'
        write(base/"options"/(ident+".opt"),opt)
        write(base/"config/FreeJ2ME-Plus"/(Path(game["rom_file"]).stem+".opt"),opt)
        write(base/"launcher-config"/(ident+".cfg"),cfg)
        write(out/"Roms/PORTS"/("J2ME_PCM06_"+ident.replace("-","_")+".sh"),
              "#!/bin/sh\nexec /bin/sh "+shlex.quote(BASE+"/dispatch.sh")+" "+shlex.quote(ident)+" "+shlex.quote(g.ROMS+"/"+game["rom_file"])+"\n")
    for p in sorted(out.rglob("*")):
        if p.is_file() and (p.suffix==".sh" or p.name=="java"):
            subprocess.run(["sh","-n",str(p)],check=True)
            p.chmod(0o755)
    files=[p for p in sorted(out.rglob("*")) if p.is_file()]
    write(out/"SHA256SUMS","".join(sha(p)+"  "+p.relative_to(out).as_posix()+"\n" for p in files))
    print("PCM06_STAGE_OK",out,len(files),"files")
if __name__=="__main__":
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
