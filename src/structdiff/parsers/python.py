import ast
import hashlib
import io
import tokenize

import tree_sitter_python
from tree_sitter import Language, Node, Parser

from structdiff.models import ModuleSnapshot, Symbol, SymbolKind

_LANGUAGE = Language(tree_sitter_python.language())


def _text(node: Node) -> str:
    return (node.text or b"").decode("utf-8", errors="replace")


def _statement(node: Node) -> ast.stmt | None:
    try:
        statements = ast.parse(_text(node)).body
    except (SyntaxError, ValueError):
        return None
    return statements[0] if statements else None


def _expression(node: Node) -> str:
    try:
        return ast.unparse(ast.parse(_text(node).strip(), mode="eval"))
    except (SyntaxError, ValueError):
        return _text(node).strip()


def _parameter(argument: ast.arg, default: ast.expr | None) -> str:
    text = ast.unparse(argument)
    if default is not None:
        text += " = " + ast.unparse(default)
    return text


def _parameters(arguments: ast.arguments) -> str:
    positional = arguments.posonlyargs + arguments.args
    defaults = [None] * (len(positional) - len(arguments.defaults)) + arguments.defaults
    parameters = [
        _parameter(argument, default)
        for argument, default in zip(positional, defaults, strict=True)
    ]
    if arguments.posonlyargs:
        parameters.insert(len(arguments.posonlyargs), "/")
    if arguments.vararg is not None:
        parameters.append("*" + ast.unparse(arguments.vararg))
    elif arguments.kwonlyargs:
        parameters.append("*")
    parameters.extend(
        _parameter(argument, default)
        for argument, default in zip(
            arguments.kwonlyargs, arguments.kw_defaults, strict=True
        )
    )
    if arguments.kwarg is not None:
        parameters.append("**" + ast.unparse(arguments.kwarg))
    return "(" + ", ".join(parameters) + ")"


def _tokens(node: Node) -> tuple:
    if not node.children or node.type in {"string", "concatenated_string"}:
        return node.type, _text(node)
    return node.type, tuple(
        _tokens(child) for child in node.children if child.type != "comment"
    )


def _body_hash(node: Node, statement: ast.stmt | None) -> str:
    if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
        body = statement.body
        if ast.get_docstring(statement, clean=False) is not None:
            body = body[1:]
        normalized = ast.dump(ast.Module(body=body, type_ignores=[]))
    else:
        normalized = repr(_tokens(node))
    return hashlib.sha256(normalized.encode()).hexdigest()


def _imports(node: Node) -> list[str]:
    statement = _statement(node)
    if isinstance(statement, ast.Import):
        return [alias.name for alias in statement.names]
    if isinstance(statement, ast.ImportFrom):
        prefix = "." * statement.level
        if statement.module:
            prefix += statement.module + "."
        return [prefix + alias.name for alias in statement.names]
    return []


def _symbol(node: Node, *, in_class: bool = False) -> Symbol | None:
    decorators = []
    if node.type == "decorated_definition":
        decorators = [
            "@" + _expression(child.named_children[0])
            for child in node.named_children
            if child.type == "decorator" and child.named_children
        ]
        definition = node.child_by_field_name("definition")
        if definition is None:
            return None
        node = definition

    if in_class and node.type == "expression_statement":
        statement = _statement(node)
        if isinstance(statement, ast.AnnAssign) and isinstance(
            statement.target, ast.Name
        ):
            signature = ast.unparse(statement.annotation)
            if statement.value is not None:
                signature += " = " + ast.unparse(statement.value)
            return Symbol(
                name=statement.target.id,
                kind=SymbolKind.FIELD,
                signature=signature,
                decorators=[],
                body_hash="",
                children=[],
            )

    if node.type not in {"class_definition", "function_definition"}:
        return None

    name = node.child_by_field_name("name")
    body = node.child_by_field_name("body")
    if name is None or body is None:
        return None

    statement = _statement(node)
    children = []
    signature = None
    type_parameters = node.child_by_field_name("type_parameters")
    type_prefix = ""
    if type_parameters is not None:
        if isinstance(statement, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            type_prefix = "[" + ", ".join(map(ast.unparse, statement.type_params)) + "]"
        else:
            type_prefix = _text(type_parameters)

    if node.type == "class_definition":
        kind = SymbolKind.CLASS
        bases = node.child_by_field_name("superclasses")
        if isinstance(statement, ast.ClassDef):
            arguments = [ast.unparse(base) for base in statement.bases]
            arguments.extend(ast.unparse(keyword) for keyword in statement.keywords)
            if arguments:
                signature = "(" + ", ".join(arguments) + ")"
        elif bases is not None:
            signature = _text(bases)
        if type_prefix:
            signature = type_prefix + (signature or "")
        children = [
            symbol
            for child in body.named_children
            if (symbol := _symbol(child, in_class=True)) is not None
        ]
    else:
        kind = SymbolKind.METHOD if in_class else SymbolKind.FUNCTION
        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
            signature = _parameters(statement.args)
            if statement.returns is not None:
                signature += " -> " + ast.unparse(statement.returns)
        else:
            parameters = node.child_by_field_name("parameters")
            returns = node.child_by_field_name("return_type")
            signature = _text(parameters) if parameters is not None else "()"
            if returns is not None:
                signature += " -> " + _text(returns)
        signature = type_prefix + signature
        if any(child.type == "async" for child in node.children):
            signature = "async " + signature

    return Symbol(
        name=_text(name),
        kind=kind,
        signature=signature,
        decorators=decorators,
        body_hash=_body_hash(body, statement) if kind != SymbolKind.CLASS else "",
        children=children,
    )


class PythonParser:
    def parse(self, path: str, source: bytes) -> ModuleSnapshot:
        try:
            encoding, _ = tokenize.detect_encoding(io.BytesIO(source).readline)
            source = source.decode(encoding).encode("utf-8")
        except (SyntaxError, UnicodeError):
            pass

        root = Parser(_LANGUAGE).parse(source).root_node
        imports = []
        symbols = []
        for child in root.named_children:
            if child.type in {
                "import_statement",
                "import_from_statement",
                "future_import_statement",
            }:
                imports.extend(_imports(child))
            elif (symbol := _symbol(child)) is not None:
                symbols.append(symbol)

        return ModuleSnapshot(path=path, imports=imports, symbols=symbols)
