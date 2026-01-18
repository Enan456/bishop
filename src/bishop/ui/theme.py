"""
Bishop Theme Configuration

Styling and theming for the Bishop UI using NiceGUI.
Features a chess bishop-inspired color scheme.
"""

from dataclasses import dataclass


@dataclass
class BishopColors:
    """Color palette for Bishop UI."""

    # Primary colors - Indigo/Purple theme (bishop on dark squares)
    primary: str = "#6366f1"  # Indigo 500
    primary_dark: str = "#4f46e5"  # Indigo 600
    primary_light: str = "#818cf8"  # Indigo 400

    # Secondary colors - Purple accent
    secondary: str = "#8b5cf6"  # Purple 500
    secondary_dark: str = "#7c3aed"  # Purple 600
    secondary_light: str = "#a78bfa"  # Purple 400

    # Accent - Amber for highlights
    accent: str = "#f59e0b"  # Amber 500

    # Status colors
    success: str = "#10b981"  # Emerald 500
    warning: str = "#f59e0b"  # Amber 500
    error: str = "#ef4444"  # Red 500
    info: str = "#3b82f6"  # Blue 500

    # Neutrals
    background: str = "#ffffff"
    surface: str = "#f8fafc"  # Slate 50
    surface_variant: str = "#f1f5f9"  # Slate 100
    border: str = "#e2e8f0"  # Slate 200

    # Text colors
    text_primary: str = "#1e293b"  # Slate 800
    text_secondary: str = "#64748b"  # Slate 500
    text_muted: str = "#94a3b8"  # Slate 400

    # Dark mode variants
    dark_background: str = "#0f172a"  # Slate 900
    dark_surface: str = "#1e293b"  # Slate 800
    dark_surface_variant: str = "#334155"  # Slate 700
    dark_border: str = "#475569"  # Slate 600
    dark_text_primary: str = "#f8fafc"  # Slate 50
    dark_text_secondary: str = "#cbd5e1"  # Slate 300


# Default color instance
COLORS = BishopColors()

# Bishop icon SVG (chess bishop piece)
BISHOP_ICON_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor">
  <path d="M12 2c-.5 0-1 .19-1.41.59L9 4.17 7.41 2.59a2 2 0 00-2.83 0 2 2 0 000 2.83L6.17 7l-1.58 1.59c-.4.4-.59.9-.59 1.41 0 1.1.9 2 2 2h1v6H5a2 2 0 00-2 2v2h18v-2a2 2 0 00-2-2h-2v-6h1c1.1 0 2-.9 2-2 0-.5-.19-1-.59-1.41L17.83 7l1.58-1.58a2 2 0 000-2.83 2 2 0 00-2.83 0L15 4.17l-1.59-1.58C13 2.19 12.5 2 12 2zm0 2.83L13.17 6 12 7.17 10.83 6 12 4.83zM9 12h6v6H9v-6z"/>
</svg>
"""

# CSS styles for Bishop UI
BISHOP_CSS = """
/* Bishop Custom Styles */

/* Header gradient */
.bishop-header {
    background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);
}

/* Card styling */
.bishop-card {
    border-radius: 12px;
    box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06);
    transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.bishop-card:hover {
    transform: translateY(-2px);
    box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1), 0 4px 6px -2px rgba(0, 0, 0, 0.05);
}

/* Tab styling */
.bishop-tabs .q-tab--active {
    color: #6366f1;
}

.bishop-tabs .q-tab__indicator {
    background: #6366f1;
}

/* Status indicators */
.status-badge {
    padding: 2px 8px;
    border-radius: 9999px;
    font-size: 0.75rem;
    font-weight: 500;
}

.status-todo { background: #e2e8f0; color: #475569; }
.status-in-progress { background: #dbeafe; color: #1d4ed8; }
.status-done { background: #dcfce7; color: #16a34a; }
.status-blocked { background: #fee2e2; color: #dc2626; }

/* Priority badges */
.priority-critical { background: #fecaca; color: #991b1b; }
.priority-high { background: #fed7aa; color: #9a3412; }
.priority-medium { background: #fef08a; color: #854d0e; }
.priority-low { background: #d1fae5; color: #065f46; }

/* Work item tree */
.work-item-tree .q-tree__node--selected {
    background: rgba(99, 102, 241, 0.1);
}

/* Chat interface */
.chat-message {
    padding: 12px 16px;
    border-radius: 12px;
    max-width: 80%;
}

.chat-message.user {
    background: #6366f1;
    color: white;
    margin-left: auto;
}

.chat-message.assistant {
    background: #f1f5f9;
    color: #1e293b;
}

/* Pulse animation for loading */
.bishop-pulse {
    animation: bishop-pulse 2s infinite;
}

@keyframes bishop-pulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.5; }
}

/* Smooth transitions */
.bishop-transition {
    transition: all 0.3s ease;
}
"""


def get_custom_css() -> str:
    """Get custom CSS for Bishop UI."""
    return BISHOP_CSS


def get_bishop_icon() -> str:
    """Get Bishop icon SVG."""
    return BISHOP_ICON_SVG
