"""
Beads CLI Wrapper

Wrapper for the Beads (bd) command-line interface.
Provides async Python interface to Beads operations.

Security Note: Uses asyncio.create_subprocess_exec (not shell=True)
which prevents command injection by passing arguments as a list.
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
from pathlib import Path
from typing import Any

from bishop.config import settings


class BeadsCLIError(Exception):
    """Raised when Beads CLI command fails."""

    def __init__(self, message: str, command: str, returncode: int, stderr: str):
        self.command = command
        self.returncode = returncode
        self.stderr = stderr
        super().__init__(f"Beads CLI error: {message}\nCommand: {command}\nStderr: {stderr}")


class BeadsCLI:
    """
    Async wrapper for the Beads CLI (bd).

    Provides Python interface to all bd commands with JSON output parsing.
    Uses asyncio.create_subprocess_exec for safe command execution.
    """

    def __init__(self, working_dir: Path | None = None):
        """
        Initialize Beads CLI wrapper.

        Args:
            working_dir: Working directory for Beads operations.
                        Defaults to current directory.
        """
        self.working_dir = working_dir or Path.cwd()
        self._bd_path: str | None = None

    @property
    def bd_path(self) -> str:
        """Get path to bd executable."""
        if self._bd_path is None:
            # Check configured path first
            if settings.beads_path.exists():
                self._bd_path = str(settings.beads_path)
            else:
                # Fall back to PATH lookup
                bd_in_path = shutil.which("bd")
                if bd_in_path:
                    self._bd_path = bd_in_path
                else:
                    raise FileNotFoundError(
                        "Beads CLI (bd) not found. "
                        "Install with: brew tap steveyegge/beads && brew install bd"
                    )
        return self._bd_path

    async def _run_command(
        self,
        *args: str,
        json_output: bool = True,
    ) -> dict[str, Any] | str | list[dict[str, Any]]:
        """
        Run a bd command asynchronously.

        Uses asyncio.create_subprocess_exec which passes arguments
        as a list, preventing shell injection attacks.

        Args:
            *args: Command arguments
            json_output: Whether to parse output as JSON

        Returns:
            Parsed JSON dict or raw string output

        Raises:
            BeadsCLIError: If command fails
        """
        cmd_args = [self.bd_path]
        if json_output:
            cmd_args.append("--json")
        cmd_args.extend(args)

        # Set environment variables
        env = os.environ.copy()
        env["BEADS_ACTOR"] = settings.beads_actor
        if settings.beads_no_auto_flush:
            env["BEADS_NO_AUTO_FLUSH"] = "1"

        # Use create_subprocess_exec (NOT shell=True) for security
        process = await asyncio.create_subprocess_exec(
            *cmd_args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=self.working_dir,
            env=env,
        )

        stdout, stderr = await process.communicate()

        if process.returncode != 0:
            raise BeadsCLIError(
                message=f"Command failed with code {process.returncode}",
                command=" ".join(cmd_args),
                returncode=process.returncode,
                stderr=stderr.decode("utf-8"),
            )

        output = stdout.decode("utf-8").strip()

        if json_output and output:
            try:
                return json.loads(output)
            except json.JSONDecodeError:
                # Some commands return newline-delimited JSON
                lines = output.split("\n")
                if len(lines) > 1:
                    return [json.loads(line) for line in lines if line.strip()]
                return {"raw": output}

        return output

    # =========================================================================
    # Initialization
    # =========================================================================

    async def init(self, stealth: bool = False) -> dict[str, Any]:
        """
        Initialize Beads in the current directory.

        Args:
            stealth: Use stealth mode (local only, no git commits)

        Returns:
            Initialization result
        """
        args = ["init"]
        if stealth:
            args.append("--stealth")
        result = await self._run_command(*args)
        return result if isinstance(result, dict) else {"status": "initialized"}

    async def is_initialized(self) -> bool:
        """Check if Beads is initialized in the working directory."""
        beads_dir = self.working_dir / ".beads"
        return beads_dir.exists() and beads_dir.is_dir()

    # =========================================================================
    # Issue Management
    # =========================================================================

    async def create(
        self,
        title: str,
        *,
        priority: int = 2,
        issue_type: str = "task",
        description: str | None = None,
        parent: str | None = None,
        labels: list[str] | None = None,
        assignee: str | None = None,
    ) -> dict[str, Any]:
        """
        Create a new issue.

        Args:
            title: Issue title
            priority: Priority (0=critical, 1=high, 2=medium, 3=low)
            issue_type: Type (epic, feature, task, bug, chore)
            description: Issue description
            parent: Parent issue ID for sub-tasks
            labels: Labels to apply
            assignee: Assignee username

        Returns:
            Created issue data
        """
        args = ["create", title, "-p", str(priority), "-t", issue_type]

        if description:
            args.extend(["-d", description])
        if parent:
            args.extend(["--parent", parent])
        if labels:
            for label in labels:
                args.extend(["-l", label])
        if assignee:
            args.extend(["-a", assignee])

        result = await self._run_command(*args)
        return result if isinstance(result, dict) else {"title": title}

    async def show(self, issue_id: str) -> dict[str, Any]:
        """
        Show detailed issue information.

        Args:
            issue_id: Issue ID (e.g., bd-a1b2)

        Returns:
            Issue details including dependencies
        """
        result = await self._run_command("show", issue_id)
        return result if isinstance(result, dict) else {"id": issue_id}

    async def list(
        self,
        *,
        status: str | None = None,
        priority: int | None = None,
        issue_type: str | None = None,
        assignee: str | None = None,
        label: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        List issues with optional filters.

        Args:
            status: Filter by status (open, in-progress, closed)
            priority: Filter by priority
            issue_type: Filter by type
            assignee: Filter by assignee
            label: Filter by label

        Returns:
            List of matching issues
        """
        args = ["list"]

        if status:
            args.extend(["--status", status])
        if priority is not None:
            args.extend(["-p", str(priority)])
        if issue_type:
            args.extend(["-t", issue_type])
        if assignee:
            args.extend(["-a", assignee])
        if label:
            args.extend(["-l", label])

        result = await self._run_command(*args)
        if isinstance(result, list):
            return result
        elif isinstance(result, dict):
            return [result] if result else []
        return []

    async def ready(self) -> list[dict[str, Any]]:
        """
        Find tasks with no blockers ready to work on.

        Returns:
            List of ready-to-work issues
        """
        result = await self._run_command("ready")
        if isinstance(result, list):
            return result
        elif isinstance(result, dict):
            return [result] if result else []
        return []

    async def update(
        self,
        issue_id: str,
        *,
        title: str | None = None,
        status: str | None = None,
        priority: int | None = None,
        description: str | None = None,
        notes: str | None = None,
        assignee: str | None = None,
    ) -> dict[str, Any]:
        """
        Update an existing issue.

        Args:
            issue_id: Issue ID
            title: New title
            status: New status
            priority: New priority
            description: New description
            notes: Design notes or research findings
            assignee: New assignee

        Returns:
            Updated issue data
        """
        args = ["update", issue_id]

        if title:
            args.extend(["--title", title])
        if status:
            args.extend(["--status", status])
        if priority is not None:
            args.extend(["-p", str(priority)])
        if description:
            args.extend(["-d", description])
        if notes:
            args.extend(["--notes", notes])
        if assignee:
            args.extend(["-a", assignee])

        result = await self._run_command(*args)
        return result if isinstance(result, dict) else {"id": issue_id}

    async def close(self, issue_id: str) -> dict[str, Any]:
        """
        Close a completed issue.

        Args:
            issue_id: Issue ID

        Returns:
            Closed issue data
        """
        result = await self._run_command("close", issue_id)
        return result if isinstance(result, dict) else {"id": issue_id, "status": "closed"}

    async def delete(self, issue_id: str) -> bool:
        """
        Delete an issue.

        Args:
            issue_id: Issue ID

        Returns:
            True if deleted
        """
        await self._run_command("delete", issue_id, json_output=False)
        return True

    # =========================================================================
    # Dependencies
    # =========================================================================

    async def dep_add(
        self,
        child_id: str,
        parent_id: str,
        dep_type: str = "blocks",
    ) -> dict[str, Any]:
        """
        Add a dependency between issues.

        Args:
            child_id: Child/blocked issue
            parent_id: Parent/blocking issue
            dep_type: Dependency type (blocks, related, parent-child, discovered-from)

        Returns:
            Dependency result
        """
        result = await self._run_command("dep", "add", child_id, parent_id, "--type", dep_type)
        return result if isinstance(result, dict) else {"child": child_id, "parent": parent_id}

    async def dep_remove(self, child_id: str, parent_id: str) -> dict[str, Any]:
        """
        Remove a dependency between issues.

        Args:
            child_id: Child issue
            parent_id: Parent issue

        Returns:
            Removal result
        """
        result = await self._run_command("dep", "remove", child_id, parent_id)
        return result if isinstance(result, dict) else {"removed": True}

    # =========================================================================
    # Statistics
    # =========================================================================

    async def stats(self) -> dict[str, Any]:
        """
        Get project statistics.

        Returns:
            Statistics including counts by status, type, priority
        """
        result = await self._run_command("stats")
        return result if isinstance(result, dict) else {}

    # =========================================================================
    # Version
    # =========================================================================

    async def version(self) -> str:
        """
        Get Beads CLI version.

        Returns:
            Version string
        """
        result = await self._run_command("--version", json_output=False)
        return result if isinstance(result, str) else str(result)
