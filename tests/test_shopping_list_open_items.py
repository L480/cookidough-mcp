"""Checked-off shopping list items stay out of the default response (fork addition)."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast
from unittest.mock import AsyncMock, MagicMock

import pytest

from cookidough_mcp.context import AppContext
from cookidough_mcp.models import ShoppingItemSource, ShoppingList, ShoppingListItem
from cookidough_mcp.server import build_server

from ._mcp_internals import get_tool_fn

if TYPE_CHECKING:
    from cookidough_mcp.config import Settings


def _item(item_id: str, owned: bool) -> ShoppingListItem:
    source = next(iter(ShoppingItemSource))
    return ShoppingListItem(id=item_id, name=item_id, is_owned=owned, source=source)


@pytest.mark.parametrize(
    ("include_checked", "ingredients", "additional", "hidden"),
    [(False, ["a"], ["c"], 3), (True, ["a", "b"], ["c", "d", "e"], 0)],
)
async def test_checked_items_are_hidden_by_default(
    settings: Settings,
    include_checked: bool,
    ingredients: list[str],
    additional: list[str],
    hidden: int,
) -> None:
    full = ShoppingList(
        ingredient_items=[_item("a", False), _item("b", True)],
        additional_items=[_item("c", False), _item("d", True), _item("e", True)],
    )
    app = MagicMock(spec=AppContext)
    app.session = MagicMock(get_shopping_list=AsyncMock(return_value=full))
    ctx = MagicMock()
    ctx.request_context.lifespan_context = app

    tool = get_tool_fn(build_server(settings), "get_shopping_list")
    result = cast(ShoppingList, await tool(ctx, include_checked=include_checked))

    assert [i.id for i in result.ingredient_items] == ingredients
    assert [i.id for i in result.additional_items] == additional
    assert result.hidden_checked_items == hidden
