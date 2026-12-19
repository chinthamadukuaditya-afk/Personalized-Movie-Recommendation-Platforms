@echo off
echo ============================================
echo  CineMood - Building C Data Structures
echo ============================================
echo.

where gcc >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] GCC not found on PATH!
    echo.
    echo Please install MinGW-w64 GCC:
    echo   Option 1: Download from https://github.com/niXman/mingw-builds-binaries/releases
    echo            Extract to C:\mingw64 and add C:\mingw64\bin to PATH
    echo   Option 2: Install via MSYS2: https://www.msys2.org/
    echo            Then run: pacman -S mingw-w64-x86_64-gcc
    echo   Option 3: Install via winget: winget install -e --id GnuWin32.Make
    echo.
    echo After installing, restart your terminal and try again.
    exit /b 1
)

echo [1/2] Compiling shared library...
gcc -shared -O2 -Wall -Wextra -o cinemood.dll hashtable.c trie.c heap.c graph.c -Wl,--out-implib,cinemood.lib

if %ERRORLEVEL% EQU 0 (
    echo [OK] Created cinemood.dll
) else (
    echo [FAILED] Compilation failed!
    exit /b 1
)

echo.
echo [2/2] Compiling unit tests...
gcc -O2 -Wall -Wextra -I. -o test_structs.exe tests/test_all.c hashtable.c trie.c heap.c graph.c

if %ERRORLEVEL% EQU 0 (
    echo [OK] Created test_structs.exe
    echo.
    echo Running tests...
    test_structs.exe
) else (
    echo [FAILED] Test compilation failed!
    exit /b 1
)

echo.
echo ============================================
echo  Build complete!
echo ============================================
