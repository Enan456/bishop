"""
Bishop Main Application

NiceGUI-based web interface with three main tabs:
- Import: Connect to PM systems and import work items
- Process: Claude Code interaction for story generation
- Launch: Export work items to target PM systems
"""

from nicegui import app, ui

from bishop.config import settings
from bishop.ui.theme import BISHOP_CSS, COLORS, get_bishop_icon


class BishopApp:
    """
    Main Bishop application class.

    Manages the NiceGUI application lifecycle and tab navigation.
    """

    def __init__(self):
        """Initialize the Bishop application."""
        self._setup_app()

    def _setup_app(self):
        """Configure NiceGUI application settings."""
        # Add custom CSS
        ui.add_head_html(f"<style>{BISHOP_CSS}</style>")

        # Configure colors
        ui.colors(
            primary=COLORS.primary,
            secondary=COLORS.secondary,
            accent=COLORS.accent,
            positive=COLORS.success,
            negative=COLORS.error,
            warning=COLORS.warning,
            info=COLORS.info,
        )

    def build(self):
        """Build the main application UI."""
        # Header
        with ui.header().classes("bishop-header items-center justify-between px-4"):
            with ui.row().classes("items-center gap-2"):
                # Bishop icon
                ui.html(get_bishop_icon(), sanitize=False).classes("w-8 h-8 text-white")
                ui.label("Bishop").classes("text-xl font-bold text-white")

            # Right side - status indicators
            with ui.row().classes("items-center gap-4"):
                ui.label("Project Management Hub").classes("text-white/80 text-sm")

        # Main content with tabs
        with ui.column().classes("w-full max-w-7xl mx-auto p-4"):
            # Tab navigation
            with ui.tabs().classes("w-full bishop-tabs") as tabs:
                import_tab = ui.tab("Import", icon="download")
                process_tab = ui.tab("Process", icon="psychology")
                launch_tab = ui.tab("Launch", icon="rocket_launch")

            # Tab panels
            with ui.tab_panels(tabs, value=import_tab).classes("w-full"):
                # Import Tab
                with ui.tab_panel(import_tab):
                    self._build_import_tab()

                # Process Tab
                with ui.tab_panel(process_tab):
                    self._build_process_tab()

                # Launch Tab
                with ui.tab_panel(launch_tab):
                    self._build_launch_tab()

    def _build_import_tab(self):
        """Build the Import tab content."""
        ui.label("Import from PM Systems").classes("text-2xl font-bold mb-4")

        with ui.row().classes("w-full gap-4"):
            # Left column - Connections
            with ui.column().classes("w-1/3"):
                with ui.card().classes("bishop-card w-full"):
                    ui.label("Connections").classes("text-lg font-semibold mb-2")

                    # Add connection button
                    ui.button("+ Add Connection", icon="add").classes("w-full mb-4")

                    # Connection list (placeholder)
                    with ui.column().classes("gap-2"):
                        self._connection_card("Beads", "Local", connected=True)
                        self._connection_card("GitHub", "Not configured", connected=False)
                        self._connection_card("Jira", "Not configured", connected=False)

            # Right column - Work items tree
            with ui.column().classes("w-2/3"):
                with ui.card().classes("bishop-card w-full"):
                    ui.label("Work Items").classes("text-lg font-semibold mb-2")

                    # Placeholder tree
                    with ui.tree(
                        [
                            {
                                "id": "epic-1",
                                "label": "Epic: User Authentication",
                                "icon": "folder",
                                "children": [
                                    {
                                        "id": "story-1",
                                        "label": "Story: Login Flow",
                                        "icon": "description",
                                    },
                                    {
                                        "id": "story-2",
                                        "label": "Story: OAuth Integration",
                                        "icon": "description",
                                    },
                                ],
                            },
                            {
                                "id": "epic-2",
                                "label": "Epic: Dashboard",
                                "icon": "folder",
                                "children": [
                                    {
                                        "id": "story-3",
                                        "label": "Story: Charts",
                                        "icon": "description",
                                    },
                                ],
                            },
                        ],
                        label_key="label",
                        tick_strategy="leaf",
                    ).classes("w-full work-item-tree"):
                        pass

                    ui.button("Import Selected", icon="download").classes("mt-4")

        # Commit history section
        with ui.card().classes("bishop-card w-full mt-4"):
            ui.label("Recent Commits").classes("text-lg font-semibold mb-2")

            with ui.column().classes("gap-1"):
                self._commit_row("abc1234", "feat: Add login component", "2h ago")
                self._commit_row("def5678", "fix: Handle auth errors", "5h ago")
                self._commit_row("ghi9012", "chore: Update dependencies", "1d ago")

    def _build_process_tab(self):
        """Build the Process tab content."""
        ui.label("Process with Claude Code").classes("text-2xl font-bold mb-4")

        with ui.row().classes("w-full gap-4"):
            # Chat interface
            with ui.column().classes("w-2/3"):
                with ui.card().classes("bishop-card w-full h-96"):
                    ui.label("Claude Code").classes("text-lg font-semibold mb-2")

                    # Chat messages area
                    with ui.scroll_area().classes("h-64 w-full"):
                        with ui.column().classes("gap-2 p-2"):
                            self._chat_message(
                                "assistant",
                                "Hello! I'm ready to help you generate user stories and plan "
                                "your implementation. What would you like to work on?",
                            )
                            self._chat_message(
                                "user",
                                "I need to implement a user authentication system.",
                            )
                            self._chat_message(
                                "assistant",
                                "I'll help you plan that. Let me research the best approach "
                                "and generate structured user stories following the Bishop methodology...",
                            )

                    # Input area
                    with ui.row().classes("w-full gap-2 mt-2"):
                        ui.input(placeholder="Type your message...").classes("flex-grow")
                        ui.button(icon="send").props("round")

            # Side panel
            with ui.column().classes("w-1/3"):
                # Generated items preview
                with ui.card().classes("bishop-card w-full"):
                    ui.label("Generated Items").classes("text-lg font-semibold mb-2")

                    with ui.column().classes("gap-2"):
                        self._generated_item("Story: OAuth Setup", checked=True)
                        self._generated_item("Task: Provider Config", checked=True)
                        self._generated_item("Task: Token Storage", checked=False)
                        self._generated_item("Task: Refresh Logic", checked=True)

                    with ui.row().classes("gap-2 mt-4"):
                        ui.button("Accept", icon="check").props("color=positive")
                        ui.button("Regenerate", icon="refresh").props("outline")

                # Methodology config
                with ui.card().classes("bishop-card w-full mt-4"):
                    ui.label("Methodology").classes("text-lg font-semibold mb-2")

                    ui.select(
                        ["Agile/Scrum", "Kanban", "Custom"],
                        value="Agile/Scrum",
                        label="Framework",
                    ).classes("w-full")

                    ui.select(
                        ["Fibonacci", "T-Shirt", "Linear"],
                        value="Fibonacci",
                        label="Story Points",
                    ).classes("w-full mt-2")

    def _build_launch_tab(self):
        """Build the Launch tab content."""
        ui.label("Launch to PM Systems").classes("text-2xl font-bold mb-4")

        with ui.row().classes("w-full gap-4"):
            # Export configuration
            with ui.column().classes("w-1/2"):
                with ui.card().classes("bishop-card w-full"):
                    ui.label("Export Configuration").classes("text-lg font-semibold mb-4")

                    ui.select(
                        ["Beads (Local)", "GitHub Projects", "Jira", "Azure DevOps"],
                        value="Beads (Local)",
                        label="Target System",
                    ).classes("w-full")

                    ui.select(
                        ["BISHOP", "My Project"],
                        value="BISHOP",
                        label="Project",
                    ).classes("w-full mt-2")

                    ui.label("Work Items to Export").classes("mt-4 font-medium")

                    with ui.column().classes("gap-2 mt-2"):
                        ui.checkbox("Epic: User Auth (3 stories, 8 tasks)", value=True)
                        ui.checkbox("Epic: Dashboard (2 stories, 5 tasks)", value=True)
                        ui.checkbox("Epic: Settings (draft)", value=False)

                    with ui.row().classes("gap-2 mt-4"):
                        ui.button("Preview Export", icon="visibility").props("outline")
                        ui.button("Export Selected", icon="upload").props("color=primary")

            # GitHub Actions
            with ui.column().classes("w-1/2"):
                with ui.card().classes("bishop-card w-full"):
                    ui.label("GitHub Actions").classes("text-lg font-semibold mb-4")

                    with ui.row().classes("gap-4"):
                        self._workflow_card("CI Pipeline", "Pass", "2h ago")
                        self._workflow_card("Deploy Prod", "Idle", "3d ago")

                    ui.button("+ Create Workflow", icon="add").classes("mt-4")

    # =========================================================================
    # Helper Components
    # =========================================================================

    def _connection_card(self, name: str, status: str, connected: bool):
        """Render a connection status card."""
        color = "positive" if connected else "grey"
        icon = "check_circle" if connected else "radio_button_unchecked"

        with ui.row().classes("items-center justify-between p-2 rounded hover:bg-gray-50"):
            with ui.row().classes("items-center gap-2"):
                ui.icon(icon, color=color)
                ui.label(name).classes("font-medium")
            ui.label(status).classes("text-sm text-gray-500")

    def _commit_row(self, sha: str, message: str, time_ago: str):
        """Render a commit history row."""
        with ui.row().classes("items-center gap-4 p-2 hover:bg-gray-50 rounded"):
            ui.label(sha).classes("font-mono text-sm text-gray-500 w-20")
            ui.label(message).classes("flex-grow")
            ui.label(time_ago).classes("text-sm text-gray-400")

    def _chat_message(self, role: str, content: str):
        """Render a chat message."""
        alignment = "justify-end" if role == "user" else "justify-start"
        bg_class = "bg-indigo-500 text-white" if role == "user" else "bg-gray-100"

        with ui.row().classes(f"w-full {alignment}"):
            ui.label(content).classes(f"chat-message {role} {bg_class} max-w-[80%]")

    def _generated_item(self, title: str, checked: bool = False):
        """Render a generated item checkbox."""
        ui.checkbox(title, value=checked)

    def _workflow_card(self, name: str, status: str, last_run: str):
        """Render a GitHub Actions workflow card."""
        status_color = "positive" if status == "Pass" else "grey"
        status_icon = "check_circle" if status == "Pass" else "schedule"

        with ui.card().classes("p-3"):
            with ui.row().classes("items-center gap-2"):
                ui.icon("play_circle", color="primary")
                ui.label(name).classes("font-medium")

            with ui.row().classes("items-center gap-1 mt-2"):
                ui.icon(status_icon, color=status_color).classes("text-sm")
                ui.label(f"Status: {status}").classes("text-sm")

            ui.label(f"Last: {last_run}").classes("text-xs text-gray-500 mt-1")

            with ui.row().classes("gap-1 mt-2"):
                ui.button("Trigger").props("dense outline size=sm")
                ui.button("View").props("dense outline size=sm")


def create_app() -> BishopApp:
    """
    Create and configure the Bishop application.

    Returns:
        BishopApp: Configured application instance
    """
    return BishopApp()
