"""Tests the judges module."""

from __future__ import annotations

import io
import pathlib
import random
from typing import Any

import amos
import chrisjen
import fjc_biographies
import pandas as pd
import pytest
from conftest import make_cluster, make_opinion, write_case

import courtpy
from courtpy import judges, loaders

EXAMPLES = pathlib.Path(__file__).parents[2] / 'examples'
FIRST = 'U.S. Court of Appeals for the First Circuit'
NINTH = 'U.S. Court of Appeals for the Ninth Circuit'
APPEALS = 'U.S. Court of Appeals'
DISTRICT = 'U.S. District Court'
# Invented judges, in the layout of the Federal Judicial Center's file of
# federal judicial service: nid, sequence, name, court type, court,
# president, party, ABA rating, recess appointment, vote type, ayes/nays,
# commission, senior status, and termination.
SERVICE = [
    (101, 1, 'Lynch, Mary Ann', APPEALS, FIRST, 'William J. Clinton', 'Democratic', 'Well Qualified', '', 'Voice', '', '1995-03-17', '', ''),
    (102, 1, 'Howard, John Q.', APPEALS, FIRST, 'George W. Bush', 'Republican', 'Qualified', '', 'Roll Call', ' 99/1', '2002-04-23', '', ''),
    (103, 1, 'Thompson, Rita Mae', APPEALS, FIRST, 'Barack Obama', 'Democratic', 'Exceptionally Well Qualified', '', 'Roll Call', ' 98/0', '2010-03-17', '', ''),
    (104, 1, 'Smith, Milton Dale, Jr.', APPEALS, NINTH, 'George W. Bush', 'Republican', 'Well Qualified', '', 'Voice', '', '2006-05-18', '', ''),
    (105, 1, 'Smith, N[orman] Roy', APPEALS, NINTH, 'George W. Bush', 'Republican', '', '', 'Roll Call', ' 94/0', '2007-03-19', '', ''),
    (106, 1, 'Woods, Dana Paul', DISTRICT, 'U.S. District Court for the District of Massachusetts', 'Ronald Reagan', 'Republican', 'Not Qualified', '', 'Voice', '', '1986-06-16', '2015-06-01', ''),
    (107, 2, 'Stone, Nora H.', APPEALS, FIRST, 'George H.W. Bush', 'Republican', 'Well Qualified', '', 'Voice', '', '1992-04-30', '2001-04-16', ''),
    (107, 1, 'Stone, Nora H.', DISTRICT, 'U.S. District Court for the District of New Hampshire', 'George H.W. Bush', 'Republican', 'Qualified', '', 'Voice', '', '1990-04-27', '', '1992-04-30'),
    (108, 1, 'Fields, R[ay] Lanier III', APPEALS, 'U.S. Court of Appeals for the Fifth Circuit', 'Jimmy Carter', 'Democratic', 'Well Qualified', '', 'Roll Call', ' 60/30', '1979-07-13', '', '1981-10-01'),
    (108, 2, 'Fields, R[ay] Lanier III', APPEALS, 'U.S. Court of Appeals for the Eleventh Circuit', 'None (reassignment)', 'None (reassignment)', '', '', '', '', '1981-10-01', '', ''),
    (109, 1, 'Rake, Jed Saul', DISTRICT, 'U.S. District Court for the Southern District of New York', 'William J. Clinton', 'Democratic', 'Well Qualified', '', 'Voice', '', '1996-03-01', '', ''),
    (110, 1, 'Poser, Richard Allen', APPEALS, 'U.S. Court of Appeals for the Seventh Circuit', 'Ronald Reagan', 'Republican', 'Qualified', '', 'Voice', '', '1981-12-01', '', '2017-09-02'),
    (111, 1, 'Gray, Roger L.', APPEALS, 'U.S. Court of Appeals for the Fourth Circuit', 'William J. Clinton', 'Democratic', '', '2000-12-27', 'Unknown', '', '', '', '2001-07-20'),
    (112, 1, 'Marsh, John', 'Supreme Court', 'Supreme Court of the United States', 'John Adams', 'Federalist', '', '', 'Voice', '', '1801-01-31', '', '1835-07-06')]
SERVICE_COLUMNS = [
    'nid', 'Sequence', 'Judge Name', 'Court Type', 'Court Name',
    'Appointing President', 'Party of Appointing President', 'ABA Rating',
    'Recess Appointment Date', 'Senate Vote Type', 'Ayes/Nays',
    'Commission Date', 'Senior Status Date', 'Termination Date']
DEMOGRAPHICS = [
    (101, 'Lynch', 'Mary', 'Ann', '', '1946', 'Female', 'White'),
    (102, 'Howard', 'John', 'Q.', '', '1955', 'Male', 'White'),
    (103, 'Thompson', 'Rita', 'Mae', '', '1951', 'Female', 'African American'),
    (104, 'Smith', 'Milton', 'Dale', 'Jr.', '1942', 'Male', 'White'),
    (105, 'Smith', 'N[orman]', 'Roy', '', '1949', 'Male', 'Hispanic/White'),
    (106, 'Woods', 'Dana', 'Paul', '', '1947', 'Male', 'White'),
    (107, 'Stone', 'Nora', 'H.', '', '1931', 'Female', 'White'),
    (108, 'Fields', 'R[ay]', 'Lanier', 'III', '1936', 'Male', 'White'),
    (109, 'Rake', 'Jed', 'Saul', '', '1943', 'Male', 'White'),
    (110, 'Poser', 'Richard', 'Allen', '', '1939', 'Male', 'White'),
    (111, 'Gray', 'Roger', 'L.', '', '1953', 'Male', 'African American'),
    (112, 'Marsh', 'John', ' ', '', '1755', '', '')]
DEMOGRAPHICS_COLUMNS = [
    'nid', 'Last Name', 'First Name', 'Middle Name', 'Suffix', 'Birth Year',
    'Gender', 'Race or Ethnicity']
CAREER = [
    (101, 'Law clerk, Hon. A. Judge, U.S. District Court, District of Rhode Island, 1971-1973'),
    (101, 'Assistant attorney general, State of Massachusetts, 1973-1974'),
    (102, 'Assistant U.S. attorney, District of New Hampshire, 1981-1987'),
    (103, 'Assistant public defender, Rhode Island, 1976-1979'),
    (104, 'Law clerk, Hon. B. Justice, Supreme Court of the United States, 1970-1971'),
    (104, 'Professor, University of the West School of Law, 1980-1990'),
    (105, 'Reporter of decisions, Supreme Court of the United States, 1990-1991'),
    (105, 'Law clerk, Hon. C. Judge, U.S. District Court, District of Idaho, 1977-1978')]


def tables() -> dict[str, pd.DataFrame]:
    """Returns the three files of invented judges."""
    return {
        'service': pd.DataFrame(SERVICE, columns = SERVICE_COLUMNS),
        'demographics': pd.DataFrame(DEMOGRAPHICS, columns = DEMOGRAPHICS_COLUMNS),
        'career': pd.DataFrame(CAREER, columns = ['nid', 'Professional Career'])}


@pytest.fixture
def table() -> pd.DataFrame:
    """Returns the table of a roster of the invented judges."""
    return judges.build_roster(**tables()).set_index('court', drop = False)


@pytest.fixture
def roster() -> judges.Roster:
    """Returns a roster of the invented judges."""
    return judges.Roster(judges.build_roster(**tables()))


def found(roster: judges.Roster, name: str, court: Any, year: Any) -> tuple[int, str] | None:
    """Returns the id and court of the judge that a name is matched to."""
    row = roster.match(name, court, year)
    if row is None:
        return None
    return int(roster.data['nid'].iloc[row]), str(roster.data['court'].iloc[row])


def test_techniques_are_in_the_library() -> None:
    # Each is the genre of `amos` that says what it does to the cases.
    assert amos.library.classify('add_biographies') == 'merger'
    assert amos.library.classify('code_panels') == 'munger'
    assert amos.library.classify('cases_to_votes') == 'shaper'
    assert amos.library.classify('votes_to_cases') == 'shaper'
    assert amos.library.classify('cases_to_judges') == 'shaper'
    assert amos.library.classify('download_biographies') == 'reference_loader'
    assert amos.library.classify('add_appellate_ideology') == 'merger'
    assert amos.library.classify('add_trial_court') == 'merger'
    assert amos.library.classify('add_panel_alignment') == 'munger'
    # A roster comes from fjc-biographies, so there is no loader of a saved one.
    with pytest.raises(ValueError, match = 'not in the library'):
        amos.library.classify('load_roster')


def test_build_roster(table: pd.DataFrame) -> None:
    assert len(table) == len(SERVICE)
    # Rows are sorted by judge and then by the order of the judge's service.
    assert list(table.loc[table['nid'] == 107, 'court_type']) == [DISTRICT, APPEALS]
    lynch = table.loc[FIRST].iloc[0]
    assert lynch['judge'] == 'Lynch, Mary Ann'
    assert (lynch['last_name'], lynch['first_name'], lynch['middle_name']) == ('Lynch', 'Mary', 'Ann')
    assert (lynch['court_num'], lynch['circuit_num']) == (1, 1)
    assert (lynch['start_year'], lynch['birth_year']) == (1995, 1946)
    assert pd.isna(lynch['end_year']) and pd.isna(lynch['senior_year'])
    assert (lynch['party'], lynch['aba_rating'], lynch['senate_vote']) == (-1, 3, 1.0)
    assert lynch['woman'] and not lynch['minority'] and not lynch['recess']
    by_nid = table.drop_duplicates('nid', keep = 'last').set_index('nid')
    assert list(by_nid.loc[[102, 103, 106], 'aba_rating']) == [2, 4, 1]
    assert pd.isna(by_nid.loc[105, 'aba_rating'])
    assert by_nid.loc[102, 'senate_vote'] == pytest.approx(0.99)
    assert by_nid.loc[103, 'minority'] and by_nid.loc[105, 'minority']
    assert by_nid.loc[110, 'end_year'] == 2017
    assert by_nid.loc[106, 'senior_year'] == 2015


def test_build_roster_courts(table: pd.DataFrame) -> None:
    numbers = table.drop_duplicates('court').set_index('court')
    assert numbers.loc[NINTH, 'court_num'] == 9
    assert numbers.loc['U.S. Court of Appeals for the Eleventh Circuit', 'court_num'] == 11
    assert numbers.loc['Supreme Court of the United States', 'court_num'] == 99
    # A district court has its number in the table of federal courts, so the
    # district judge whose decision is reviewed can be found, and its circuit.
    massachusetts = numbers.loc['U.S. District Court for the District of Massachusetts']
    assert massachusetts['court_num'] == 1026 and massachusetts['circuit_num'] == 1
    assert numbers.loc['U.S. District Court for the Southern District of New York', 'circuit_num'] == 2
    # A court of appeals or the Supreme Court is its own circuit, numbered as
    # the federal rules number it.
    assert numbers.loc['Supreme Court of the United States', 'circuit_num'] == 99
    # The columns that courtpy adds are beside those of fjc-biographies.
    columns = list(table.columns)
    assert columns.index('aliases') == columns.index('suffix') + 1
    assert columns.index('court_num') == columns.index('circuit_num') - 1


def test_build_roster_appointments(table: pd.DataFrame) -> None:
    by_court = table.set_index('court')
    fifth = by_court.loc['U.S. Court of Appeals for the Fifth Circuit']
    eleventh = by_court.loc['U.S. Court of Appeals for the Eleventh Circuit']
    # A reassigned judge keeps the appointment of the judge's earlier service.
    assert (fifth['start_year'], fifth['end_year'], eleventh['start_year']) == (1979, 1981, 1981)
    for column in ('president', 'party', 'aba_rating', 'senate_vote'):
        assert eleventh[column] == fifth[column]
    assert eleventh['president'] == 'Jimmy Carter'
    assert eleventh['senate_vote'] == pytest.approx(60 / 90)
    # A recess appointment starts a judge's service, and a party other than
    # the two of today, an unrecorded vote, and an unknown gender are missing.
    fourth = by_court.loc['U.S. Court of Appeals for the Fourth Circuit']
    assert fourth['recess'] and fourth['start_year'] == 2000
    assert pd.isna(fourth['senate_vote'])
    supreme = by_court.loc['Supreme Court of the United States']
    assert pd.isna(supreme['party']) and pd.isna(supreme['woman']) and pd.isna(supreme['minority'])


def test_build_roster_careers(table: pd.DataFrame) -> None:
    careers = table.drop_duplicates('nid').set_index('nid')
    flags = ['prosecutor', 'public_defender', 'law_clerk', 'supreme_court_clerk', 'solicitor_general', 'law_professor']
    assert list(careers.loc[101, flags]) == [True, False, True, False, False, False]
    assert list(careers.loc[102, flags]) == [True, False, False, False, False, False]
    assert list(careers.loc[103, flags]) == [False, True, False, False, False, False]
    assert list(careers.loc[104, flags]) == [False, False, True, True, False, True]
    # A clerkship and the Supreme Court in different positions are not a
    # clerkship at the Supreme Court, and "District" alone is not a prosecutor.
    assert list(careers.loc[105, flags]) == [False, False, True, False, False, False]
    # A judge with no career in the file has no flags.
    assert not careers.loc[106, flags].any()
    assert careers['prosecutor'].dtype == bool


def test_build_roster_options(tmp_path: pathlib.Path) -> None:
    files = tables()
    scores = pd.DataFrame({'nid': [101, 104, 999], 'jcs': [-0.3, 0.4, 0.0]})
    table = judges.build_roster(files['service'], files['demographics'], scores = scores)
    assert 'prosecutor' not in table.columns
    assert table.loc[table['nid'] == 101, 'jcs'].iloc[0] == -0.3
    assert pd.isna(table.loc[table['nid'] == 102, 'jcs'].iloc[0])
    assert 'jcs' in judges.Roster(table).attributes
    # Files are read from paths too, and rules can be the user's own.
    paths = {}
    for kind, frame in files.items():
        paths[kind] = tmp_path / f'{kind}.csv'
        frame.to_csv(paths[kind], index = False)
    rules = tmp_path / 'careers.csv'
    rules.write_text(
        'column,name,kind,pattern,value,flags,separator,note\n'
        'career,positions,counts,\\d{4}-\\d{4},,,,\n', encoding = 'utf-8')
    table = judges.build_roster(**paths, rules = rules)
    assert list(table.loc[table['nid'].isin([101, 106]), 'positions']) == [2, 0]
    # A file that is not in UTF-8 is read as Windows-1252.
    files['demographics'].loc[0, 'Last Name'] = 'Peña'
    files['demographics'].to_csv(paths['demographics'], index = False, encoding = 'cp1252')
    table = judges.build_roster(paths['service'], paths['demographics'])
    assert table.loc[table['nid'] == 101, 'last_name'].iloc[0] == 'Peña'


def test_build_roster_missing_columns() -> None:
    files = tables()
    with pytest.raises(KeyError, match = 'federal judicial service'):
        judges.build_roster(files['service'].drop(columns = 'Court Name'), files['demographics'])
    with pytest.raises(KeyError, match = 'demographics'):
        judges.build_roster(files['service'], files['demographics'].drop(columns = 'Gender'))
    with pytest.raises(KeyError, match = 'careers'):
        judges.build_roster(files['service'], files['demographics'], files['career'].drop(columns = 'nid'))
    with pytest.raises(KeyError, match = 'scores'):
        judges.build_roster(files['service'], files['demographics'], scores = pd.DataFrame({'jcs': [1.0]}))
    with pytest.raises(KeyError, match = 'roster'):
        judges.Roster(pd.DataFrame({'judge': ['Lynch, Mary Ann']}))


def test_name_forms() -> None:
    assert judges.name_forms('Sandra', 'Lea', 'Lynch') == {
        'full': ['SANDRA LEA LYNCH', 'SANDRA L LYNCH', 'SANDRA LYNCH'],
        'initials': ['S LEA LYNCH', 'S L LYNCH', 'SL LYNCH', 'S LYNCH', 'LEA LYNCH'],
        'last': ['LYNCH']}
    assert judges.name_forms('Ronnie', '', 'Abrams') == {
        'full': ['RONNIE ABRAMS'], 'initials': ['R ABRAMS'], 'last': ['ABRAMS']}
    # Each form is also written with the suffix.
    smith = judges.name_forms('Milton', 'Dale', 'Smith', 'Jr.')
    assert smith['full'][:2] == ['MILTON DALE SMITH', 'MILTON DALE SMITH JR']
    assert 'M SMITH JR' in smith['initials'] and smith['last'] == ['SMITH', 'SMITH JR']
    assert 'R LANIER FIELDS' in judges.name_forms('R[ay]', 'Lanier', 'Fields')['initials']
    oscannlain = judges.name_forms('Diarmuid', 'F.', "O'Scannlain")
    assert 'D OSCANNLAIN' in oscannlain['initials'] and 'F OSCANNLAIN' not in oscannlain['initials']
    # A first name that is an initial makes a full name, and without a first
    # name, there is only the last name.
    assert judges.name_forms('J.', '', 'Doe') == {'full': ['J DOE'], 'initials': [], 'last': ['DOE']}
    assert judges.name_forms('', '', 'Doe') == {'full': [], 'initials': [], 'last': ['DOE']}
    assert judges.name_forms('John', '', '') == {'full': [], 'initials': [], 'last': []}
    assert judges.clean_name(" N.R.  Smith, Jr. ") == 'NR SMITH JR'
    assert judges.clean_name('Gelpí') == judges.clean_name('Gelpi') == 'GELPI'


def test_match_by_how_much_of_the_name(roster: judges.Roster) -> None:
    # A full name, in any of the ways that fjc-biographies writes it.
    assert found(roster, 'Mary Ann Lynch', 1, 2020) == (101, FIRST)
    assert found(roster, 'Milton Dale Smith, Jr.', 9, 2010) == (104, NINTH)
    assert found(roster, 'Norman Roy Smith', 9, 2010) == (105, NINTH)
    assert found(roster, 'R. Lanier Fields', 11, 1990) == (108, 'U.S. Court of Appeals for the Eleventh Circuit')
    # Initials and the last name tell apart judges who share a last name.
    assert found(roster, 'M. D. Smith', 9, 2010) == (104, NINTH)
    assert found(roster, 'N.R. Smith', 9, 2010) == (105, NINTH)
    # A suffix is part of the last name.
    assert found(roster, 'SMITH, JR.', 9, 2010) == (104, NINTH)
    # A full name finds a judge of another circuit, who sits by designation.
    assert found(roster, 'Ray Fields', 1, 1990) == (108, 'U.S. Court of Appeals for the Eleventh Circuit')
    # Every level uses the years of the judges' service.
    assert found(roster, 'Norman Roy Smith', 9, 2006) is None


def test_match_prefers_a_full_name() -> None:
    files = tables()
    files['service'] = pd.concat([files['service'], pd.DataFrame([
        (120, 1, 'Lynch, Ann', DISTRICT, 'U.S. District Court for the District of Maine', 'Barack Obama', 'Democratic', '', '', 'Voice', '', '2012-05-01', '', '')],
        columns = SERVICE_COLUMNS)])
    files['demographics'] = pd.concat([files['demographics'], pd.DataFrame([
        (120, 'Lynch', 'Ann', '', '', '1960', 'Female', 'White')], columns = DEMOGRAPHICS_COLUMNS)])
    roster = judges.Roster(judges.build_roster(**files))
    maine = 'U.S. District Court for the District of Maine'
    # "Ann Lynch" is the full name of the district judge, and only the middle
    # and last names of the circuit judge, so it is the district judge.
    assert found(roster, 'ANN LYNCH', 1, 2020) == (120, maine)
    assert found(roster, 'A. LYNCH', 1, 2020) == (120, maine)
    assert found(roster, 'M. LYNCH', 1, 2020) == (101, FIRST)
    # The last name alone is the judge of the case's court, and then a
    # district judge of its circuit.
    assert found(roster, 'LYNCH', 1, 2020) == (101, FIRST)
    assert found(roster, 'LYNCH', 1, 1990) is None
    assert found(roster, 'LYNCH', 1, 1996) == (101, FIRST)


def test_match_prefers_the_court(roster: judges.Roster) -> None:
    assert found(roster, 'LYNCH', 1, 2020) == (101, FIRST)
    assert found(roster, 'Mary A. Lynch', 1, 2020) == (101, FIRST)
    # Two judges of a court share a name, so only their initials tell them apart.
    assert found(roster, 'SMITH', 9, 2010) is None
    assert found(roster, 'M SMITH', 9, 2010) == (104, NINTH)
    assert found(roster, 'N.R. Smith', 9, 2010) == (105, NINTH)
    # One of them was not yet a judge in 2006.
    assert found(roster, 'SMITH', 9, 2006) == (104, NINTH)
    # A district judge of the circuit sits by designation.
    assert found(roster, 'WOODS', 1, 2010) == (106, 'U.S. District Court for the District of Massachusetts')
    # A judge of another circuit visits.
    assert found(roster, 'RAKE', 9, 2015) == (109, 'U.S. District Court for the Southern District of New York')
    assert found(roster, 'NOBODY', 1, 2020) is None


def test_match_uses_the_year(roster: judges.Roster, monkeypatch: pytest.MonkeyPatch) -> None:
    district = 'U.S. District Court for the District of New Hampshire'
    assert found(roster, 'STONE', 1, 1991) == (107, district)
    assert found(roster, 'STONE', 1, 1993) == (107, FIRST)
    assert found(roster, 'STONE', 1, 1989) is None
    # An opinion may name a judge for two years after the judge left.
    seventh = 'U.S. Court of Appeals for the Seventh Circuit'
    assert found(roster, 'POSER', 7, 2019) == (110, seventh)
    assert found(roster, 'POSER', 7, 2020) is None
    assert judges.Roster(roster.data, grace = 0).match('POSER', 7, 2018) is None
    monkeypatch.setattr(courtpy.options, '_JUDGE_GRACE', 5)
    assert judges.Roster(roster.data).match('POSER', 7, 2022) is not None
    assert found(roster, 'R LANIER FIELDS', 5, 1980) == (108, 'U.S. Court of Appeals for the Fifth Circuit')
    assert found(roster, 'FIELDS', 11, 1990) == (108, 'U.S. Court of Appeals for the Eleventh Circuit')
    # Without a year, any year fits, and the latest service is used.
    assert found(roster, 'STONE', 1, None) == (107, FIRST)
    assert found(roster, 'POSER', None, None) == (110, seventh)
    assert found(roster, 'SMITH', None, 2010) is None


def test_shorter_names() -> None:
    assert judges.shorter_names('SUSAN P GRABER') == ['SUSAN GRABER', 'S GRABER']
    assert judges.shorter_names('SARAH A L MERRIAM') == ['SARAH MERRIAM', 'S MERRIAM']
    assert judges.shorter_names('ED CARNES') == ['E CARNES']
    assert judges.shorter_names('MILTON D SMITH JR') == ['MILTON SMITH JR', 'M SMITH JR']
    assert judges.shorter_names('M SMITH') == []
    assert judges.shorter_names('SMITH') == []
    assert judges.shorter_names('SMITH JR') == []


def test_match_shorter_names(roster: judges.Roster) -> None:
    # More of a name than the files give, or other middle initials: the first
    # and last names fit.
    assert found(roster, 'Rita M. Q. Thompson', 1, 2015) == (103, FIRST)
    assert found(roster, 'John Quincy Howard', 1, 2015) == (102, FIRST)
    # A short first name: its initial and the last name fit.
    assert found(roster, 'Ricky Poser', 7, 2010) == (110, 'U.S. Court of Appeals for the Seventh Circuit')
    # The shorter forms still tell apart judges who share a last name, and
    # never fall back to the last name alone.
    assert found(roster, 'Milt X. Smith', 9, 2010) == (104, NINTH)
    assert found(roster, 'Zed X. Smith', 9, 2010) is None
    assert found(roster, 'Zed Lynch', 1, 2015) is None


def test_match_does_not_guess(roster: judges.Roster) -> None:
    # A bankruptcy appellate panel (999) has no judges in the roster.
    assert found(roster, 'RAKE', 999, 2015) is None
    assert found(roster, 'LYNCH', 999, 2020) is None


def test_edit_distance_and_repaired_names() -> None:
    assert judges.edit_distance('KRAVTTCH', 'KRAVITCH') == 1
    assert judges.edit_distance('TJOFALT', 'TJOFLAT') == 1
    assert judges.edit_distance('SCANNLAIN', 'OSCANNLAIN') == 1
    assert judges.edit_distance('SMITH', 'SMITH') == 0
    assert judges.edit_distance('SMITH', 'JONES') == 5
    assert 'POSNER' in judges.repaired_names('P OSNER')
    assert 'VAN BOKKELEN' in judges.repaired_names('V AN B OKKELEN')
    assert 'JACKSON-AKIWUMI' in judges.repaired_names('JACKSON- AKIWUMI')
    assert 'NIEMEYER' in judges.repaired_names('BEFORENIEMEYER')
    assert 'DELGADO HERNANDEZ' in judges.repaired_names('DELGADO-HERNANDEZ')
    # A word of the place before a first name and a last name, but never
    # before a last name alone.
    assert 'VINCE CHHABRIA' in judges.repaired_names('CALIFORNIA VINCE CHHABRIA')
    assert 'SMITH' not in judges.repaired_names('JOHN SMITH')
    assert judges.repaired_names('SMITH') == []


def test_match_repairs_names_that_fit_no_judge(roster: judges.Roster) -> None:
    seventh = 'U.S. Court of Appeals for the Seventh Circuit'
    # Small capitals, a scanning error, and a first and last name run
    # together.
    assert found(roster, 'P OSER', 7, 2010) == (110, seventh)
    assert found(roster, 'THOMSPON', 1, 2015) == (103, FIRST)
    assert found(roster, 'RITATHOMPSON', 1, 2015) == (103, FIRST)
    # Only one judge of the case's own court may fit, and the name must be
    # long enough.
    assert found(roster, 'SMIHT', 9, 2010) is None
    assert found(roster, 'THOMSPON', 9, 2015) is None
    assert found(roster, 'LYNH', 1, 2015) is None
    # A word of the place, and the initial of a middle name.
    assert found(roster, 'BOSTON MARY LYNCH', 1, 2015) == (101, FIRST)
    assert found(roster, 'A LYNCH', 1, 2015) == (101, FIRST)
    assert found(roster, 'Z LYNCH', 1, 2015) is None


def test_candidates_and_names(roster: judges.Roster) -> None:
    rows = roster.candidates('SMITH', 9, 2010)
    assert sorted(roster.nids(rows)) == [104, 105]
    assert roster.nids(roster.candidates('LYNCH', 1, 2020)) == [101]
    assert roster.candidates('NOBODY', 1, 2020) == []
    milton = next(row for row in rows if roster.nids([row]) == [104])
    assert roster.full_name(milton) == 'MILTON DALE SMITH JR'
    assert roster.name_words(milton) == {'MILTON', 'DALE', 'MILTOND'}
    assert found(roster, roster.full_name(milton), 9, 2010) == (104, NINTH)


def test_code_panels_reads_the_panel_together(roster: judges.Roster) -> None:
    # 0: a first name tells apart the judges who share a last name, and is
    #    not a judge of its own.
    # 1: so does the author's full name.
    # 2: nothing tells them apart.
    # 3: a scanning error is the same judge, who is counted once.
    # 4: a first and middle name, as separate words.
    data = pd.DataFrame({
        'panel_judges': [
            'MILTON; SMITH; RAKE', 'SMITH; RAKE', 'SMITH; RAKE',
            'POSER; P OSER', 'NORMAN; ROY; SMITH'],
        'authors': [None, 'N.R. Smith', None, None, None],
        'court_num': [9, 9, 9, 7, 9],
        'year': [2010] * 5,
        'panel_size': [3, 2, 2, 2, 3]})
    result = judges.CodePanels().apply(amos.Dataset(data), roster = roster).data
    assert list(result['panel_judges']) == [
        'MILTON DALE SMITH JR; RAKE', 'NORMAN ROY SMITH; RAKE', 'SMITH; RAKE',
        'POSER; P OSER', 'NORMAN ROY SMITH']
    assert list(result['panel_found']) == [2, 2, 1, 1, 1]
    assert list(result['panel_size']) == [2, 2, 2, 1, 1]
    assert list(result['judge_nid1'].astype(object)) == [104, 105, pd.NA, 110, 105]


def test_aliases(table: pd.DataFrame) -> None:
    table.loc[table['nid'] == 101, 'aliases'] = 'Mary Ann Lane; M. A. Lyn'
    roster = judges.Roster(table)
    assert found(roster, 'LANE', 1, 2000) == (101, FIRST)
    assert found(roster, 'MA LYN', 1, 2000) == (101, FIRST)
    assert found(roster, 'LYNCH', 1, 2000) == (101, FIRST)
    built = judges.build_roster(
        pd.DataFrame([(1386716, 1, 'King, Carolyn Dineen', APPEALS, 'U.S. Court of Appeals for the Fifth Circuit', 'Jimmy Carter', 'Democratic', '', '', 'Voice', '', '1979-07-13', '', '')], columns = SERVICE_COLUMNS),
        pd.DataFrame([(1386716, 'King', 'Carolyn', 'Dineen', '', '1938', 'Female', 'White')], columns = DEMOGRAPHICS_COLUMNS))
    assert judges.Roster(built).match('RANDALL', 5, 1985) == 0
    # Judge Richman sat as Priscilla Owen, so "OWEN" in the Fifth Circuit is
    # her, and not a district judge of another circuit named Owen.
    fifth = 'U.S. Court of Appeals for the Fifth Circuit'
    built = judges.build_roster(
        pd.DataFrame([
            (1392271, 1, 'Richman, Priscilla', APPEALS, fifth, 'George W. Bush', 'Republican', '', '', 'Roll Call', ' 55/43', '2005-06-03', '', ''),
            (130, 1, 'Owen, Richard', DISTRICT, 'U.S. District Court for the Southern District of New York', 'Richard M. Nixon', 'Republican', '', '', 'Voice', '', '1973-12-19', '', '')],
            columns = SERVICE_COLUMNS),
        pd.DataFrame([
            (1392271, 'Richman', 'Priscilla', '', '', '1954', 'Female', 'White'),
            (130, 'Owen', 'Richard', '', '', '1922', 'Male', 'White')],
            columns = DEMOGRAPHICS_COLUMNS))
    renamed = judges.Roster(built)
    for year in (2012, 2020):
        assert found(renamed, 'OWEN', 5, year) == (1392271, fifth)
        assert found(renamed, 'RICHMAN', 5, year) == (1392271, fifth)
    assert found(renamed, 'Richard Owen', 5, 2012) == (130, 'U.S. District Court for the Southern District of New York')


def test_identify_and_describe(roster: judges.Roster) -> None:
    rows = roster.identify(['LYNCH', 'HOWARD', 'NOBODY', 'MARY LYNCH', 'WOODS'], 1, 2016)
    assert roster.nids(rows) == [101, 102, 106]
    assert roster.names(rows) == ['Lynch, Mary Ann', 'Howard, John Q.', 'Woods, Dana Paul']
    lynch, _, woods = (roster.describe(row, 1, 2016) for row in rows)
    assert list(lynch) == roster.described
    assert roster.described[-4:] == ['age', 'senior', 'designated', 'district_judge']
    assert (lynch['party'], lynch['woman'], lynch['prosecutor']) == (-1.0, 1.0, 1.0)
    assert (lynch['age'], lynch['senior'], lynch['designated'], lynch['district_judge']) == (70.0, 0.0, 0.0, 0.0)
    assert (woods['senior'], woods['designated'], woods['district_judge']) == (1.0, 1.0, 1.0)
    assert roster.describe(rows[2], 1, 2014)['senior'] == 0.0
    unknown = roster.describe(rows[0])
    assert unknown['age'] is None and unknown['senior'] is None and unknown['designated'] is None
    # A judge with no rating has none, rather than a rating of zero.
    assert roster.describe(roster.match('N R SMITH', 9, 2010), 9, 2010)['aba_rating'] is None


def test_save_and_load(roster: judges.Roster, tmp_path: pathlib.Path) -> None:
    with pytest.raises(FileNotFoundError, match = 'from_fjc'):
        judges.Roster.load()
    saved = roster.save()
    assert saved == courtpy.utilities.data_folder() / 'judges' / 'roster.csv'
    loaded = judges.Roster.load()
    assert loaded.attributes == roster.attributes
    assert found(loaded, 'N.R. SMITH', 9, 2010) == (105, NINTH)
    assert loaded.describe(loaded.match('LYNCH', 1, 2016), 1, 2016) == roster.describe(roster.match('LYNCH', 1, 2016), 1, 2016)
    assert loaded.data['woman'].dtype == 'boolean'
    elsewhere = roster.save(tmp_path / 'mine' / 'judges.csv')
    assert judges.Roster.create(elsewhere).match('HOWARD', 1, 2020) is not None
    assert judges.Roster.create(roster) is roster
    assert judges.Roster.create(roster.data).match('HOWARD', 1, 2020) is not None
    # The columns of text that fjc-biographies adds are not attributes, even
    # when they are blank, which a saved roster would read as numbers.
    blank = judges.Roster(roster.data.assign(name_other = None, recess_date = None, career = None))
    assert blank.attributes == roster.attributes
    assert judges.Roster.load(blank.save(tmp_path / 'blank.csv')).attributes == roster.attributes
    assert 'sequence' not in roster.attributes and 'name_first_last' in roster.data.columns


class Website:
    """Serves the invented judges' files in place of the center's website."""

    def __init__(self) -> None:
        self.urls: list[str] = []
        self.files = {
            fjc_biographies.options._CATEGORIES[kind]: frame.to_csv(index = False).encode()
            for kind, frame in tables().items()}

    def open(self, url: str) -> io.BytesIO:
        """Records the request and returns the file it names."""
        self.urls.append(url)
        return io.BytesIO(self.files[url.rsplit('/', 1)[-1]])


@pytest.fixture
def website(monkeypatch: pytest.MonkeyPatch) -> Website:
    """Returns the website that fjc-biographies downloads the files from."""
    site = Website()
    monkeypatch.setattr(fjc_biographies.downloader, '_open', site.open)
    return site


def test_download(website: Website, tmp_path: pathlib.Path) -> None:
    paths = judges.download(tmp_path / 'fjc')
    assert list(paths) == ['service', 'demographics', 'career']
    assert [p.name for p in paths.values()] == [
        'federal-judicial-service.csv', 'demographics.csv', 'professional-career.csv']
    # fjc-biographies keeps the files in the "raw" folder of the folder.
    assert {p.parent for p in paths.values()} == {tmp_path / 'fjc' / 'raw'}
    assert website.urls[0] == 'https://www.fjc.gov/sites/default/files/history/federal-judicial-service.csv'
    assert len(website.urls) == 3
    # Files that are there are not downloaded again unless asked.
    judges.download(tmp_path / 'fjc')
    assert len(website.urls) == 3
    judges.download(tmp_path / 'fjc', overwrite = True)
    assert len(website.urls) == 6
    assert judges.Roster(judges.build_roster(**paths)).match('LYNCH', 1, 2020) is not None
    # The default folder is outside of any project.
    assert judges.download()['service'].parent == (
        courtpy.utilities.data_folder() / 'judges' / 'raw')


def test_from_fjc(website: Website, tmp_path: pathlib.Path) -> None:
    roster = judges.Roster.from_fjc(tmp_path)
    assert len(website.urls) == 3
    assert found(roster, 'LYNCH', 1, 2020) == (101, FIRST)
    assert 'prosecutor' in roster.attributes
    assert 'jcs' not in roster.data.columns
    judges.Roster.from_fjc(tmp_path, update = True)
    assert len(website.urls) == 6


def test_from_fjc_scores(website: Website, monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    calls: list[tuple[str, Any, dict[str, Any]]] = []

    def add_jcs(roster: pd.DataFrame, folder: Any = None, **kwargs: Any) -> pd.DataFrame:
        calls.append(('jcs', folder, kwargs))
        return roster.assign(jcs = roster['nid'].astype('Float64') / 1000)

    def add_martin_quinn(roster: pd.DataFrame, folder: Any = None, **kwargs: Any) -> pd.DataFrame:
        calls.append(('martin_quinn', folder, kwargs))
        return roster.assign(mq_mean = pd.array([None] * len(roster), dtype = 'Float64'))

    monkeypatch.setattr(fjc_biographies, 'add_jcs', add_jcs)
    monkeypatch.setattr(fjc_biographies, 'add_martin_quinn', add_martin_quinn)
    roster = judges.Roster.from_fjc(tmp_path, jcs = True)
    # The scores are computed from the files that fjc-biographies downloaded,
    # and the files of judicial-common-space are kept with courtpy's.
    assert calls == [('jcs', tmp_path, {
        'scores_folder': courtpy.utilities.data_folder(), 'martin_quinn': None, 'update': False})]
    assert 'jcs' in roster.attributes and 'mq_mean' not in roster.data.columns
    assert roster.describe(roster.match('LYNCH', 1, 2020), 1, 2020)['jcs'] == pytest.approx(0.101)
    calls.clear()
    saved = tmp_path / 'justices.csv'
    roster = judges.Roster.from_fjc(tmp_path, jcs = True, martin_quinn = saved, update = True)
    assert [call[0] for call in calls] == ['jcs', 'martin_quinn']
    assert all(call[2]['martin_quinn'] == saved and call[2]['update'] for call in calls)
    assert 'mq_mean' in roster.attributes
    calls.clear()
    judges.Roster.from_fjc(tmp_path, martin_quinn = True)
    assert [call[0] for call in calls] == ['martin_quinn']
    assert calls[0][2]['martin_quinn'] is None


def test_add_biographies(roster: judges.Roster, tmp_path: pathlib.Path) -> None:
    # A row for each judge on each case, as `lists_to_rows` makes them.
    data = pd.DataFrame({
        'judge': ['LYNCH', 'WOODS', 'NOBODY', None, 'SMITH', 'M. SMITH'],
        'court_num': [1, 1, 1, 1, 9, 9],
        'year': [2016, 2016, 2016, 2016, 2010, 2010],
        'reversed': [True, True, True, False, False, False]}, index = list('abcdef'))
    dataset = judges.AddBiographies().apply(
        amos.Dataset(data.copy(), label = 'reversed'), source = roster, indicator = 'found')
    merged = dataset.data
    # A merger never adds, removes, or reorders rows.
    assert list(merged.index) == list(data.index) and dataset.label == 'reversed'
    assert list(merged['found']) == [True, True, False, False, False, True]
    assert list(merged.columns[4:-1]) == [f'judge_{name}' for name in roster.described]
    assert merged.loc['a', ['judge_party', 'judge_woman', 'judge_age', 'judge_designated']].tolist() == [-1.0, 1.0, 70.0, 0.0]
    assert merged.loc['b', ['judge_senior', 'judge_designated', 'judge_district_judge']].tolist() == [1.0, 1.0, 1.0]
    assert merged.loc[['c', 'd', 'e'], 'judge_party'].isna().all()
    assert all(merged[c].dtype == 'float64' for c in merged.columns[4:-1])
    record = dataset.history[0]
    assert (record['technique'], record['source'], record['rows'], record['matched']) == ('add_biographies', 'Roster', 6, 3)
    assert record['created'] == list(merged.columns[4:])
    # Other columns of the roster can be added, under another prefix, and
    # the judge can be named by another column, such as a case's author.
    cases = data.rename(columns = {'judge': 'author'})
    path = roster.save(tmp_path / 'roster.csv')
    dataset = judges.AddBiographies().apply(
        amos.Dataset(cases), source = str(path), name = 'author', prefix = 'author_',
        columns = 'judge, nid, president, party, age')
    merged = dataset.data
    assert list(merged.columns[4:]) == ['author_judge', 'author_nid', 'author_president', 'author_party', 'author_age']
    assert merged.loc['f', ['author_judge', 'author_nid', 'author_president']].tolist() == [
        'Smith, Milton Dale, Jr.', 104, 'George W. Bush']
    assert pd.isna(merged.loc['c', 'author_judge'])
    assert dataset.history[0]['source'] == str(path)
    assert judges.AddBiographies().match(data, roster).tolist() == [0, 5, -1, -1, -1, 3]


def test_add_biographies_fails_clearly(roster: judges.Roster) -> None:
    data = pd.DataFrame({'judge': ['LYNCH'], 'court_num': [1], 'year': [2016], 'judge_party': [0]})
    with pytest.raises(ValueError, match = 'prefix'):
        judges.AddBiographies().apply(amos.Dataset(data), source = roster)
    with pytest.raises(KeyError, match = 'no_such'):
        judges.AddBiographies().apply(amos.Dataset(data), source = roster, columns = ['party', 'no_such'])
    with pytest.raises(KeyError, match = 'add_biographies'):
        judges.AddBiographies().apply(amos.Dataset(data.drop(columns = 'year')), source = roster)


def test_code_panels(court_listener_folder: pathlib.Path, roster: judges.Roster) -> None:
    parsed = courtpy.parse(court_listener_folder)
    dataset = courtpy.code(
        parsed, ['code_panels'], parameters = {'code_panels': {'roster': roster}})
    data = dataset.data
    assert data.loc['1', 'panel_names'] == ['Lynch, Mary Ann', 'Howard, John Q.', 'Thompson, Rita Mae']
    assert list(data['panel_found']) == [3, 3, 3]
    # Each judge who is found has the center's name and number.
    assert [data.loc['1', f'judge_name{n}'] for n in (1, 2, 3)] == data.loc['1', 'panel_names']
    assert [data.loc['1', f'judge_nid{n}'] for n in (1, 2, 3)] == [101, 102, 103]
    assert data['judge_nid1'].dtype == 'Int64' and 'judge_name4' not in data.columns
    assert list(data['panel_found']) == list(data['panel_size'])
    assert data.loc['1', 'author_name'] == 'Lynch, Mary Ann'
    assert data.loc['1', 'dissenting_names'] == []
    assert data.loc['2', 'dissenting_names'] == ['Thompson, Rita Mae']
    assert data.loc['1', 'panel_party'] == pytest.approx(-1 / 3)
    assert data.loc['1', 'panel_woman'] == pytest.approx(2 / 3)
    assert data.loc['1', 'panel_age'] == pytest.approx((74 + 65 + 69) / 3)
    assert data.loc['1', 'panel_designated'] == 0.0
    assert data['panel_prosecutor'].dtype == 'float64'
    created = dataset.history[0]['created']
    assert created[:2] == ['panel_names', 'panel_found']
    assert {'author_name', 'concurring_names', 'panel_senior', 'panel_district_judge'} <= set(created)


def test_code_panels_with_little(roster: judges.Roster, tmp_path: pathlib.Path) -> None:
    # Names can be the text of a saved table, and judges and years missing.
    data = pd.DataFrame({
        'panel_judges': ['LYNCH; WOODS', None, 'NOBODY', 'HOWARD'],
        'court_num': pd.array([1, 1, 1, pd.NA], dtype = 'Int64'),
        'year': pd.array([2016, 2016, 2016, pd.NA], dtype = 'Int64')})
    path = roster.save(tmp_path / 'roster.csv')
    result = judges.CodePanels().apply(amos.Dataset(data), roster = str(path)).data
    assert list(result['panel_found']) == [2, 0, 0, 1]
    assert [c for c in result.columns if c.startswith('judge')] == ['judge_name1', 'judge_nid1', 'judge_name2', 'judge_nid2']
    assert list(result['judge_nid1'].astype(object).where(result['judge_nid1'].notna(), None)) == [101, None, None, 102]
    assert result.loc[0, 'judge_name2'] == 'Woods, Dana Paul' and pd.isna(result.loc[3, 'judge_name2'])
    # A name that is not matched leaves its place empty, so the judges after
    # it keep their places.
    gaps = pd.DataFrame({
        'panel_judges': [['NOBODY', 'LYNCH', 'HOWARD'], ['LYNCH', 'NOBODY', 'NOBODY']],
        'court_num': [1, 1], 'year': [2016, 2016]})
    seated = judges.CodePanels().apply(amos.Dataset(gaps), roster = roster).data
    assert [c for c in seated.columns if c.startswith('judge')] == [
        'judge_name1', 'judge_nid1', 'judge_name2', 'judge_nid2', 'judge_name3', 'judge_nid3']
    assert pd.isna(seated.loc[0, 'judge_name1']) and pd.isna(seated.loc[0, 'judge_nid1'])
    assert (seated.loc[0, 'judge_nid2'], seated.loc[0, 'judge_nid3']) == (101, 102)
    assert seated.loc[1, 'judge_name1'] == 'Lynch, Mary Ann' and seated.loc[1, ['judge_name2', 'judge_name3']].isna().all()
    assert list(seated['panel_found']) == [2, 1]
    assert result.loc[0, 'panel_district_judge'] == 0.5
    assert pd.isna(result.loc[1, 'panel_party']) and pd.isna(result.loc[3, 'panel_age'])
    assert 'author_name' not in result.columns
    with pytest.raises(KeyError, match = 'panel_judges'):
        judges.CodePanels().apply(amos.Dataset(pd.DataFrame({'year': [2016]})), roster = roster)


def test_vote_table(court_listener_folder: pathlib.Path, roster: judges.Roster) -> None:
    coded = courtpy.code(courtpy.parse(court_listener_folder)).data
    votes = judges.vote_table(coded, roster)
    assert votes.index.name == 'vote_id'
    assert list(votes.index[:4]) == ['1-1', '1-2', '1-3', '2-1']
    assert list(votes['case_id']) == ['1'] * 3 + ['2'] * 3 + ['3'] * 3
    assert list(votes.columns[:3]) == ['case_id', 'judge', 'judge_nid']
    assert list(votes.loc[['1-1', '1-2', '1-3'], 'judge_nid']) == [101, 102, 103]
    # The case's columns are repeated for each of its judges.
    assert list(votes.loc[votes['case_id'] == '2', 'case_name']) == ['Smith v. Acme Corp.'] * 3
    lynch = votes.loc['1-1']
    assert (lynch['judge_party'], lynch['colleagues_party']) == (-1.0, 0.0)
    assert (lynch['judge_woman'], lynch['colleagues_woman']) == (1.0, 0.5)
    assert lynch['judge_author'] and not lynch['judge_concurred'] and not lynch['judge_dissented']
    assert not votes.loc['1-2', 'judge_author']
    # Case 1 was reversed with no dissent, and case 2 affirmed over one.
    assert list(votes.loc[votes['case_id'] == '1', 'vote_reversal']) == [True, True, True]
    assert list(votes.loc[votes['case_id'] == '2', 'judge_dissented']) == [False, False, True]
    assert list(votes.loc[votes['case_id'] == '2', 'vote_reversal']) == [False, False, True]
    assert not votes.loc['2-3', 'outcome_reversal']
    # The winner of case 3 is not known, so neither is how its judges voted.
    assert votes.loc[votes['case_id'] == '3', 'vote_party1_won'].isna().all()
    assert votes['vote_reversal'].dtype == 'boolean'
    assert votes['judge_dissented'].dtype == bool
    assert votes['judge_age'].dtype == 'float64'


def test_vote_table_options(roster: judges.Roster) -> None:
    data = pd.DataFrame({
        'panel_judges': [['LYNCH', 'NOBODY'], [], ['SMITH'], ['HOWARD', 'LYNCH']],
        'dissenting': [[], [], [], ['LYNCH']],
        'concurring': [[], [], [], ['LYNCH']],
        'court_num': [1, 1, 9, 1],
        'year': [2016, 2016, 2010, 2016],
        'judge': ['kept', 'out', 'out', 'replaced'],
        'reversed': [True, True, True, False]}, index = pd.Index(['a', 'b', 'c', 'd'], name = 'case_id'))
    votes = judges.vote_table(data, roster, outcomes = ['reversed'])
    # Cases with no judge who is found are left out.
    assert list(votes.index) == ['a-1', 'd-1', 'd-2']
    assert pd.isna(votes.loc['a-1', 'colleagues_party'])
    assert votes.loc['d-1', 'colleagues_party'] == -1.0
    assert list(votes['judge']) == ['Lynch, Mary Ann', 'Howard, John Q.', 'Lynch, Mary Ann']
    assert list(votes['vote_reversed']) == [True, False, True]
    assert votes.loc['d-2', 'judge_concurred'] and votes.loc['d-2', 'judge_dissented']
    assert not votes['judge_author'].any()
    assert [c for c in votes.columns if c.startswith('vote_')] == ['vote_reversed']
    with pytest.raises(KeyError, match = 'no_such'):
        judges.vote_table(data, roster, outcomes = ['no_such'])
    with pytest.raises(KeyError, match = 'year'):
        judges.vote_table(data.drop(columns = 'year'), roster)
    assert judges.vote_table(data.iloc[1:3], roster).empty


def test_cases_to_votes_in_a_loader(court_listener_folder: pathlib.Path, roster: judges.Roster) -> None:
    # With a roster saved where the techniques look for it, a loader can make
    # the judges' votes, and a vote can be the label of a study.
    roster.save()
    dataset = loaders.LoadCourtlistener().apply(
        None, source = court_listener_folder,
        coders = 'code_parties, code_case_type, code_outcome, code_panels, cases_to_votes',
        label = 'vote_reversal', groups = 'case_id')
    assert dataset.label == 'vote_reversal'
    assert dataset.groups == ['case_id']
    assert dataset.data.shape[0] == 9
    assert [e['technique'] for e in dataset.history][-2:] == ['code_panels', 'cases_to_votes']
    assert dataset.history[-1]['rows'] == [3, 9]
    assert {'panel_party', 'judge_party', 'colleagues_party'} <= set(dataset.data.columns)
    shaped = judges.CasesToVotes().apply(
        amos.Dataset(courtpy.code(courtpy.parse(court_listener_folder)).data),
        outcomes = 'outcome_reversal')
    assert [c for c in shaped.data.columns if c.startswith('vote_')] == ['vote_reversal']


def test_cases_to_votes_is_a_shaper(court_listener_folder: pathlib.Path, roster: judges.Roster) -> None:
    coded = courtpy.code(courtpy.parse(court_listener_folder)).data
    # Like every shaper, it names the label and groups of the table it makes.
    dataset = judges.CasesToVotes().apply(
        amos.Dataset(coded.copy(), label = 'outcome_reversal'), roster = roster,
        label = 'vote_reversal', groups = 'case_id')
    assert (dataset.label, dataset.task, dataset.groups) == ('vote_reversal', 'classify', ['case_id'])
    record = dataset.history[-1]
    assert record['rows'] == [3, 9] and record['columns'][1] == dataset.data.shape[1]
    # It changes what a row is, so it must come before the data is split.
    split = amos.Dataset(coded.copy(), label = 'outcome_reversal', test = coded.index[:1])
    with pytest.raises(ValueError, match = 'before the data is split'):
        judges.CasesToVotes().apply(split, roster = roster)
    with pytest.raises(KeyError, match = 'no_such'):
        judges.CasesToVotes().apply(amos.Dataset(coded.copy()), roster = roster, label = 'no_such')


def test_build_roster_merges_by_judge() -> None:
    files = tables()
    # A judge who is not in the file of demographics has missing ones.
    table = judges.build_roster(files['service'], files['demographics'].iloc[1:])
    lynch = table.loc[table['nid'] == 101].iloc[0]
    assert pd.isna(lynch['last_name']) and pd.isna(lynch['first_name']) and pd.isna(lynch['woman'])
    assert judges.Roster(table).match('LYNCH', 1, 2020) is None
    assert table.loc[table['nid'] == 102, 'last_name'].iloc[0] == 'Howard'
    # A judge can only be one row of the demographics.
    twice = pd.concat([files['demographics'], files['demographics'].iloc[:1]])
    with pytest.raises(ValueError, match = 'not unique'):
        judges.build_roster(files['service'], twice)
    # The first of a judge's scores is used, and a judge without a number or
    # a column that the roster already has is left out.
    scores = pd.DataFrame({
        'nid': [101, 101, None, '104'], 'jcs': [0.1, 0.9, 0.5, 0.4], 'party': [9, 9, 9, 9]})
    table = judges.build_roster(files['service'], files['demographics'], scores = scores)
    by_nid = table.drop_duplicates('nid').set_index('nid')
    assert (by_nid.loc[101, 'jcs'], by_nid.loc[104, 'jcs']) == (0.1, 0.4)
    assert by_nid.loc[101, 'party'] == -1


def test_cases_to_votes_example(roster: judges.Roster, tmp_path: pathlib.Path) -> None:
    # The example study of judges' votes, on invented cases.
    rng = random.Random(7)
    folder = tmp_path / 'data' / 'courtlistener'
    bench = ['Lynch', 'Howard', 'Thompson', 'Stone', 'Woods']
    for number in range(1, 91):
        panel = rng.sample(bench, 3)
        reversed_ = rng.random() < 0.4
        dissenter = rng.choice(panel[1:]) if rng.random() < 0.3 else None
        opinions = [make_opinion(
            number * 10, number, author_str = panel[0],
            html_with_citations = '<p>He appeals his sentence for possession of a firearm.</p>')]
        if dissenter:
            opinions.append(make_opinion(
                number * 10 + 1, number, type = '040dissent', author_str = dissenter,
                html_with_citations = f'<p>{dissenter.upper()}, Circuit Judge, dissenting.</p>'))
        write_case(
            folder,
            make_cluster(
                number, judges = f'Before {panel[0]}, {panel[1]}, and {panel[2]}, Circuit Judges.',
                disposition = 'Reversed and remanded.' if reversed_ else 'Affirmed.',
                date_filed = f'{rng.randint(2011, 2014)}-06-15'),
            opinions)
    roster.save()
    idea = chrisjen.Idea.create(EXAMPLES / 'cases_to_votes.ini')
    # The cases are in the folder already, so they are loaded, not downloaded.
    idea['wrangler']['techniques'][0] = 'load_courtlistener'
    idea['load_courtlistener_parameters'] = idea.contents.pop('download_courtlistener_parameters')
    project = courtpy.Project.create(idea, clerk = tmp_path)
    result = project.result
    assert result.label == 'vote_reversal' and result.groups == ['case_id']
    assert [e['technique'] for e in result.history][:7] == [
        'load_courtlistener', 'code_parties', 'code_case_type', 'code_outcome',
        'code_panels', 'add_executive', 'cases_to_votes']
    assert (tmp_path / 'data' / 'votes.csv').is_file()
    assert len(result.data) == 270
    assert {'vote_reversal', 'case_id', 'judge_party', 'colleagues_woman',
            'executive_ideology'} <= set(result.data.columns)
    assert 'outcome_reversal' not in result.data.columns
    assert set(result.tables) >= {'summarize', 'label_balance', 'analyst_comparison', 'scorecard'}
    assert 0 <= result.metrics['roc_auc'] <= 1
    # The judges of a case are all in the training rows or all in the test rows.
    training = set(result.data.loc[result.train, 'case_id'])
    assert not training & set(result.data.loc[result.test, 'case_id'])
    # A dissenter's vote is the opposite of the case's outcome.
    votes = judges.vote_table(courtpy.code(courtpy.parse(folder)).data, roster)
    dissents = votes[votes['judge_dissented']]
    assert len(dissents) > 5
    assert (dissents['vote_reversal'] != dissents['outcome_reversal']).all()
    # A second run loads the saved table of votes instead of making it again.
    again = courtpy.Project.create(idea, clerk = tmp_path).result
    assert any('reused' in entry for entry in again.history) and len(again.data) == 270
    assert list(again.train) == list(result.train)
    assert again.metrics['roc_auc'] == result.metrics['roc_auc']


def test_techniques_in_a_wrangler(
    court_listener_folder: pathlib.Path,
    roster: judges.Roster,
    tmp_path: pathlib.Path) -> None:
    # As techniques of the wrangler (after the loader), they take parameters,
    # such as a roster and a table of years that are not in the usual places.
    folder = tmp_path / 'data' / 'courtlistener'
    folder.parent.mkdir()
    court_listener_folder.rename(folder)
    # The mergers find the files that their "source" names as the clerk finds
    # files: in the current folder, and then in the input folder.
    named = roster.save(tmp_path / 'data' / 'my_roster.csv')
    (tmp_path / 'data' / 'executives.csv').write_text(
        'executive_name,executive_ideology,start_date,end_date\nChief,1,1900-01-01,2100-01-01\n', encoding = 'utf-8')
    settings = tmp_path / 'study.ini'
    settings.write_text(
        '[general]\n'
        'label = outcome_reversal\n'
        '[files]\n'
        'input_folder = data\n'
        '[panels_project]\n'
        'panels_workers = wrangler\n'
        '[wrangler]\n'
        'techniques = load_courtlistener, add_biographies, code_panels, add_executive, cases_to_votes\n'
        '[add_biographies_parameters]\n'
        'source = my_roster.csv\n'
        'name = author\n'
        'prefix = author_\n'
        'columns = judge, party, age\n'
        'indicator = author_found\n'
        '[code_panels_parameters]\n'
        f'roster = {named.as_posix()}\n'
        '[add_executive_parameters]\n'
        'source = executives.csv\n'
        'prefix = state_\n'
        '[cases_to_votes_parameters]\n'
        f'roster = {named.as_posix()}\n'
        'outcomes = outcome_reversal\n'
        'label = vote_reversal\n'
        'groups = case_id\n', encoding = 'utf-8')
    result = courtpy.Project.create(settings, clerk = tmp_path).result
    history = {e['technique']: e for e in result.history}
    assert list(history)[-4:] == ['add_biographies', 'code_panels', 'add_executive', 'cases_to_votes']
    # Each merger records its source and how many rows it matched.
    assert (history['add_biographies']['source'], history['add_biographies']['matched']) == ('my_roster.csv', 3)
    assert (history['add_executive']['source'], history['add_executive']['matched']) == ('executives.csv', 3)
    assert history['cases_to_votes']['rows'] == [3, 9]
    # The shaper names the label and groups of the table that it makes.
    assert (result.label, result.task, result.groups) == ('vote_reversal', 'classify', ['case_id'])
    assert len(result.data) == 9
    assert list(result.data['state_executive_name'].unique()) == ['Chief']
    assert isinstance(result, courtpy.Votes)
    assert list(result.data['author_judge'].unique()) == ['Lynch, Mary Ann']
    assert result.data['author_found'].all() and result.data.loc['1-1', 'author_age'] == 74.0
    assert result.data.loc['1-1', 'panel_found'] == 3
    assert [c for c in result.data.columns if c.startswith('vote_')] == ['vote_reversal']


def test_votes_to_cases(court_listener_folder: pathlib.Path, roster: judges.Roster) -> None:
    coded = courtpy.code(courtpy.parse(court_listener_folder)).data
    votes = judges.CasesToVotes().apply(
        amos.Dataset(coded.copy(), label = 'outcome_reversal'), roster = roster,
        label = 'vote_reversal', groups = 'case_id')
    table = votes.data.copy()
    # It undoes `cases_to_votes`: the cases come back as they were.
    dataset = judges.VotesToCases().apply(votes)
    pd.testing.assert_frame_equal(dataset.data, coded)
    # The label of the votes becomes the outcome it was made from, and the
    # groups of the votes are dropped.
    assert (dataset.label, dataset.groups) == ('outcome_reversal', [])
    assert dataset.history[-1]['rows'] == [9, 3]
    # Columns added to the votes about each judge are removed, and others
    # are kept from each case's first row.
    extra = table.assign(judge_extra = 1.0, colleagues_extra = 2.0, note = 'x')
    shaped = judges.VotesToCases().shape(extra)
    assert 'judge_extra' not in shaped and 'colleagues_extra' not in shaped
    assert list(shaped['note']) == ['x'] * 3
    # A case with no judge who was found is not in the table of votes.
    some = pd.DataFrame({
        'panel_judges': [['LYNCH'], ['NOBODY']], 'court_num': [1, 1],
        'year': [2016, 2016]}, index = pd.Index(['a', 'b'], name = 'case_id'))
    assert list(judges.VotesToCases().shape(judges.vote_table(some, roster)).index) == ['a']
    with pytest.raises(KeyError, match = 'case_id'):
        judges.VotesToCases().shape(coded.reset_index(drop = True))


def test_cases_to_judges(court_listener_folder: pathlib.Path, roster: judges.Roster) -> None:
    coded = courtpy.code(courtpy.parse(court_listener_folder)).data
    votes = judges.vote_table(coded, roster)
    table = judges.CasesToJudges().shape(votes.copy())
    assert table.index.name == 'judge_nid'
    assert list(table.index) == [101, 102, 103]
    assert list(table.columns[:2]) == ['judge', 'cases']
    assert list(table['judge']) == ['Lynch, Mary Ann', 'Howard, John Q.', 'Thompson, Rita Mae']
    assert list(table['cases']) == [3, 3, 3]
    # Shares of votes, and the judge's attributes, which do not change.
    assert table.loc[103, 'judge_dissented'] == pytest.approx(1 / 3)
    assert table.loc[101, 'judge_dissented'] == 0
    assert table.loc[101, 'judge_woman'] == 1
    # Lynch wrote every opinion, so the column has one value for each judge.
    assert list(table['judge_author']) == [True, False, False]
    # Nothing about any one case is kept: text (even text that is the same
    # in each judge's cases) and ids are left out unless "keep" names them.
    assert 'court' not in table and 'panel_judges' not in table
    assert 'case_id' not in table and 'case_name' not in table
    assert 'panel_ids' not in table
    # The shares of the judge's cases of each type are kept.
    assert table.loc[101, 'type_criminal'] == pytest.approx(coded['type_criminal'].mean())
    kept = judges.CasesToJudges().shape(votes.copy(), keep = ['judge', 'court'])
    assert list(kept['court']) == ['ca1'] * 3
    # "how" chooses other summaries, and "count" another name or none.
    listed = judges.CasesToJudges().shape(
        votes.copy(), how = {'case_id': 'list'}, count = None)
    assert listed.loc[101, 'case_id'] == ['1', '2', '3']
    assert 'cases' not in listed
    # A table of cases is made a table of votes first.
    pd.testing.assert_frame_equal(
        judges.CasesToJudges().shape(coded.copy(), roster = roster), table)


def test_cases_to_judges_is_a_shaper(court_listener_folder: pathlib.Path, roster: judges.Roster) -> None:
    coded = courtpy.code(courtpy.parse(court_listener_folder)).data
    votes = judges.CasesToVotes().apply(
        amos.Dataset(coded.copy(), label = 'outcome_reversal'), roster = roster,
        label = 'vote_reversal', groups = 'case_id')
    assert votes.task == 'classify'
    # A vote is a share of votes for a judge, so the task is inferred again,
    # and the groups of the votes are not columns of the judges.
    dataset = judges.CasesToJudges().apply(votes)
    assert (dataset.label, dataset.task, dataset.groups) == ('vote_reversal', 'regress', [])
    assert dataset.history[-1]['rows'] == [9, 3]
    roster.save()
    project = courtpy.code(
        coded.copy(), ['cases_to_judges'],
        parameters = {'cases_to_judges': {'outcomes': 'outcome_reversal'}})
    assert list(project.data.index) == [101, 102, 103]
    # As in the recipe, a loader's coders can make a table of judges.
    dataset = loaders.LoadCourtlistener().apply(
        None, source = court_listener_folder,
        coders = 'code_parties, code_case_type, code_outcome, cases_to_votes, cases_to_judges',
        label = 'judge_dissented')
    assert (dataset.label, dataset.task) == ('judge_dissented', 'regress')
    assert dataset.data.loc[103, 'judge_dissented'] == pytest.approx(1 / 3)


def test_default_roster(website: Website) -> None:
    # Without a saved roster, one is made from the center's files with
    # fjc-biographies and saved, so it is made only once. The scores need
    # files that the tests cannot download, so it is made without them.
    data = pd.DataFrame({'judge': ['LYNCH'], 'court_num': [1], 'year': [2016]})
    with pytest.warns(amos.AmosWarning, match = 'without Judicial Common Space'):
        found = judges.AddBiographies().apply(amos.Dataset(data), columns = 'party').data
    assert found.loc[0, 'judge_party'] == -1
    assert judges.Roster.load().match('LYNCH', 1, 2016) is not None
    requests = len(website.urls)
    judges.CodePanels().apply(amos.Dataset(data.rename(columns = {'judge': 'panel_judges'})))
    assert len(website.urls) == requests
    assert judges.find_roster(None).match('HOWARD', 1, 2016) is not None


def test_download_biographies(website: Website, tmp_path: pathlib.Path) -> None:
    dataset = judges.DownloadBiographies().apply(
        None, source = str(tmp_path / 'fjc'), save = 'true')
    assert len(website.urls) == 3
    assert 101 in set(dataset.data['nid'])
    # The roster was saved where the techniques look for it.
    assert judges.Roster.load().match('LYNCH', 1, 2020) is not None
    judges.DownloadBiographies().apply(None, source = str(tmp_path / 'fjc'))
    assert len(website.urls) == 3
    judges.DownloadBiographies().apply(
        None, source = str(tmp_path / 'fjc'), refresh = 'yes',
        save = str(tmp_path / 'saved.csv'))
    assert len(website.urls) == 6
    assert (tmp_path / 'saved.csv').is_file()


def test_add_biographies_numbers_the_judges_of_cases(roster: judges.Roster) -> None:
    frame = pd.DataFrame({
        'case_id': ['a', 'b', 'c'],
        'panel_judges': ['LYNCH; NOBODY; HOWARD', 'THOMPSON', None],
        'court_num': [1, 1, 1], 'year': [2016, 2016, 2016]})
    cases = courtpy.Cases.create(frame.copy())
    data = judges.AddBiographies().apply(
        cases, source = roster, columns = ['party', 'woman'], indicator = 'found').data
    assert [c for c in data.columns if c.startswith('judge_')] == [
        'judge_name1', 'judge_nid1', 'judge_party1', 'judge_woman1',
        'judge_name2', 'judge_nid2', 'judge_party2', 'judge_woman2',
        'judge_name3', 'judge_nid3', 'judge_party3', 'judge_woman3']
    assert data.loc['a', 'judge_name1'] == 'Lynch, Mary Ann' and data.loc['a', 'judge_party1'] == -1
    # A name that is not matched leaves its seat missing.
    assert pd.isna(data.loc['a', 'judge_name2']) and pd.isna(data.loc['a', 'judge_party2'])
    assert data.loc['a', 'judge_nid3'] == 102 and data.loc['a', 'judge_party3'] == 1
    assert data.loc['b', 'judge_woman1'] == 1 and pd.isna(data.loc['b', 'judge_name2'])
    assert list(data['found']) == [2, 1, 0]
    assert data['judge_nid1'].dtype == 'Int64'
    # With the judges' names and numbers from code_panels, only the rest are
    # added.
    paneled = judges.CodePanels().apply(courtpy.Cases.create(frame.copy()), roster = roster)
    data = judges.AddBiographies().apply(paneled, source = roster, columns = 'party').data
    assert [c for c in data.columns if c.startswith('judge_party')] == ['judge_party1', 'judge_party2', 'judge_party3']
    # A named column of one judge in each case is not numbered.
    data = judges.AddBiographies().apply(
        courtpy.Cases.create(frame.assign(author = ['LYNCH', None, None])), source = roster,
        name = 'author', prefix = 'author_', columns = 'party').data
    assert list(data['author_party'].fillna(0)) == [-1, 0, 0]


def test_add_biographies_with_a_lookup() -> None:
    known = {'LYNCH': {'party': -1, 'school': 'Harvard'}, 'HOWARD': {'party': 1}}
    def lookup(name: str, court: int | None, year: int | None) -> dict[str, Any] | None:
        return known.get(name)
    cases = courtpy.Cases.create(pd.DataFrame({
        'case_id': ['a'], 'panel_judges': ['LYNCH; NOBODY; HOWARD'], 'court_num': [1], 'year': [2016]}))
    data = judges.AddBiographies().apply(cases, lookup = lookup).data
    assert data.loc['a', 'judge_name1'] == 'LYNCH' and pd.isna(data.loc['a', 'judge_name2'])
    assert (data.loc['a', 'judge_party1'], data.loc['a', 'judge_party3']) == (-1, 1)
    assert data.loc['a', 'judge_school1'] == 'Harvard' and pd.isna(data.loc['a', 'judge_school3'])
    assert 'judge_nid1' not in data
    votes = amos.Dataset(pd.DataFrame({'judge': ['HOWARD'], 'court_num': [1], 'year': [2016]}))
    assert judges.AddBiographies().apply(votes, lookup = lookup, columns = 'party').data.loc[0, 'judge_party'] == 1


def test_add_judge_jcs(roster: judges.Roster) -> None:
    assert amos.library.classify('add_judge_jcs') == 'merger'
    scored = judges.Roster(roster.data.assign(jcs = [-0.4, 0.3, -0.2, 0.5, 0.4, 0.2, 0.1, 0.1, -0.3, -0.3, -0.5, 0.4, -0.1, None]))
    votes = amos.Dataset(pd.DataFrame({'judge': ['LYNCH', 'HOWARD'], 'court_num': [1, 1], 'year': [2016, 2016]}))
    data = judges.AddJudgeJcs().apply(votes, source = scored).data
    assert list(data.columns) == ['judge', 'court_num', 'year', 'judge_jcs']
    assert list(data['judge_jcs']) == [-0.4, 0.3]
    cases = courtpy.Cases.create(pd.DataFrame({
        'case_id': ['a'], 'panel_judges': ['LYNCH; HOWARD'], 'court_num': [1], 'year': [2016]}))
    data = judges.AddJudgeJcs().apply(cases, source = scored).data
    assert (data.loc['a', 'judge_jcs1'], data.loc['a', 'judge_jcs2']) == (-0.4, 0.3)
    with pytest.raises(KeyError, match = r'jcs = True'):
        judges.AddJudgeJcs().apply(votes, source = roster)


def test_add_appellate_ideology(roster: judges.Roster) -> None:
    frame = pd.DataFrame({
        'case_id': ['a', 'b', 'c', 'd', 'e'],
        'date_filed': ['2016-06-15', '2000-01-01', '2016-06-15', None, '2016-06-15'],
        'court_num': pd.array([1, 1, pd.NA, 1, 99], dtype = 'Int64'),
        # A district court's case is in the circuit of its district.
        'court': ['ca1', 'ca1', 'mad', 'ca1', 'scotus']})
    cases = courtpy.Cases.create(frame.copy())
    with pytest.warns(amos.AmosWarning, match = 'jcs = True'):
        data = judges.AddAppellateIdeology().apply(cases, source = roster).data
    # On June 15, 2016, Lynch, Howard, and Thompson were active, and Stone
    # had taken senior status. In 2000, Lynch and Stone were active.
    assert list(data.loc[['a', 'c'], 'appellate_median_party']) == [-1, -1]
    assert list(data.loc[['a', 'b', 'c'], 'appellate_judges']) == [3, 2, 3]
    assert data.loc['b', 'appellate_median_party'] == 0
    assert 'appellate_mean_party' not in data
    # A case with no date, or in no circuit, gets missing values.
    assert data.loc[['d', 'e'], ['appellate_median_party', 'appellate_judges']].isna().all().all()
    assert 'appellate_median_jcs' not in data
    # Means, and senior judges, can be asked for.
    data = judges.AddAppellateIdeology().apply(
        courtpy.Cases.create(frame.copy()), source = roster, measures = 'party',
        statistics = 'median, mean', senior = 'true').data
    assert data.loc['a', 'appellate_judges'] == 4
    assert (data.loc['a', 'appellate_median_party'], data.loc['a', 'appellate_mean_party']) == (0, 0)
    scored = judges.Roster(roster.data.assign(jcs = [-0.4, 0.3, -0.2, 0.5, 0.4, 0.2, 0.1, 0.1, -0.3, -0.3, -0.5, 0.4, -0.1, None]))
    data = judges.AddAppellateIdeology().apply(
        courtpy.Cases.create(frame.iloc[:2].copy()), source = scored,
        statistics = ['median', 'mean']).data
    assert data.loc['a', 'appellate_median_jcs'] == pytest.approx(-0.2)
    assert data.loc['a', 'appellate_mean_jcs'] == pytest.approx(-0.1)
    assert data.loc['a', 'appellate_mean_party'] == pytest.approx(-1 / 3)
    # The same summaries can be had for any court and days.
    summary = judges.court_ideology(
        pd.Series(['2016-06-15']), pd.Series([1]), scored, measures = 'jcs',
        statistics = 'mean', senior = True)
    assert summary.loc[0, 'mean_jcs'] == pytest.approx(-0.05)
    with pytest.raises(KeyError, match = 'summarizes'):
        judges.AddAppellateIdeology().apply(courtpy.Cases.create(frame.copy()), source = scored, measures = 'woman')
    with pytest.raises(ValueError, match = 'statistics'):
        judges.AddAppellateIdeology().apply(courtpy.Cases.create(frame.copy()), source = scored, statistics = 'mode')


def test_add_trial_court(roster: judges.Roster) -> None:
    frame = pd.DataFrame({
        'case_id': ['a', 'b', 'c', 'd'],
        'year': [2016, 2016, 2016, 2016],
        # The courts below: Massachusetts, the Southern District of New
        # York, and none.
        'lower_court_num': pd.array([1026, 1104, 1026, pd.NA], dtype = 'Int64'),
        'originating_docket': ['1:15-cv-01234', None, None, None],
        'originating_judge': ['Hon. Dana P. Woods', None, None, None],
        'lower_docket': ['1:15-cv-99999', '1:14-cr-00012-JSR', None, None],
        'district_judges': [None, 'JED S RAKE', 'NOBODY', None]})
    data = judges.AddTrialCourt().apply(courtpy.Cases.create(frame), source = roster).data
    # CourtListener's records come first, and the opinion fills in the rest.
    assert list(data['trial_docket'].fillna('')) == ['1:15-cv-01234', '1:14-cr-00012-JSR', '', '']
    assert list(data['trial_docket_source'].fillna('')) == ['courtlistener', 'opinion', '', '']
    assert list(data['trial_judge'].fillna('')) == ['Dana P. Woods', 'JED S RAKE', 'NOBODY', '']
    assert list(data['trial_judge_source'].fillna('')) == ['courtlistener', 'opinion', 'opinion', '']
    # The judges are found among those of the court below.
    assert list(data['trial_judge_nid'].astype(object).where(data['trial_judge_nid'].notna(), None)) == [106, 109, None, None]
    assert data.loc['a', 'trial_judge_name'] == 'Woods, Dana Paul'
    assert (data.loc['a', 'trial_judge_party'], data.loc['b', 'trial_judge_party']) == (1, -1)
    assert data.loc['b', 'trial_judge_president'] == 'William J. Clinton'
    # Only one of the places can be looked in.
    data = judges.AddTrialCourt().apply(
        courtpy.Cases.create(frame), source = roster, sources = 'opinion').data
    assert data.loc['a', 'trial_docket'] == '1:15-cv-99999' and pd.isna(data.loc['a', 'trial_judge'])
    with pytest.raises(ValueError, match = 'sources'):
        judges.AddTrialCourt().apply(courtpy.Cases.create(frame), source = roster, sources = 'pacer')


def test_add_trial_court_in_the_circuit() -> None:
    # Two district judges named Thomas Lynch, in the First and Ninth
    # Circuits, and the First Circuit's Judge Lynch.
    extra = [
        (113, 1, 'Lynch, Thomas Edward', DISTRICT, 'U.S. District Court for the District of Maine', 'George W. Bush', 'Republican', '', '', 'Voice', '', '2003-05-01', '', ''),
        (114, 1, 'Lynch, Thomas Frank', DISTRICT, 'U.S. District Court for the District of Arizona', 'Barack Obama', 'Democratic', '', '', 'Voice', '', '2011-05-01', '', '')]
    files = tables()
    files['service'] = pd.concat([files['service'], pd.DataFrame(extra, columns = SERVICE_COLUMNS)])
    files['demographics'] = pd.concat([files['demographics'], pd.DataFrame([
        (113, 'Lynch', 'Thomas', 'Edward', '', '1950', 'Male', 'White'),
        (114, 'Lynch', 'Thomas', 'Frank', '', '1960', 'Male', 'White')], columns = DEMOGRAPHICS_COLUMNS)])
    roster = judges.Roster(judges.build_roster(**files))
    frame = pd.DataFrame({
        'case_id': list('abcdefg'),
        'year': [2016] * 7,
        'court_num': pd.array([1, 9, pd.NA, 1, 1, 1, 2], dtype = 'Int64'),
        'lower_court_num': pd.array([pd.NA, pd.NA, pd.NA, pd.NA, 1104, pd.NA, 1104], dtype = 'Int64'),
        'originating_judge': [None, None, None, None, 'Hon. Nobody Atall', None, None],
        'district_judges': [
            'THOMAS LYNCH', 'THOMAS LYNCH', 'THOMAS LYNCH', 'THOMAS LYNCH',
            'JED S RAKE', ['NOBODY', 'THOMAS E LYNCH'], 'JED S RAKE'],
        'judge_nid1': [101, 104, 101, 113, 101, 101, 109]})
    data = judges.AddTrialCourt().apply(
        courtpy.Cases.create(frame.copy()), source = roster, sources = 'courtlistener, opinion')
    nids = data.data['trial_judge_nid'].astype(object).where(data.data['trial_judge_nid'].notna(), None)
    # Without a court below, the name fits one district judge of the case's
    # circuit, but two judges in all; a judge on the panel is never the
    # district judge; a name that fits no judge gives way to the next one
    # (whether from another place or the same); and a district judge of
    # the court below who sat on the panel is not taken.
    assert list(nids) == [113, 114, None, None, 109, 113, None]
    assert list(data.data['trial_judge_source']) == [
        'opinion', 'opinion', 'opinion', 'opinion', 'opinion', 'opinion', 'opinion']
    assert data.data.loc['e', 'trial_judge'] == 'JED S RAKE'
    assert data.data.loc['f', 'trial_judge'] == 'THOMAS E LYNCH'
    assert data.history[-1]['matched_in_circuit'] == 3
    # Without a circuit, a name without its court below is looked for among
    # all judges.
    data = judges.AddTrialCourt().apply(
        courtpy.Cases.create(frame.copy()), source = roster, sources = 'opinion', circuit = None)
    found = data.data['trial_judge_nid']
    assert pd.isna(found['a']) and found['f'] == 113 and found['e'] == 109


def test_add_panel_alignment() -> None:
    cases = courtpy.Cases.create(pd.DataFrame({
        'case_id': ['a', 'b', 'c'],
        'judge_party1': [1, -1, 1], 'judge_party2': [1, -1, -1], 'judge_party3': [-1, -1, None],
        'trial_judge_party': [1, 1, -1],
        'appellate_median_party': [-1.0, -1.0, 0.0]}))
    data = judges.AddPanelAlignment().apply(cases).data
    # The third panel is evenly split, and its circuit too.
    assert list(data['panel_majority_party'].astype(object).where(data['panel_majority_party'].notna(), None)) == [1, -1, None]
    assert list(data['panel_aligned_trial'].astype(object).where(data['panel_aligned_trial'].notna(), None)) == [1, 0, None]
    assert list(data['panel_aligned_appellate'].astype(object).where(data['panel_aligned_appellate'].notna(), None)) == [0, 1, None]
    votes = amos.Dataset(pd.DataFrame({'judge_party': [1, -1], 'trial_judge_party': [1, 1]}))
    data = judges.AddPanelAlignment().apply(votes).data
    assert list(data['judge_aligned_trial']) == [1, 0] and 'panel_majority_party' not in data
    with pytest.raises(KeyError, match = 'trial_judge_party'):
        judges.AddPanelAlignment().apply(amos.Dataset(pd.DataFrame({'judge_party': [1]})))


def test_conversions_make_their_kinds(court_listener_folder: pathlib.Path, roster: judges.Roster) -> None:
    coded = courtpy.code(courtpy.parse(court_listener_folder))
    assert isinstance(coded, courtpy.Cases)
    votes = judges.CasesToVotes().apply(coded, roster = roster)
    assert isinstance(votes, courtpy.Votes) and votes.data.index.name == 'vote_id'
    back = judges.VotesToCases().apply(courtpy.Votes.create(votes.data.copy()))
    assert isinstance(back, courtpy.Cases) and back.data.index.name == 'case_id'
    judged = judges.CasesToJudges().apply(courtpy.Votes.create(votes.data.copy()))
    assert isinstance(judged, courtpy.Judges) and judged.data.index.name == 'judge_nid'


def test_dockets_to_votes(court_listener_folder: pathlib.Path, roster: judges.Roster) -> None:
    assert amos.library.classify('dockets_to_votes') == 'shaper'
    coded = courtpy.code(courtpy.parse(court_listener_folder)).data
    coded['docket_numbers'] = ['17-1; 17-2', '18-5', None]
    dockets = courtpy.code(courtpy.Cases.create(coded), ['cases_to_dockets'])
    votes = judges.DocketsToVotes().apply(dockets, roster = roster, label = 'vote_reversal', groups = 'case_id')
    assert isinstance(votes, courtpy.Votes)
    data = votes.data
    # Each judge votes once on each docket of a case.
    assert list(data.index[:4]) == ['1-1-1', '1-1-2', '1-1-3', '1-2-1']
    assert len(data) == 3 * 4
    assert list(data['case_docket'].unique()) == ['1-1', '1-2', '2-1', '3-1']
    assert set(data.loc[data['case_docket'] == '1-2', 'case_id']) == {'1'}
    assert {'docket', 'judge_party', 'vote_reversal'} <= set(data.columns)
    # Made cases again, the dockets' columns are removed.
    back = judges.VotesToCases().apply(votes)
    assert list(back.data.index) == ['1', '2', '3']
    assert not {'case_docket', 'docket'} & set(back.data.columns)
    with pytest.raises(KeyError, match = 'cases_to_dockets'):
        judges.DocketsToVotes().shape(pd.DataFrame({'x': [1]}), roster = roster)


def test_panel_compositions() -> None:
    seats = pd.DataFrame({
        'judge_party1': [-1, 1, -1, 1],
        'judge_party2': [-1, 1, 1, 1],
        'judge_party3': [-1, 1, 1, None]})
    assert courtpy.judges.republican_appointees(seats).tolist() == [0, 3, 2, pd.NA]
    found = courtpy.judges.panel_compositions(seats)
    assert found.tolist()[:3] == ['DDD', 'RRR', 'DRR'] and pd.isna(found.iloc[3])
    assert list(found.cat.categories) == ['DDD', 'DDR', 'DRR', 'RRR']
    # A fourth judge makes a panel of another size.
    four = seats.assign(judge_party4 = [None, 1, None, None])
    assert courtpy.judges.republican_appointees(four).tolist()[:2] == [0, pd.NA]
    # From code_panels' mean party.
    means = pd.DataFrame({'panel_party': [-1 / 3, 1.0, 0.5], 'panel_found': [3, 3, 2]})
    assert courtpy.judges.republican_appointees(means).tolist() == [1, 3, pd.NA]
    with pytest.raises(KeyError, match = 'add_biographies'):
        courtpy.judges.republican_appointees(pd.DataFrame({'year': [2008]}))
