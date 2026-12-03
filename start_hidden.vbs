Set sh = CreateObject("WScript.Shell")
dir = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = dir
sh.Run "cmd /c ""cd /d " & dir & " && for /f ""usebackq eol=# tokens=1,* delims=="" %a in ("".env"") do @set ""%a=%b"" && .venv\Scripts\python.exe run.py --no-browser""", 0, False
