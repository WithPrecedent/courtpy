"""Identifies the judges in parsed cases and adds what is known about them.

The federal rules find the names of the judges on each case as the opinion
writes them, such as "LYNCH" and "R THOMPSON" (the "panel_judges", "authors",
"concurring", and "dissenting" columns, with "; " between the names). To
study the judges, each name has to be matched to a person. A `Roster` is a
table of judges, with one row for each court that a judge has served on,
which finds the judge that a name refers to from the court and year of the
case.

`build_roster` makes that table with the fjc-biographies package
(https://github.com/WithPrecedent/fjc_biographies), from three files of the
Federal Judicial Center's Biographical Directory of Article III Federal
Judges (which `download` gets with it): the judges' service on each court,
their demographics, and their careers before the bench. fjc-biographies
writes each judge's name in the ways that other sources write it, and its
rules (`fjc_biographies.ParseCareer`) code the careers; other rules can be
named, so they can be changed without changing courtpy. fjc-biographies
also adds scores of the judges' ideology, which it gets from the
judicial-common-space package
(https://github.com/WithPrecedent/judicial_common_space): each
appointment's Judicial Common Space score ("jcs") and the justices'
Martin-Quinn scores ("mq_first", "mq_last", "mq_mean", and "mq_terms"):

```python
import courtpy

roster = courtpy.judges.Roster.from_fjc(jcs = True, martin_quinn = True)
roster.save()
```

A saved roster is kept outside of projects (in "judges" in
`courtpy.utilities.data_folder()`), where the techniques look for it when no
roster is named. If there is none, the techniques make one with
fjc-biographies (with the Judicial Common Space scores) and save it there
(see `find_roster`). It is a CSV file, so judges and columns (such as a
score of each judge's ideology) can be added to it in a spreadsheet. Every
column of numbers or booleans that does not identify or date a judge's
service is an attribute of the judge, which the techniques use.

These techniques use a roster or the tables that it makes. They are added
to the `amos` library as soon as courtpy is imported, so they can be named
in settings. Cases and judges are different things, so the techniques are
built from the mergers and shapers of `amos`, which join tables whose rows
are not the same:

* `add_biographies` (an `amos.Merger`) adds what the roster says about each
  judge that each row names. Each row of `Votes` gets "judge_party",
  "judge_woman", and so on, and each row of `Cases` gets them for each seat
  of its panel: "judge_name1", "judge_party1", "judge_woman1", and so on
  for the first judge, "judge_name2" and the rest for the second.
* `add_judge_jcs` (an `amos.Merger`) is `add_biographies` for each judge's
  Judicial Common Space score alone ("judge_jcs", or "judge_jcs1" and so
  on).
* `add_appellate_ideology` (an `amos.Merger`) adds the median or mean of the
  parties of the appointing presidents, and of the Judicial Common Space
  scores, of the judges of each case's circuit on the day it was decided,
  with or without its senior judges (see `court_ideology`).
* `add_trial_court` (an `amos.Merger`) adds the docket number and judge of
  the district court whose decision each case reviews, from CourtListener's
  records of the court below, the district docket, or the opinion, and what
  the roster says about the judge. Each name is looked for among the judges
  of the court below and then among the district judges of the case's
  circuit, and a judge on the case's panel is never taken.
* `add_panel_alignment` (an `amos.Munger`) adds whether each panel (or
  judge) shares the party of the district judge it reviews and of the
  majority of its circuit.
* `code_panels` (an `amos.Munger`) adds the composition of each case's
  panel: the share of its judges who are women, the mean party of the
  presidents who appointed them, and so on. It makes a row for each judge on
  each case (with `lists_to_rows`), finds the judges (with
  `add_biographies`), and adds summaries of each case's judges to the case
  (with `merge_summary`).
* `cases_to_votes` (an `amos.Shaper`) makes `Votes`: a table with one row
  for each judge on each case, with the judge's attributes, those of the
  other judges on the panel, and how the judge voted.
* `dockets_to_votes` (an `amos.Shaper`) is `cases_to_votes` for `Dockets`:
  a row for each judge on each docket.
* `votes_to_cases` (an `amos.Shaper`) undoes `cases_to_votes`: it makes
  `Votes` `Cases` again.
* `cases_to_judges` (an `amos.Shaper`) makes `Judges`: a table with one row
  for each judge, which summarizes the judge's votes (with `group_rows`).
* `download_biographies` (a reference loader, see
  `courtpy.loaders.ReferenceLoader`) starts a study of the judges
  themselves with a roster made from the Federal Judicial Center's files.

The parts are in private modules: `_names` (how names are compared),
`_roster` (the roster and its loader), `_biographies` (`AddBiographies` and
`AddJudgeJcs`), `_appellate` (`AddAppellateIdeology`), `_trial`
(`AddTrialCourt`), `_alignment` (`AddPanelAlignment`), and `_panels` (the
techniques for panels and votes).

Contents:
    AddAppellateIdeology: adds the ideology of the judges of each case's
        circuit when the case was decided.
    AddBiographies: adds what a roster says about each judge that each row
        names.
    AddJudgeJcs: adds the Judicial Common Space score of each judge that
        each row names.
    AddPanelAlignment: adds whether each panel (or judge) shares the party
        of the district judge it reviews and of its circuit's majority.
    AddTrialCourt: adds the docket number and judge of the district court
        whose decision each case reviews.
    CasesToJudges: makes a table with one row for each judge.
    CasesToVotes: makes a table with one row for each judge on each case.
    CodePanels: adds the judges and the composition of each case's panel.
    DocketsToVotes: makes a table with one row for each judge on each
        docket.
    DownloadBiographies: downloads the Federal Judicial Center's files about
        judges and loads the roster that they make.
    Roster: a table of judges that finds the judge a name refers to.
    VotesToCases: makes a table of votes a table of cases again.
    build_roster: makes the table of a roster from the Federal Judicial
        Center's files with fjc-biographies.
    clean_name: returns a name the way that names are compared.
    court_ideology: returns a summary of the ideology of the judges of a
        court on each day.
    download: downloads the Federal Judicial Center's files about judges
        with fjc-biographies.
    edit_distance: returns how many edits turn one name into another.
    find_roster: returns the roster that a technique's "source" names, or
        makes one with fjc-biographies.
    majority_party: returns the party of the presidents who appointed the
        majority of each case's panel.
    name_forms: returns the ways that an opinion may write a judge's name,
        grouped by how much of the name they give.
    panel_compositions: returns the composition of each case's panel by
        the parties of the presidents who appointed its judges, such as
        "DDR".
    repaired_names: returns a name with the damage that some opinions' text
        does undone.
    republican_appointees: returns how many judges of each case's panel a
        Republican president appointed.
    shorter_names: returns shorter ways of writing a name that an opinion
        gives, to try when the name itself fits no judge.
    vote_table: returns a table with one row for each judge on each case.

"""

from __future__ import annotations

from ._alignment import AddPanelAlignment, majority_party
from ._appellate import AddAppellateIdeology, court_ideology
from ._biographies import AddBiographies, AddJudgeJcs, find_roster
from ._names import (
    clean_name,
    edit_distance,
    name_forms,
    repaired_names,
    shorter_names,
)
from ._panels import (
    CasesToJudges,
    CasesToVotes,
    CodePanels,
    DocketsToVotes,
    VotesToCases,
    panel_compositions,
    republican_appointees,
    vote_table,
)
from ._roster import DownloadBiographies, Roster, build_roster, download
from ._trial import AddTrialCourt

__all__ = [
    'AddAppellateIdeology',
    'AddBiographies',
    'AddJudgeJcs',
    'AddPanelAlignment',
    'AddTrialCourt',
    'CasesToJudges',
    'CasesToVotes',
    'CodePanels',
    'DocketsToVotes',
    'DownloadBiographies',
    'Roster',
    'VotesToCases',
    'build_roster',
    'clean_name',
    'court_ideology',
    'download',
    'edit_distance',
    'find_roster',
    'majority_party',
    'name_forms',
    'panel_compositions',
    'repaired_names',
    'republican_appointees',
    'shorter_names',
    'vote_table']
