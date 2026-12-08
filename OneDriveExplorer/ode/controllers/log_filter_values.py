"""Available-value calculations for ODL log column filters."""
from __future__ import annotations

from collections.abc import Callable

import pandas as pd

from .log_table_data import (
    FilterCondition,
    FilterNode,
    clone_filter_node,
    filter_positions,
    prune_empty_filter_groups,
    remove_filter_conditions,
)


def filter_tree_excluding_column(root: FilterNode | None, column: str) -> FilterNode | None:
    """Clone *root* and remove conditions targeting *column*."""
    if root is None:
        return None

    cloned = clone_filter_node(root)
    if isinstance(cloned, FilterCondition):
        return None if cloned.column == column else cloned

    remove_filter_conditions(cloned, column=column)
    prune_empty_filter_groups(cloned)
    return cloned if cloned.children else None


def available_column_values(
    dataframe: pd.DataFrame,
    column: str,
    query: str = "",
    *,
    filter_tree: FilterNode | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> list[str]:
    """Return values possible under the current quick/structured filters.

    The target column's own structured filter is ignored so an existing column
    filter can be revised, while all other active filters continue to constrain
    the value list.
    """
    if column not in dataframe.columns or dataframe.empty:
        return []

    positions = filter_positions(
        dataframe,
        query,
        filter_tree=filter_tree_excluding_column(filter_tree, column),
        cancelled=cancelled,
    )
    if cancelled is not None and cancelled():
        return []

    series = dataframe.iloc[positions][column]
    try:
        normalized = series.astype("string").fillna("")
    except (TypeError, ValueError):
        normalized = series.astype(str).fillna("")

    return ["" if pd.isna(value) else str(value) for value in pd.unique(normalized)]
