"""Adds the trial court's docket and judge to each case that reviews it.

Contents:
    AddTrialCourt: adds the docket number and judge of the district court
        whose decision each case reviews, and what is known about the
        judge.
    _COURTLISTENER: the columns of CourtListener's record of the court
        below, which are tried first.
    _OPINION: the columns that the rules find in the opinion's text.
    _SOURCES: the places that `AddTrialCourt` looks, in its default order.
    _TITLES: pattern for the titles around a judge's name that
        CourtListener sometimes keeps.

"""

from __future__ import annotations

import dataclasses
import re
import warnings
from collections.abc import Sequence
from typing import Any

import amos
import numpy as np
import pandas as pd

from ...core import cases, utilities
from .. import dockets
from ._biographies import AddBiographies, find_roster

_COURTLISTENER: dict[str, str] = {
    'docket': 'originating_docket', 'judge': 'originating_judge'}
_OPINION: dict[str, str] = {
    'docket': 'lower_docket', 'judge': 'district_judges'}
_SOURCES: tuple[str, ...] = ('courtlistener', 'dockets', 'opinion')
_TITLES: re.Pattern[str] = re.compile(
    r'^\s*(?:the\s+)?(?:hon(?:orable|\.)?\s+)?'
    r'(?:(?:chief|senior|district|magistrate|u\.?\s?s\.?|united\s+states)\s+)*'
    r'(?:judge\s+)?|,?\s*(?:(?:chief|senior|u\.?\s?s\.?)\s+)*'
    r'(?:district\s+)?judge\.?\s*$|,?\s*j\.\s*$',
    re.IGNORECASE)


@dataclasses.dataclass
class AddTrialCourt(amos.Merger):
    """Adds the docket and judge of the district court each case reviews.

    For an appeal from a district court, the docket number of the case in
    the district court and the name of the district judge whose decision is
    reviewed are looked for in every place that has them, in this order,
    and each is taken from the first place that has it:

    1. "courtlistener": CourtListener's record of the court below, which a
       case downloaded from CourtListener has if CourtListener does
       ("originating_docket" and "originating_judge"; see
       `courtpy.courtlistener.read_case`).
    2. "dockets": the district court's own docket in CourtListener's bulk
       file of dockets, found by the court below and the docket number (see
       `courtpy.dockets.district_dockets`). It gives the judge whose
       initials end the docket number ("6:20-cr-00025-CEM" for Judge Carlos
       E. Mendoza), learned from the court's dockets that give both, or
       else the judge the docket names (the judge assigned to the case now,
       who may have taken it over after the decision appealed from).
    3. "opinion": the opinion itself, whose "review" rules find the
       district docket number ("lower_docket", such as "D.C. Docket No.
       6:20-cr-00025-CEM-DCI-1") and the district judge ("district_judges",
       from "Dean D. Pregerson, District Judge, Presiding", the Second
       Circuit's "(Brodie, J.)", or the Eighth Circuit's footnote) at the
       start of the opinion, in its history, or in a footnote.

    The docket number of the first or third place is what the second
    searches for. Reading the bulk file of dockets takes a few minutes,
    since it has the dockets of every court; it is read only if some case
    still lacks its judge, and leaving "dockets" out of "sources" skips it.
    If it cannot be read, the other places are still used, with a warning.

    The judge is then found in a roster of judges (see `Roster`), among the
    judges of the court below ("lower_court_num") in the year of the case,
    as `add_biographies` finds judges, and what the roster says about the
    judge is added. These columns are added:

    | Column | Meaning |
    | --- | --- |
    | `trial_docket` | The docket number in the district court. |
    | `trial_docket_source` | Where it was found: "courtlistener" or "opinion". |
    | `trial_docket_id` | CourtListener's id of the district docket in the bulk file (with "dockets"). |
    | `trial_docket_initials` | The initials of the judge at the end of the docket number (with "dockets"). |
    | `trial_judge` | The district judge's name, as it was found. |
    | `trial_judge_source` | Where it was found: "courtlistener", "dockets", or "opinion". |
    | `trial_judge_nid`, `trial_judge_name` | The Federal Judicial Center's number and name for the judge. |
    | `trial_judge_president`, `trial_judge_party`, `trial_judge_jcs` | The president who appointed the judge, that president's party (-1 for Democratic and 1 for Republican), and the judge's Judicial Common Space score (if the roster has it). |

    With "dockets", the table of the judges' initials in each court is
    added to the dataset's tables as "district_judge_initials". A case that
    is not an appeal from a district court, or whose docket or judge is not
    found, gets missing values. Like every merger of `amos`, it never adds,
    removes, or reorders rows, and records how many rows it matched in the
    dataset's history. It takes these parameters:

    | Parameter | Meaning |
    | --- | --- |
    | `source` | The roster: the path of a saved one, a roster, or the table of one. Without it, the roster that `find_roster` finds or makes is used. |
    | `columns` | The columns of the roster to add for the judge. By default, they are "nid", "judge" (added as `trial_judge_name`), "president", "party", and "jcs" (if the roster has it). Any attribute of the judges can be named (see `add_biographies`). |
    | `prefix` | Text to put before the names of the judge's columns. It is "trial_judge_" unless another is set. |
    | `court`, `court_name`, `year` | The columns with courtpy's number and name for the court below and the year of each case. They are "lower_court_num", "lower_court_name", and "year" unless others are set. |
    | `sources` | Where to look, in order: any of "courtlistener", "dockets", and "opinion" (all three by default). |
    | `dockets_source`, `bulk_folder`, `bulk_date`, `stream` | For "dockets", the bulk file of dockets ("dockets-{date}.csv.bz2", looked for in the current folder and then in the clerk's input folder), or else where the bulk files are kept, the date of the files to use (the newest by default), and whether to read the file without saving it, as `download_courtlistener` takes them. |

    """

    """ Public Methods """

    def apply(
        self,
        item: amos.Dataset,
        *,
        source: Any = None,
        columns: Sequence[str] | str | None = None,
        prefix: str | None = 'trial_judge_',
        court: str = 'lower_court_num',
        court_name: str = 'lower_court_name',
        year: str = 'year',
        sources: Sequence[str] | str = _SOURCES,
        dockets_source: Any = None,
        bulk_folder: Any = None,
        bulk_date: Any = None,
        stream: Any = False,
        **kwargs: Any) -> amos.Dataset:
        """Adds the trial court's docket and judge to each case.

        Args:
            item: the dataset of cases (or of votes).
            source: the roster: a roster, the table of one, or the path of a
                saved one. Defaults to `None`, for the roster that
                `find_roster` finds or makes.
            columns: the columns of the roster to add for the judge.
                Defaults to `None`, for "nid", "judge", "president", "party",
                and "jcs" (if the roster has it).
            prefix: text to put before the names of the judge's columns.
                Defaults to "trial_judge_".
            court: the column of `item` with courtpy's number for the court
                below. Defaults to "lower_court_num".
            court_name: the column of `item` with courtpy's name for the
                court below (or CourtListener's id), which finds its
                dockets. Defaults to "lower_court_name".
            year: the column of `item` with the year of each case. Defaults
                to "year".
            sources: where to look for the docket and judge, in order: any
                of "courtlistener", "dockets", and "opinion". Defaults to
                all three.
            dockets_source: for "dockets", the path of the bulk file of
                dockets. Defaults to `None`, in which case the file of
                `bulk_date` in `bulk_folder` is used.
            bulk_folder: for "dockets" without `dockets_source`, the folder
                of the bulk files. Defaults to `None`, for "bulk" in
                `utilities.data_folder()`.
            bulk_date: for "dockets" without `dockets_source`, the date of
                the bulk files. Defaults to `None` (the newest).
            stream: for "dockets" without `dockets_source`, whether to read
                the file without saving it. Defaults to `False`.
            **kwargs: not used.

        Raises:
            KeyError: if `item` lacks `year`, or a column of the roster is
                named that it does not have.
            ValueError: if one of `sources` is not a place to look, or an
                added column would have the name of a column of the data.

        Returns:
            The dataset with the added columns.

        """
        data = item.data
        cases.require_columns(data, [year], repr(self.name))
        order = [str(name).strip().lower() for name in utilities.listify(sources)]
        unknown = [name for name in order if name not in _SOURCES]
        if unknown:
            message = f'sources must be among {list(_SOURCES)}, not {unknown}'
            raise ValueError(message)
        texts = {'courtlistener': _COURTLISTENER, 'opinion': _OPINION}
        found: dict[str, pd.Series] = {}
        found['trial_docket'], found['trial_docket_source'] = _first_found(
            data,
            [(name, texts[name]['docket']) for name in order if name in texts],
            cleaner = _docket)
        judges = [
            (name, pd.Series(
                data[texts[name]['judge']].map(_judge_name)
                if texts[name]['judge'] in data.columns
                else pd.Series(pd.NA, index = data.index),
                index = data.index).astype('string'))
            for name in order if name in texts]
        if 'dockets' in order:
            looked_up = self._dockets(
                item, found['trial_docket'], data, court_name,
                needed = _missing_from(
                    judges[:order.index('dockets')], data.index),
                source = dockets_source, bulk_folder = bulk_folder,
                bulk_date = bulk_date, stream = stream)
            found['trial_docket_id'] = looked_up['id']
            found['trial_docket_initials'] = looked_up['initials']
            named = looked_up['initials_judge'].fillna(
                looked_up['judge']).astype('string')
            judges.insert(order.index('dockets'), ('dockets', named))
        found['trial_judge'], found['trial_judge_source'] = _first_of(
            judges, data.index)
        roster = find_roster(source, self.clerk)
        chosen = (
            utilities.listify(columns) if columns is not None
            else ['nid', 'judge', 'president', 'party'] + (
                ['jcs'] if 'jcs' in roster.data.columns else []))
        lookup = pd.DataFrame({
            'trial_judge': found['trial_judge'],
            court: (
                pd.to_numeric(data[court], errors = 'coerce')
                if court in data.columns
                else pd.Series(np.nan, index = data.index)),
            year: data[year]}, index = data.index)
        start = prefix or ''
        merged = AddBiographies().apply(
            amos.Dataset(lookup), source = roster, columns = chosen,
            prefix = start, name = 'trial_judge', court = court, year = year,
            numbered = False).data
        biography = merged.drop(columns = lookup.columns).rename(
            columns = {f'{start}judge': f'{start}name'})
        table = pd.concat([pd.DataFrame(found), biography], axis = 1)
        clashes = [c for c in table.columns if c in data.columns]
        if clashes:
            message = (
                f'{self.name!r} would add columns named {clashes}, which the '
                f'data already has: set "prefix" to tell them apart')
            raise ValueError(message)
        item.replace(pd.concat([data, table], axis = 1))
        identified = f'{start}nid'
        item.record(
            self.name,
            rows = len(data),
            dockets = int(table['trial_docket'].notna().sum()),
            judges = int(table['trial_judge'].notna().sum()),
            matched = int(
                table[identified].notna().sum()
                if identified in table.columns else 0),
            created = list(table.columns))
        return item

    def match(
        self,
        data: pd.DataFrame,
        other: pd.DataFrame,  # noqa: ARG002
        **kwargs: Any) -> Any:
        """Returns no row of a roster for any case.

        The judge of each case is found by `add_biographies`, which `apply`
        uses, after the judge's name is found.

        Args:
            data: the cases.
            other: the table of a roster.
            **kwargs: not used.

        Returns:
            -1 for each case.

        """
        return np.full(len(data), -1, dtype = 'int64')


    """ Private Methods """

    def _dockets(
        self,
        item: amos.Dataset,
        numbers: pd.Series,
        data: pd.DataFrame,
        court_name: str,
        *,
        needed: pd.Series,
        source: Any,
        bulk_folder: Any,
        bulk_date: Any,
        stream: Any) -> pd.DataFrame:
        """Returns what the district dockets say about each case.

        Args:
            item: the dataset, whose tables get the judges' initials.
            numbers: each case's docket number in the court below.
            data: the cases.
            court_name: the column of `data` with the court below.
            needed: whether each case lacks its judge from the places
                before "dockets". Only those cases' dockets are looked
                for.
            source: the path of the bulk file of dockets, or `None`.
            bulk_folder: without a `source`, the folder of the bulk files.
            bulk_date: without a `source`, the date of the bulk files.
            stream: without a `source`, whether to read the file without
                saving it.

        Returns:
            A table with "id", "judge", "initials", and "initials_judge" for
                each case (see `courtpy.dockets.district_dockets`), missing
                for the cases that were not looked for or not found.

        """
        empty = pd.DataFrame(
            {column: pd.Series(pd.NA, index = data.index, dtype = 'object')
             for column in ('id', 'judge', 'initials', 'initials_judge')})
        if court_name not in data.columns:
            return empty
        wanted = needed & numbers.notna()
        if not wanted.any():
            return empty
        try:
            found, initials = dockets.district_dockets(
                numbers.where(wanted).astype(object).tolist(),
                data[court_name].where(wanted).tolist(),
                source = source, bulk_folder = bulk_folder,
                bulk_date = bulk_date, stream = stream, clerk = self.clerk)
        except Exception as error:  # noqa: BLE001
            warnings.warn(
                f'{self.name!r} could not read the district dockets, so it '
                f'used the other places: {error}',
                category = amos.AmosWarning,
                stacklevel = 3)
            return empty
        item.tables['district_judge_initials'] = initials
        found.index = data.index
        return found.astype(object)

""" Private Functions """


def _docket(value: Any) -> str | None:
    """Returns a docket number as it is kept.

    Args:
        value: a docket number, or a missing value.

    Returns:
        The number without spaces around it, or `None` if it is missing or
            blank.

    """
    if not isinstance(value, str) or not value.strip():
        return None
    return value.strip()


def _first_found(
    data: pd.DataFrame,
    places: Sequence[tuple[str, str]],
    *,
    cleaner: Any) -> tuple[pd.Series, pd.Series]:
    """Returns each row's first value among columns, and where it was found.

    Args:
        data: the cases.
        places: the name of each source and its column, in order. A column
            that the data lacks is skipped.
        cleaner: a function that returns a value as it is kept, or `None` if
            it is not a value.

    Returns:
        The value of each row (missing if no column has one), and the name
            of the source it was found in.

    """
    values = pd.Series(pd.NA, index = data.index, dtype = 'string')
    origins = pd.Series(pd.NA, index = data.index, dtype = 'string')
    for name, column in places:
        if column not in data.columns:
            continue
        cleaned = data[column].map(cleaner).astype('string')
        fill = values.isna() & cleaned.notna()
        values = values.mask(fill, cleaned)
        origins = origins.mask(fill, name)
    return values, origins


def _judge_name(value: Any) -> str | None:
    """Returns the first judge's name in a value, without titles.

    Args:
        value: a name as CourtListener writes it (such as "Hon. John Z.
            Lee"), or names as the rules find them ("JOHN Z LEE", with "; "
            between several), or a missing value.

    Returns:
        The first name, without titles such as "Judge" and "Hon.", or `None`
            if there is none.

    """
    if not isinstance(value, str):
        return None
    first = value.split(';')[0]
    name = _TITLES.sub('', first).strip(' ,')
    return name or None


def _first_of(
    places: Sequence[tuple[str, pd.Series]],
    index: pd.Index) -> tuple[pd.Series, pd.Series]:
    """Returns each row's first value among places, and where it was found.

    Args:
        places: the name of each place and its values, in order.
        index: the labels of the rows.

    Returns:
        The value of each row (missing if no place has one), and the name of
            the place it was found in.

    """
    values = pd.Series(pd.NA, index = index, dtype = 'string')
    origins = pd.Series(pd.NA, index = index, dtype = 'string')
    for name, place in places:
        given = place.astype('string')
        fill = values.isna() & given.notna()
        values = values.mask(fill, given)
        origins = origins.mask(fill, name)
    return values, origins


def _missing_from(
    places: Sequence[tuple[str, pd.Series]],
    index: pd.Index) -> pd.Series:
    """Returns whether no place has a value for each row.

    Args:
        places: the name of each place and its values.
        index: the labels of the rows.

    Returns:
        True for each row that no place has a value for.

    """
    values, _ = _first_of(places, index)
    return values.isna()
