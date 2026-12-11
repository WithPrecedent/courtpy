"""Tests finding the judges of district dockets in CourtListener's dockets."""

from __future__ import annotations

import bz2
import collections
import csv
import io
import pathlib

import amos
import pandas as pd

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


def test_technique_is_in_the_library() -> None:
    assert amos.library.classify('add_district_docket') == 'merger'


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


def test_add_district_docket(tmp_path: pathlib.Path) -> None:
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
    source = write_dockets(tmp_path / 'dockets-2026-09-30.csv.bz2', rows)
    data = pd.DataFrame(
        {'lower_docket': ['6:20-cr-00025-CEM-DCI-1', '4:19-CR-123', None, '6:20-cv-25', '1:19-cr-00999'],
         'lower_court_name': ['middle_district_of_florida', 'southern_district_of_texas', 'flmd', 'flmd', 'nysd']},
        index = pd.Index(list('abcde'), name = 'case_id'))
    item = courtpy.dockets.AddDistrictDocket().apply(courtpy.Cases.create(data), source = str(source))
    result = item.data
    # The criminal docket, which names no judge, and the judge of the
    # opinion's initials.
    assert result.loc['a', 'lower_docket_id'] == 1
    assert pd.isna(result.loc['a', 'lower_docket_judge'])
    assert result.loc['a', 'lower_docket_initials'] == 'CEM'
    assert result.loc['a', 'lower_docket_initials_judge'] == 'Carlos E. Mendoza'
    # The docket's judge, and its initials, which too few dockets give.
    assert result.loc['b', 'lower_docket_judge'] == 'Lee H. Rosenthal'
    assert result.loc['b', 'lower_docket_initials'] == 'LHR'
    assert pd.isna(result.loc['b', 'lower_docket_initials_judge'])
    # No docket number, and a number that no docket has.
    assert result.loc[['c', 'e'], 'lower_docket_id'].isna().all()
    assert result.loc['d', 'lower_docket_judge'] == 'Paul G. Byron'
    assert list(item.tables['district_judge_initials']['initials']) == ['CEM']
    assert item.history[-1]['matched'] == 3
