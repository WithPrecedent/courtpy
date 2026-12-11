"""Finds the judge of the court below from CourtListener's district dockets.

Many opinions of the courts of appeals give the docket number of the case
in the district court ("D.C. Docket No. 6:20-cr-00025-CEM-DCI-1") but not
the name of its judge, which the federal rules find as "lower_docket" (see
the "review" rules). CourtListener's bulk file of dockets has the district
courts' dockets too, many with their judge ("assigned_to_str") or the
initials that the court gives its judges in docket numbers
("federal_dn_judge_initials_assigned"). `add_district_docket` finds each
case's district docket there, and the judge whose initials end the docket
number, from the dockets that give both a judge's name and initials.

Contents:
    AddDistrictDocket: adds the judge of each case's district docket.
    docket_parts: returns the year, type, number, and initials of a district
        court's docket number.
    judge_initials: returns the judge that each set of initials names in
        each district court.
    _COLUMNS: the columns of the bulk file of dockets that are read.
    _CORE_DIGITS: the digits of the number in CourtListener's core of a
        district docket number.
    _DOCKET: pattern of a district court's docket number.
    _FEWEST_DOCKETS: the fewest dockets that must give a judge's initials
        and name for the initials to name the judge.
    _LEAST_SHARE: the least share of a court's dockets with a set of
        initials that must name the same judge.
    _TYPES: the other spellings of the types of cases, by the type.

"""

from __future__ import annotations

import collections
import dataclasses
import re
from collections.abc import Iterable, Iterator
from typing import Any

import amos
import numpy as np
import pandas as pd

from ..core import cases, utilities
from . import courts

_COLUMNS: tuple[str, ...] = (
    'id', 'court_id', 'docket_number', 'docket_number_core',
    'assigned_to_str', 'federal_dn_judge_initials_assigned')
# CourtListener's core of a district docket number is the year's two digits
# and the number's five ("1:20-cv-00549" is "2000549").
_CORE_DIGITS: int = 5
# A district docket number: an optional office ("6:"), the year, the type of
# case, the number, the initials of judges ("-CEM-DCI"), and a defendant's
# number ("-1"), as courts write them.
_DOCKET: re.Pattern[str] = re.compile(
    r'(?:\d{1,2}\s?:\s?)?(?P<year>\d{2})\s?[-\u2010-\u2014]\s?'
    r'(?P<type>[A-Z]{1,4})\s?[-\u2010-\u2014]?\s?(?P<number>\d{1,6})'
    r'(?P<initials>(?:-[A-Z]{1,4}\b)*)',
    re.IGNORECASE)
# Initials name a judge only if enough dockets say so, nearly all alike, so
# that a docket mistyped or reassigned does not decide.
_FEWEST_DOCKETS: int = 3
_LEAST_SHARE: float = 0.8
_TYPES: dict[str, str] = {'CRIM': 'CR', 'CIV': 'CV'}


@dataclasses.dataclass
class AddDistrictDocket(amos.Merger):
    """Adds the judge of each case's district docket from CourtListener.

    Each case's district docket is found in CourtListener's bulk file of
    dockets by its court below ("lower_court_name", as the header rules
    find it) and its docket number there ("lower_docket", as the "review"
    rules find it): CourtListener's core of the number (the year and the
    number) and the type of case ("cr" or "cv"). The judge whose initials
    end the docket number in the opinion (the first initials, since the
    second are usually a magistrate judge's), or else in the docket, is
    found among the dockets of the court that give both a judge's name and
    initials (see `judge_initials`). It adds:

    | Column | Meaning |
    | --- | --- |
    | `lower_docket_id` | CourtListener's id of the district docket. |
    | `lower_docket_judge` | The judge that the district docket names, as CourtListener writes the name. CourtListener names the judge assigned to the case now, who may have taken it over after the decision appealed from. |
    | `lower_docket_initials` | The initials of the judge at the end of the docket number in the opinion (such as "CEM"), or else in the district docket. |
    | `lower_docket_initials_judge` | The judge whom those initials name in the court below. |

    The table of initials is added to the dataset's tables as
    "district_judge_initials". Reading the bulk file of dockets takes a few
    minutes, since it has the dockets of every court.

    Like every merger of `amos`, it never adds, removes, or reorders rows,
    and records how many rows it matched in the dataset's history. It takes
    these parameters:

    | Parameter | Meaning |
    | --- | --- |
    | `source` | The bulk file of dockets ("dockets-{date}.csv.bz2"), looked for in the current folder and then in the clerk's input folder. Without it, the file of `bulk_date` in `bulk_folder` is used (and downloaded if it is missing). |
    | `bulk_folder`, `bulk_date`, `stream` | Without a `source`, where the bulk files are kept, the date of the files to use (the newest by default), and whether to read the file without saving it, as `download_courtlistener` takes them. |
    | `docket`, `court` | The columns with the docket number in the court below and that court's name (courtpy's, or CourtListener's id). They are "lower_docket" and "lower_court_name" unless others are set. |
    | `prefix` | Text to put before the names of the added columns. It is "lower_docket_" unless another is set. |

    """

    """ Public Methods """

    def apply(
        self,
        item: amos.Dataset,
        *,
        source: Any = None,
        bulk_folder: Any = None,
        bulk_date: Any = None,
        stream: Any = False,
        docket: str = 'lower_docket',
        court: str = 'lower_court_name',
        prefix: str | None = 'lower_docket_',
        **kwargs: Any) -> amos.Dataset:
        """Adds the judge of each case's district docket.

        Args:
            item: the dataset of parsed cases.
            source: the path of the bulk file of dockets, found as the clerk
                finds files. Defaults to `None`, in which case the file of
                `bulk_date` in `bulk_folder` is used.
            bulk_folder: without a `source`, the folder of the bulk files,
                found with the clerk. Defaults to `None`, in which case
                "bulk" in `utilities.data_folder()` is used.
            bulk_date: without a `source`, the date of the bulk files.
                Defaults to `None` (the newest).
            stream: without a `source`, whether to read the file without
                saving it. Defaults to `False`.
            docket: the column of `item` with the docket number in the court
                below. Defaults to "lower_docket".
            court: the column of `item` with the court below (courtpy's
                name for it, or CourtListener's id). Defaults to
                "lower_court_name".
            prefix: text to put before the names of the added columns.
                Defaults to "lower_docket_".
            **kwargs: not used.

        Raises:
            KeyError: if `item` lacks `docket` or `court`.
            ValueError: if an added column would have the name of a column of
                the data.

        Returns:
            The dataset with the added columns.

        """
        prefix = prefix or ''
        data = item.data
        cases.require_columns(data, [docket, court], repr(self.name))
        parts = [docket_parts(value) for value in data[docket]]
        court_ids = _court_ids(data[court])
        keys = [
            (court_id, f'{found[0]}{found[2].zfill(_CORE_DIGITS)}')
            if found and court_id else None
            for found, court_id in zip(parts, court_ids, strict = True)]
        wanted = {key for key in keys if key is not None}
        chunks = (
            self._read(
                source, bulk_folder, bulk_date, stream,
                sorted({court_id for court_id, _ in wanted}))
            if wanted else iter(()))
        matched, initials = _scan(chunks, wanted)
        table = judge_initials(initials)
        named = {
            (str(court_id), str(letters)): str(judge)
            for court_id, letters, judge in zip(
                table['court_id'], table['initials'], table['judge'],
                strict = True)}
        added = _added(
            parts, keys, court_ids, matched = matched, named = named,
            prefix = prefix)
        added.index = data.index
        clashes = [c for c in added.columns if c in data.columns]
        if clashes:
            message = (
                f'{self.name!r} would add columns named {clashes}, which the '
                f'data already has: set "prefix" to tell them apart')
            raise ValueError(message)
        item.replace(pd.concat([data, added], axis = 1))
        item.tables['district_judge_initials'] = table
        item.record(
            self.name,
            rows = len(data),
            matched = int(added[f'{prefix}id'].notna().sum()),
            created = list(added.columns))
        return item

    def match(
        self,
        data: pd.DataFrame,
        other: pd.DataFrame,  # noqa: ARG002
        **kwargs: Any) -> Any:
        """Returns no row of the dockets for any case.

        The dockets are read a chunk at a time, which `apply` searches,
        rather than as one table that each case matches.

        Args:
            data: the cases.
            other: a table of dockets.
            **kwargs: not used.

        Returns:
            -1 for each case.

        """
        return np.full(len(data), -1, dtype = 'int64')

    """ Private Methods """

    def _read(
        self,
        source: Any,
        bulk_folder: Any,
        bulk_date: Any,
        stream: Any,
        court_ids: list[str]) -> Iterator[pd.DataFrame]:
        """Yields the dockets of some courts from the bulk file of dockets.

        Args:
            source: the path of the bulk file, or `None`.
            bulk_folder: without a `source`, the folder of the bulk files.
            bulk_date: without a `source`, the date of the bulk files.
            stream: without a `source`, whether to read the file without
                saving it.
            court_ids: CourtListener's ids of the courts whose dockets are
                read.

        Yields:
            pd.DataFrame: the dockets of each chunk, as text.

        """
        keep = {'court_id': court_ids}
        if source is not None:
            yield from amos.loaders.read_chunks(
                utilities.locate(source, self.clerk),
                columns = list(_COLUMNS),
                keep = keep,
                double_quote = False,
                escape_char = '\\')
            return
        from ..sources import courtlistener  # noqa: PLC0415 (a cycle)
        client = courtlistener.CourtListener(
            bulk_folder = (
                utilities.locate(bulk_folder, self.clerk) if bulk_folder
                else None),
            bulk_date = utilities.to_date(bulk_date),
            stream = utilities.to_bool(stream))
        yield from client.read_bulk_chunks(
            'dockets', columns = list(_COLUMNS), keep = keep)


""" Public Functions """


def docket_parts(value: Any) -> tuple[str, str, str, list[str]] | None:
    """Returns the parts of a district court's docket number.

    Args:
        value: the docket number, such as "6:20-cr-00025-CEM-DCI-1" or
            "18-CV-1234".

    Returns:
        The year's two digits, the type of case (such as "CR" or "CV"), the
            number without its leading zeros, and the initials of judges
            after it (such as ["CEM", "DCI"]), or `None` if `value` is not a
            docket number.

    """
    if not isinstance(value, str):
        return None
    found = _DOCKET.search(value)
    if found is None:
        return None
    kind = found.group('type').upper()
    initials = [
        part.upper() for part in found.group('initials').split('-') if part]
    return (
        found.group('year'), _TYPES.get(kind, kind),
        found.group('number').lstrip('0') or '0', initials)


def judge_initials(counts: collections.Counter[tuple[str, str, str]]) -> (
        pd.DataFrame):
    """Returns the judge that each set of initials names in each court.

    Courts end their docket numbers with the initials of the judges of the
    case ("6:20-cr-00025-CEM-DCI" for Judge Carlos E. Mendoza and a
    magistrate judge), which CourtListener keeps for many dockets beside
    the name of the judge. Initials name a judge in a court if at least
    `_FEWEST_DOCKETS` dockets give both, and at least `_LEAST_SHARE` of them
    name the same judge.

    Args:
        counts: the number of dockets of each court that give each set of
            initials and each judge's name, by (court id, initials, name).

    Returns:
        A table with a row for each court and set of initials that names a
            judge: "court_id", "initials", "judge", "dockets" (that give the
            initials and a name), and "share" (of them that give the judge).

    """
    columns = ['court_id', 'initials', 'judge', 'dockets', 'share']
    if not counts:
        return pd.DataFrame(columns = columns)
    table = pd.DataFrame(
        [(*key, count) for key, count in counts.items()],
        columns = ['court_id', 'initials', 'judge', 'count'])
    table['dockets'] = table.groupby(
        ['court_id', 'initials'])['count'].transform('sum')
    table['share'] = table['count'] / table['dockets']
    table = table.sort_values(
        ['court_id', 'initials', 'count'], ascending = [True, True, False])
    table = table.drop_duplicates(['court_id', 'initials'])
    kept = table[
        (table['dockets'] >= _FEWEST_DOCKETS)
        & (table['share'] >= _LEAST_SHARE)]
    return kept[columns].reset_index(drop = True)


""" Private Functions """


def _added(
    parts: list[tuple[str, str, str, list[str]] | None],
    keys: list[tuple[str, str] | None],
    court_ids: list[str | None],
    *,
    matched: dict[tuple[str, str], list[tuple[str, str, str, str]]],
    named: dict[tuple[str, str], str],
    prefix: str) -> pd.DataFrame:
    """Returns the added columns of each case.

    Args:
        parts: the parts of each case's docket number (see `docket_parts`).
        keys: each case's court id and core of the docket number.
        court_ids: each case's court id.
        matched: the dockets found for each key, as tuples of the docket's
            id, type, judge, and initials.
        named: the judge that each court's initials name.
        prefix: text to put before the names of the columns.

    Returns:
        The columns, in the order of the cases.

    """
    ids, judges, initials, initials_judges = [], [], [], []
    for found, key, court_id in zip(parts, keys, court_ids, strict = True):
        dockets = matched.get(key, []) if key else []
        if found and dockets:
            same = [d for d in dockets if d[1] in {'', found[1]}]
            dockets = same or dockets
        chosen = _chosen(dockets)
        given = found[3][0] if found and found[3] else ''
        letters = given or (chosen[3] if chosen else '')
        ids.append(chosen[0] if chosen else None)
        judges.append((chosen[2] or None) if chosen else None)
        initials.append(letters or None)
        initials_judges.append(
            named.get((court_id, letters)) if court_id and letters else None)
    return pd.DataFrame({
        f'{prefix}id': pd.array(
            [int(i) if i else None for i in ids], dtype = 'Int64'),
        f'{prefix}judge': pd.array(judges, dtype = object),
        f'{prefix}initials': pd.array(initials, dtype = object),
        f'{prefix}initials_judge': pd.array(initials_judges, dtype = object)})


def _chosen(
    dockets: list[tuple[str, str, str, str]]) -> (
        tuple[str, str, str, str] | None):
    """Returns the docket to use of those that a case's docket number fits.

    Args:
        dockets: the dockets, as tuples of id, type, judge, and initials.

    Returns:
        The first docket that names a judge, or else the first, or `None`.

    """
    for docket in dockets:
        if docket[2]:
            return docket
    return dockets[0] if dockets else None


def _court_ids(values: Iterable[Any]) -> list[str | None]:
    """Returns CourtListener's id of each court below.

    Args:
        values: courtpy's names of the courts (such as
            "middle_district_of_florida") or CourtListener's ids (such as
            "flmd").

    Returns:
        CourtListener's id of each court, or `None` if it is not known.

    """
    table = courts.court_table()
    ids = dict(zip(
        table['court'].astype(str), table['courtlistener_name'], strict = True))
    known = set(table['courtlistener_name'].dropna().astype(str))
    found: list[str | None] = []
    for value in values:
        if not isinstance(value, str):
            found.append(None)
        elif value in known:
            found.append(value)
        else:
            court_id = ids.get(value)
            found.append(court_id if isinstance(court_id, str) else None)
    return found


def _scan(
    chunks: Iterable[pd.DataFrame],
    wanted: set[tuple[str, str]]) -> tuple[
        dict[tuple[str, str], list[tuple[str, str, str, str]]],
        collections.Counter[tuple[str, str, str]]]:
    """Finds the wanted dockets and counts initials with names in chunks.

    Args:
        chunks: the dockets, a chunk at a time, as text.
        wanted: the court ids and cores of the dockets to find.

    Returns:
        The dockets found for each wanted key (as tuples of id, type of
            case, judge, and initials), and the number of dockets that give
            each court's initials with each judge's name.

    """
    matched: dict[tuple[str, str], list[tuple[str, str, str, str]]] = {}
    counts: collections.Counter[tuple[str, str, str]] = collections.Counter()
    for chunk in chunks:
        named = chunk[
            (chunk['assigned_to_str'] != '')
            & (chunk['federal_dn_judge_initials_assigned'] != '')]
        counts.update(collections.Counter(zip(
            named['court_id'],
            named['federal_dn_judge_initials_assigned'].str.upper(),
            named['assigned_to_str'], strict = True)))
        keys = list(zip(
            chunk['court_id'], chunk['docket_number_core'], strict = True))
        hits = [key in wanted for key in keys]
        for row, key in zip(
                chunk[hits].itertuples(index = False),
                [k for k, hit in zip(keys, hits, strict = True) if hit],
                strict = True):
            found = docket_parts(row.docket_number)
            matched.setdefault(key, []).append((
                str(row.id), found[1] if found else '',
                str(row.assigned_to_str),
                str(row.federal_dn_judge_initials_assigned).upper()))
    return matched, counts
