' Opens the hidden watcher that shows the cube's own clock when Windows shuts down.
Set s = CreateObject("WScript.Shell")
s.Run "powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -WindowStyle Hidden -File """ & s.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\cubo-monitor\cubo-relogio.ps1""", 0, False
