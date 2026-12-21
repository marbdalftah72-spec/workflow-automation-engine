"""Safe condition expressions evaluated with the ast module (no eval)."""
from __future__ import annotations

import ast
import operator

from .errors import ConditionError
from .variables import resolve
from .errors import TemplateError

_COMPARE = {
    ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
    ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge,
    ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b,
    ast.Is: operator.is_, ast.IsNot: operator.is_not,
}
_BINOP = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
          ast.Div: operator.truediv, ast.Mod: operator.mod, ast.FloorDiv: operator.floordiv}
_FUNCS = {"len": len, "abs": abs, "min": min, "max": max, "str": str,
          "int": int, "float": float, "bool": bool, "lower": lambda s: str(s).lower(),
          "upper": lambda s: str(s).upper()}


def _dotted(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return None


def _eval(node, context):
    if isinstance(node, ast.Expression):
        return _eval(node.body, context)
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, (ast.Name, ast.Attribute)):
        name = _dotted(node)
        if name is None:
            raise ConditionError("unsupported name expression")
        if name in ("true", "True"):
            return True
        if name in ("false", "False"):
            return False
        if name in ("null", "None"):
            return None
        try:
            return resolve(name, context)
        except TemplateError as exc:
            raise ConditionError(str(exc)) from exc
    if isinstance(node, ast.BoolOp):
        values = [_eval(v, context) for v in node.values]
        return all(values) if isinstance(node.op, ast.And) else any(values)
    if isinstance(node, ast.UnaryOp):
        value = _eval(node.operand, context)
        if isinstance(node.op, ast.Not):
            return not value
        if isinstance(node.op, ast.USub):
            return -value
        if isinstance(node.op, ast.UAdd):
            return +value
        raise ConditionError("unsupported unary operator")
    if isinstance(node, ast.Compare):
        left = _eval(node.left, context)
        for op, comparator in zip(node.ops, node.comparators):
            right = _eval(comparator, context)
            func = _COMPARE.get(type(op))
            if func is None:
                raise ConditionError("unsupported comparison")
            try:
                if not func(left, right):
                    return False
            except TypeError as exc:
                raise ConditionError(str(exc)) from exc
            left = right
        return True
    if isinstance(node, ast.BinOp):
        func = _BINOP.get(type(node.op))
        if func is None:
            raise ConditionError("unsupported arithmetic operator")
        try:
            return func(_eval(node.left, context), _eval(node.right, context))
        except (TypeError, ZeroDivisionError) as exc:
            raise ConditionError(str(exc)) from exc
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in _FUNCS:
            raise ConditionError("only whitelisted functions may be called")
        if node.keywords:
            raise ConditionError("keyword arguments are not supported")
        return _FUNCS[node.func.id](*[_eval(a, context) for a in node.args])
    if isinstance(node, (ast.List, ast.Tuple)):
        return [_eval(e, context) for e in node.elts]
    if isinstance(node, ast.Dict):
        return {_eval(k, context): _eval(v, context)
                for k, v in zip(node.keys, node.values)}
    if isinstance(node, ast.IfExp):
        branch = node.body if _eval(node.test, context) else node.orelse
        return _eval(branch, context)
    raise ConditionError(f"unsupported expression: {type(node).__name__}")


def evaluate(condition, context):
    """Evaluate a condition string; empty/None conditions are True."""
    if condition is None or (isinstance(condition, str) and not condition.strip()):
        return True
    if isinstance(condition, bool):
        return condition
    try:
        tree = ast.parse(str(condition), mode="eval")
    except SyntaxError as exc:
        raise ConditionError(f"invalid condition {condition!r}: {exc.msg}") from exc
    return bool(_eval(tree, context or {}))


def validate_condition(condition):
    """Return an error string, or None if the condition parses."""
    if not condition:
        return None
    try:
        ast.parse(str(condition), mode="eval")
        return None
    except SyntaxError as exc:
        return f"invalid condition {condition!r}: {exc.msg}"
