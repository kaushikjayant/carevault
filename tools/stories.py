"""User stories for the CareVault board. Tuple: (title, column, story points, description, tags). Epics live in stories_*.py."""
COLUMNS = ["Backlog", "Ready", "In progress", "Review / test", "Done"]
D, B, R = "Done", "Backlog", "Ready"


def s(title, col, pts, who, want, why, accept, tags=()):
    mark = "x" if col == D else " "
    body = f"**As a** {who}\n**I want** {want}\n**So that** {why}\n\n**Acceptance criteria**\n" + "\n".join(f"- [{mark}] {a}" for a in accept)
    return (title, col, pts, body, list(tags))


from stories_a import EPIC_A   # noqa: E402
from stories_b import EPIC_B   # noqa: E402
from stories_c import EPIC_C   # noqa: E402

EPICS = {**EPIC_A, **EPIC_B, **EPIC_C}
from stories_d import EXTRA   # noqa: E402
for _k, _v in EXTRA.items():
    EPICS[_k] = EPICS[_k] + _v
