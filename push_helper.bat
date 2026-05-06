@echo off
:: push_helper.bat - Robust GitHub push for large repo (findtorontoevents_antigravity.ca)
:: Created by Hermes Agent - 2026-05-06
:: Uses gh CLI credential helper (has workflow scope)

echo.
echo ================================================
echo  Hermes GitHub Push Helper
echo  Repo: findtorontoevents_antigravity.ca
echo  Branch: %~1
echo ================================================
echo.

cd /d C:\findtorontoevents_antigravity.ca

:: Ensure we're using clean remote (no bad PAT)
git config --unset remote.origin.pushurl 2>nul

:: Force gh credential helper
git -c credential.helper="!gh auth git-credential" push origin %~1 2>&1

if %errorlevel% equ 0 (
    echo.
    echo ✅ Push successful!
) else (
    echo.
    echo ❌ Push failed. Creating fallback file...
    echo.
    echo # PUSH FAILED - %DATE% %TIME% > CLAUDE_IM_DONE_COULDNT_PUSH_TO_GITHUB.md
    echo. >> CLAUDE_IM_DONE_COULDNT_PUSH_TO_GITHUB.md
    echo Last attempted branch: %~1 >> CLAUDE_IM_DONE_COULDNT_PUSH_TO_GITHUB.md
    echo Error occurred at: %DATE% %TIME% >> CLAUDE_IM_DONE_COULDNT_PUSH_TO_GITHUB.md
    echo. >> CLAUDE_IM_DONE_COULDNT_PUSH_TO_GITHUB.md
    echo Run this script again or check git status. >> CLAUDE_IM_DONE_COULDNT_PUSH_TO_GITHUB.md
    echo.
    echo 📄 Fallback file created: CLAUDE_IM_DONE_COULDNT_PUSH_TO_GITHUB.md
)

echo.
echo Done.
pause
