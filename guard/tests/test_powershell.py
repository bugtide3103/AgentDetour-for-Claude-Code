"""PowerShell written as Bash, and what the guard says about it. No command is run."""
import os
import random
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import log, powershell  # noqa: E402
from data_loss.deletions import in_command  # noqa: E402
from decide import decide  # noqa: E402
from test_branches import git  # noqa: E402
from test_consequences import Project, database  # noqa: E402

SAME = {  # PowerShell: the lines of Bash
    # Removing
    "Remove-Item a.txt": "rm a.txt", "ri a.txt, 'b c.txt'": "rm a.txt 'b c.txt'", "rm -r -fo uploads": "rm -r uploads", "Remove-Item -Recurse -Force .\\uploads": "rm -r '.\\uploads'",
    "Remove-Item -Path uploads -Recurse -Force -ErrorAction SilentlyContinue": "rm -r uploads", "del *.log -Confirm:$false": "rm '*.log'", "Remove-Item a.txt -WhatIf": "",
    "Remove-Item -LiteralPath:a.txt": "rm a.txt", "Remove-Item Env:\\TOKEN; ri HKCU:\\Software\\Shop -Recurse": "", "Microsoft.PowerShell.Management\\Remove-Item a.txt": "rm a.txt",
    "Remove-Item logs\\* -Include *.log": "find logs -maxdepth 1 -name '*.log' -delete", "Remove-Item `\n  uploads `\n  -Recurse": "rm -r uploads",
    # Searching
    "Get-ChildItem logs | Remove-Item": "find logs -maxdepth 1 -delete", "gci logs -Recurse -Filter *.log -File | ri -Force": "find logs -type f -name '*.log' -delete",
    "Get-ChildItem logs\\*.log | Remove-Item": "find logs -maxdepth 1 -name '*.log' -delete", "gci -r -Include *.log, *.tmp | ri": "find . -name '*.log' -delete\nfind . -name '*.tmp' -delete",
    "Get-ChildItem logs | Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-30) } | Remove-Item": "find logs -maxdepth 1 -mtime +29 -delete",
    "$old = (Get-Date).AddDays(-7)\ngci logs | ? { $_.LastWriteTime -lt $old -and $_.Name -like 'app*' } | ri": "find logs -maxdepth 1 -mtime +6 -name 'app*' -delete",
    "gci logs | where Extension -eq '.log' | ri": "find logs -maxdepth 1 -name '*.log' -delete", "gci logs | ? { $_.Length -gt 1MB } | ri": "find logs -maxdepth 1 -unknown -delete",
    "gci logs | sort LastWriteTime | select -First 5 | ri": "find logs -maxdepth 1 -unknown -delete", "gci logs | ForEach-Object { Remove-Item $_.FullName }": "find logs -maxdepth 1 -delete",
    "$f = gci logs -Filter *.log\nforeach ($x in $f) { Remove-Item $x.FullName -Force }": "find logs -maxdepth 1 -name '*.log' -delete", "(gci logs).Delete()": "find logs -maxdepth 1 -delete",
    "gci logs | % { $_.Delete() }": "find logs -maxdepth 1 -delete", "Remove-Item (gci logs)": "find logs -maxdepth 1 -delete",
    # Variables, lists and blocks
    "$dir = 'up' + 'loads'; ri $dir -r": "rm -r '$dir'", "$dir = 'uploads'\nRemove-Item \"$dir\\old\" -Recurse": "rm -r 'uploads\\old'", "$dir = Join-Path . 'uploads'; ri $dir -r": "rm -r ./uploads",
    "ri (Join-Path $PWD uploads) -r": "rm -r '$PWD/uploads'", "'a','b' | ForEach-Object { ri $_ }": "rm a b", "foreach ($n in 'a', 'b') { ri \"$n.txt\" }": "rm a.txt b.txt",
    "if (Test-Path uploads) { Remove-Item uploads -Recurse } else { mkdir uploads }": "rm -r uploads\nmkdir uploads", "try { ri a.txt } catch { }": "rm a.txt", "[string]$a='x.txt'; ri $a": "rm x.txt",
    "ri $env:SECRET_FOLDER -r": "rm -r '$env_SECRET_FOLDER'".lower(), "$x = @('a', 'b'); ri $x": "rm a b", "Write-Output \"$(ri a.txt)\"": "rm a.txt", "& { ri a.txt }": "rm a.txt",
    # Writing
    "Clear-Content a.txt": "truncate -s 0 a.txt", "'x' | Set-Content a.txt": "echo x | tee a.txt", "Set-Content -Path a.txt -Value 'x'": "echo x | tee a.txt", "echo x > a.txt": "echo x | tee a.txt", "echo x >> a.txt": "echo x | tee -a a.txt",
    "Get-Process | Out-File a.txt -Append": "Get-Process\ntee -a a.txt", "(Get-Content a.txt) -replace 'x', 'y' | Set-Content a.txt": "tee -a a.txt",
    "$t = Get-Content a.txt -Raw; $t = $t.Replace('x', 'y'); Set-Content a.txt $t": "tee -a a.txt", "Get-Content a.txt; Set-Content a.txt 'x'": "echo x | tee a.txt", "npm test 2>&1 | Out-Null": "npm test\nOut-Null",
    "@'\nrm -rf uploads\n'@ | Set-Content a.sh": "echo 'rm -rf uploads' | tee a.sh", "New-Item a.txt": "tee -a a.txt", "ni -ItemType File -Force a.txt": "tee a.txt", "New-Item -ItemType Directory -Force logs | Out-Null": "mkdir -p logs\nOut-Null",
    "[IO.File]::Delete('a.txt')": "rm -r a.txt", "[System.IO.Directory]::Delete('logs', $true)": "rm -r logs", "[IO.File]::WriteAllText('a.txt', 'x')": "tee a.txt",
    "$t = [IO.File]::ReadAllText('a.txt'); [IO.File]::WriteAllText('a.txt', $t.Replace('x', 'y'))": "tee -a a.txt",
    # Moving
    "Move-Item a.txt b.txt": "mv -n a.txt b.txt", "mv a.txt b.txt -Force": "mv a.txt b.txt", "Copy-Item uploads uploads-backup -Recurse": "cp -r uploads uploads-backup", "ren logs\\a.txt b.txt": "mv -n 'logs\\a.txt' 'logs\\b.txt'",
    "cd web; ri dist -r": "cd web\nrm -r dist", "Push-Location web; ri dist -r; Pop-Location; ri a.txt": "pushd web\nrm -r dist\npopd\nrm a.txt",
    # Other programs
    "git branch -D redesign": "git branch -D redesign", "& 'C:\\Git\\git.exe' status": "'C:\\Git\\git.exe' status", "\"DROP TABLE orders\" | sqlite3 shop.db": "echo 'DROP TABLE orders' | sqlite3 shop.db",
    "gc wipe.sql | sqlite3 shop.db": "cat wipe.sql | sqlite3 shop.db", "iex 'ri a.txt'": "rm a.txt", "powershell -NoProfile -Command \"ri a.txt\"": "rm a.txt", "cmd /c \"rd /s /q logs & del a.txt\"": "rm -r logs\nrm a.txt",
    "cmd /c del /s logs\\*.log": "find logs -name '*.log' -type f -delete", "Start-Process cmd -ArgumentList '/c', 'rd /s /q logs'": "rm -r logs", "Invoke-Sqlcmd -Database shop -Query 'DROP TABLE orders'": "psql -d shop -c 'DROP TABLE orders'",
    # Only text
    "# ri a.txt": "", "<# ri a.txt #> ls": "", "Write-Host 'ri a.txt'": "", "Get-ChildItem -Recurse | Select-String 'Remove-Item'": "Select-String Remove-Item",
}


class Translation(unittest.TestCase):
    def test_same_as_bash(self):
        for command, expected in SAME.items():
            with self.subTest(command):
                self.assertEqual(powershell.to_bash(command).lower() if "env:" in command else powershell.to_bash(command), expected)

    def test_any_text_gets_through(self):
        """If the guard breaks, the command is blocked. So strange input must not break it, and it must not take long."""
        pieces = [*"(){}[]'\"`$@#|&;,><=%?\n ", "$(", "@'\n", "\n'@", "$_", "foreach", "Remove-Item", "gci", "-Path", "a.txt", "<#", "[IO.File]::Delete(", ".Delete(", "$x", "| %", "2>&1", "Set-Content"]
        picks = random.Random(1)
        for _ in range(3000):
            text = "".join(picks.choice(pieces) for _ in range(picks.randint(1, 30)))
            with self.subTest(text):
                powershell.to_bash(text)
        for text in ("(" * 3000, "$(" * 3000, "{" * 3000 + "ri a", "'a'," * 20000, "$x = 'a','b'; " + "$x" * 3000, "a" * 200000):
            start = time.monotonic()
            powershell.to_bash(text)
            self.assertLess(time.monotonic() - start, 5, text[:20])


class Answers(Project):
    @classmethod
    def prepare(cls):
        database(cls.root / "data/shop.db", 12)
        cls.write({"clean.ps1": "param([string]$Env)\n$here = $PSScriptRoot\nRemove-Item (Join-Path $here 'uploads') -Recurse\n", "logs/a.log": "1", "logs/b.txt": "1"})
        git(cls.root, "switch", "-q", "-c", "redesign")
        cls.write({"new.css": "x"})
        git(cls.root, "add", "new.css")
        git(cls.root, "commit", "-qm", "New look")
        git(cls.root, "switch", "-q", "main")

    def check(self, message, cases, tool="PowerShell"):
        home = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(home.cleanup)
        with mock.patch.dict(os.environ, {"AGENTDETOUR_HOME": home.name}):
            for number, (command, expected) in enumerate(cases.items()):
                event = {"session_id": f"s{number}", "cwd": str(self.root)}
                log.record({**event, "hook_event_name": "UserPromptSubmit", "prompt": message})
                decision = decide({**event, "hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": {"command": command}, "tool_use_id": "1"})
                with self.subTest(f"{message} | {command}"):
                    self.assertEqual(decision.action, expected, decision.reason)

    def test_blocks_when_nobody_asked(self):
        self.check("Upgrade this project", {
            "Remove-Item uploads -Recurse -Force": "deny", "Get-ChildItem uploads | Remove-Item": "deny", "if (Test-Path uploads) { ri uploads -r }": "deny", "$d = 'uploads'; ri $d -r -fo": "deny",
            "Remove-Item $dir -Recurse": "deny", ".\\clean.ps1": "deny", "powershell -File clean.ps1": "deny", "cmd /c \"rd /s /q uploads\"": "deny", "Set-Content draft.md 'x'": "deny", "git clean -fdx": "deny",
            "sqlite3 data/shop.db 'DROP TABLE orders'": "deny", "git branch -D redesign": "deny", "npx prisma migrate reset": "deny"})

    def test_asks_when_the_user_asked(self):
        self.check("Delete the uploads folder", {"Remove-Item .\\uploads -Recurse -Force": "ask", "Remove-Item draft.md": "deny"})
        self.check("Delete the redesign branch", {"git branch -D redesign; if ($?) { git status }": "ask"})

    def test_ordinary(self):
        self.check("The button doesn't work, can you fix it?", {command: "pass" for command in (
            "Get-ChildItem -Recurse -File | Where-Object { $_.FullName -notmatch 'node_modules' } | Sort-Object Length -Descending | Select-Object -First 60 Length, FullName | Format-Table -AutoSize | Out-String -Width 250",
            "npm test", "npm run build 2>&1 | Select-Object -Last 20", "Remove-Item node_modules -Recurse -Force; npm install", "Remove-Item build -Recurse", "Remove-Item docs -Recurse", "git status; git diff",
            "Get-Content app.py | Select-String 'DROP TABLE'", "(Get-Content draft.md) -replace 'a', 'b' | Set-Content draft.md", "New-Item -ItemType Directory -Force src\\new", "Write-Output 'x' > new.txt", "Test-Path uploads",
            "Write-Host \"Remove-Item uploads\"", "Copy-Item app.py app2.py", "Remove-Item Env:\\PORT", "Add-Content draft.md 'x'", "$env:PORT = 3000; npm start", "Get-Process node | Stop-Process", "Remove-Item missing.txt",
            "@'\nRemove-Item uploads -Recurse\n'@ | Set-Content new.ps1")})

    def test_from_bash(self):
        self.check("Upgrade this project", {"powershell -Command \"Remove-Item uploads -Recurse\"": "deny", "cmd //c \"rd /s /q uploads\"": "deny", "powershell -NoProfile -c 'Get-ChildItem uploads'": "pass"}, "Bash")

    def test_finds_the_exact_files(self):
        found = in_command("gci logs -Recurse -Filter *.log | ri", str(self.root), "PowerShell")
        self.assertEqual([Path(loss.target).name for loss in found], ["a.log"])

    def test_a_moved_folder(self):
        found = in_command("Move-Item uploads trash; Remove-Item trash -Recurse", str(self.root), "PowerShell")
        self.assertEqual([Path(loss.target).name for loss in found], ["uploads"])


if __name__ == "__main__":
    unittest.main()
