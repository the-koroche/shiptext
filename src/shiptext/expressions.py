from __future__ import annotations

import ast
import math
import operator


_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def evaluate_expression(
    expression: int | float | str,
    width: int,
    height: int,
    *,
    variables: dict[str, int] | None = None,
) -> int:
    """Evaluate a numeric value or a restricted arithmetic expression."""
    if isinstance(expression, bool):
        raise ValueError("viewport values must be numbers or arithmetic expressions")
    if isinstance(expression, (int, float)):
        result = expression
    elif isinstance(expression, str):
        try:
            tree = ast.parse(expression, mode="eval")
        except SyntaxError as error:
            raise ValueError(f"invalid viewport expression {expression!r}") from error
        if sum(1 for _ in ast.walk(tree)) > 64:
            raise ValueError("viewport expression is too complex")

        names = {"width": width, "height": height}
        if variables:
            names.update(variables)

        def visit(node):
            if isinstance(node, ast.Expression):
                return visit(node.body)
            if isinstance(node, ast.Constant) and type(node.value) in (int, float):
                return node.value
            if isinstance(node, ast.Name):
                if node.id in names:
                    return names[node.id]
                raise ValueError(f"unknown variable in viewport expression: {node.id}")
            if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
                return _OPERATORS[type(node.op)](visit(node.left), visit(node.right))
            if isinstance(node, ast.UnaryOp) and type(node.op) in _OPERATORS:
                return _OPERATORS[type(node.op)](visit(node.operand))
            raise ValueError(f"unsupported syntax in viewport expression {expression!r}")

        try:
            result = visit(tree)
        except (ArithmeticError, OverflowError) as error:
            raise ValueError(f"cannot evaluate viewport expression {expression!r}: {error}") from error
    else:
        raise ValueError("viewport values must be numbers or arithmetic expressions")

    if isinstance(result, bool) or not isinstance(result, (int, float)):
        raise ValueError("viewport expression must produce a finite number")
    if abs(result) > 1_000_000:
        raise ValueError("viewport value exceeds the supported range")
    if not math.isfinite(result):
        raise ValueError("viewport expression must produce a finite number")
    return int(result)


def validate_expression(expression: int | float | str, name: str) -> None:
    variables = {"rwidth": 80, "rheight": 24, "x": 0, "y": 0}
    try:
        evaluate_expression(expression, 80, 24, variables=variables)
    except ValueError as error:
        raise ValueError(f"{name}: {error}") from error
