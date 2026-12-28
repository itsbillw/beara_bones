"""
Places the dbt lineage (football.lineage) for the "How this works" page's server-drawn SVG: a row
per dependency depth, raw sources at the top, with each row ordered to sit near its neighbours.

An edge that skips rows gets a lane in each row it passes (a place in the ordering, like a thin
node), so it runs between the boxes, never behind one it has nothing to do with.
"""

import functools
from dataclasses import dataclass

from football.gates import DBT_PROJECT_DIR
from football.lineage import Lineage, Node, read_lineage

CHARACTER_WIDTH = 7.3  # of the 12px monospace labels in how.css
LABEL_PADDING = 24
NODE_HEIGHT = 30
LANE_WIDTH = 12
COLUMN_GAP = 12
ROW_GAP = 46
MARGIN = 4
ORDERING_SWEEPS = 12

Slot = str | tuple[str, str, int]  # a node's id, or an edge's lane: (parent, child, row)
Point = tuple[float, float]


@dataclass(frozen=True)
class PlacedNode:
    node: Node
    layer: int
    x: float
    y: float
    width: float
    parents: list[str]  # labels, for the text version
    height: int = NODE_HEIGHT

    @property
    def text_x(self) -> float:
        return self.width / 2

    @property
    def text_y(self) -> float:
        return self.height / 2


@dataclass(frozen=True)
class PlacedEdge:
    parent: str
    child: str
    points: list[Point]  # bottom of the parent, in and out of each lane, top of the child

    @property
    def path(self) -> str:
        """The SVG path: a curve across each gap between rows, a straight line down each lane."""
        (x, y), *rest = self.points
        parts = [f"M{x:g} {y:g}"]
        for next_x, next_y in rest:
            middle = (y + next_y) / 2
            parts.append(
                f"V{next_y:g}" if next_x == x else f"C{x:g} {middle:g} {next_x:g} {middle:g} {next_x:g} {next_y:g}"
            )
            x, y = next_x, next_y
        return " ".join(parts)


@dataclass(frozen=True)
class Layout:
    width: float
    height: float
    nodes: list[PlacedNode]
    edges: list[PlacedEdge]


def _layers(parents: dict[str, list[str]], children: dict[str, list[str]]) -> dict[str, int]:
    """Each node's row: one below its furthest parent; without parents, one above its first reader."""

    @functools.cache
    def depth(name: str) -> int:  # dbt refuses cycles, so this ends
        return max((depth(parent) + 1 for parent in parents[name]), default=0)

    return {
        name: depth(name) if parents[name] else min((depth(child) for child in children[name]), default=1) - 1
        for name in parents
    }


def _order(rows: list[list[Slot]], neighbours: dict[Slot, list[Slot]]) -> None:
    """Sort each row by its neighbours' average position (the barycentre heuristic), in place."""
    position: dict[Slot, float] = {}

    def place(row: list[Slot]) -> None:
        # Centred, so a short row lines up with the middle of a long one.
        position.update({slot: index - (len(row) - 1) / 2 for index, slot in enumerate(row)})

    for row in rows:
        place(row)
    for sweep in range(ORDERING_SWEEPS):
        for row in rows if sweep % 2 == 0 else reversed(rows):
            means = {
                slot: sum(position[n] for n in neighbours[slot]) / len(neighbours[slot])
                if neighbours[slot]
                else position[slot]
                for slot in row
            }
            row.sort(key=lambda slot: (means[slot], str(slot)))
            place(row)


def layout(lineage: Lineage) -> Layout:
    parents: dict[str, list[str]] = {name: [] for name in lineage.nodes}
    children: dict[str, list[str]] = {name: [] for name in lineage.nodes}
    for parent, child in sorted(lineage.edges):
        parents[child].append(parent)
        children[parent].append(child)

    layers = _layers(parents, children)
    rows: list[list[Slot]] = [[] for _ in range(max(layers.values(), default=-1) + 1)]
    neighbours: dict[Slot, list[Slot]] = {name: [] for name in lineage.nodes}
    for name in sorted(lineage.nodes):
        rows[layers[name]].append(name)
    routes: dict[tuple[str, str], list[Slot]] = {}
    for parent, child in sorted(lineage.edges):
        lanes: list[Slot] = [(parent, child, row) for row in range(layers[parent] + 1, layers[child])]
        for row, lane in enumerate(lanes, start=layers[parent] + 1):
            rows[row].append(lane)
        route: list[Slot] = [parent, *lanes, child]
        routes[parent, child] = route
        for above, below in zip(route, route[1:], strict=False):
            neighbours.setdefault(above, []).append(below)
            neighbours.setdefault(below, []).append(above)
    _order(rows, neighbours)

    def width(slot: Slot) -> float:
        return (
            round(len(lineage.nodes[slot].label) * CHARACTER_WIDTH) + LABEL_PADDING
            if isinstance(slot, str)
            else LANE_WIDTH
        )

    row_widths = [sum(width(slot) + COLUMN_GAP for slot in row) - COLUMN_GAP for row in rows]
    widest = max(row_widths, default=0)
    left: dict[Slot, float] = {}
    for slots, row_width in zip(rows, row_widths, strict=True):
        x = MARGIN + (widest - row_width) / 2
        for slot in slots:
            left[slot] = x
            x += width(slot) + COLUMN_GAP

    def top(row: int) -> float:
        return MARGIN + row * (NODE_HEIGHT + ROW_GAP)

    nodes = [
        PlacedNode(
            node=lineage.nodes[slot],
            layer=row,
            x=left[slot],
            y=top(row),
            width=width(slot),
            parents=[lineage.nodes[parent].label for parent in parents[slot]],
        )
        for row, slots in enumerate(rows)
        for slot in slots
        if isinstance(slot, str)
    ]
    edges = []
    for (parent, child), route in routes.items():
        points: list[Point] = [(left[parent] + width(parent) / 2, top(layers[parent]) + NODE_HEIGHT)]
        for row, lane in enumerate(route[1:-1], start=layers[parent] + 1):
            x = left[lane] + LANE_WIDTH / 2
            points += [(x, top(row)), (x, top(row) + NODE_HEIGHT)]
        points.append((left[child] + width(child) / 2, top(layers[child])))
        edges.append(PlacedEdge(parent, child, points))
    return Layout(
        width=2 * MARGIN + widest,
        height=2 * MARGIN + max(len(rows) * (NODE_HEIGHT + ROW_GAP) - ROW_GAP, 0),
        nodes=nodes,
        edges=edges,
    )


def _lists_as_one(lineage: Lineage) -> Lineage:
    """The lineage with every hand-kept list (dbt seed) joined into one node, so that a new list doesn't widen it."""
    lists = Node("lists", "hand-kept lists", "seed", "csv", False)
    joined = {name: lists.id if node.kind == lists.kind else name for name, node in lineage.nodes.items()}
    return Lineage(
        nodes={joined[name]: lists if node.kind == lists.kind else node for name, node in lineage.nodes.items()},
        edges={(joined[parent], joined[child]) for parent, child in lineage.edges},
    )


@functools.cache
def project_layout() -> Layout:
    """The real project's drawing. Its files only change with a deploy, so once per process is enough."""
    return layout(_lists_as_one(read_lineage(DBT_PROJECT_DIR)))
