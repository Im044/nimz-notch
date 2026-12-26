@echo off
setlocal
title Update Nimz Notch
set "DIR=%LOCALAPPDATA%\NimzNotch"

where git >nul 2>nul || (echo Git is missing. Install it from https://git-scm.com then run this again. & goto :end)
where python >nul 2>nul || (echo Python is missing. Install 3.10 or newer from https://python.org then run this again. & goto :end)

echo Closing any running Nimz Notch...
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name like 'python%%'\" | Where-Object { $_.CommandLine -match 'src\.(notch|dock|settings)_app' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"

if exist "%DIR%\.git" (
    echo Updating...
    git -C "%DIR%" pull --ff-only || goto :failed
) else (
    echo Installing to %DIR% ...
    git clone https://github.com/Im044/nimz-notch.git "%DIR%" || goto :failed
)
python -m pip install --upgrade pywebview || goto :failed

powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Nimz Notch.lnk'); $s.TargetPath='%DIR%\Launch-Nimz-Notch.bat'; $s.WorkingDirectory='%DIR%'; $s.WindowStyle=7; $s.Save()"

del "%USERPROFILE%\.nimz-notch\error.log" >nul 2>nul
call "%DIR%\Launch-Nimz-Notch.bat"
echo Waiting to check for errors...
timeout /t 10 /nobreak >nul
powershell -NoProfile -Command "if (Get-CimInstance Win32_Process -Filter \"Name like 'python%%'\" | Where-Object { $_.CommandLine -match 'src\.notch_app' }) { exit 0 } else { exit 1 }"
if errorlevel 1 (
    echo Nimz Notch did not start. Run this to see why:  cd /d "%DIR%" ^&^& python -m src.notch_app
    goto :failed
)
if exist "%USERPROFILE%\.nimz-notch\error.log" (
    echo Nimz Notch reported errors. Send this file for a fix:
    echo %USERPROFILE%\.nimz-notch\error.log
    type "%USERPROFILE%\.nimz-notch\error.log"
) else (
    echo Done. Nimz Notch is running. You can delete your old Nimz Notch folder.
)
goto :end

:failed
echo Update failed. Copy the messages above and send them for a fix.
:end
pause
