"""Dependency graph utilities: topological order, layers, cycle checks."""
from __future__ import annotations

from collections import defaultdict, deque

from .errors import CycleError, ValidationError


def dependents_map(steps):
    result = defaultdict(list)
    for step in steps:
        for dep in step.depends_on:
            result[dep].append(step.id)
    return dict(result)


def find_cycle(steps):
    """Return one cycle as a list of ids, or None."""
    by_id = {s.id: s for s in steps}
    state = {}  # 0 unvisited, 1 visiting, 2 done
    stack = []

    def visit(step_id):
        state[step_id] = 1
        stack.append(step_id)
        for dep in by_id[step_id].depends_on:
            if dep not in by_id:
                continue
            if state.get(dep, 0) == 1:
                return stack[stack.index(dep):] + [dep]
            if state.get(dep, 0) == 0:
                found = visit(dep)
                if found:
                    return found
        stack.pop()
        state[step_id] = 2
        return None

    for step in steps:
        if state.get(step.id, 0) == 0:
            found = visit(step.id)
            if found:
                return found
    return None


def topological_sort(steps):
    """Kahn's algorithm; preserves declaration order among ready steps."""
    ids = [s.id for s in steps]
    known = set(ids)
    for step in steps:
        for dep in step.depends_on:
            if dep not in known:
                raise ValidationError(f"step {step.id!r} depends on unknown step {dep!r}")
    cycle = find_cycle(steps)
    if cycle:
        raise CycleError("dependency cycle: " + " -> ".join(cycle))
    indegree = {s.id: len(s.depends_on) for s in steps}
    dependents = dependents_map(steps)
    by_id = {s.id: s for s in steps}
    queue = deque([sid for sid in ids if indegree[sid] == 0])
    ordered = []
    while queue:
        sid = queue.popleft()
        ordered.append(by_id[sid])
        for nxt in dependents.get(sid, []):
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                queue.append(nxt)
    if len(ordered) != len(steps):  # defensive; find_cycle already guards
        raise CycleError("dependency cycle detected")
    return ordered


def layers(steps):
    """Group steps into parallelizable layers (list of lists of Step)."""
    ordered = topological_sort(steps)
    depth = {}
    for step in ordered:
        depth[step.id] = 0 if not step.depends_on else 1 + max(depth[d] for d in step.depends_on)
    grouped = defaultdict(list)
    for step in ordered:
        grouped[depth[step.id]].append(step)
    return [grouped[i] for i in sorted(grouped)]


def ancestors(steps, step_id):
    by_id = {s.id: s for s in steps}
    seen, stack = set(), list(by_id[step_id].depends_on) if step_id in by_id else []
    while stack:
        cur = stack.pop()
        if cur not in seen and cur in by_id:
            seen.add(cur)
            stack.extend(by_id[cur].depends_on)
    return seen


def descendants(steps, step_id):
    dependents = dependents_map(steps)
    seen, stack = set(), list(dependents.get(step_id, []))
    while stack:
        cur = stack.pop()
        if cur not in seen:
            seen.add(cur)
            stack.extend(dependents.get(cur, []))
    return seen


def roots(steps):
    return [s for s in steps if not s.depends_on]


def leaves(steps):
    depended = {dep for s in steps for dep in s.depends_on}
    return [s for s in steps if s.id not in depended]
