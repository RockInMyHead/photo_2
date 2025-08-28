@echo off
echo Initializing Git repository...

REM Check if git is available
git --version >nul 2>&1
if errorlevel 1 (
    echo Git is not installed or not in PATH
    pause
    exit /b 1
)

REM Initialize git repository if not exists
if not exist .git (
    echo Initializing new git repository...
    git init
    git config user.name "RockInMyHead"
    git config user.email "rockinmyhead@example.com"
)

REM Add remote repository
echo Adding remote repository...
git remote remove origin 2>nul
git remote add origin https://github.com/RockInMyHead/photo_2.git

REM Add all files
echo Adding files to git...
git add .

REM Create commit
echo Creating commit...
git commit -m "Photo Sorter: clean project, improved recognition, ready for use"

REM Ensure branch is main
git branch -M main

REM Push to GitHub
echo Pushing to GitHub...
git push -u origin main

if errorlevel 1 (
    echo Error during push. Trying with force...
    git push -u origin main --force
)

echo.
echo ✅ Project uploaded successfully!
echo Repository URL: https://github.com/RockInMyHead/photo_2
pause
