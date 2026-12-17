"""Tests finding the judges of district dockets in CourtListener's dockets."""

from __future__ import annotations

import bz2
import collections
import csv
import io
import pathlib

import amos
import pandas as pd
import pytest

import courtpy
from courtpy import dockets

HEADER = [
    'id', 'court_id', 'docket_number', 'docket_number_core',
    'assigned_to_str', 'federal_dn_judge_initials_assigned', 'source']


def write_dockets(path: pathlib.Path, rows: list[list[object]]) -> pathlib.Path:
    """Writes a bulk file of dockets the way PostgreSQL does."""
    text = io.StringIO()
    writer = csv.writer(text, escapechar = '\\', doublequote = False, lineterminator = '\n')
    writer.writerow(HEADER)
    writer.writerows(rows)
    path.write_bytes(bz2.compress(text.getvalue().encode('utf-8')))
    return path


def test_technique_is_folded_into_add_trial_court() -> None:
    # The district dockets are one of the places that add_trial_court looks.
    assert amos.library.classify('add_trial_court') == 'merger'
    with pytest.raises(ValueError, match = 'not in the library'):
        amos.library.classify('add_district_docket')


def test_docket_parts() -> None:
    assert dockets.docket_parts('6:20-cr-00025-CEM-DCI-1') == ('20', 'CR', '25', ['CEM', 'DCI'])
    assert dockets.docket_parts('USDC No. 5:20-CRIM-2232-1') == ('20', 'CR', '2232', [])
    assert dockets.docket_parts('18-CV-1234') == ('18', 'CV', '1234', [])
    # An appeal's own number has no type of case.
    assert dockets.docket_parts('20-14259') is None
    assert dockets.docket_parts(None) is None


def test_judge_initials() -> None:
    counts = collections.Counter({
        ('flmd', 'CEM', 'Carlos E. Mendoza'): 4,
        # Too few dockets.
        ('flmd', 'PGB', 'Paul G. Byron'): 2,
        # Too many judges for the same initials.
        ('txsd', 'H', 'Lynn N. Hughes'): 5,
        ('txsd', 'H', 'Lee H. Rosenthal'): 5})
    table = dockets.judge_initials(counts)
    assert table[['court_id', 'initials', 'judge']].values.tolist() == [
        ['flmd', 'CEM', 'Carlos E. Mendoza']]
    assert dockets.judge_initials(collections.Counter()).empty


def write_example(tmp_path: pathlib.Path) -> pathlib.Path:
    """Writes a bulk file of dockets of three courts."""
    rows: list[list[object]] = [
        # A criminal docket with no judge, and a civil one of the same number.
        [1, 'flmd', '6:20-cr-00025', '2000025', '', '', '9'],
        [2, 'flmd', '6:20-cv-00025', '2000025', 'Paul G. Byron', 'PGB', '1'],
        # Judge Mendoza's initials on other dockets of the court.
        *[[10 + i, 'flmd', f'6:1{i}-cv-0010{i}', f'1{i}00010{i}', 'Carlos E. Mendoza', 'CEM', '1']
          for i in range(4)],
        [20, 'txsd', '4:19-cr-00123', '1900123', 'Lee H. Rosenthal', 'LHR', '1'],
        # A docket of a court that no case names.
        [30, 'nysd', '1:19-cr-00123', '1900123', 'Jed S. Rakoff', 'JSR', '1']]
    return write_dockets(tmp_path / 'dockets-2026-09-30.csv.bz2', rows)


def test_district_dockets(tmp_path: pathlib.Path) -> None:
    source = write_example(tmp_path)
    found, initials = dockets.district_dockets(
        ['6:20-cr-00025-CEM-DCI-1', '4:19-CR-123', None, '6:20-cv-25', '1:19-cr-00999'],
        ['middle_district_of_florida', 'southern_district_of_texas', 'flmd', 'flmd', 'nysd'],
        source = str(source))
    # The criminal docket, which names no judge, and the judge of the
    # opinion's initials.
    assert found.loc[0, 'id'] == 1 and pd.isna(found.loc[0, 'judge'])
    assert found.loc[0, 'initials'] == 'CEM'
    assert found.loc[0, 'initials_judge'] == 'Carlos E. Mendoza'
    # The docket's judge, and its initials, which too few dockets give.
    assert found.loc[1, 'judge'] == 'Lee H. Rosenthal'
    assert found.loc[1, 'initials'] == 'LHR' and pd.isna(found.loc[1, 'initials_judge'])
    # No docket number, and a number that no docket has.
    assert found.loc[[2, 4], 'id'].isna().all()
    assert found.loc[3, 'judge'] == 'Paul G. Byron'
    assert list(initials['initials']) == ['CEM']


def test_add_trial_court_reads_the_dockets(tmp_path: pathlib.Path) -> None:
    source = write_example(tmp_path)
    numbers = courtpy.courts.court_table().set_index('court')['court_num']
    roster = courtpy.judges.Roster(pd.DataFrame({
        'nid': [1, 2], 'judge': ['Mendoza, Carlos E.', 'Rosenthal, Lee H.'],
        'last_name': ['Mendoza', 'Rosenthal'], 'first_name': ['Carlos', 'Lee'],
        'middle_name': ['E.', 'H.'],
        'court_num': [numbers['middle_district_of_florida'], numbers['southern_district_of_texas']],
        'circuit_num': [11, 5], 'start_year': [2012, 1992], 'end_year': [None, None],
        'president': ['Barack Obama', 'George H.W. Bush'], 'party': [-1, 1]}))
    data = pd.DataFrame({
        'year': [2021, 2020, 2020],
        'lower_court_name': ['middle_district_of_florida', 'southern_district_of_texas', 'flmd'],
        'lower_court_num': [numbers['middle_district_of_florida'], numbers['southern_district_of_texas'], None],
        'lower_docket': ['6:20-cr-00025-CEM-DCI-1', '4:19-CR-123', None],
        'originating_judge': [None, None, 'Paul G. Byron'],
        'district_judges': ['NOBODY', None, None]}, index = pd.Index(list('abc'), name = 'case_id'))
    item = courtpy.judges.AddTrialCourt().apply(
        courtpy.Cases.create(data), source = roster, dockets_source = str(source))
    result = item.data
    # CourtListener's record of the court below comes first, then the
    # district docket (the judge of its initials, or else the one it names),
    # and then the opinion.
    assert list(result['trial_judge_source']) == ['dockets', 'dockets', 'courtlistener']
    assert list(result['trial_judge']) == ['Carlos E. Mendoza', 'Lee H. Rosenthal', 'Paul G. Byron']
    assert list(result['trial_docket_id'].astype(object).where(result['trial_docket_id'].notna(), None)) == [1, 20, None]
    assert result.loc['a', 'trial_docket_initials'] == 'CEM'
    assert list(result['trial_judge_nid'].astype(object).where(result['trial_judge_nid'].notna(), None)) == [1, 2, None]
    assert list(item.tables['district_judge_initials']['initials']) == ['CEM']
    # Without the dockets, the opinion's judge is used.
    alone = courtpy.judges.AddTrialCourt().apply(
        courtpy.Cases.create(data), source = roster, sources = 'courtlistener, opinion').data
    assert list(alone['trial_judge_source'].fillna('')) == ['opinion', '', 'courtlistener']
    # A file that cannot be read leaves the other places, with a warning.
    with pytest.warns(amos.AmosWarning, match = 'district dockets'):
        missing = courtpy.judges.AddTrialCourt().apply(
            courtpy.Cases.create(data), source = roster,
            dockets_source = str(tmp_path / 'no_such.csv.bz2')).data
    assert list(missing['trial_judge_source'].fillna('')) == ['opinion', '', 'courtlistener']
