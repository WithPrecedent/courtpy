"""Adds whether panels share the party of the judges around them.

A panel may treat a district judge appointed by a president of its own
party differently from one appointed by the other party, and a panel whose
majority differs from that of the whole circuit may be wary of being
reversed en banc (the "whistleblower" effect of Cross and Tiller, "Judicial
Partisanship and Obedience to Legal Doctrine," 107 Yale L.J. 2155 (1998)).
`add_panel_alignment` adds those comparisons.

Contents:
    AddPanelAlignment: adds whether each panel (or judge) shares the party
        of the district judge it reviews and of its circuit's majority.
    majority_party: returns the party of the presidents who appointed the
        majority of each case's panel.

"""

from __future__ import annotations

import dataclasses
from typing import Any

import amos
import numpy as np
import pandas as pd

from ...core import cases


@dataclasses.dataclass
class AddPanelAlignment(amos.Munger):
    """Adds whether panels share the party of the judges around them.

    Parties are those of the presidents who appointed the judges (-1 for
    Democratic and 1 for Republican). In `Cases`, the panel's party is that
    of the majority of its judges (see `majority_party`); in `Votes`, it is
    each judge's own ("judge_party"). These columns are added, as 1 and 0,
    for each comparison that the data has the columns for:

    | Column | Meaning | Needs |
    | --- | --- | --- |
    | `panel_majority_party` | The party of the majority of the panel (`Cases` only). | "judge_party1" and so on (from `add_biographies`), or "panel_party" and "panel_found" (from `code_panels`). |
    | `panel_aligned_trial` (`judge_aligned_trial` in `Votes`) | Whether the panel (or judge) shares the party of the district judge whose decision is reviewed. | "trial_judge_party" (from `add_trial_court`). |
    | `panel_aligned_appellate` (`judge_aligned_appellate` in `Votes`) | Whether the panel (or judge) shares the party of the majority of the active judges of its circuit. | "appellate_median_party" (from `add_appellate_ideology`). |

    A comparison is missing where either party is not known, or the
    circuit's judges are evenly split.

    """

    """ Required Methods """

    def munge(self, data: pd.DataFrame, **kwargs: Any) -> pd.DataFrame:
        """Adds whether each panel or judge shares the parties around it.

        Args:
            data: the cases or the votes.
            **kwargs: not used.

        Raises:
            KeyError: if the data has none of the columns that any
                comparison needs.

        Returns:
            The data, with the new columns.

        """
        # A table of votes has each judge's own party, and a table of cases
        # the parties of each seat of its panel.
        votes = (
            'judge_party' in data.columns
            and 'judge_party1' not in data.columns)
        start = 'judge' if votes else 'panel'
        if votes:
            own = pd.to_numeric(data['judge_party'], errors = 'coerce')
        else:
            own = majority_party(data)
            data['panel_majority_party'] = own.astype('Int64')
        others = {
            'trial': 'trial_judge_party',
            'appellate': 'appellate_median_party'}
        compared = False
        for name, column in others.items():
            if column not in data.columns:
                continue
            other = np.sign(pd.to_numeric(data[column], errors = 'coerce'))
            other = other.where(other != 0)
            known = own.notna() & other.notna()
            data[f'{start}_aligned_{name}'] = (
                (own == other).astype('Int64').where(known))
            compared = True
        if not compared and votes:
            message = (
                f'{self.name!r} needs "trial_judge_party" (from '
                f'add_trial_court) or "appellate_median_party" (from '
                f'add_appellate_ideology)')
            raise KeyError(message)
        return data


""" Public Functions """


def majority_party(data: pd.DataFrame) -> pd.Series:
    """Returns the party of the majority of each case's panel.

    The parties are those of the presidents who appointed the judges, read
    from each seat's "judge_party1", "judge_party2", and so on (which
    `add_biographies` adds to cases), or else from "panel_party" (the mean
    party, which `code_panels` adds).

    Args:
        data: the cases.

    Raises:
        KeyError: if `data` has neither the parties of the seats nor
            "panel_party".

    Returns:
        -1 where most of the judges whose parties are known were appointed
            by Democrats, 1 where most were appointed by Republicans, and
            missing where they are evenly split or none is known.

    """
    seats = sorted(
        (c for c in data.columns
         if str(c).startswith('judge_party') and str(c)[11:].isdigit()),
        key = lambda c: int(str(c)[11:]))
    if seats:
        parties = data[seats].apply(pd.to_numeric, errors = 'coerce')
        total = parties.where(parties.isin([-1, 1])).sum(
            axis = 1, min_count = 1)
    elif 'panel_party' in data.columns:
        total = pd.to_numeric(data['panel_party'], errors = 'coerce')
    else:
        cases.require_columns(
            data, ['judge_party1'], 'the parties of the panel',
            hint = 'Add them with add_biographies or code_panels')
        total = pd.Series(np.nan, index = data.index)
    sign: pd.Series = np.sign(total.astype('float64'))
    return sign.where(sign != 0).rename('panel_majority_party')
