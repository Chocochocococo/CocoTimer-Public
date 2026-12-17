@echo off
rem 在 Windows 上打包 CocoTimer：雙擊執行，或在命令提示字元輸入 build_windows.bat
rem 需要先安裝最新的 Python 3.14（python.org）。完成後程式在 dist\CocoTimer\CocoTimer.exe
chcp 65001 > nul
cd /d "%~dp0"
python --version || goto fail

rem 每次都在全新的虛擬環境裡打包：電腦上另外裝的套件（例如 Pillow、numpy）不會被夾帶進去，
rem 用到的套件也一定是最新版（裡面有最新的安全性修正）
if exist .build-venv rmdir /s /q .build-venv
python -m venv .build-venv || goto fail
set PY=.build-venv\Scripts\python.exe
%PY% -m pip install --upgrade pip || goto fail
rem 只裝需要的部分：PySide6-Essentials 比完整的 PySide6 小很多；openpyxl 是「匯出 Excel」用的（不裝會改存 CSV）
%PY% -m pip install --upgrade "PySide6-Essentials>=6.12.0" "openpyxl>=3.1.5" "pyinstaller>=6.22.1" zhdate || goto fail

rem 打包會把整個 dist\CocoTimer 資料夾刪掉重建。裡面如果有資料（timemanager_data），先搬出來，打包完再搬回去
set KEEP=dist\_kept_timemanager_data
if exist "%KEEP%" (
    echo 上次打包時暫存的資料還在 %KEEP% 資料夾裡。請先確認裡面的資料，搬回 dist\CocoTimer\timemanager_data 再打包。
    goto fail
)
if exist "dist\CocoTimer\timemanager_data" move "dist\CocoTimer\timemanager_data" "%KEEP%" > nul || goto busy
%PY% -m PyInstaller --noconfirm --clean CocoTimer.spec
set BUILD=%errorlevel%
if exist "%KEEP%" (
    if not exist "dist\CocoTimer" mkdir "dist\CocoTimer"
    move "%KEEP%" "dist\CocoTimer\timemanager_data" > nul
)
if not "%BUILD%"=="0" goto fail
copy /y LICENSE dist\CocoTimer\LICENSE.txt > nul
echo 完成！程式在 dist\CocoTimer\ 資料夾裡。
goto end

:busy
echo dist\CocoTimer 裡的資料搬不動，可能是那裡的 CocoTimer 還開著。請先結束它再打包。

:fail
echo 打包失敗，請把上面的訊息截圖給水豚君。

:end
pause
