# Bishop - Claude Code Instructions

Project management integration hub with AI-powered methodology enforcement.

## Project Philosophy

Bishop acts as a "preacher" inferring the best path forward. Like a bishop advising a king in chess, it guides users toward optimal project management decisions through structured workflows and intelligent automation.

**Core Principles**:
- Evidence-based decisions over assumptions
- Structured methodology over ad-hoc development
- Quality gates at every stage
- Automatic code review enforcement

---

## Development Workflow

### Task Phases

Every task follows the 5-phase lifecycle. When implementing features, organize work by phase:

```
RESEARCH → SCAFFOLD → BUILD → TEST → INTEGRATE
```

| Phase | Purpose | Activities |
|-------|---------|------------|
| **RESEARCH** | Investigation and analysis | Explore existing code, identify patterns, research best practices |
| **SCAFFOLD** | Project structure setup | Create files, set up directories, configure dependencies |
| **BUILD** | Core implementation | Write the actual feature code |
| **TEST** | Testing and validation | Unit tests, integration tests, manual verification |
| **INTEGRATE** | Integration and deployment | Documentation, PR creation, code review |

**Example Task Breakdown**:
```python
# For a "User Authentication" feature:
tasks = [
    Task(name="Research: auth patterns", phase=TaskPhase.RESEARCH),
    Task(name="Set up auth module structure", phase=TaskPhase.SCAFFOLD),
    Task(name="Implement: login flow", phase=TaskPhase.BUILD),
    Task(name="Write unit tests", phase=TaskPhase.TEST),
    Task(name="Update documentation", phase=TaskPhase.INTEGRATE),
]
```

### Epic Hierarchy

Organize large work efforts using the 3-level epic hierarchy:

```
SYSTEM > FEATURE > COMPONENT
```

| Level | Scope | Example |
|-------|-------|---------|
| **SYSTEM** | Massive system-wide changes | "Database Migration to PostgreSQL" |
| **FEATURE** | End-to-end feature work | "User Authentication System" |
| **COMPONENT** | Focused component work | "Login Form Component" |

**When to Use Each Level**:
- `SYSTEM`: Infrastructure overhauls, major architectural changes, cross-cutting concerns
- `FEATURE`: User-facing features, complete workflows, API endpoints with consumers
- `COMPONENT`: UI components, single modules, isolated utilities

---

## User Story Standards

### Story Format

All stories MUST follow this format:

```
As a [developer|data scientist|user],
I want [specific capability],
So that [business value].
```

### Definition of Done (DoD)

Every story requires completion of ALL DoD items:

- [ ] Code complete and follows project conventions
- [ ] Unit tests written and passing (>80% coverage)
- [ ] Functional/integration tests passing
- [ ] Documentation updated
- [ ] Code reviewed (via CodeRabbit)
- [ ] Merged to main branch

---

## PR Methodology & Code Review

### Automatic Code Review with CodeRabbit

Bishop integrates with CodeRabbit for automatic PR reviews. Reviews are triggered automatically when PRs are created.

**Review Flow**:
1. Create PR on GitHub
2. CodeRabbit automatically analyzes changes
3. Review issues are categorized by severity:
   - `CRITICAL`: Security vulnerabilities, data loss risks → Must fix before merge
   - `HIGH`: Significant bugs, performance issues → Should fix before merge
   - `MEDIUM`: Code quality issues → Consider fixing
   - `LOW`: Style suggestions → Optional
   - `INFO`: Informational comments → No action required

**Configuration**:
```bash
# .env
CODERABBIT_API_KEY=your-api-key
CODERABBIT_AUTO_REVIEW=true
```

### PR Creation Checklist

Before creating a PR:

1. **Tests Pass**: Run `pytest` - all tests must pass
2. **Lint Clean**: Run `ruff check src/` - no errors
3. **Type Check**: Run `mypy src/` - no type errors
4. **Coverage**: Maintain >80% test coverage for new code
5. **Documentation**: Update relevant docs/docstrings

### PR Description Template

```markdown
## Summary
[1-3 bullet points describing the change]

## Changes
- [List of specific changes made]

## Test Plan
- [ ] Unit tests added/updated
- [ ] Integration tests added/updated
- [ ] Manual testing completed

## Definition of Done
- [ ] Code follows project conventions
- [ ] Tests passing (>80% coverage)
- [ ] Documentation updated
- [ ] CodeRabbit review addressed
```

---

## Code Organization

### Directory Structure

```
src/bishop/
├── models/           # Data models (Pydantic)
│   ├── work_item.py  # WorkItem, Task, TaskPhase, EpicLevel
│   └── tags.py       # Tag, TagSet, DomainTag, EffortTag
├── services/         # Business logic
│   ├── methodology_service.py  # Story/task generation
│   ├── code_review_service.py  # CodeRabbit integration
│   └── git_service.py          # Git operations
├── adapters/         # PM tool integrations
│   ├── beads/        # Primary storage
│   ├── github_projects/
│   ├── jira/
│   └── azure_devops/
├── ui/               # NiceGUI frontend
└── claude_executor/  # Claude Code execution
```

### Tagging System

Use categorical tags to organize and filter work items:

**Domain Tags** (technical area):
- `backend`, `frontend`, `infra`, `api`, `auth`
- `security`, `database`, `ui`, `testing`, `docs`

**Effort Tags** (size estimation):
| Tag | Time | Story Points |
|-----|------|--------------|
| `XS` | < 1 hour | 1 |
| `S` | 1-4 hours | 2 |
| `M` | 4-8 hours | 3 |
| `L` | 1-3 days | 5 |
| `XL` | 3+ days | 8 |

**Usage Example**:
```python
tag_set = TagSet()
tag_set.add_domain(DomainTag.BACKEND)
tag_set.add_domain(DomainTag.API)
tag_set.add_effort(EffortTag.M)
```

---

## Testing Requirements

### Test Structure

```
tests/
├── unit/           # Unit tests for individual components
├── integration/    # Integration tests for service interactions
└── e2e/            # End-to-end tests for full workflows
```

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src/bishop --cov-report=term-missing

# Run specific test file
pytest tests/unit/test_methodology_service.py

# Run tests matching pattern
pytest -k "test_task"
```

### Test Conventions

1. **Naming**: `test_<function_name>_<scenario>`
2. **Structure**: Arrange → Act → Assert
3. **Async Tests**: Use `@pytest.mark.asyncio` decorator
4. **Mocking**: Use `unittest.mock` or `pytest-mock`

**Example Test**:
```python
class TestTaskPhase:
    def test_ordered_phases_returns_correct_sequence(self):
        """Test phases are returned in correct lifecycle order."""
        phases = TaskPhase.ordered_phases()

        assert phases[0] == TaskPhase.RESEARCH
        assert phases[-1] == TaskPhase.INTEGRATE
        assert len(phases) == 5
```

---

## Common Commands

```bash
# Development
pip install -e ".[dev]"    # Install with dev dependencies
pytest                      # Run tests
ruff check src/            # Lint
mypy src/                  # Type check

# Beads (issue tracking)
bd ready                   # Show unblocked tasks
bd create "Title" -t task  # Create task
bd done bd-xxx             # Mark complete

# Git workflow
git checkout -b feature/xxx
git add . && git commit -m "feat: description"
git push -u origin feature/xxx
gh pr create               # Create PR (triggers CodeRabbit review)
```

---

## Implementation Patterns

### Creating New Features

1. **Plan First**: Use `MethodologyService.create_feature_plan()`
2. **Generate Tasks**: Use `generate_tasks_for_story()` for phased tasks
3. **Tag Appropriately**: Add domain and effort tags
4. **Track Progress**: Update task status as you work

### Service Pattern

```python
class MyService:
    """Services encapsulate business logic."""

    def __init__(self, dependency: Optional[Dependency] = None):
        self._dependency = dependency or Dependency()

    async def perform_action(self, input: Input) -> Output:
        """Document public methods with docstrings."""
        # Implementation
        pass
```

### Model Pattern

```python
class MyModel(BaseModel):
    """Models use Pydantic for validation."""

    id: str = Field(default_factory=lambda: str(uuid4())[:8])
    name: str = Field(..., min_length=1)
    status: Status = Status.PENDING

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Name cannot be empty")
        return v.strip()
```

---

## Quality Standards

### Code Quality Checklist

- [ ] Functions are small and focused (single responsibility)
- [ ] Type hints on all function signatures
- [ ] Docstrings on public classes and methods
- [ ] No hardcoded values (use config or constants)
- [ ] Error handling with specific exceptions
- [ ] Logging for important operations

### Security Considerations

- Never commit secrets (use `.env` files)
- Validate all user input
- Use parameterized queries for database operations
- Apply principle of least privilege
- Review CodeRabbit security findings carefully

---

## Getting Help

- **Project Structure**: See `README.md`
- **API Reference**: Check docstrings in `src/bishop/`
- **Design Patterns**: Reference [refactoring.guru](https://refactoring.guru)
- **Beads Documentation**: See [Beads GitHub](https://github.com/steveyegge/beads)
