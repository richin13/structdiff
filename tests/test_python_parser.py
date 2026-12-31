from structdiff.models import SymbolKind
from structdiff.parsers import get_parser
from structdiff.parsers.python import PythonParser


def test_extracts_imports_and_symbols():
    source = b"""
import stripe as payment, os.path
from billing.models import (Subscription, Invoice as Bill)
from .. import accounts
from .receipts import *

@registered("billing")
class BillingService(Base, metaclass=Registry):
    count: int = 1
    customer_id: str | None
    ignored = 0

    @classmethod
    async def charge(cls, user_id: str, *, amount: int = 1) -> Receipt:
        return await process(user_id, amount)

def initialize() -> None:
    pass
"""
    parser = get_parser("billing/service.py")
    assert parser is not None
    snapshot = parser.parse("billing/service.py", source)

    assert snapshot.path == "billing/service.py"
    assert snapshot.imports == [
        "stripe",
        "os.path",
        "billing.models.Subscription",
        "billing.models.Invoice",
        "..accounts",
        ".receipts.*",
    ]
    service, initialize = snapshot.symbols
    assert (service.name, service.kind, service.signature) == (
        "BillingService",
        SymbolKind.CLASS,
        "(Base, metaclass=Registry)",
    )
    assert service.decorators == ["@registered('billing')"]

    count, customer_id, charge = service.children
    assert (count.name, count.kind, count.signature) == (
        "count",
        SymbolKind.FIELD,
        "int = 1",
    )
    assert (customer_id.name, customer_id.signature) == ("customer_id", "str | None")
    assert (charge.name, charge.kind, charge.signature) == (
        "charge",
        SymbolKind.METHOD,
        "async (cls, user_id: str, *, amount: int = 1) -> Receipt",
    )
    assert charge.decorators == ["@classmethod"]
    assert (initialize.name, initialize.kind, initialize.signature) == (
        "initialize",
        SymbolKind.FUNCTION,
        "() -> None",
    )


def test_normalizes_function_signatures_and_bodies():
    first = b"""
def foo(a:int=1):
    \"Old docstring.\"
    if a:
        return (a+1)
    return 0
"""
    formatted = b"""
def foo(
        a: int = 1,  # default
):
  \"New docstring.\"
  if a:
      # offset
      return a + 1
  return 0
"""
    changed = formatted.replace(b"      return a + 1", b"      pass\n  return a + 1")
    parser = PythonParser()
    original, equivalent, different = [
        parser.parse("file.py", source).symbols[0]
        for source in (first, formatted, changed)
    ]
    assert original.signature == equivalent.signature == "(a: int = 1)"
    assert original.body_hash == equivalent.body_hash
    assert original.body_hash != different.body_hash


def test_rejects_unsupported_extension():
    assert get_parser("billing/service.ts") is None
