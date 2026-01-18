"""
Work Item Tree Component

Displays hierarchical work items (Epic -> Story -> Task) with selection support.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from nicegui import ui

from bishop.models.work_item import WorkItem, WorkItemType


@dataclass
class TreeNode:
    """Represents a node in the work item tree."""

    id: str
    label: str
    icon: str
    item_type: WorkItemType
    children: list["TreeNode"] = field(default_factory=list)
    work_item: WorkItem | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to NiceGUI tree format."""
        result = {
            "id": self.id,
            "label": self.label,
            "icon": self.icon,
        }
        if self.children:
            result["children"] = [child.to_dict() for child in self.children]
        return result


class WorkItemTree:
    """
    Interactive tree component for work item hierarchy.

    Features:
    - Expandable/collapsible nodes
    - Checkbox selection
    - Type-based icons
    - Selection callbacks
    """

    # Icon mapping for work item types
    TYPE_ICONS = {
        WorkItemType.EPIC: "folder",
        WorkItemType.FEATURE: "category",
        WorkItemType.STORY: "description",
        WorkItemType.TASK: "task_alt",
        WorkItemType.BUG: "bug_report",
    }

    def __init__(
        self,
        on_select: Callable[[list[str]], None] | None = None,
        on_expand: Callable[[str], None] | None = None,
    ):
        """
        Initialize work item tree.

        Args:
            on_select: Callback when items are selected
            on_expand: Callback when a node is expanded
        """
        self.on_select = on_select
        self.on_expand = on_expand
        self._nodes: list[TreeNode] = []
        self._selected: set[str] = set()
        self._tree: ui.tree | None = None

    def set_items(self, items: list[WorkItem]) -> None:
        """
        Set work items to display.

        Args:
            items: List of work items (will be organized hierarchically)
        """
        self._nodes = self._build_tree(items)
        self._refresh()

    def _build_tree(self, items: list[WorkItem]) -> list[TreeNode]:
        """Build tree structure from flat work item list."""
        # Index items by ID
        items_by_id: dict[str, WorkItem] = {item.id: item for item in items}
        nodes_by_id: dict[str, TreeNode] = {}

        # Create nodes
        for item in items:
            node = TreeNode(
                id=item.id,
                label=f"{item.item_type.value.title()}: {item.title}",
                icon=self.TYPE_ICONS.get(item.item_type, "article"),
                item_type=item.item_type,
                work_item=item,
            )
            nodes_by_id[item.id] = node

        # Build hierarchy
        root_nodes: list[TreeNode] = []
        for item in items:
            node = nodes_by_id[item.id]
            if item.parent_id and item.parent_id in nodes_by_id:
                nodes_by_id[item.parent_id].children.append(node)
            else:
                root_nodes.append(node)

        return root_nodes

    def _refresh(self) -> None:
        """Refresh the tree display."""
        if self._tree:
            self._tree.delete()
        self._render()

    def _render(self) -> None:
        """Render the tree component."""
        tree_data = [node.to_dict() for node in self._nodes]

        with ui.tree(
            tree_data,
            label_key="label",
            tick_strategy="leaf",
            on_tick=self._handle_tick,
        ).classes("w-full work-item-tree") as tree:
            self._tree = tree

    def _handle_tick(self, e: Any) -> None:
        """Handle checkbox tick events."""
        self._selected = set(e.value) if e.value else set()
        if self.on_select:
            self.on_select(list(self._selected))

    def get_selected(self) -> list[str]:
        """Get list of selected item IDs."""
        return list(self._selected)

    def select_all(self) -> None:
        """Select all leaf items."""
        self._selected = self._get_all_leaf_ids()
        self._refresh()

    def clear_selection(self) -> None:
        """Clear all selections."""
        self._selected.clear()
        self._refresh()

    def _get_all_leaf_ids(self) -> set[str]:
        """Get IDs of all leaf nodes."""
        leaves: set[str] = set()

        def collect_leaves(nodes: list[TreeNode]) -> None:
            for node in nodes:
                if node.children:
                    collect_leaves(node.children)
                else:
                    leaves.add(node.id)

        collect_leaves(self._nodes)
        return leaves

    def build(self) -> "WorkItemTree":
        """Build and render the component."""
        self._render()
        return self


def create_work_item_tree(
    items: list[WorkItem] | None = None,
    on_select: Callable[[list[str]], None] | None = None,
) -> WorkItemTree:
    """
    Create a work item tree component.

    Args:
        items: Initial work items to display
        on_select: Selection callback

    Returns:
        WorkItemTree instance
    """
    tree = WorkItemTree(on_select=on_select)
    if items:
        tree.set_items(items)
    return tree.build()
