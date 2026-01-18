#!/usr/bin/env bash
# Bishop Setup Script
# Installs Beads and project dependencies

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

echo "=== Bishop Setup ==="
echo ""

# Detect OS
OS="$(uname -s)"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if command exists
command_exists() {
    command -v "$1" &> /dev/null
}

# Install Beads
install_beads() {
    log_info "Checking for Beads (bd) installation..."

    if command_exists bd; then
        log_info "Beads is already installed: $(bd --version 2>/dev/null || echo 'version unknown')"
        return 0
    fi

    log_info "Installing Beads..."

    case "$OS" in
        Darwin)
            if command_exists brew; then
                log_info "Installing via Homebrew..."
                brew tap steveyegge/beads 2>/dev/null || true
                brew install bd
            elif command_exists npm; then
                log_info "Installing via npm..."
                npm install -g @beads/bd
            else
                log_error "Neither Homebrew nor npm found. Please install one of them first."
                exit 1
            fi
            ;;
        Linux)
            if command_exists npm; then
                log_info "Installing via npm..."
                npm install -g @beads/bd
            elif command_exists go; then
                log_info "Installing via Go..."
                go install github.com/steveyegge/beads/cmd/bd@latest
            else
                log_error "Neither npm nor Go found. Please install one of them first."
                exit 1
            fi
            ;;
        *)
            log_error "Unsupported OS: $OS"
            exit 1
            ;;
    esac

    if command_exists bd; then
        log_info "Beads installed successfully!"
    else
        log_error "Beads installation failed. Please install manually."
        exit 1
    fi
}

# Install Python dependencies
install_python_deps() {
    log_info "Checking Python installation..."

    if ! command_exists python3; then
        log_error "Python 3 is not installed. Please install Python 3.11 or later."
        exit 1
    fi

    PYTHON_VERSION=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
    log_info "Found Python $PYTHON_VERSION"

    # Check for minimum version (3.11)
    if python3 -c 'import sys; exit(0 if sys.version_info >= (3, 11) else 1)'; then
        log_info "Python version is compatible"
    else
        log_warn "Python 3.11+ is recommended. You have $PYTHON_VERSION"
    fi

    log_info "Installing Bishop in development mode..."
    cd "$PROJECT_ROOT"

    # Create virtual environment if it doesn't exist
    if [ ! -d ".venv" ]; then
        log_info "Creating virtual environment..."
        python3 -m venv .venv
    fi

    # Activate virtual environment
    source .venv/bin/activate

    # Upgrade pip
    pip install --upgrade pip

    # Install project with dev dependencies
    pip install -e ".[dev]"

    log_info "Python dependencies installed successfully!"
}

# Initialize Beads in project
init_beads() {
    log_info "Initializing Beads in project..."

    cd "$PROJECT_ROOT"

    if [ -d ".beads" ]; then
        log_info "Beads already initialized in this project"
        return 0
    fi

    bd init
    log_info "Beads initialized successfully!"
}

# Initialize Git repository
init_git() {
    log_info "Checking Git repository..."

    cd "$PROJECT_ROOT"

    if [ -d ".git" ]; then
        log_info "Git repository already exists"
        return 0
    fi

    log_info "Initializing Git repository..."
    git init
    log_info "Git repository initialized!"
}

# Create .env file from example if it doesn't exist
setup_env() {
    log_info "Setting up environment configuration..."

    cd "$PROJECT_ROOT"

    if [ -f ".env" ]; then
        log_info ".env file already exists"
        return 0
    fi

    if [ -f ".env.example" ]; then
        cp .env.example .env
        log_warn "Created .env from .env.example - please update with your actual values!"
    else
        log_error ".env.example not found!"
        exit 1
    fi
}

# Main setup flow
main() {
    log_info "Starting Bishop setup..."
    echo ""

    # Step 1: Install Beads
    install_beads
    echo ""

    # Step 2: Initialize Git
    init_git
    echo ""

    # Step 3: Install Python dependencies
    install_python_deps
    echo ""

    # Step 4: Setup environment
    setup_env
    echo ""

    # Step 5: Initialize Beads
    init_beads
    echo ""

    log_info "=== Setup Complete ==="
    echo ""
    echo "Next steps:"
    echo "  1. Update .env with your API keys"
    echo "  2. Activate the virtual environment: source .venv/bin/activate"
    echo "  3. Run the application: python -m bishop"
    echo "  4. Or run with Docker: docker-compose up"
    echo ""
    echo "Verify Beads is working: bd ready"
    echo ""
}

main "$@"
