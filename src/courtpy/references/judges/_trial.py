"""Adds the trial court's docket and judge to each case that reviews it.

Contents:
    AddTrialCourt: adds the docket number and judge of the district court
        whose decision each case reviews, and what is known about the
        judge.
    _ANYWHERE_SCOPE: where a judge was found who was looked for among all
        judges, since the case's court below and circuit were not known.
    _CIRCUIT_SCOPE: where a judge was found among the district judges of the
        case's circuit.
    _COURT_SCOPE: where a judge was found among the judges of the court
        below.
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
from ._biographies import find_roster, roster_columns
from ._roster import _DISTRICT_COURT, Roster, _whole

_ANYWHERE_SCOPE: str = 'anywhere'
_CIRCUIT_SCOPE: str = 'circuit'
_COURT_SCOPE: str = 'court'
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

    Each name from each place, in that order, is then looked for in a roster
    of judges (see `Roster`) until one is found: first among the judges of
    the court below ("lower_court_num") in the year of the case, as
    `add_biographies` finds judges, and then, if the court below is not
    known or the name fits none of its judges, among the district judges of
    the case's circuit serving that year ("court_num"). Since a name need
    then fit only one of the circuit's district judges, it is found when
    the court below is not known (as in many opinions from before 2018,
    unless `add_idb_district` came first) and when the same name belongs to
    a judge elsewhere. A judge who sat on the case's panel (in its
    "judge_nid1", "judge_nid2", ... columns, as a district judge sitting by
    designation may) is never taken for the district judge. With neither a
    court below nor a circuit, the name is looked for among all judges.
    What the roster says about the judge is then added. These columns are
    added:

    | Column | Meaning |
    | --- | --- |
    | `trial_docket` | The docket number in the district court. |
    | `trial_docket_source` | Where it was found: "courtlistener" or "opinion". |
    | `trial_docket_id` | CourtListener's id of the district docket in the bulk file (with "dockets"). |
    | `trial_docket_initials` | The initials of the judge at the end of the docket number (with "dockets"). |
    | `trial_judge` | The district judge's name, as it was found: the name that was matched to a judge, or else the first name found. |
    | `trial_judge_source` | Where that name was found: "courtlistener", "dockets", or "opinion". |
    | `trial_judge_nid`, `trial_judge_name` | The Federal Judicial Center's number and name for the judge. |
    | `trial_judge_president`, `trial_judge_party`, `trial_judge_jcs` | The president who appointed the judge, that president's party (-1 for Democratic and 1 for Republican), and the judge's Judicial Common Space score (if the roster has it). |

    With "dockets", the table of the judges' initials in each court is
    added to the dataset's tables as "district_judge_initials". A case that
    is not an appeal from a district court, or whose docket or judge is not
    found, gets missing values. Like every merger of `amos`, it never adds,
    removes, or reorders rows, and records how many rows it matched in the
    dataset's history, with how many of the judges were found only among
    the circuit's district judges ("matched_in_circuit"). It takes these
    parameters:

    | Parameter | Meaning |
    | --- | --- |
    | `source` | The roster: the path of a saved one, a roster, or the table of one. Without it, the roster that `find_roster` finds or makes is used. |
    | `columns` | The columns of the roster to add for the judge. By default, they are "nid", "judge" (added as `trial_judge_name`), "president", "party", and "jcs" (if the roster has it). Any attribute of the judges can be named (see `add_biographies`). |
    | `prefix` | Text to put before the names of the judge's columns. It is "trial_judge_" unless another is set. |
    | `court`, `court_name`, `year` | The columns with courtpy's number and name for the court below and the year of each case. They are "lower_court_num", "lower_court_name", and "year" unless others are set. |
    | `circuit` | The column with courtpy's number for the case's court of appeals, whose district judges are searched when the court below does not find the judge. It is "court_num" unless another is set; an empty value searches no circuit. |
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
        circuit: str | None = 'court_num',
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
            circuit: the column of `item` with courtpy's number for the
                court of appeals of each case, whose district judges are
                searched when the judge is not found among those of the
                court below. Defaults to "court_num". `None` searches no
                circuit.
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
        roster = find_roster(source, self.clerk)
        finder = _DistrictJudgeFinder.create(
            roster, data, court = court, circuit = circuit, year = year)
        for place in order:
            if place == 'dockets':
                looked_up = self._dockets(
                    item, found['trial_docket'], data, court_name,
                    needed = pd.Series(~finder.matched, index = data.index),
                    source = dockets_source, bulk_folder = bulk_folder,
                    bulk_date = bulk_date, stream = stream)
                found['trial_docket_id'] = looked_up['id']
                found['trial_docket_initials'] = looked_up['initials']
                # The judge whose initials end the docket number decided the
                # case; the judge the docket names may have taken it over.
                names = [
                    _judge_names(initialed) + _judge_names(named)
                    for initialed, named in zip(
                        looked_up['initials_judge'], looked_up['judge'],
                        strict = True)]
            else:
                column = texts[place]['judge']
                names = (
                    [_judge_names(value) for value in data[column]]
                    if column in data.columns else [[] for _ in data.index])
            finder.try_names(place, names)
        found['trial_judge'] = pd.Series(
            finder.chosen_names(), index = data.index, dtype = 'string')
        found['trial_judge_source'] = pd.Series(
            finder.chosen_places(), index = data.index, dtype = 'string')
        chosen = (
            utilities.listify(columns) if columns is not None
            else ['nid', 'judge', 'president', 'party'] + (
                ['jcs'] if 'jcs' in roster.data.columns else []))
        start = prefix or ''
        biography = roster_columns(
            roster, finder.rows, finder.courts, finder.years,
            chosen).add_prefix(start)
        biography.index = data.index
        biography = biography.rename(
            columns = {f'{start}judge': f'{start}name'})
        table = pd.concat([pd.DataFrame(found), biography], axis = 1)
        clashes = [c for c in table.columns if c in data.columns]
        if clashes:
            message = (
                f'{self.name!r} would add columns named {clashes}, which the '
                f'data already has: set "prefix" to tell them apart')
            raise ValueError(message)
        item.replace(pd.concat([data, table], axis = 1))
        item.record(
            self.name,
            rows = len(data),
            dockets = int(table['trial_docket'].notna().sum()),
            judges = int(table['trial_judge'].notna().sum()),
            matched = int(finder.matched.sum()),
            matched_in_circuit = int(
                (finder.scopes == _CIRCUIT_SCOPE).sum()),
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

@dataclasses.dataclass
class _DistrictJudgeFinder:
    """Finds the district judge of each case among the names it is given.

    Attributes:
        roster: the roster of judges.
        courts: the number of each case's court below, or `None`.
        circuits: the number of each case's court of appeals, or `None`.
        years: the year of each case, or `None`.
        panels: the numbers of the judges of each case's panel.
        districts: for each circuit, the positions in `roster` of its
            district judges' rows, and a roster of only them.
        rows: the position in `roster` of each case's judge, or -1.
        scopes: where each case's judge was found (`_COURT_SCOPE`,
            `_CIRCUIT_SCOPE`, or `_ANYWHERE_SCOPE`), or "".
        names: the name that was matched to each case's judge, or `None`.
        places: the place that name was found in, or `None`.
        first_names: the first name found for each case, or `None`.
        first_places: the place that name was found in, or `None`.

    """

    roster: Roster
    courts: list[int | None]
    circuits: list[int | None]
    years: list[int | None]
    panels: list[set[int]]
    districts: dict[int, tuple[np.ndarray, Roster]]
    rows: np.ndarray = dataclasses.field(init = False)
    scopes: np.ndarray = dataclasses.field(init = False)
    names: list[str | None] = dataclasses.field(init = False)
    places: list[str | None] = dataclasses.field(init = False)
    first_names: list[str | None] = dataclasses.field(init = False)
    first_places: list[str | None] = dataclasses.field(init = False)

    """ Initialization Methods """

    def __post_init__(self) -> None:
        """Starts with no judge found for any case."""
        size = len(self.courts)
        self.rows = np.full(size, -1, dtype = 'int64')
        self.scopes = np.full(size, '', dtype = object)
        self.names = [None] * size
        self.places = [None] * size
        self.first_names = [None] * size
        self.first_places = [None] * size

    """ Class Methods """

    @classmethod
    def create(
        cls,
        roster: Roster,
        data: pd.DataFrame,
        *,
        court: str,
        circuit: str | None,
        year: str) -> _DistrictJudgeFinder:
        """Returns a finder for the cases of a table.

        Args:
            roster: the roster of judges.
            data: the cases.
            court: the column of `data` with the number of the court below.
            circuit: the column of `data` with the number of the court of
                appeals, or `None` to search no circuit.
            year: the column of `data` with the year of each case.

        Returns:
            The finder, with no judge found yet.

        """
        circuits: list[int | None] = (
            _whole_numbers(data, circuit) if circuit
            else [None] * len(data))
        districts: dict[int, tuple[np.ndarray, Roster]] = {}
        table = roster.data
        if {'court_type', 'circuit_num'} <= set(table.columns):
            district = (table['court_type'] == _DISTRICT_COURT).to_numpy()
            numbers = pd.to_numeric(
                table['circuit_num'], errors = 'coerce').to_numpy()
            for number in sorted({c for c in circuits if c is not None}):
                positions = np.flatnonzero(district & (numbers == number))
                if positions.size:
                    districts[number] = (positions, Roster(
                        table.iloc[positions], grace = roster.grace))
        return cls(
            roster = roster,
            courts = _whole_numbers(data, court),
            circuits = circuits,
            years = _whole_numbers(data, year),
            panels = _panel_nids(data),
            districts = districts)

    """ Properties """

    @property
    def matched(self) -> np.ndarray:
        """Returns whether each case's judge has been found.

        Returns:
            True for each case whose judge has been found.

        """
        return self.rows >= 0

    """ Public Methods """

    def chosen_names(self) -> list[str | None]:
        """Returns the name of each case's judge, as it was found.

        Returns:
            The name that was matched to each case's judge, or else the first
                name found for the case, or `None`.

        """
        return [
            name if name is not None else first
            for name, first in zip(self.names, self.first_names, strict = True)]

    def chosen_places(self) -> list[str | None]:
        """Returns the place that each case's chosen name was found in.

        Returns:
            The place of each name that `chosen_names` returns, or `None`.

        """
        return [
            place if place is not None else first
            for place, first in zip(
                self.places, self.first_places, strict = True)]

    def try_names(self, place: str, names: Sequence[list[str]]) -> None:
        """Looks for the judge of each case not yet found among a place's names.

        Args:
            place: the name of the place the names were found in.
            names: the names that the place gives for each case, in order.

        """
        for position, listed in enumerate(names):
            if not listed:
                continue
            if self.first_names[position] is None:
                self.first_names[position] = listed[0]
                self.first_places[position] = place
            if self.rows[position] >= 0:
                continue
            for name in listed:
                row, scope = self._match(name, position)
                if row >= 0:
                    self.rows[position] = row
                    self.scopes[position] = scope
                    self.names[position] = name
                    self.places[position] = place
                    break

    """ Private Methods """

    def _allowed(self, row: int, position: int) -> bool:
        """Returns whether a judge can be the district judge of a case.

        Args:
            row: the position of the judge in the roster.
            position: the position of the case.

        Returns:
            Whether the judge did not sit on the case's panel.

        """
        return self.roster.nids([row])[0] not in self.panels[position]

    def _match(self, name: str, position: int) -> tuple[int, str]:
        """Returns the judge that a name on a case refers to.

        Args:
            name: the name, as it was found.
            position: the position of the case.

        Returns:
            The position of the judge in the roster (or -1 if the name fits
                no judge who can be the case's district judge), and where
                the judge was found (or "").

        """
        court = self.courts[position]
        circuit = self.circuits[position]
        year = self.years[position]
        if court is not None:
            row = self.roster.match(name, court, year)
            if row is not None and self._allowed(row, position):
                return row, _COURT_SCOPE
        if circuit is not None and circuit in self.districts:
            positions, district = self.districts[circuit]
            found = district.match(name, None, year)
            if found is not None:
                row = int(positions[found])
                if self._allowed(row, position):
                    return row, _CIRCUIT_SCOPE
            return -1, ''
        if court is None:
            row = self.roster.match(name, None, year)
            if row is not None and self._allowed(row, position):
                return row, _ANYWHERE_SCOPE
        return -1, ''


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


def _judge_names(value: Any) -> list[str]:
    """Returns every judge's name in a value, without titles.

    Args:
        value: a name as CourtListener writes it, names as the rules find
            them ("; " between several, or in a list), or a missing value.

    Returns:
        The names, without titles such as "Judge" and "Hon.", in order.

    """
    named = (_judge_name(str(part)) for part in cases.split_cell(value))
    return [name for name in named if name]


def _panel_nids(data: pd.DataFrame) -> list[set[int]]:
    """Returns the numbers of the judges of each case's panel.

    Args:
        data: the cases, with the "judge_nid1", "judge_nid2", ... columns
            that `code_panels` makes, if it was applied.

    Returns:
        The numbers of each case's judges who were found, which are empty
            for every case if `code_panels` was not applied.

    """
    columns = [
        c for c in data.columns if re.fullmatch(r'judge_nid\d+', str(c))]
    if not columns:
        return [set() for _ in range(len(data))]
    numbers = data[columns].apply(pd.to_numeric, errors = 'coerce')
    return [
        {int(v) for v in row if not np.isnan(v)}
        for row in numbers.to_numpy(dtype = 'float64')]


def _whole_numbers(data: pd.DataFrame, column: str) -> list[int | None]:
    """Returns a column as whole numbers.

    Args:
        data: the cases.
        column: the column, which may be missing.

    Returns:
        Each row's value as a whole number, or `None` if it is missing or
            not a number (every row, if `data` lacks the column).

    """
    if column not in data.columns:
        return [None] * len(data)
    numbers = pd.to_numeric(data[column], errors = 'coerce')
    return [_whole(value) for value in numbers]
