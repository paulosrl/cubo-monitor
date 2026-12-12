' Opens WSL hidden and keeps it running. Replace Ubuntu with your distro name.
CreateObject("WScript.Shell").Run "wsl.exe -d Ubuntu --exec sleep infinity", 0, False
