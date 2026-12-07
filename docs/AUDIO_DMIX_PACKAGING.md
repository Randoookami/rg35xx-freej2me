# Host-only dmix packaging (draft)

Requires Python 3.9+ and dpkg-deb on Linux/WSL. No target-side package manager, source rebuild or TF1 changes. The exact previously authenticated Debian Bullseye libasound2 ARMHF and libasound2-data packages are user-provided; archive hashes are pinned in the script. The old diagnostic ALSA directory is no longer needed by this package. The historical package versions are experimental, not a current security recommendation. Existing Java/glibc are inventoried, not independently authenticated; the known core/JAR hashes are mandatory. No binaries are published in GitHub.

Stage on the Linux filesystem; the TF2 argument is a read-only source during staging. Replace the paths with actual mounted TF2 and local authenticated .deb archives:

    python3 -m unittest discover -s tests -v
    python3 scripts/package-audio-dmix.py stage "$HOME/dmix-stage-v1" --tf2 /mnt/f --libasound /path/libasound2_armhf.deb --alsa-data /path/libasound2-data_all.deb --only Bounce.jar --only "Diamond Rush.jar"
    python3 scripts/package-audio-dmix.py install "$HOME/dmix-stage-v1" --tf2 /mnt/f

Omit --only to generate shortcuts for all supported JAR filenames; known resolutions and declarative overrides are preserved. Unrecognized games use 240x320. Existing silent profiles are not changed. The new namespace is J2ME/audio-dmix-v1 and PORTS entries start with J2ME_AUDIO_. The new system, saves, states, options, config and logs are separate. Direct audio still bypasses RetroArch gain and mute. Do not run old and new launchers concurrently.

Only after reviewing the dry-run and the tests, add --apply to the install command. It refuses any existing audio namespace or shortcut; no overwrite/migration mode. It rechecks dependencies and stage hashes, writes shortcuts last using exclusive creation, verifies postwrite hashes and rolls back new files on ordinary exceptions. Use only an offline TF2 card, not a concurrently accessed filesystem. A power loss can leave a partial namespace; do not rerun blindly. The host-only manifest records every installed file/hash. Recovery is manual, with backup of any new saves/logs before removing only the partial new namespace and listed shortcuts. Never delete stable saves. A successful install can be abandoned without deletion simply by launching the existing silent entries. TF1 firmware can still perform its own writes; scripts do not target TF1.

Acceptance remains pending: actual verified Debian archive extraction, clean WSL run, independent review of stage and dry-run, then one target acceptance with representative games, audio, normal exit, new RMS persistence and silent baseline regression. No new softvol probes. Do not merge the draft until these gates are satisfied.
