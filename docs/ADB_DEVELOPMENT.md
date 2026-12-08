# RG35XX USB ADB development notes

User hardware report: Windows platform-tools adb.exe invoked from WSL recognizes the original RG35XX, root shell succeeds, /proc/meminfo reports 237624 KiB and no swap, TF2 is /mnt/SDCARD (also /cfw/mnt/SDCARD), TF1 is /mnt/mmc, GarlicOS chroot is /cfw. The base shell lacks uname. Reading TF2 and pulling seven dmix logs succeeded. USB identifiers can look like a generic Android device; do not rely on model alone for target selection.

Read-only commands for future telemetry (one connected target, or specify adb -s SERIAL):

    adb.exe shell "cat /proc/version"
    adb.exe shell "cat /proc/meminfo"
    adb.exe shell "cat /proc/stat"
    adb.exe shell "cat /proc/mounts"
    adb.exe shell "ls /proc"

Use host timestamps, not device FAT modification dates; device clock may differ. Root ADB is powerful; do not enable TCP ADB or connect to an untrusted PC. No writes to TF1, no remounts, no system edits. Future staging must target a fresh, explicit TF2 experiment directory, verify host and device hashes, and require explicit deployment approval. Stable saves and dmix are not test targets. ADB write functionality is not yet tested. Do not publish device serial or private logs.
