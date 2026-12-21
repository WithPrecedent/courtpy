"""Tests the fjc_idb module."""

from __future__ import annotations

import pathlib
from typing import Any

import amos
import fjc_idb
import fjc_idb.main
import pandas as pd
import pytest
from conftest import make_cluster, make_opinion

import courtpy
from courtpy import fjc_idb as idb

# Invented appeals, in the layout of fjc-idb's parsed table of appeals. The
# D.C. Circuit's appeal was remanded by the Supreme Court and ended twice,
# and the Fifth and Eleventh Circuits each have an appeal 18-11574.
APPEALS = [
    ('First Circuit', '0801234', 'No. 08-1234', None, '2008-03-01', '2009-05-01', 'Criminal', 1),
    ('First Circuit', '1701234', 'No. 17-1234', None, '2017-03-01', '2018-05-01', 'Criminal', 1),
    ('D.C. Circuit', '1507034', 'No. 15-7034', None, '2015-04-08', '2019-05-14', 'U.S. civil', 1),
    ('D.C. Circuit', '1507034', 'No. 15-7034', 'Remanded from the Supreme Court', '2020-06-03', '2020-08-18', 'U.S. civil', 0),
    ('Second Circuit', '1803672', 'No. 18-3672', None, '2018-11-01', '2019-06-03', 'Private civil', 0),
    ('Second Circuit', '1803701', 'No. 18-3701', None, '2018-11-05', '2019-06-03', 'Private civil', 0),
    ('Fifth Circuit', '1811574', 'No. 18-11574', None, '2018-10-01', '2019-07-03', 'Criminal', 0),
    ('Eleventh Circuit', '1811574', 'No. 18-11574', None, '2018-04-11', '2019-05-09', 'Prisoner', 0)]
COLUMNS = [
    'circuit', 'docket_num_idb', 'docket_number', 'reopened_or_remanded',
    'docket_date', 'judgment_date', 'appeal_type', 'published']


def table() -> pd.DataFrame:
    """Returns the invented appeals as fjc-idb's table of them."""
    data = pd.DataFrame(APPEALS, columns = COLUMNS)
    for column in ('docket_date', 'judgment_date'):
        data[column] = pd.to_datetime(data[column])
    return data


def cases(**columns: list[Any]) -> amos.Dataset:
    """Returns a dataset of parsed cases with the columns given."""
    return amos.Dataset(pd.DataFrame(columns))


def save(folder: pathlib.Path, number: int, court: str, docket: str, date: str) -> None:
    """Saves a CourtListener case with a docket, as the bulk data does."""
    cluster = make_cluster(number, date_filed = date)
    path = courtpy.courtlistener.case_path(folder, court, cluster['id'])
    courtpy.courtlistener.save_case(path, {
        'source': 'courtlistener',
        'court': {'id': court, 'full_name': f'Court of Appeals ({court})'},
        'cluster': cluster,
        'docket': {'id': number * 10, 'court_id': court, 'docket_number': docket},
        'citations': [],
        'opinions': [courtpy.courtlistener.slim_opinion(make_opinion(number * 10, number))]})


def test_add_idb_is_a_merger() -> None:
    assert amos.library.classify('add_idb') == 'merger'


def test_add_idb() -> None:
    dataset = cases(
        court = ['ca1', 'ca5', 'ca11', 'ca2', 'cafc', 'scotus', 'ca1'],
        docket_number = [
            '17-1234', '18-11574', 'No. 18-11574', '18-9999-cv, 18-3701-cv',
            '2018-1234', '17-1234', None],
        date_filed = [
            '2018-05-01', '2019-07-03', '2019-05-09', '2019-06-03',
            '2019-01-01', '2019-01-01', '2018-05-01'])
    result = idb.AddIdb().apply(dataset, source = table(), indicator = 'found')
    data = result.data
    assert list(data['found']) == [True, True, True, True, False, False, False]
    assert list(data['idb_circuit'].iloc[:4]) == [
        'First Circuit', 'Fifth Circuit', 'Eleventh Circuit', 'Second Circuit']
    # The first docket number that the database has is used.
    assert data['idb_docket_number'].iloc[3] == 'No. 18-3701'
    assert data['idb_appeal_type'].iloc[2] == 'Prisoner'
    assert data['idb_judgment_date'].iloc[:5].isna().tolist() == [False] * 4 + [True]
    assert [c for c in data.columns if c.startswith('idb_')] == [f'idb_{c}' for c in COLUMNS]
    record = result.history[-1]
    assert (record['technique'], record['source'], record['rows'], record['matched']) == (
        'add_idb', 'DataFrame', 7, 4)


def test_fill_from_idb() -> None:
    data = pd.DataFrame({
        # 0: the opinion gives nothing; 1: the opinion gives another court,
        # whose docket the database's number is not; 2: the opinion gives
        # both; 3: the database has nothing.
        'lower_court_name': [None, 'district_of_utah', 'district_of_utah', None],
        'lower_docket': [None, None, '2:19-cv-00123', None],
        'type_criminal': [True, False, False, False]})
    filled = idb.fill_from_idb(
        data,
        pd.Series(['Middle District of Florida', 'District of Colorado', 'District of Utah', None]),
        pd.Series(['1001870', '1900123', 1900999.0, None]))
    assert filled['lower_court_name'].tolist()[:3] == [
        'middle_district_of_florida', 'district_of_utah', 'district_of_utah']
    assert filled['lower_docket'].tolist()[::2] == ['10-cr-01870', '2:19-cv-00123']
    assert filled['lower_court_name'].isna().tolist() == [False, False, False, True]
    assert filled['lower_docket'].isna().tolist() == [False, True, False, True]
    assert filled['lower_from_idb'].tolist() == [True, False, False, False]
    assert pd.notna(filled['lower_court_num'][0])
    assert pd.isna(filled['lower_court_num'][3])


def test_add_idb_district() -> None:
    assert amos.library.classify('add_idb_district') == 'munger'
    appeals = table().assign(
        district_of_origin = ['District of Massachusetts', 'District of Maine', *[None] * 6],
        district_docket = ['0700321', '1600555', *[None] * 6])
    dataset = cases(
        court = ['ca1', 'ca1', 'ca1'],
        docket_number = ['08-1234', '17-1234', '99-0001'],
        date_filed = ['2009-05-01', '2018-05-01', '2018-05-01'],
        type_criminal = [True, True, False],
        lower_court_name = [None, 'district_of_maine', None],
        lower_docket = [None, '2:16-cr-00555-JAW', None])
    data = idb.AddIdbDistrict().apply(dataset, source = appeals).data
    # The first case gets its court and docket from the database; the
    # second keeps the opinion's; the third is not in the database.
    assert data['lower_court_name'].tolist()[:2] == ['district_of_massachusetts', 'district_of_maine']
    assert data['lower_court_num'].tolist()[:2] == [1026, 1024]
    assert data['lower_docket'].tolist()[:2] == ['07-cr-00321', '2:16-cr-00555-JAW']
    assert data['lower_from_idb'].tolist() == [True, False, False]
    assert pd.isna(data['lower_court_name'][2])
    # No database columns are left behind.
    assert not [c for c in data.columns if c.startswith('_idb_')]


def test_add_idb_district_without_files(tmp_path: pathlib.Path) -> None:
    dataset = cases(
        court_num = [1], docket_number = ['14-0001'],
        date_filed = ['2015-06-15'], type_criminal = [False])
    with pytest.warns(amos.AmosWarning, match = 'Integrated Database'):
        data = idb.AddIdbDistrict().apply(
            dataset, folder = tmp_path, download = False).data
    assert data['lower_from_idb'].tolist() == [False]


def test_add_idb_to_dockets() -> None:
    cases = courtpy.Cases.create(pd.DataFrame({
        'case_id': ['a', 'b'],
        'court': ['ca2', 'ca1'],
        'docket_number': ['18-9999-cv, 18-3701-cv', '17-1234'],
        'date_filed': ['2019-06-03', '2018-05-01']}))
    dockets = courtpy.code(cases, ['cases_to_dockets'])
    assert isinstance(dockets, courtpy.Dockets)
    assert list(dockets.data['docket']) == ['18-9999', '18-3701', '17-1234']
    result = idb.AddIdb().apply(dockets, source = table(), indicator = 'found')
    data = result.data
    # Each docket is matched by its own number only, so the docket that the
    # database lacks is not given its sibling's record.
    assert list(data['found']) == [False, True, True]
    assert data.loc['a-2', 'idb_docket_number'] == 'No. 18-3701'
    assert pd.isna(data.loc['a-1', 'idb_docket_number'])
    assert result.history[-1]['matched'] == 2
    # Made cases again, each case has its first docket's record.
    back = courtpy.code(result, ['dockets_to_cases'])
    assert isinstance(back, courtpy.Cases)
    assert back.data.loc['a', 'docket_numbers'] == '18-9999; 18-3701'
    assert pd.isna(back.data.loc['a', 'idb_docket_number'])


def test_reopened_appeals() -> None:
    dataset = cases(
        court = ['cadc'] * 4,
        docket_number = ['15-7034'] * 4,
        date_filed = ['2016-01-01', '2019-05-14', '2020-08-18', '2021-03-01'])
    result = idb.AddIdb().apply(dataset, source = table(), columns = 'judgment_date')
    # The record whose judgment is nearest the decision is used.
    assert [str(d.date()) for d in result.data['idb_judgment_date']] == [
        '2019-05-14', '2019-05-14', '2020-08-18', '2020-08-18']
    # A record of an appeal docketed after the decision is never used.
    remand = table().drop(index = 2)
    result = idb.AddIdb().apply(
        cases(court = ['cadc'], docket_number = ['15-7034'], date_filed = ['2019-05-14']),
        source = remand, indicator = 'found')
    assert list(result.data['found']) == [False]
    # Without dates, the latest record is used.
    result = idb.AddIdb().apply(
        cases(court = ['cadc'], docket_number = ['15-7034']),
        source = table(), columns = 'reopened_or_remanded')
    assert result.data['idb_reopened_or_remanded'].iloc[0] == 'Remanded from the Supreme Court'


def test_rules_columns() -> None:
    # Cases from Lexis-Nexis have the federal rules' numbers for the courts
    # (12 is the D.C. Circuit and 13 the Federal Circuit) and years.
    dataset = cases(
        court_num = [12, 1, 13, None],
        docket_numbers = [['15-7034'], ['17-1234', '17-1235'], ['18-1234'], ['17-1234']],
        year = [2019, 2018, 2019, 2018])
    result = idb.AddIdb().apply(
        dataset, source = table(), columns = ['judgment_date'], indicator = 'found')
    assert list(result.data['found']) == [True, True, False, False]
    assert str(result.data['idb_judgment_date'].iloc[0].date()) == '2019-05-14'


def test_needed_columns() -> None:
    with pytest.raises(KeyError, match = 'courts'):
        idb.AddIdb().apply(cases(docket_number = ['17-1234']), source = table())
    with pytest.raises(KeyError, match = 'docket numbers'):
        idb.AddIdb().apply(cases(court = ['ca1']), source = table())
    with pytest.raises(KeyError, match = 'docket_num_idb'):
        idb.AddIdb().apply(
            cases(court = ['ca1'], docket_number = ['17-1234']),
            source = table().drop(columns = ['docket_number', 'docket_num_idb']))


def test_a_csv_file(tmp_path: pathlib.Path) -> None:
    # The CSV file that the fjc-idb command makes keeps the docket numbers
    # that begin with 0, and its dates are read as dates.
    path = tmp_path / 'fjc_idb_appellate_data_2008_2026.csv'
    table().drop(columns = 'docket_number').to_csv(path, index = False)
    read = idb.AddIdb().read(path)
    assert read['docket_num_idb'].iloc[0] == '0801234'
    assert pd.api.types.is_datetime64_any_dtype(read['judgment_date'])
    result = idb.AddIdb().apply(
        cases(court = ['ca1'], docket_number = ['08-1234'], date_filed = ['2009-05-01']),
        source = path, columns = 'appeal_type', indicator = 'found')
    assert list(result.data['found']) == [True]
    assert result.history[-1]['source'] == str(path)


def test_years_of_the_cases(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[Any, ...]] = []

    def appeals(start: int, stop: int, folder: Any, **kwargs: Any) -> pd.DataFrame:
        calls.append((start, stop, folder, kwargs))
        return table()

    monkeypatch.setattr(idb, 'appeals', appeals)
    dataset = cases(
        court = ['ca1', 'cadc', 'scotus'],
        docket_number = ['17-1234', '15-7034', '1'],
        date_filed = ['2018-05-01', '2019-05-14', '1950-01-01'])
    result = idb.AddIdb().apply(dataset, district = 'false', download = 'no')
    # The years begin with the database's first and end with the year after
    # the latest decision.
    assert calls[-1] == (2008, 2020, None, {'district': False, 'download': False})
    assert result.history[-1]['source'] == 'FJC IDB appeals, 2008-2020'
    idb.AddIdb().apply(
        cases(court = ['ca1'], docket_number = ['17-1234'], date_filed = ['2018-05-01']),
        district = True, folder = '~/idb')
    assert calls[-1][:3] == (2018, 2019, pathlib.Path('~/idb').expanduser())
    assert calls[-1][3]['district'] is True
    with pytest.raises(ValueError, match = 'begin in 2008'):
        idb.AddIdb().apply(
            cases(court = ['ca1'], docket_number = ['05-1234'], date_filed = ['2005-06-01']))


def test_download(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    calls: list[tuple[Any, ...]] = []

    def download(kind: str, start: int, stop: int, root: pathlib.Path, **kwargs: Any) -> list[pathlib.Path]:
        calls.append((kind, start, stop, root, kwargs))
        return [root / f'{kind}{start}']

    monkeypatch.setattr(fjc_idb, 'download', download)
    appellate = tmp_path / 'appellate'
    appellate.mkdir()
    (appellate / 'ap17.sas7bdat').touch()
    (appellate / 'ap18_0.sas7bdat').touch()
    # Only the years that are missing are asked for.
    assert idb.download(2017, 2020, tmp_path) == [tmp_path / 'appellate2019']
    assert calls == [('appellate', 2019, 2020, tmp_path, {'overwrite': False})]
    calls.clear()
    idb.download(2017, 2018, tmp_path)
    assert calls == []
    idb.download(2017, 2018, tmp_path, district = True, overwrite = True)
    assert [call[:3] for call in calls] == [
        ('appellate', 2017, 2018), ('civil', 2017, 2018), ('criminal', 2017, 2018)]
    # The years begin with the database's first.
    calls.clear()
    idb.download(2000, 2008, tmp_path)
    assert calls[0][:3] == ('appellate', 2008, 2008)
    with pytest.raises(ValueError, match = 'begin in 2008'):
        idb.download(2000, 2005, tmp_path)


def test_default_folder(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    calls: list[pathlib.Path] = []
    monkeypatch.setenv('COURTPY_DATA_DIR', str(tmp_path))
    monkeypatch.setattr(
        fjc_idb, 'download',
        lambda kind, start, stop, root, **kwargs: calls.append(root) or [])
    idb.download(2019, 2019)
    assert calls == [tmp_path / 'fjc_idb']


def test_appeals(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    calls: list[tuple[Any, ...]] = []
    monkeypatch.setattr(
        fjc_idb.main, 'import_data',
        lambda *args: calls.append(('import', *args)) or 'imported')
    monkeypatch.setattr(
        fjc_idb.main, 'parse_data',
        lambda data, kind, **kwargs: calls.append(('parse', data, kind, kwargs)) or table())
    monkeypatch.setattr(
        fjc_idb, 'merge_district',
        lambda *args, **kwargs: calls.append(('merge', *args, kwargs)) or table())
    monkeypatch.setattr(
        fjc_idb, 'download',
        lambda *args, **kwargs: calls.append(('download', *args[:3])) or [])
    assert idb.appeals(2017, 2018, tmp_path, download = False).equals(table())
    assert calls == [
        ('import', 'appellate', 2017, 2018, tmp_path / 'appellate'),
        ('parse', 'imported', 'appellate', {'fix_city_spellings': True})]
    calls.clear()
    idb.appeals(2017, 2018, tmp_path, district = True)
    assert calls == [
        ('download', 'appellate', 2017, 2018),
        ('download', 'civil', 2017, 2018),
        ('download', 'criminal', 2017, 2018),
        ('merge', 2017, 2018, tmp_path, {'fix_city_spellings': True, 'export': False})]


def test_add_idb_in_a_wrangler(tmp_path: pathlib.Path) -> None:
    # A file of the database that the settings name is found as the clerk
    # finds files: in the input folder.
    folder = tmp_path / 'data' / 'courtlistener'
    save(folder, 1, 'ca2', '18-3672-cv, 18-3701-cv', '2019-06-03')
    save(folder, 2, 'cadc', '15-7034', '2020-08-18')
    save(folder, 3, 'cafc', '2019-1234', '2019-06-03')
    table().to_csv(tmp_path / 'data' / 'appeals.csv', index = False)
    settings = tmp_path / 'study.ini'
    settings.write_text(
        '[files]\n'
        'input_folder = data\n'
        '[court_project]\n'
        'court_workers = wrangler\n'
        '[wrangler]\n'
        'techniques = load_courtlistener, add_idb\n'
        '[add_idb_parameters]\n'
        'source = appeals.csv\n'
        'columns = appeal_type, judgment_date\n'
        'indicator = in_idb\n', encoding = 'utf-8')
    result = courtpy.Project.create(settings, clerk = tmp_path).result
    assert list(result.data['in_idb']) == [True, True, False]
    assert list(result.data['idb_appeal_type'].iloc[:2]) == ['Private civil', 'U.S. civil']
    assert str(result.data['idb_judgment_date'].iloc[1].date()) == '2020-08-18'
    assert result.history[-1]['source'] == 'appeals.csv'


def test_load_and_download_idb(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    assert amos.library.classify('load_idb') == 'reference_loader'
    assert amos.library.classify('download_idb') == 'reference_loader'
    calls: list[tuple[Any, ...]] = []
    monkeypatch.setattr(
        idb, 'appeals',
        lambda start, stop, folder, **kwargs: calls.append(('appeals', start, stop, folder, kwargs)) or table())
    monkeypatch.setattr(
        idb, 'download',
        lambda start, stop, folder, **kwargs: calls.append(('download', start, stop, folder, kwargs)) or [])
    # Settings are text, and with no source the current files are used.
    dataset = idb.LoadIdb().apply(None, start_year = '2017', stop_year = 2018, district = 'no')
    assert dataset.data.equals(table())
    assert calls == [('appeals', 2017, 2018, None, {
        'district': False, 'download': True, 'fix_city_spellings': True})]
    calls.clear()
    idb.DownloadIdb().apply(None, source = str(tmp_path), start_year = 2017, refresh = 'true')
    assert calls == [
        ('download', 2017, None, tmp_path, {'district': False, 'overwrite': True}),
        ('appeals', 2017, None, tmp_path, {
            'district': False, 'download': False, 'fix_city_spellings': True})]


# Invented merits appeals for `compare_with_idb`: the First Circuit's 17-1237
# and the Second Circuit's 18-0001 are missing from the cases below, 18-0004
# was not decided on the merits, and 18-0005 was judged after every case.
COMPARED = pd.DataFrame({
    'circuit': ['First Circuit'] * 4 + ['Second Circuit'] * 5,
    'docket_number': [
        'No. 17-1234', 'No. 17-1235', 'No. 17-1236', 'No. 17-1237',
        'No. 18-1', 'No. 18-2', 'No. 18-3', 'No. 18-4', 'No. 18-5'],
    'docket_date': pd.to_datetime(['2017-01-01'] * 9),
    'judgment_date': pd.to_datetime([
        '2018-05-01', '2018-06-01', '2018-07-01', '2018-08-01', '2018-05-01',
        '2018-06-01', '2018-12-01', '2018-06-01', '2019-02-01']),
    'appeal_type': ['19', '4', '19', '3', '21', '4', '4', '4', '4'],
    'disposition': ['1', '2', '1', '6', '1', '2', '3', None, '2'],
    'published': [1, 0, 0, 1, 0, 1, 1, 0, 0],
    'dissents': [0, 1, 0, 0, 0, 0, 0, 0, 0],
    'district_of_origin': ['D. Mass.'] * 4 + ['S.D.N.Y.'] * 5})


def compared_cases() -> courtpy.Cases:
    """Returns cases to compare with `COMPARED`."""
    return courtpy.Cases.create(pd.DataFrame({
        'case_id': ['a', 'b', 'c'],
        'court': ['ca1', 'ca1', 'ca2'],
        'docket_number': ['17-1234, 17-1235', '17-1236', '18-2, 18-3'],
        'date_filed': ['2018-05-01', '2018-07-01', '2018-12-01'],
        'type_criminal': [True, True, False],
        'type_civil': [False, False, True],
        'outcome_reversal': [False, True, True],
        'published': ['True', 'False', None]}))


def test_compare_with_idb_is_a_describer() -> None:
    assert amos.library.classify('compare_with_idb') == 'describer'


def test_compare_with_idb_agreement() -> None:
    cases = compared_cases()
    result = idb.CompareWithIdb().apply(cases, source = COMPARED)
    # The cases stay cases, though they are compared as dockets.
    assert result is cases and isinstance(result, courtpy.Cases)
    table = result.tables['compare_with_idb']
    # The data lacks "dissents" and the parties' columns, so those are left out.
    assert list(table.index) == ['criminal', 'civil', 'reversal', 'published']
    criminal = table.loc['criminal']
    # 17-1235 is criminal in the data and civil in the database.
    assert (criminal['dockets'], criminal['compared'], criminal['matches']) == (5, 5, 4)
    assert (criminal['data_only'], criminal['idb_only']) == (1, 0)
    reversal = table.loc['reversal']
    # 17-1234 (affirmed) is no reversal in either, and 17-1235 (reversed) is
    # no reversal in the data; 17-1236 is affirmed but a reversal in the
    # data; 18-2 (reversed) and 18-3 (affirmed and reversed in part) are both.
    assert (reversal['both_true'], reversal['both_false']) == (2, 1)
    assert (reversal['data_only'], reversal['idb_only']) == (1, 1)
    assert reversal['match_share'] == pytest.approx(0.6)
    published = table.loc['published']
    # Case c's two dockets have no value, so they are not compared.
    assert (published['compared'], published['data_missing']) == (3, 2)
    assert published['kappa'] == pytest.approx(0.4)
    # Cohen's kappa of criminal: 0.8 agree, and 0.48 would by chance.
    assert criminal['kappa'] == pytest.approx((0.8 - 0.48) / 0.52)
    record = result.history[-1]
    assert (record['dockets'], record['matched'], record['idb_appeals'], record['in_data']) == (
        5, 5, 7, 5)


def test_compare_with_idb_missing() -> None:
    result = idb.CompareWithIdb().apply(
        compared_cases(), source = COMPARED, report = ['reversal', 'published'])
    table = result.tables['compare_with_idb_missing']
    assert list(table['group'].unique()) == ['All', 'First Circuit', 'Second Circuit']
    row = table.set_index(['group', 'variable']).loc['All', 'reversal']
    # Seven merits appeals are in the cases' circuits and dates, and the cases
    # have five of them.
    assert (row['appeals'], row['in_data']) == (7, 5)
    assert row['coverage'] == pytest.approx(5 / 7)
    # The missing appeals (17-1237, remanded, and 18-1, affirmed) are half
    # reversals, and three of the five that the data has are.
    assert row['share_in_data'] == pytest.approx(0.6)
    assert row['share_missing'] == pytest.approx(0.5)
    assert row['difference'] == pytest.approx(0.1)
    assert 0 < row['p_value'] <= 1
    # Every appeal the database has, decided on the merits or not.
    every = idb.CompareWithIdb().apply(
        compared_cases(), source = COMPARED, merits_only = False, by = 'district')
    table = every.tables['compare_with_idb_missing']
    assert list(table['group'].unique()) == ['All', 'D. Mass.', 'S.D.N.Y.']
    assert table.set_index(['group', 'variable']).loc[('All', 'criminal'), 'appeals'] == 8


def test_compare_with_idb_variables() -> None:
    cases = compared_cases()
    table = idb.CompareWithIdb().describe(
        cases, source = COMPARED, variables = {'criminal_code': 'type_criminal, appeal_type'})
    assert list(table.index) == ['criminal_code']
    with pytest.raises(KeyError, match = 'dissent'):
        idb.CompareWithIdb().describe(cases, source = COMPARED, variables = 'dissent')
    with pytest.raises(KeyError, match = 'unknown'):
        idb.CompareWithIdb().describe(cases, source = COMPARED, variables = 'nope')
    with pytest.raises(KeyError, match = 'merits_only'):
        idb.CompareWithIdb().describe(cases, source = COMPARED.drop(columns = 'disposition'))


def test_compare_with_idb_figures() -> None:
    pytest.importorskip('matplotlib')
    result = idb.CompareWithIdb().apply(compared_cases(), source = COMPARED, visualize = True)
    record = result.history[-1]
    assert (record['figure'], record['missing_figure']) == (
        'compare_with_idb', 'compare_with_idb_missing')
    matrices = result.figures['compare_with_idb']
    assert [a.get_title() for a in matrices.axes if a.get_visible()][0] == 'criminal (κ = 0.62)'
    differences = result.figures['compare_with_idb_missing']
    labels = [t.get_text() for t in differences.axes[0].get_yticklabels()]
    assert labels[0] == 'All (71% in data)'
