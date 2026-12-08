"""Data operations for large ODL log tables.

These helpers deliberately contain no Tk or PandasTable dependencies so filtering
and sorting can run on worker threads and be regression-tested independently.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from fnmatch import translate as glob_translate
import time

import numpy as np
import pandas as pd


COLUMN_FILTER_OPERATORS = (
    "Equals",
    "Does not equal",
    "Contains",
    "Does not contain",
    "Is like",
    "Is not like",
    "Begins with",
    "Ends with",
    "Is greater than",
    "Is greater than or equal to",
    "Is less than",
    "Is less than or equal to",
)


def _string_series(series: pd.Series) -> pd.Series:
    try:
        return series.astype("string").fillna("")
    except (TypeError, ValueError):
        return series.astype(str).fillna("")


def _comparison_series(series: pd.Series, value: str):
    """Return a comparable series/value pair.

    Numeric comparison is preferred when the filter text is numeric and the
    column contains numeric values.  Datetime comparison is used next when the
    filter text and at least one column value can be parsed as a timestamp.
    Everything else falls back to case-insensitive lexical comparison.
    """
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = None

    if number is not None:
        numeric = pd.to_numeric(series, errors="coerce")
        if numeric.notna().any():
            return numeric, number

    try:
        target_time = pd.to_datetime(value, errors="raise")
    except (TypeError, ValueError, OverflowError):
        target_time = None

    if target_time is not None:
        datetimes = pd.to_datetime(series, errors="coerce")
        if datetimes.notna().any():
            return datetimes, target_time

    strings = _string_series(series).str.casefold()
    return strings, str(value).casefold()


def column_filter_mask(series: pd.Series, operator: str, value: str) -> np.ndarray:
    """Return a boolean mask for one Timeline-Explorer-style column filter."""
    operator = str(operator or "").strip()
    value = "" if value is None else str(value)
    strings = _string_series(series)
    folded = strings.str.casefold()
    needle = value.casefold()

    if operator == "Equals":
        result = folded.eq(needle)
    elif operator == "Does not equal":
        result = ~folded.eq(needle)
    elif operator == "Contains":
        result = folded.str.contains(needle, regex=False, na=False)
    elif operator == "Does not contain":
        result = ~folded.str.contains(needle, regex=False, na=False)
    elif operator in {"Is like", "Is not like"}:
        # Timeline-style wildcard matching: * = any characters, ? = one char.
        # fnmatch.translate anchors the pattern, which is what we want here.
        regex = glob_translate(needle)
        matched = folded.str.match(regex, na=False)
        result = ~matched if operator == "Is not like" else matched
    elif operator == "Begins with":
        result = folded.str.startswith(needle, na=False)
    elif operator == "Ends with":
        result = folded.str.endswith(needle, na=False)
    elif operator in {
        "Is greater than",
        "Is greater than or equal to",
        "Is less than",
        "Is less than or equal to",
    }:
        comparable, target = _comparison_series(series, value)
        if operator == "Is greater than":
            result = comparable.gt(target)
        elif operator == "Is greater than or equal to":
            result = comparable.ge(target)
        elif operator == "Is less than":
            result = comparable.lt(target)
        else:
            result = comparable.le(target)
        result = result.fillna(False)
    else:
        raise ValueError(f"Unsupported column filter operator: {operator}")

    return result.to_numpy(dtype=bool, na_value=False)


def filter_positions(
    dataframe: pd.DataFrame,
    query: str,
    *,
    column_filters: Mapping[str, tuple[str, str]] | None = None,
    filter_tree=None,
    chunk_size: int = 25_000,
    cancelled: Callable[[], bool] | None = None,
) -> np.ndarray:
    """Return integer row positions matching the global and column filters.

    *query* is the existing case-insensitive literal search across all columns.
    ``column_filters`` maps a column name to ``(operator, value)``.  Column
    filters are combined using AND.  When both are present, a row must satisfy
    the global query *and* every active column filter.

    The dataframe is processed in bounded chunks so a very large log table does
    not require a second full-size string dataframe in memory.
    """
    text = str(query or "").strip()
    active_filters = {
        str(column): (str(operator), "" if value is None else str(value))
        for column, (operator, value) in (column_filters or {}).items()
        if column in dataframe.columns
    }

    if not text and not active_filters and filter_tree is None:
        return np.arange(len(dataframe), dtype=np.int64)

    if dataframe.empty:
        return np.empty(0, dtype=np.int64)

    chunk_size = max(1_000, int(chunk_size))
    matches: list[np.ndarray] = []

    for start in range(0, len(dataframe), chunk_size):
        if cancelled is not None and cancelled():
            return np.empty(0, dtype=np.int64)

        stop = min(start + chunk_size, len(dataframe))
        chunk = dataframe.iloc[start:stop]
        mask = np.ones(len(chunk), dtype=bool)

        if text:
            global_mask = np.zeros(len(chunk), dtype=bool)
            for column in chunk.columns:
                if cancelled is not None and cancelled():
                    return np.empty(0, dtype=np.int64)

                series = chunk[column]
                try:
                    found = series.astype("string").str.contains(
                        text,
                        case=False,
                        regex=False,
                        na=False,
                    )
                except (TypeError, ValueError):
                    found = series.astype(str).str.contains(
                        text,
                        case=False,
                        regex=False,
                        na=False,
                    )

                global_mask |= found.to_numpy(dtype=bool, na_value=False)
                if global_mask.all():
                    break
            mask &= global_mask

        if mask.any() and filter_tree is not None:
            mask &= filter_tree_mask(chunk, filter_tree)

        if mask.any() and active_filters:
            for column, (operator, value) in active_filters.items():
                if cancelled is not None and cancelled():
                    return np.empty(0, dtype=np.int64)
                mask &= column_filter_mask(chunk[column], operator, value)
                if not mask.any():
                    break

        local = np.flatnonzero(mask)
        if local.size:
            matches.append(local.astype(np.int64, copy=False) + start)

        # Filtering runs on a Python worker thread.  Explicitly yield the GIL
        # between chunks so Tk can service animation/repaint callbacks even on
        # very large multi-million-row log sets.
        time.sleep(0)

    if not matches:
        return np.empty(0, dtype=np.int64)
    if len(matches) == 1:
        return matches[0]
    return np.concatenate(matches)


def sorted_view(
    dataframe: pd.DataFrame,
    columns: list[str] | tuple[str, ...],
    ascending: list[bool] | tuple[bool, ...],
) -> pd.DataFrame:
    """Return a sorted view without mutating the source dataframe.

    Pandas can reject mixed Python types in object columns.  ODL data sometimes
    contains exactly that after CSV/project round-trips, so a string-key
    fallback preserves deterministic sorting instead of failing the UI action.
    """
    columns = [column for column in columns if column in dataframe.columns]
    if not columns or dataframe.empty:
        return dataframe

    directions = list(ascending)
    if len(directions) < len(columns):
        directions.extend([True] * (len(columns) - len(directions)))
    directions = directions[: len(columns)]

    try:
        return dataframe.sort_values(
            by=columns,
            ascending=directions,
            kind="mergesort",
            na_position="last",
        )
    except (TypeError, ValueError):
        keys = pd.DataFrame(index=np.arange(len(dataframe)))
        for column in columns:
            keys[column] = dataframe[column].astype("string").fillna("").to_numpy()
        keys["__ode_position__"] = np.arange(len(dataframe), dtype=np.int64)
        order = keys.sort_values(
            by=columns,
            ascending=directions,
            kind="mergesort",
            na_position="last",
        )["__ode_position__"].to_numpy(dtype=np.int64)
        return dataframe.iloc[order]

# --- Structured filter-expression model -----------------------------------
from dataclasses import dataclass, field
from typing import Iterable

FILTER_GROUP_OPERATORS = ("And", "Or", "Not And", "Not Or")


@dataclass
class FilterCondition:
    column: str
    operator: str = "Contains"
    value: str = ""


@dataclass
class FilterGroup:
    operator: str = "And"
    children: list["FilterNode"] = field(default_factory=list)


FilterNode = FilterCondition | FilterGroup


def clone_filter_node(node: FilterNode) -> FilterNode:
    if isinstance(node, FilterCondition):
        return FilterCondition(node.column, node.operator, node.value)
    return FilterGroup(node.operator, [clone_filter_node(child) for child in node.children])


def filter_tree_signature(node: FilterNode | None):
    if node is None:
        return ()
    if isinstance(node, FilterCondition):
        return ("condition", node.column, node.operator, str(node.value).casefold())
    return (
        "group",
        node.operator,
        tuple(filter_tree_signature(child) for child in node.children),
    )


def filter_tree_expression(node: FilterNode | None) -> str:
    """Return a compact Timeline-Explorer-style expression preview."""
    if node is None:
        return ""
    if isinstance(node, FilterCondition):
        value = str(node.value).replace("'", "''")
        return f"{node.operator.replace(' ', '')}([{node.column}], '{value}')"

    parts = [filter_tree_expression(child) for child in node.children]
    parts = [part for part in parts if part]
    if not parts:
        return ""
    connector = " And " if node.operator in {"And", "Not And"} else " Or "
    expression = connector.join(parts)
    if len(parts) > 1:
        expression = f"({expression})"
    if node.operator in {"Not And", "Not Or"}:
        expression = f"Not {expression}"
    return expression


def iter_filter_conditions(node: FilterNode | None) -> Iterable[FilterCondition]:
    if node is None:
        return
    if isinstance(node, FilterCondition):
        yield node
        return
    for child in node.children:
        yield from iter_filter_conditions(child)


def remove_filter_conditions(node: FilterGroup, *, column: str | None = None) -> bool:
    """Remove matching conditions recursively; return True when modified."""
    changed = False
    kept: list[FilterNode] = []
    for child in node.children:
        if isinstance(child, FilterCondition):
            if column is None or child.column == column:
                changed = True
                continue
        else:
            if remove_filter_conditions(child, column=column):
                changed = True
        kept.append(child)
    if changed:
        node.children[:] = kept
    return changed


def remove_filter_node_at_path(root: FilterGroup, path: tuple[int, ...]) -> bool:
    if not path:
        return False
    parent: FilterGroup = root
    for index in path[:-1]:
        if index < 0 or index >= len(parent.children):
            return False
        child = parent.children[index]
        if not isinstance(child, FilterGroup):
            return False
        parent = child
    index = path[-1]
    if index < 0 or index >= len(parent.children):
        return False
    del parent.children[index]
    return True


def _condition_mask_for_chunk(chunk: pd.DataFrame, condition: FilterCondition) -> np.ndarray:
    if condition.column not in chunk.columns:
        return np.zeros(len(chunk), dtype=bool)
    return column_filter_mask(chunk[condition.column], condition.operator, condition.value)


def filter_tree_mask(chunk: pd.DataFrame, node: FilterNode | None) -> np.ndarray:
    """Evaluate a nested filter expression for one dataframe chunk."""
    if node is None:
        return np.ones(len(chunk), dtype=bool)
    if isinstance(node, FilterCondition):
        return _condition_mask_for_chunk(chunk, node)
    if not node.children:
        return np.ones(len(chunk), dtype=bool)

    masks = [filter_tree_mask(chunk, child) for child in node.children]
    if node.operator in {"And", "Not And"}:
        result = np.logical_and.reduce(masks)
    else:
        result = np.logical_or.reduce(masks)
    if node.operator in {"Not And", "Not Or"}:
        result = ~result
    return result


def direct_condition_for_column(root: FilterGroup, column: str) -> FilterCondition | None:
    """Return the first root-level condition used by header-filter menus."""
    for child in root.children:
        if isinstance(child, FilterCondition) and child.column == column:
            return child
    return None


def iter_filter_condition_paths(node: FilterNode | None, path: tuple[int, ...] = ()):
    """Yield ``(path, condition)`` pairs for all conditions in a tree."""
    if node is None:
        return
    if isinstance(node, FilterCondition):
        yield path, node
        return
    for index, child in enumerate(node.children):
        yield from iter_filter_condition_paths(child, path + (index,))



def prune_empty_filter_groups(group: FilterGroup) -> bool:
    """Remove empty nested groups left behind by column-specific edits."""
    changed = False
    kept: list[FilterNode] = []
    for child in group.children:
        if isinstance(child, FilterGroup):
            if prune_empty_filter_groups(child):
                changed = True
            if not child.children:
                changed = True
                continue
        kept.append(child)
    if changed:
        group.children[:] = kept
    return changed


def column_value_filter_state(root: FilterGroup, column: str):
    """Return a header-value-filter state when *column* has a simple root filter.

    The return value is ``("include"|"exclude", set(values))``.  Complex
    editor expressions are intentionally not flattened because doing so could
    change their boolean meaning.
    """
    matches = []
    for child in root.children:
        if isinstance(child, FilterCondition):
            if child.column != column:
                continue
            if child.operator == "Equals":
                matches.append(("include", {str(child.value)}))
            elif child.operator == "Does not equal":
                matches.append(("exclude", {str(child.value)}))
            else:
                return None
            continue

        if not isinstance(child, FilterGroup):
            continue
        conditions = list(child.children)
        if not conditions:
            continue
        if not all(
            isinstance(item, FilterCondition)
            and item.column == column
            and item.operator == "Equals"
            for item in conditions
        ):
            continue
        values = {str(item.value) for item in conditions}
        if child.operator == "Or":
            matches.append(("include", values))
        elif child.operator == "Not Or":
            matches.append(("exclude", values))

    if len(matches) != 1:
        return None
    return matches[0]


def replace_column_value_filter(
    root: FilterGroup,
    column: str,
    selected_values,
    all_values,
):
    """Replace *column* filters with a compact value-selection expression.

    A small selected set is represented as ``Equals``/``Or``.  When most
    values are selected, the smaller excluded set is represented as
    ``Does not equal``/``Not Or``.  Selecting every value clears the filter.
    """
    all_values = [str(value) for value in all_values]
    selected_values = [str(value) for value in selected_values]

    # Preserve the caller's displayed order while removing duplicates.
    all_values = list(dict.fromkeys(all_values))
    selected_lookup = set(selected_values)
    selected_values = [value for value in all_values if value in selected_lookup]

    remove_filter_conditions(root, column=column)
    prune_empty_filter_groups(root)

    if len(selected_values) == len(all_values):
        return None
    if not selected_values:
        raise ValueError("At least one column value must remain selected")

    selected_set = set(selected_values)
    excluded_values = [value for value in all_values if value not in selected_set]

    if len(selected_values) <= len(excluded_values):
        if len(selected_values) == 1:
            node: FilterNode = FilterCondition(column, "Equals", selected_values[0])
        else:
            node = FilterGroup(
                "Or",
                [FilterCondition(column, "Equals", value) for value in selected_values],
            )
    else:
        if len(excluded_values) == 1:
            node = FilterCondition(column, "Does not equal", excluded_values[0])
        else:
            node = FilterGroup(
                "Not Or",
                [FilterCondition(column, "Equals", value) for value in excluded_values],
            )

    root.children.append(node)
    return node
