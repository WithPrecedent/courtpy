"""Adds the ideology of the whole court of appeals of each case's circuit.

Contents:
    AddAppellateIdeology: adds the ideology of the judges of each case's
        circuit when the case was decided.
    court_ideology: returns a summary of the ideology of the judges of a
        court on each day.
    _COURT_OF_APPEALS: the Federal Judicial Center's name for the type of a
        court of appeals.
    _MEASURES: the columns of a roster that can be summarized, by the word
        that names them in the added columns.
    _STATISTICS: the summaries of the judges' scores that can be added.

"""

from __future__ import annotations

import dataclasses
import warnings
from collections.abc import Sequence
from typing import Any

import amos
import numpy as np
import pandas as pd

from ...core import cases, utilities
from .. import courts
from ._biographies import find_roster
from ._roster import Roster

_COURT_OF_APPEALS: str = 'U.S. Court of Appeals'
_MEASURES: dict[str, str] = {'party': 'party', 'jcs': 'jcs'}
_STATISTICS: tuple[str, ...] = ('median', 'mean')


@dataclasses.dataclass
class AddAppellateIdeology(amos.Merger):
    """Adds the ideology of the judges of each case's circuit.

    For a case of a court of appeals, the circuit is the court's own; for a
    case of a district court, it is the circuit of the court of appeals that
    hears its appeals (see `courtpy.courts.circuits`). The judges of the
    circuit are those of its court of appeals in a roster (see `Roster`) who
    were serving on the day the case was decided: they had been appointed
    and had not left the court. Judges who had taken senior status are left
    out unless "senior" is true (senior judges hear fewer cases and do not
    sit on the court en banc). Their scores are summarized (see
    `court_ideology`):

    | Column | Meaning |
    | --- | --- |
    | `appellate_median_party`, `appellate_mean_party` | The median or mean party of the presidents who appointed the judges (-1 for Democratic and 1 for Republican). |
    | `appellate_median_jcs`, `appellate_mean_jcs` | The median or mean of their Judicial Common Space scores (higher is more conservative). |
    | `appellate_judges` | How many judges were counted. |

    Only the summaries named in "statistics" ("median" unless others are
    set) of the measures named in "measures" are added. The scores of the
    Judicial Common Space are added if the roster has them (a roster that
    courtpy makes has them; see `find_roster`). A judge without a score is
    left out of its summaries. A case whose circuit or date is not known (or
    whose circuit had no judge in the roster) gets missing values.

    Like every merger of `amos`, it never adds, removes, or reorders rows,
    and records how many rows it matched in the dataset's history. It takes
    these parameters:

    | Parameter | Meaning |
    | --- | --- |
    | `source` | The roster: the path of a saved one, a roster, or the table of one. Without it, the roster that `find_roster` finds or makes is used. |
    | `measures` | The scores to summarize: "party", "jcs", or both (the default, if the roster has "jcs"). |
    | `statistics` | The summaries to add: "median" (the default), "mean", or both. |
    | `senior` | Whether to count judges who had taken senior status. It is false unless it is set. |
    | `date` | The column with the date each case was decided. It is "date_filed" unless another is set. |
    | `court_num`, `court` | The columns with courtpy's number for each case's court and CourtListener's id for it. They are "court_num" and "court" unless others are set. |
    | `prefix` | Text to put before the names of the added columns. It is "appellate_" unless another is set. |

    """

    """ Public Methods """

    def apply(
        self,
        item: amos.Dataset,
        *,
        source: Any = None,
        measures: Sequence[str] | str | None = None,
        statistics: Sequence[str] | str = 'median',
        senior: bool | str = False,
        date: str = 'date_filed',
        court_num: str = 'court_num',
        court: str = 'court',
        prefix: str | None = 'appellate_',
        **kwargs: Any) -> amos.Dataset:
        """Adds the ideology of the judges of each case's circuit.

        Args:
            item: the dataset of cases (or of votes).
            source: the roster: a roster, the table of one, or the path of a
                saved one. Defaults to `None`, for the roster that
                `find_roster` finds or makes.
            measures: the scores to summarize: "party", "jcs", or both.
                Defaults to `None`, for both if the roster has "jcs", and
                otherwise "party" (with a warning).
            statistics: the summaries to add: "median", "mean", or both.
                Defaults to "median".
            senior: whether to count judges who had taken senior status.
                Defaults to `False`.
            date: the column of `item` with the date each case was decided.
                Defaults to "date_filed".
            court_num: the column of `item` with courtpy's number for each
                case's court. Defaults to "court_num".
            court: the column of `item` with CourtListener's id for each
                case's court. Defaults to "court".
            prefix: text to put before the names of the added columns.
                Defaults to "appellate_".
            **kwargs: not used.

        Raises:
            KeyError: if `item` lacks `date`, or one of `measures` is not a
                score or not in the roster.
            ValueError: if one of `statistics` is not a summary that can be
                added, or an added column would have the name of a column
                of the data.

        Returns:
            The dataset with the added columns.

        """
        prefix = prefix or ''
        data = item.data
        cases.require_columns(data, [date], repr(self.name))
        roster = find_roster(source, self.clerk)
        chosen = self._choose(roster, measures)
        circuit = courts.circuits(data, court_num = court_num, court = court)
        table = court_ideology(
            data[date], circuit, roster, measures = chosen,
            statistics = statistics, senior = utilities.to_bool(senior))
        table = table.add_prefix(prefix)
        table.index = data.index
        clashes = [c for c in table.columns if c in data.columns]
        if clashes:
            message = (
                f'{self.name!r} would add columns named {clashes}, which the '
                f'data already has: set "prefix" to tell them apart')
            raise ValueError(message)
        item.replace(pd.concat([data, table], axis = 1))
        counts = table[f'{prefix}judges'].fillna(0)
        item.record(
            self.name,
            rows = len(data),
            matched = int((counts > 0).sum()),
            created = list(table.columns))
        return item

    def match(
        self,
        data: pd.DataFrame,
        other: pd.DataFrame,  # noqa: ARG002
        **kwargs: Any) -> Any:
        """Returns no row of a roster for any case.

        The judges of a circuit are many rows of a roster, which `apply`
        summarizes, rather than one row that each case matches.

        Args:
            data: the cases.
            other: the table of a roster.
            **kwargs: not used.

        Returns:
            -1 for each case.

        """
        return np.full(len(data), -1, dtype = 'int64')

    """ Private Methods """

    def _choose(
        self,
        roster: Roster,
        measures: Sequence[str] | str | None) -> list[str]:
        """Returns the scores to summarize.

        Args:
            roster: the roster.
            measures: the scores that are named, or `None`.

        Raises:
            KeyError: if one of `measures` is not a score or not in the
                roster.

        Returns:
            The scores.

        """
        if measures is None:
            if 'jcs' in roster.data.columns:
                return ['party', 'jcs']
            warnings.warn(
                f'{self.name!r} adds no Judicial Common Space scores, because '
                f'the roster has none: make it with '
                f'Roster.from_fjc(jcs = True)',
                category = amos.AmosWarning,
                stacklevel = 3)
            return ['party']
        chosen = utilities.listify(measures)
        unknown = [c for c in chosen if c not in _MEASURES]
        if unknown:
            message = f'{self.name!r} summarizes {list(_MEASURES)}, not {unknown}'
            raise KeyError(message)
        cases.require_columns(
            roster.data, chosen, 'the roster for ' + repr(self.name),
            hint = 'Make the roster with Roster.from_fjc(jcs = True)')
        return chosen


""" Public Functions """


def court_ideology(
    dates: pd.Series,
    courts_of_rows: pd.Series,
    roster: Roster | pd.DataFrame,
    *,
    measures: Sequence[str] | str = ('party',),
    statistics: Sequence[str] | str = 'median',
    senior: bool = False,
    court_type: str | None = _COURT_OF_APPEALS) -> pd.DataFrame:
    """Returns a summary of the ideology of the judges of a court on each day.

    For each row, the judges are those of the roster whose court has the
    row's number (and, with `court_type`, is of that type) and who were
    serving on the row's date: they had been appointed and had not left the
    court, and (unless `senior`) had not taken senior status. A roster that
    has no dates (only years) has a judge's service begin on the first day
    of its first year, and end (or turn senior) on the last day of its last
    year. A judge without a score is left out of its summaries.

    `AddAppellateIdeology` adds these summaries of each case's circuit,
    `AddHighCourtIdeology` of the Supreme Court (for the party of the
    presidents who appointed the justices), and `outcome_by_appellate`
    draws them.

    Args:
        dates: the date of each row.
        courts_of_rows: the number of the court whose judges are summarized
            for each row (such as each case's circuit, or 99 for the Supreme
            Court), as the roster's "court_num" numbers it.
        roster: the roster, or the table of one.
        measures: the columns of the roster to summarize: "party", "jcs", or
            both. Defaults to "party".
        statistics: the summaries: "median", "mean", or both. Defaults to
            "median".
        senior: whether to count judges who had taken senior status.
            Defaults to `False`.
        court_type: the type of court (as in the roster's "court_type")
            whose judges are counted, or `None` for any. Defaults to "U.S.
            Court of Appeals".

    Raises:
        KeyError: if the roster lacks one of `measures`.
        ValueError: if one of `statistics` is not "median" or "mean".

    Returns:
        A table with a row for each row (in order, with a new index) and the
            columns "{statistic}_{measure}" (such as "median_party") for
            each statistic and measure, and "judges" (how many judges were
            counted, missing where the date or court is not known).

    """
    table = roster.data if isinstance(roster, Roster) else roster
    chosen = utilities.listify(measures)
    summaries = utilities.listify(statistics)
    unknown = [s for s in summaries if s not in _STATISTICS]
    if unknown:
        message = f'statistics must be among {list(_STATISTICS)}, not {unknown}'
        raise ValueError(message)
    cases.require_columns(table, chosen, 'the roster')
    size = len(dates)
    when = pd.to_datetime(
        pd.Series(dates).reset_index(drop = True), errors = 'coerce').to_numpy(
            dtype = 'datetime64[D]')
    numbers = pd.to_numeric(
        pd.Series(courts_of_rows).reset_index(drop = True),
        errors = 'coerce').to_numpy(dtype = 'float64', na_value = np.nan)
    judges = _service(table, chosen, court_type)
    added = {
        f'{summary}_{_MEASURES[measure]}': np.full(size, np.nan)
        for measure in chosen for summary in summaries}
    counts = np.zeros(size, dtype = 'int64')
    known = ~np.isnan(numbers) & ~np.isnat(when)
    for number in np.unique(numbers[known]):
        rows = np.flatnonzero(known & (numbers == number))
        serving = judges[judges['court_num'] == number]
        if serving.empty:
            continue
        days, place = np.unique(when[rows], return_inverse = True)
        active = _is_serving(serving, days, senior = senior)
        counts[rows] = active.sum(axis = 1)[place]
        for measure in chosen:
            values = serving[measure].to_numpy(dtype = 'float64')
            for summary in summaries:
                found = _summarize(active, values, summary)
                added[f'{summary}_{_MEASURES[measure]}'][rows] = found[place]
    result = pd.DataFrame(added)
    result['judges'] = pd.array(counts, dtype = 'Int64')
    result.loc[~known, 'judges'] = pd.NA
    return result


""" Private Functions """


def _service(
    table: pd.DataFrame,
    measures: Sequence[str],
    court_type: str | None) -> pd.DataFrame:
    """Returns the service of each judge of a type of court, as dates.

    Args:
        table: the table of a roster.
        measures: the columns of scores to keep.
        court_type: the type of court whose judges are kept, or `None` for
            any.

    Returns:
        A table with a row for each judge's service on a court, with
            "court_num", "start", "end", and "senior" (as days, missing if
            the service has not ended or the judge has not taken senior
            status), and `measures`.

    """
    if court_type is not None and 'court_type' in table.columns:
        table = table[table['court_type'] == court_type]
    table = table[table['court_num'].notna()]
    service = pd.DataFrame({
        'court_num': table['court_num'].astype('float64').to_numpy()})
    for name, fallback in (
            ('start', '-01-01'), ('end', '-12-31'), ('senior', '-12-31')):
        if f'{name}_date' in table.columns:
            dates = pd.to_datetime(table[f'{name}_date'], errors = 'coerce')
        else:
            years = (
                pd.to_numeric(table[f'{name}_year'], errors = 'coerce')
                if f'{name}_year' in table.columns
                else pd.Series(np.nan, index = table.index))
            dates = pd.to_datetime(
                years.astype('Int64').astype('string') + fallback,
                errors = 'coerce')
        service[name] = dates.to_numpy(dtype = 'datetime64[D]')
    for measure in measures:
        service[measure] = pd.to_numeric(
            table[measure], errors = 'coerce').to_numpy(dtype = 'float64')
    return service


def _is_serving(
    serving: pd.DataFrame,
    days: np.ndarray,
    *,
    senior: bool) -> np.ndarray:
    """Returns which judges were serving on each day.

    Args:
        serving: the service of the judges of one court (see `_service`).
        days: the days.
        senior: whether a judge who had taken senior status counts.

    Returns:
        A table of booleans with a row for each day and a column for each
            judge: whether the judge had begun to serve, had not stopped,
            and (unless `senior`) had not taken senior status.

    """
    day = days[:, None]
    start = serving['start'].to_numpy(dtype = 'datetime64[D]')[None, :]
    end = serving['end'].to_numpy(dtype = 'datetime64[D]')[None, :]
    begun: np.ndarray = ~np.isnat(start) & (start <= day)
    active: np.ndarray = begun & (np.isnat(end) | (day < end))
    if not senior:
        status = serving['senior'].to_numpy(dtype = 'datetime64[D]')[None, :]
        active = active & (np.isnat(status) | (day < status))
    return active


def _summarize(
    active: np.ndarray,
    values: np.ndarray,
    summary: str) -> np.ndarray:
    """Returns a summary of the values of the judges serving on each day.

    Args:
        active: which judges were serving on each day (see `_is_serving`).
        values: each judge's score, missing if the judge has none.
        summary: "median" or "mean".

    Returns:
        The summary of the scores of the judges who were serving on each
            day, missing on a day when none of them has a score.

    """
    chosen = np.where(active, values[None, :], np.nan)
    scored = (~np.isnan(chosen)).sum(axis = 1) > 0
    found = np.full(len(active), np.nan)
    if scored.any():
        how = np.nanmedian if summary == 'median' else np.nanmean
        found[scored] = how(chosen[scored], axis = 1)
    return found
