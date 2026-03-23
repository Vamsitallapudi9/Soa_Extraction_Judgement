"""Expand a compact matrix JSON response into DataFrames.

The compact matrix format returned by ``promptv2.md`` looks like::

    {
      "metadata": { ... },
      "visits":      [ ... ],
      "categories":  [ ... ],
      "assessments": [ ... ],
      "matrix":      [ ... ]
    }

This module converts that structure into:

* ``df_visits``      – one row per visit
* ``df_assessments`` – one row per assessment (with category name merged)
* ``df_matrix``      – pivot table (assessment × visit)
* ``final_df``       – fully expanded long-format DataFrame where each
  row is one (assessment, visit) combination.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import pandas as pd


# ------------------------------------------------------------------
# Individual DataFrame builders
# ------------------------------------------------------------------


def build_visits_df(soa_json: Dict[str, Any]) -> pd.DataFrame:
    """Build a visits DataFrame from the parsed JSON."""
    return pd.DataFrame(soa_json["visits"])


def build_assessments_df(soa_json: Dict[str, Any]) -> pd.DataFrame:
    """Build an assessments DataFrame, merging category names."""
    assessments_df = pd.DataFrame(soa_json["assessments"])

    if soa_json.get("categories"):
        categories_df = pd.DataFrame(soa_json["categories"])
        assessments_df = assessments_df.merge(
            categories_df, on="category_id", how="left"
        )
    else:
        assessments_df["category_name"] = None

    return assessments_df


def build_matrix_df(soa_json: Dict[str, Any]) -> pd.DataFrame:
    """Build a pivot-style matrix DataFrame (assessment × visit)."""
    visit_ids = [v["visit_id"] for v in soa_json["visits"]]
    rows: List[Dict[str, Any]] = []

    for entry in soa_json["matrix"]:
        record: Dict[str, Any] = {
            "assessment_id": entry["assessment_id"]
        }
        for i, vid in enumerate(visit_ids):
            record[vid] = entry["data"][i]
        rows.append(record)

    return pd.DataFrame(rows).set_index("assessment_id")


# ------------------------------------------------------------------
# Long-format expansion
# ------------------------------------------------------------------

_COLUMN_ORDER = [
    "assessment_id",
    "assessment_name",
    "category_id",
    "category_name",
    "optional",
    "visit_id",
    "visit_label",
    "visit_number",
    "phase",
    "week",
    "window_days",
    "performed",
    "annotation",
    "footnote_ids",
    "footnote_text",
    "section_references",
    "referenced_source_text",
    "source_row_text",
]


def expand_matrix_to_long(soa_json: Dict[str, Any]) -> pd.DataFrame:
    """Expand the compact matrix into a long-format DataFrame.

    Each row represents a single *(assessment, visit)* pair with full
    metadata attached.

    Args:
        soa_json: The parsed compact-matrix JSON dict.

    Returns:
        A ``pd.DataFrame`` in long format.
    """
    visits_df = build_visits_df(soa_json)
    assessments_df = build_assessments_df(soa_json)
    matrix_df = pd.DataFrame(soa_json["matrix"])

    rows: List[Dict[str, Any]] = []

    for _, mrow in matrix_df.iterrows():
        aid = mrow["assessment_id"]
        data = mrow["data"]
        annotations = mrow["annotations"]

        # Look up assessment metadata once
        a_match = assessments_df.loc[
            assessments_df["assessment_id"] == aid
        ]
        if a_match.empty:
            a_meta: Dict[str, Any] = {}
        else:
            a_meta = a_match.iloc[0].to_dict()

        for i, visit in visits_df.iterrows():
            rows.append(
                {
                    "assessment_id": aid,
                    "visit_id": visit["visit_id"],
                    "visit_label": visit["visit_label"],
                    "visit_number": visit.get("visit_number"),
                    "phase": visit.get("phase"),
                    "week": visit.get("week"),
                    "window_days": visit.get("window_days"),
                    "performed": data[i],
                    "annotation": annotations[i],
                    **a_meta,
                }
            )

    final_df = pd.DataFrame(rows)

    # Reorder columns (keep only those present)
    ordered_cols = [c for c in _COLUMN_ORDER if c in final_df.columns]
    extra_cols = [c for c in final_df.columns if c not in ordered_cols]
    final_df = final_df[ordered_cols + extra_cols]

    return final_df
