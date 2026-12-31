import subprocess


class Failed(Exception):
    """A command that didn't work, with what it said."""


class Server:
    """One web server, reached over SSH as the user for releases."""

    def __init__(self, name, user="deploy"):
        self.name, self.address = name, f"{user}@{name}"

    def run(self, command):
        result = subprocess.run(["ssh", self.address, command], capture_output=True, text=True)
        if result.returncode:
            raise Failed(f"{self.name}: {command}\n{result.stderr.strip()}")
        return result.stdout.strip()

    def sudo(self, command):
        """With a terminal, because sudo asks for the password."""
        if subprocess.run(["ssh", "-t", self.address, f"sudo {command}"]).returncode:
            raise Failed(f"{self.name}: sudo {command}")

    def upload(self, folder, target, unchanged_from=None):
        link = [f"--link-dest={unchanged_from}"] if unchanged_from else []
        if subprocess.run(["rsync", "-a", "--delete", *link, f"{folder}/", f"{self.address}:{target}/"]).returncode:
            raise Failed(f"{self.name}: the upload stopped halfway")
