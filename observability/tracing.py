from __future__ import annotations

import os
from typing import Callable, Any


def trace_function(
    name: str,
):
    """
    Optional LangSmith decorator.

    If LangSmith is not configured, execution continues normally.
    """

    def decorator(
        func: Callable,
    ):

        try:

            from langsmith import traceable

            traced = traceable(
                name=name
            )(func)

            return traced

        except Exception:

            return func

    return decorator