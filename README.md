# Bishop

**Project Management Integration Hub** - Connect PM tools with Claude Code intelligence for automated story generation and project management.

Like a bishop advising a king in chess, Bishop infers your intent and guides you toward the best path forward for your projects.

## Features

- **Multi-PM Integration**: Connect to Beads, GitHub Projects, Jira, and Azure DevOps
- **Claude Code Intelligence**: AI-powered story generation and methodology planning
- **Bishop Methodology**: Structured approach to feature development
  - Research best practices before implementation
  - Plan using design patterns from [refactoring.guru](https://refactoring.guru)
  - Test-first with unit and functional tests
  - Implement with minimal, focused stories
- **Three-Tab Workflow**:
  - **Import**: Connect to PM systems and import work items
  - **Process**: Interact with Claude Code to generate stories
  - **Launch**: Export work items to target systems
- **Commit-Based Documentation**: Auto-generate docs from git history

## Quick Start

### Prerequisites

- Python 3.11+
- Docker (optional, for containerized deployment)
- [Beads CLI](https://github.com/steveyegge/beads) (installed automatically by setup script)

### Installation

```bash
# Clone the repository
git clone https://github.com/bishop-pm/bishop.git
cd bishop

# Run setup script (installs Beads and dependencies)
./scripts/setup.sh

# Or manually:
# 1. Install Beads
brew tap steveyegge/beads && brew install bd
# Or: npm install -g @beads/bd

# 2. Create virtual environment
python -m venv .venv
source .venv/bin/activate

# 3. Install Bishop
pip install -e ".[dev]"

# 4. Copy and configure environment
cp .env.example .env
# Edit .env with your API keys

# 5. Initialize Beads
bd init
```

### Running

```bash
# Activate virtual environment
source .venv/bin/activate

# Run Bishop
python -m bishop

# Or with Docker
docker-compose up
```

Open http://localhost:8000 in your browser.

## Configuration

Copy `.env.example` to `.env` and configure:

```bash
# Required
BISHOP_SECRET_KEY=your-32-char-secret-key
ANTHROPIC_API_KEY=your-anthropic-key

# Optional - PM Integrations
GITHUB_TOKEN=your-github-token
JIRA_BASE_URL=https://your-domain.atlassian.net
JIRA_EMAIL=your-email
JIRA_API_TOKEN=your-jira-token
```

## The Bishop Methodology

Bishop enforces a structured approach to feature development:

### User Story Format

All stories follow the standard format:

```
As a [developer|data scientist|user],
I want [specific capability],
So that [business value].
```

### Definition of Done

Every story includes a DoD checklist:
- [ ] Code complete and follows project conventions
- [ ] Unit tests written and passing (>80% coverage)
- [ ] Functional/integration tests passing
- [ ] Documentation updated
- [ ] Code reviewed
- [ ] Merged to main branch

### Feature Process

1. **Research** - Use Claude Code to identify the best methodology
2. **Plan** - Design using patterns from refactoring.guru
3. **Test** - Write tests first (unit + functional)
4. **Implement** - Minimal implementation with focused tasks

## Architecture

```
bishop/
├── src/bishop/
│   ├── ui/              # NiceGUI frontend (Import, Process, Launch tabs)
│   ├── adapters/        # PM tool integrations (Beads, GitHub, Jira, ADO)
│   ├── claude_executor/ # Secure Claude Code execution
│   ├── services/        # Business logic
│   └── models/          # Data models
├── docker/              # Docker configuration
├── tests/               # Test suite
└── scripts/             # Setup and utility scripts
```

## Beads Integration

Bishop uses [Beads](https://github.com/steveyegge/beads) as the primary storage layer:

- Git-backed persistence in `.beads/issues.jsonl`
- Hash-based IDs prevent merge conflicts
- Dependency graph for blocking relationships
- Semantic summarization for context efficiency

```bash
# View ready-to-work items
bd ready

# Create an epic
bd create "User Authentication" -t epic -p 1

# Add a story
bd create "Implement login flow" -t task --parent bd-xxx
```

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Run linter
ruff check src/

# Type checking
mypy src/
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes following the Bishop methodology
4. Write tests
5. Submit a pull request

## License

MIT License - See [LICENSE](LICENSE) for details.

## Acknowledgments

- [Beads](https://github.com/steveyegge/beads) by Steve Yegge - Git-backed issue tracker for AI agents
- [NiceGUI](https://nicegui.io/) - Python UI framework
- [refactoring.guru](https://refactoring.guru) - Design patterns reference
