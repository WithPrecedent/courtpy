"""Techniques that draw figures of cases, courts, panels, and judges.

Each is an `amos` plot (`amos.plots.Plot`), so it is added to the `amos`
library when courtpy is imported, can be named in the settings of an
"artist" worker, takes the parameters that every plot takes ("width",
"height", "title", "style", and so on), and adds its figure to the
dataset's `figures` under its name. Courts are labeled with their
"feature_name" in the jurisdiction's table of courts (such as "Tenth
Circuit"; see `courtpy.courts.court_labels`), in the order of the table.

A rate is the share of the cases that have a flag (or the mean of a
number), measured from the cases themselves, so it is drawn without a
confidence interval. Each bar says how many cases it counts.

| Technique | Draws | Needs |
| --- | --- | --- |
| `court_rates` | The rate of a column in each court, with the rate of every court as a line. | `Cases`, with the column (the label, unless "column" is set). |
| `cases_over_time` | The number of cases of each court in each year, a panel for each court. | `Cases`, with "year". |
| `issues_over_time` | The number of cases with each issue (a column of flags, such as "criminal_firearm") in each court in each year, a panel for each court. | `Cases`, with "year" and the columns in "issues". |
| `panel_composition` | The rate of a column for each composition of the panel by the parties of the presidents who appointed its judges ("DDD" to "RRR"), split by another column if "by" is set. | `Cases`, with the judges' parties (from `add_biographies` or `code_panels`). |
| `lower_court_rates` | The rate of a column for each court whose decisions a court reviews, a panel for each reviewing court. | `Cases`, with "lower_court_name" or "lower_court_num". |
| `trends_by_administration` | The yearly rate of a column in each court, a panel for each court, with the terms of Democratic and Republican presidents shaded. | `Cases`, with "year". |
| `idb_confusion_matrices` | A confusion matrix for each variable that the data and the Integrated Database both have, with Cohen's kappa. | The table of `compare_with_idb`. |
| `idb_missing_differences` | The share of each variable among the appeals of the Integrated Database that the data has minus the share among those it lacks, for each circuit or district. | The second table of `compare_with_idb`. |
| `judge_network` | The judges as a network, joined by how often they sat together (or, with "dissents", how often one dissented from the other), colored by party. | `Votes` (see `cases_to_votes`). |
| `outcome_by_appointing_president` | The rate of a column for each president who appointed the judges (or the panel's majority). | `Votes` with "judge_president", or `Cases` with "judge_president1" and so on (from `add_biographies`, naming "president"). |
| `outcome_by_appointing_party` | The rate of a column for the party of the presidents who appointed the judges (or the panel's majority), split by another column if "by" is set. | The judges' parties (from `add_biographies` or `code_panels`). |
| `outcome_by_jcs` | The rate of a column in bins of the judges' Judicial Common Space scores (or the median of the panel's), with a fitted line. | "judge_jcs" in `Votes`, or "judge_jcs1" and so on (or "panel_jcs") in `Cases` (from `add_judge_jcs` or `code_panels`). |
| `outcome_by_behavioral_score` | The rate of a column in bins of a behavioral score named in "score", with a fitted line. | The score (from `add_judge_scores`, or any column). |
| `outcome_by_panel_ideology` | The rate of a column by the number of Republican appointees on the panel, or ("measure" set to "jcs") in bins of the panel's median Judicial Common Space score. | The panel's parties or scores. |
| `outcome_by_high_court` | The yearly rate of a column, and the ideology of the Supreme Court on a second axis. | "year", and "high_court_ideology" (or "date_filed", to add it with `add_high_court_ideology`). |
| `outcome_by_appellate` | The yearly rate of a column in each circuit, and the circuit's ideology (median or mean, with or without senior judges) on a second axis. | "year" and "date_filed", or the column of `add_appellate_ideology`. |
| `outcome_by_district_judge` | The rate of a column by the party of the district judge whose decision is reviewed, with a bar for each party of the panel's majority (or the judge). | "trial_judge_party" (from `add_trial_court`) and the judges' parties. |

The plots of outcomes work on panels (`Cases`) or on votes (`Votes`): their
"unit" is "panels" or "votes", which is "votes" for a table of votes unless
it is set. Those of rates can draw a bootstrapped interval around each rate
("interval", such as 0.95, with "resamples" and "seed").

Contents:
    CasesOverTime: the number of cases of each court in each year.
    CourtRates: the rate of a column in each court.
    IdbConfusionMatrices: how the data agrees with the Integrated Database,
        a confusion matrix for each variable.
    IdbMissingDifferences: how the Integrated Database's appeals that the
        data lacks differ from those it has, in each group.
    IssuesOverTime: the number of cases with each issue in each court in
        each year.
    JudgeNetwork: the judges as a network of who sat with, or dissented
        from, whom.
    LowerCourtRates: the rate of a column for each court below, by the
        court that reviewed it.
    OutcomeByAppellate: the yearly rate of a column and the ideology of
        each circuit.
    OutcomeByAppointingParty: the rate of a column by the party of the
        appointing presidents.
    OutcomeByAppointingPresident: the rate of a column by the president who
        appointed the judges.
    OutcomeByBehavioralScore: the rate of a column by a behavioral score of
        the judges.
    OutcomeByDistrictJudge: the rate of a column by the parties of the
        district judge and the panel.
    OutcomeByHighCourt: the yearly rate of a column and the ideology of the
        Supreme Court.
    OutcomeByJcs: the rate of a column by the judges' Judicial Common Space
        scores.
    OutcomeByPanelIdeology: the rate of a column by the ideology of the
        panel.
    PanelComposition: the rate of a column for each composition of the
        panel by party.
    TrendsByAdministration: the yearly rate of a column in each court, with
        the presidents' terms shaded.
    _DEFAULT_RATE: the column whose rate is drawn when there is no label and
        none is named.
    _NO_MAJORITY: the bar of the panels that no president appointed a
        majority of.
    _PARTY_COLORS: the colors of Democratic and Republican appointees and
        presidents.

"""

from __future__ import annotations

import dataclasses
import itertools
import math
from collections.abc import Mapping, Sequence
from typing import Any, ClassVar, Literal

import amos
import numpy as np
import pandas as pd

from ..core import cases, datasets, utilities
from ..references import courts, judges, politics

# The column whose rate is drawn when the dataset has no label and none is
# named: whether the court of appeals reversed the court below.
_DEFAULT_RATE: str = 'outcome_reversal'
# The colors of Democratic (-1) and Republican (1) appointees and
# presidents, as the parties are usually drawn.
_PARTY_COLORS: dict[int, str] = {-1: '#1f5aa6', 1: '#c0392b'}
# The bar of the panels that no president appointed a majority of.
_NO_MAJORITY: str = 'No majority'


@dataclasses.dataclass
class CourtRates(amos.plots.Plot):
    """Plots the rate of a column in each court, as bars.

    Each bar is the share of the court's cases that have a flag (or the mean
    of a number), with the number of cases it counts. A dashed line is the
    rate of all the cases together.

    """

    starts_at_zero: ClassVar[str] = 'x'

    """ Required Methods """

    def draw(
        self,
        item: amos.Dataset,
        figure: Any,
        *,
        column: str | None = None,
        court_name: str = 'court_name',
        court_num: str = 'court_num',
        jurisdiction: str = 'federal',
        **kwargs: Any) -> None:
        """Draws the rate of `column` in each court.

        Args:
            item: the cases.
            figure: the figure to draw on.
            column: the column whose rate is drawn. Defaults to `None`, which
                uses the dataset's label, or else `_DEFAULT_RATE`.
            court_name: the column with courtpy's name for each case's court.
                Defaults to "court_name".
            court_num: the column with courtpy's number for each case's
                court. Defaults to "court_num".
            jurisdiction: the folder of the jurisdiction's table of courts.
                Defaults to "federal".
            **kwargs: not used.

        """
        data = item.data
        column = _rate_column(item, column)
        table = pd.DataFrame({
            'court': courts.court_labels(
                data, court_name = court_name, court_num = court_num,
                jurisdiction = jurisdiction),
            'value': _numbers(data[column])}).dropna()
        rates = table.groupby('court', observed = True)['value'].agg(
            ['mean', 'size'])
        shares = _is_share(table['value'])
        axes = figure.subplots()
        places = np.arange(len(rates))
        axes.barh(places, rates['mean'])
        axes.set_yticks(places, [str(c) for c in rates.index])
        axes.invert_yaxis()
        for place, (rate, count) in zip(
                places, rates.itertuples(index = False), strict = True):
            axes.annotate(
                f' {_amount(rate, shares)} (n = {count:,})', (rate, place),
                va = 'center', fontsize = 'small')
        overall = table['value'].mean()
        axes.axvline(
            overall, color = '0.35', linestyle = '--',
            label = f'All courts: {_amount(overall, shares)}')
        # Room to the right of the longest bar for its label.
        axes.set_xlim(0, max(rates['mean'].max(), overall) * 1.45 or 1)
        figure.legend(loc = 'outside lower center')
        axes.set_xlabel(_rate_name(column, shares))
        _as_percent(axes.xaxis, shares)


@dataclasses.dataclass
class CasesOverTime(amos.plots.Plot):
    """Plots the number of cases of each court in each year.

    Each court in the data has a panel, labeled with its name, and the
    panels share their axes so that the courts can be compared.

    """

    size: ClassVar[tuple[float, float]] = (9.6, 7.2)
    shared_axes: ClassVar[str] = 'xy'
    starts_at_zero: ClassVar[str] = 'y'

    """ Required Methods """

    def draw(
        self,
        item: amos.Dataset,
        figure: Any,
        *,
        year: str = 'year',
        court_name: str = 'court_name',
        court_num: str = 'court_num',
        jurisdiction: str = 'federal',
        columns: int = 4,
        **kwargs: Any) -> None:
        """Draws the number of cases of each court in each year.

        Args:
            item: the cases.
            figure: the figure to draw on.
            year: the column with each case's year. Defaults to "year".
            court_name: the column with courtpy's name for each case's court.
                Defaults to "court_name".
            court_num: the column with courtpy's number for each case's
                court. Defaults to "court_num".
            jurisdiction: the folder of the jurisdiction's table of courts.
                Defaults to "federal".
            columns: the most panels in a row. Defaults to 4.
            **kwargs: not used.

        """
        data = item.data
        counts = _yearly(
            data, pd.Series(1, index = data.index, name = 'cases'),
            year = year, court_name = court_name, court_num = court_num,
            jurisdiction = jurisdiction, how = 'sum')
        panels = _court_panels(figure, counts.index, columns)
        years = counts.columns.to_numpy()
        for court, axes in panels.items():
            axes.plot(years, counts.loc[court].to_numpy(), marker = '.')
        figure.supxlabel('Year')
        figure.supylabel('Cases')


@dataclasses.dataclass
class IssuesOverTime(amos.plots.Plot):
    """Plots the number of cases with each issue in each court in each year.

    An issue is a column of flags, such as "criminal_firearm" (from the
    rules) or "type_immigration" (from `code_case_type`). Each court in the
    data has a panel, labeled with its name, with a line for each issue,
    and the panels share their axes.

    """

    size: ClassVar[tuple[float, float]] = (9.6, 7.2)
    shared_axes: ClassVar[str] = 'xy'
    starts_at_zero: ClassVar[str] = 'y'

    """ Required Methods """

    def draw(
        self,
        item: amos.Dataset,
        figure: Any,
        *,
        issues: Sequence[str] | str = (),
        year: str = 'year',
        court_name: str = 'court_name',
        court_num: str = 'court_num',
        jurisdiction: str = 'federal',
        columns: int = 4,
        **kwargs: Any) -> None:
        """Draws the number of cases with each issue in each court and year.

        Args:
            item: the cases.
            figure: the figure to draw on.
            issues: the columns of flags to count, as a list or a
                comma-separated `str`. Required.
            year: the column with each case's year. Defaults to "year".
            court_name: the column with courtpy's name for each case's court.
                Defaults to "court_name".
            court_num: the column with courtpy's number for each case's
                court. Defaults to "court_num".
            jurisdiction: the folder of the jurisdiction's table of courts.
                Defaults to "federal".
            columns: the most panels in a row. Defaults to 4.
            **kwargs: not used.

        Raises:
            ValueError: if no issue is named.
            KeyError: if an issue is not a column of the cases.

        """
        data = item.data
        named = utilities.listify(issues)
        if not named:
            message = 'issues_over_time needs "issues": columns of flags'
            raise ValueError(message)
        cases.require_columns(data, named, 'issues_over_time')
        counts = {
            issue: _yearly(
                data, cases.column_as_flags(data, issue).astype('int64'),
                year = year, court_name = court_name, court_num = court_num,
                jurisdiction = jurisdiction, how = 'sum')
            for issue in named}
        every = counts[named[0]].index
        panels = _court_panels(figure, every, columns)
        for issue, table in counts.items():
            years = table.columns.to_numpy()
            for court, axes in panels.items():
                axes.plot(
                    years, table.loc[court].to_numpy(), marker = '.',
                    label = _words(issue))
        first = next(iter(panels.values()))
        handles, labels = first.get_legend_handles_labels()
        figure.legend(
            handles, labels, loc = 'outside upper center',
            ncols = min(len(named), 4))
        figure.supxlabel('Year')
        figure.supylabel('Cases')


@dataclasses.dataclass
class PanelComposition(amos.plots.Plot):
    """Plots the rate of a column for each composition of the panel.

    A panel's composition is the party of the president who appointed each
    of its judges, from all Democratic appointees ("DDD") to all Republican
    ones ("RRR") for a panel of three (see
    `courtpy.judges.panel_compositions`). With "by", the cases are split by
    another column (such as "type_criminal"), with bars side by side.

    """

    starts_at_zero: ClassVar[str] = 'y'

    """ Required Methods """

    def draw(
        self,
        item: amos.Dataset,
        figure: Any,
        *,
        column: str | None = None,
        by: str | None = None,
        size: int = 3,
        **kwargs: Any) -> None:
        """Draws the rate of `column` for each composition of the panel.

        Args:
            item: the cases, with the parties of their judges.
            figure: the figure to draw on.
            column: the column whose rate is drawn. Defaults to `None`, which
                uses the dataset's label, or else `_DEFAULT_RATE`.
            by: a column to split the cases by. A column of flags splits them
                into those with the flag and the others. Defaults to `None`.
            size: the number of judges on the panels to draw. Defaults to 3.
            **kwargs: not used.

        """
        data = item.data
        column = _rate_column(item, column)
        table = pd.DataFrame({
            'composition': judges.panel_compositions(data, size),
            'value': _numbers(data[column]),
            'group': _groups(data, by)}).dropna()
        rates = table.groupby(
            ['group', 'composition'], observed = False)['value'].agg(
                ['mean', 'size'])
        groups = list(dict.fromkeys(rates.index.get_level_values('group')))
        names = list(table['composition'].cat.categories)
        axes = figure.subplots()
        width = 0.8 / len(groups)
        for place, group in enumerate(groups):
            found = rates.loc[group].reindex(names)
            spots = np.arange(len(names)) + (place - (len(groups) - 1) / 2) * (
                width)
            bars = axes.bar(
                spots, found['mean'].fillna(0).to_numpy(), width,
                label = group if by else None)
            for bar, count in zip(
                    bars, found['size'].fillna(0), strict = True):
                if count:
                    axes.annotate(
                        f'n = {int(count):,}',
                        (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                        ha = 'center', va = 'bottom', fontsize = 'x-small')
        shares = _is_share(table['value'])
        axes.set_xticks(np.arange(len(names)), names)
        axes.set_xlabel('Panel (D: Democratic appointee, R: Republican)')
        axes.set_ylabel(_rate_name(column, shares))
        _as_percent(axes.yaxis, shares)
        if by:
            axes.legend(title = _words(by))


@dataclasses.dataclass
class LowerCourtRates(amos.plots.Plot):
    """Plots the rate of a column for each court below, by reviewing court.

    Each court whose decisions the courts in the data reviewed (such as each
    district court of a circuit) has a bar, with the number of its cases.
    The bars are grouped and colored by the reviewing court, in the order of
    the table of courts, so that a court of appeals' treatment of its
    districts can be compared.

    """

    size: ClassVar[tuple[float, float]] = (7.2, 9.6)
    starts_at_zero: ClassVar[str] = 'x'

    """ Required Methods """

    def draw(
        self,
        item: amos.Dataset,
        figure: Any,
        *,
        column: str | None = None,
        minimum: int = 1,
        court_name: str = 'court_name',
        court_num: str = 'court_num',
        lower_court_name: str = 'lower_court_name',
        lower_court_num: str = 'lower_court_num',
        jurisdiction: str = 'federal',
        **kwargs: Any) -> None:
        """Draws the rate of `column` for each court below.

        Args:
            item: the cases.
            figure: the figure to draw on.
            column: the column whose rate is drawn. Defaults to `None`, which
                uses the dataset's label, or else `_DEFAULT_RATE`.
            minimum: the fewest cases of a court below to draw it. Defaults
                to 1.
            court_name: the column with courtpy's name for each case's court.
                Defaults to "court_name".
            court_num: the column with courtpy's number for each case's
                court. Defaults to "court_num".
            lower_court_name: the column with courtpy's name for the court
                below. Defaults to "lower_court_name".
            lower_court_num: the column with courtpy's number for the court
                below. Defaults to "lower_court_num".
            jurisdiction: the folder of the jurisdiction's table of courts.
                Defaults to "federal".
            **kwargs: not used.

        """
        data = item.data
        column = _rate_column(item, column)
        table = pd.DataFrame({
            'court': courts.court_labels(
                data, court_name = court_name, court_num = court_num,
                jurisdiction = jurisdiction),
            'lower': courts.court_labels(
                data, court_name = lower_court_name,
                court_num = lower_court_num, jurisdiction = jurisdiction),
            'value': _numbers(data[column])}).dropna()
        shares = _is_share(table['value'])
        rates = table.groupby(['court', 'lower'], observed = True)[
            'value'].agg(['mean', 'size'])
        rates = rates[rates['size'] >= minimum]
        axes = figure.subplots()
        places = np.arange(len(rates))
        reviewing = rates.index.get_level_values('court')
        for number, court in enumerate(dict.fromkeys(reviewing)):
            rows = reviewing == court
            axes.barh(
                places[rows], rates['mean'].to_numpy()[rows],
                color = f'C{number % 10}', label = str(court))
        lowers = rates.index.get_level_values('lower')
        axes.set_yticks(
            places,
            [f'{lower} ({int(n):,})'
             for lower, n in zip(lowers, rates['size'], strict = True)],
            fontsize = 'x-small')
        axes.invert_yaxis()
        axes.set_xlabel(_rate_name(column, shares))
        _as_percent(axes.xaxis, shares)
        figure.legend(
            title = 'Reviewing court', loc = 'outside lower center',
            ncols = 3, fontsize = 'small')


@dataclasses.dataclass
class TrendsByAdministration(amos.plots.Plot):
    """Plots the yearly rate of a column in each court, with presidents.

    Each court in the data has a panel with the yearly rate, and the
    background of every panel is shaded by the party of the president in
    office (blue for a Democrat and red for a Republican; see
    `courtpy.politics.executives`).

    """

    size: ClassVar[tuple[float, float]] = (9.6, 7.2)
    shared_axes: ClassVar[str] = 'xy'
    starts_at_zero: ClassVar[str] = 'y'

    """ Required Methods """

    def draw(
        self,
        item: amos.Dataset,
        figure: Any,
        *,
        column: str | None = None,
        year: str = 'year',
        court_name: str = 'court_name',
        court_num: str = 'court_num',
        jurisdiction: str = 'federal',
        columns: int = 4,
        **kwargs: Any) -> None:
        """Draws the yearly rate of `column` in each court.

        Args:
            item: the cases.
            figure: the figure to draw on.
            column: the column whose rate is drawn. Defaults to `None`, which
                uses the dataset's label, or else `_DEFAULT_RATE`.
            year: the column with each case's year. Defaults to "year".
            court_name: the column with courtpy's name for each case's court.
                Defaults to "court_name".
            court_num: the column with courtpy's number for each case's
                court. Defaults to "court_num".
            jurisdiction: the folder of the jurisdiction's table of courts.
                Defaults to "federal".
            columns: the most panels in a row. Defaults to 4.
            **kwargs: not used.

        """
        data = item.data
        column = _rate_column(item, column)
        rates = _yearly(
            data, _numbers(data[column]), year = year,
            court_name = court_name, court_num = court_num,
            jurisdiction = jurisdiction, how = 'mean')
        shares = _is_share(_numbers(data[column]))
        years = rates.columns.to_numpy(dtype = float)
        terms = _terms(years.min(), years.max() + 1)
        panels = _court_panels(figure, rates.index, columns)
        patch = amos.utilities.import_tool('matplotlib.patches').Patch
        for court, axes in panels.items():
            for start, end, party in terms:
                axes.axvspan(
                    start, end, color = _PARTY_COLORS[party], alpha = 0.12,
                    linewidth = 0)
            axes.plot(
                years, rates.loc[court].to_numpy(), color = '0.15',
                marker = '.')
            _as_percent(axes.yaxis, shares)
        figure.legend(
            handles = [
                patch(color = _PARTY_COLORS[-1], alpha = 0.3,
                      label = 'Democratic president'),
                patch(color = _PARTY_COLORS[1], alpha = 0.3,
                      label = 'Republican president')],
            loc = 'outside upper center', ncols = 2)
        figure.supxlabel('Year')
        figure.supylabel(_rate_name(column, shares))


@dataclasses.dataclass
class IdbConfusionMatrices(amos.plots.Plot):
    """Plots how the data agrees with the Integrated Database, by variable.

    Each variable of `compare_with_idb`'s first table is a panel with a
    confusion matrix: the data's value (true or false) in the rows and the
    database's in the columns, each cell shaded by its share of the dockets
    compared and labeled with its count and share. The panel's title has
    Cohen's kappa.

    """

    size: ClassVar[tuple[float, float]] = (8.0, 6.0)
    starts_at_zero: ClassVar[str] = ''

    """ Required Methods """

    def draw(
        self,
        item: amos.Dataset,
        figure: Any,
        *,
        source: str = 'compare_with_idb',
        columns: int = 3,
        **kwargs: Any) -> None:
        """Draws a confusion matrix for each variable.

        Args:
            item: the dataset, with the table of `compare_with_idb`.
            figure: the figure to draw on.
            source: the name of the table in the dataset's `tables`. Defaults
                to "compare_with_idb".
            columns: the most panels in a row. Defaults to 3.
            **kwargs: not used.

        """
        table = _table(item, source)
        panels = _court_panels(figure, table.index, columns, share_y = False)
        labels = ['True', 'False']
        for name, axes in panels.items():
            row = table.loc[name]
            counts = np.array([
                [row['both_true'], row['data_only']],
                [row['idb_only'], row['both_false']]], dtype = float)
            total = counts.sum()
            shares = counts / total if total else counts
            axes.imshow(shares, cmap = 'Blues', vmin = 0, vmax = 1)
            for (down, across), count in np.ndenumerate(counts):
                share = shares[down, across]
                axes.text(
                    across, down, f'{count:,.0f}\n{share:.0%}',
                    ha = 'center', va = 'center', fontsize = 'small',
                    color = 'white' if share > 0.6 else 'black')
            axes.set_xticks([0, 1], labels)
            axes.set_yticks([0, 1], labels)
            axes.set_xlabel('IDB', fontsize = 'small')
            axes.set_ylabel('Data', fontsize = 'small')
            axes.minorticks_off()
            kappa = row['kappa']
            title = _words(str(name))
            if pd.notna(kappa):
                title = f'{title} (κ = {kappa:.2f})'
            axes.set_title(title, fontsize = 'small')


@dataclasses.dataclass
class IdbMissingDifferences(amos.plots.Plot):
    """Plots how the appeals that the data lacks differ, by group.

    `compare_with_idb`'s second table is drawn as a grid of the groups
    (circuits or districts, with "All" first) and the variables. Each cell
    is the share of the appeals that the data has minus the share of those
    that it lacks, in percentage points, shaded red where the data has more
    and blue where it has less, with a star if the p value of the difference
    is below "alpha". Each group's label says what share of its appeals the
    data has.

    """

    size: ClassVar[tuple[float, float]] = (9.0, 7.0)
    starts_at_zero: ClassVar[str] = ''

    """ Required Methods """

    def draw(
        self,
        item: amos.Dataset,
        figure: Any,
        *,
        source: str = 'compare_with_idb_missing',
        alpha: float = 0.05,
        **kwargs: Any) -> None:
        """Draws the differences of each variable in each group.

        Args:
            item: the dataset, with the second table of `compare_with_idb`.
            figure: the figure to draw on.
            source: the name of the table in the dataset's `tables`. Defaults
                to "compare_with_idb_missing".
            alpha: the p value below which a difference is starred. Defaults
                to 0.05.
            **kwargs: not used.

        """
        table = _table(item, source)
        groups = list(dict.fromkeys(table['group']))
        names = list(dict.fromkeys(table['variable']))
        differences = table.pivot_table(
            index = 'group', columns = 'variable', values = 'difference',
            aggfunc = 'first', dropna = False).reindex(
                index = groups, columns = names)
        p_values = table.pivot_table(
            index = 'group', columns = 'variable', values = 'p_value',
            aggfunc = 'first', dropna = False).reindex(
                index = groups, columns = names)
        coverage = table.drop_duplicates('group').set_index('group')[
            'coverage'].reindex(groups)
        points = differences.to_numpy(dtype = float) * 100
        significance = p_values.to_numpy(dtype = float)
        largest = np.nanmax(np.abs(points)) if np.isfinite(points).any() else 1
        axes = figure.subplots()
        image = axes.imshow(
            points, cmap = 'RdBu_r', vmin = -largest, vmax = largest,
            aspect = 'auto')
        for (down, across), value in np.ndenumerate(points):
            if np.isnan(value):
                continue
            starred = significance[down, across] < float(alpha)
            axes.text(
                across, down, f'{value:+.0f}' + ('*' if starred else ''),
                ha = 'center', va = 'center', fontsize = 'small',
                color = 'white' if abs(value) > 0.6 * largest else 'black')
        axes.set_xticks(
            range(len(names)), [_words(str(n)) for n in names],
            rotation = 45, ha = 'right')
        axes.set_yticks(range(len(groups)), [
            f'{group} ({share:.0%} in data)' if pd.notna(share)
            else str(group)
            for group, share in coverage.items()])
        axes.minorticks_off()
        colorbar = figure.colorbar(image, ax = axes)
        colorbar.set_label(
            'Share in data minus share missing (points)', fontsize = 'small')
        axes.set_title(
            f'* p < {float(alpha):g}', fontsize = 'small', loc = 'right')


@dataclasses.dataclass
class JudgeNetwork(amos.plots.Plot):
    """Plots the judges as a network of who sat with, or dissented from, whom.

    Each judge is a node, colored by the party of the president who
    appointed the judge (gray if it is not known), and two judges are joined
    by a line whose width is how many cases they decided together. With
    "dissents", two judges are joined only by the cases in which one of them
    dissented and the other did not, so the lines show who dissented from
    whom.

    """

    size: ClassVar[tuple[float, float]] = (8.0, 8.0)
    starts_at_zero: ClassVar[str] = ''

    """ Required Methods """

    def draw(
        self,
        item: amos.Dataset,
        figure: Any,
        *,
        dissents: bool = False,
        minimum: int = 1,
        labels: bool = True,
        judge: str = 'judge',
        case: str = 'case_id',
        party: str = 'judge_party',
        dissented: str = 'judge_dissented',
        seed: int = 0,
        **kwargs: Any) -> None:
        """Draws the network of the judges.

        Args:
            item: the votes (see `cases_to_votes`), a row for each judge on
                each case.
            figure: the figure to draw on.
            dissents: whether to join judges by the dissents of one from the
                other, instead of by the cases they decided together.
                Defaults to `False`.
            minimum: the fewest cases that join two judges to draw the line
                between them. Defaults to 1.
            labels: whether to write each judge's name. Defaults to `True`.
            judge: the column with each judge's name. Defaults to "judge".
            case: the column with each vote's case. Defaults to "case_id".
            party: the column with the party of the president who appointed
                the judge (-1 or 1). Defaults to "judge_party".
            dissented: the column of flags of whether the judge dissented,
                for `dissents`. Defaults to "judge_dissented".
            seed: the seed of the layout, so that the same data is drawn the
                same way. Defaults to 0.
            **kwargs: not used.

        Raises:
            KeyError: if the votes lack a column that is needed.

        """
        networkx = amos.utilities.import_tool('networkx')
        data = item.data
        needed = [judge, case, *([dissented] if dissents else [])]
        cases.require_columns(
            data, needed, 'judge_network (make votes with cases_to_votes)')
        pairs = _pairs(data, judge, case, dissented if dissents else None)
        pairs = pairs[pairs['cases'] >= minimum]
        graph = networkx.Graph()
        graph.add_nodes_from(data[judge].dropna().astype(str).unique())
        graph.add_weighted_edges_from(
            pairs[['first', 'second', 'cases']].itertuples(index = False))
        parties = (
            pd.to_numeric(data[party], errors = 'coerce').groupby(
                data[judge].astype(str)).first()
            if party in data.columns else pd.Series(dtype = float))
        colors = [
            _PARTY_COLORS.get(int(parties[n]), '0.6')
            if n in parties.index and not pd.isna(parties[n]) else '0.6'
            for n in graph.nodes]
        weights = np.array(
            [graph.edges[e]['weight'] for e in graph.edges], dtype = float)
        widths = 0.5 + 3.5 * weights / weights.max() if len(weights) else []
        axes = figure.subplots()
        layout = networkx.spring_layout(graph, seed = seed, weight = 'weight')
        networkx.draw_networkx_edges(
            graph, layout, ax = axes, width = widths, edge_color = '0.6',
            alpha = 0.7)
        networkx.draw_networkx_nodes(
            graph, layout, ax = axes, node_color = colors, node_size = 120)
        if labels:
            networkx.draw_networkx_labels(
                graph, layout, ax = axes, font_size = 6)
        axes.set_axis_off()


@dataclasses.dataclass
class OutcomeByAppointingPresident(amos.plots.Plot):
    """Plots the rate of a column by the president who appointed the judges.

    With "unit" set to "votes" (the default for `Votes`), each bar is the
    rate of the votes of the judges whom a president appointed
    ("judge_president"). With "panels" (the default for `Cases`), each bar
    is the rate of the cases whose panel's majority a president appointed
    (from "judge_president1", "judge_president2", and so on), and panels
    with no such majority are a bar of their own. The bars are in the order
    of the presidents' terms and colored by their parties. Add the
    presidents with `add_biographies` and "columns" naming "president" (and
    "party", for the colors).

    """

    starts_at_zero: ClassVar[str] = 'x'

    """ Required Methods """

    def draw(
        self,
        item: amos.Dataset,
        figure: Any,
        *,
        column: str | None = None,
        unit: str | None = None,
        interval: float = 0.0,
        resamples: int = 1000,
        seed: int = 0,
        minimum: int = 1,
        **kwargs: Any) -> None:
        """Draws the rate of `column` for each appointing president.

        Args:
            item: the cases or the votes.
            figure: the figure to draw on.
            column: the column whose rate is drawn. Defaults to `None`, which
                uses the dataset's label, or else `_DEFAULT_RATE`.
            unit: "panels" or "votes". Defaults to `None`, for "votes" if
                `item` is a table of votes and otherwise "panels".
            interval: the confidence of a bootstrapped interval to draw
                around each rate (such as 0.95), or 0 for none. Defaults to
                0.
            resamples: how many times to resample for the interval.
                Defaults to 1000.
            seed: the seed of the resampling. Defaults to 0.
            minimum: the fewest rows that a president needs to be drawn.
                Defaults to 1.
            **kwargs: not used.

        Raises:
            KeyError: if the data lacks the presidents or `column`.

        """
        data = item.data
        column = _rate_column(item, column)
        chosen = _unit(item, unit)
        presidents, parties = _appointing_presidents(data, chosen)
        table = pd.DataFrame({
            'group': presidents, 'value': _numbers(data[column])}).dropna()
        rates = _group_rates(table, interval, resamples, seed)
        rates = rates[rates['size'] >= minimum]
        rates = rates.reindex(_president_order(rates.index))
        colors = [
            _PARTY_COLORS.get(parties.get(name, 0), '0.6')
            for name in rates.index]
        axes = figure.subplots()
        _bars(axes, rates, colors, _is_share(table['value']))
        axes.set_xlabel(_rate_name(column, _is_share(table['value'])))
        axes.set_ylabel(
            'Appointing president of the judge' if chosen == 'votes'
            else "Appointing president of the panel's majority")


@dataclasses.dataclass
class OutcomeByAppointingParty(amos.plots.Plot):
    """Plots the rate of a column by the party of the appointing presidents.

    With "unit" set to "votes" (the default for `Votes`), the bars are the
    rates of the votes of judges appointed by Democratic and by Republican
    presidents ("judge_party"). With "panels" (the default for `Cases`),
    they are the rates of the cases whose panel's majority each party
    appointed (see `courtpy.judges.majority_party`). With "by", the rows are
    split by another column, with bars side by side.

    """

    starts_at_zero: ClassVar[str] = 'y'

    """ Required Methods """

    def draw(
        self,
        item: amos.Dataset,
        figure: Any,
        *,
        column: str | None = None,
        unit: str | None = None,
        by: str | None = None,
        interval: float = 0.0,
        resamples: int = 1000,
        seed: int = 0,
        **kwargs: Any) -> None:
        """Draws the rate of `column` for each party.

        Args:
            item: the cases or the votes.
            figure: the figure to draw on.
            column: the column whose rate is drawn. Defaults to `None`, which
                uses the dataset's label, or else `_DEFAULT_RATE`.
            unit: "panels" or "votes". Defaults to `None`, for "votes" if
                `item` is a table of votes and otherwise "panels".
            by: a column to split the rows by. Defaults to `None`.
            interval: the confidence of a bootstrapped interval to draw
                around each rate, or 0 for none. Defaults to 0.
            resamples: how many times to resample for the interval.
                Defaults to 1000.
            seed: the seed of the resampling. Defaults to 0.
            **kwargs: not used.

        Raises:
            KeyError: if the data lacks the parties or `column`.

        """
        data = item.data
        column = _rate_column(item, column)
        chosen = _unit(item, unit)
        table = pd.DataFrame({
            'party': _party_of_unit(data, chosen),
            'value': _numbers(data[column]),
            'group': _groups(data, by)}).dropna()
        names = {-1: 'Democratic', 1: 'Republican'}
        table['party'] = table['party'].map(names)
        _grouped_bars(
            figure, table, 'party', list(names.values()),
            interval = interval, resamples = resamples, seed = seed,
            bar_colors = [_PARTY_COLORS[-1], _PARTY_COLORS[1]],
            legend = _words(by) if by else None)
        axes = figure.axes[0]
        axes.set_xlabel(
            'Party of the appointing president' + (
                '' if chosen == 'votes' else " of the panel's majority"))
        axes.set_ylabel(_rate_name(column, _is_share(table['value'])))


@dataclasses.dataclass
class OutcomeByJcs(amos.plots.Plot):
    """Plots the rate of a column by the judges' Judicial Common Space scores.

    The rows are put in bins of equal size by the score (higher is more
    conservative), and each point is the rate of a bin at the mean score of
    its rows, with a line fitted to the rows themselves. With "unit" set to
    "votes" (the default for `Votes`), the score is each judge's
    ("judge_jcs"); with "panels" (the default for `Cases`), it is the median
    of the scores of the panel's judges ("judge_jcs1" and so on, from
    `add_judge_jcs`, or else "panel_jcs" from `code_panels`).

    """

    """ Required Methods """

    def draw(
        self,
        item: amos.Dataset,
        figure: Any,
        *,
        column: str | None = None,
        unit: str | None = None,
        bins: int = 10,
        interval: float = 0.0,
        resamples: int = 1000,
        seed: int = 0,
        **kwargs: Any) -> None:
        """Draws the rate of `column` by the judges' scores.

        Args:
            item: the cases or the votes.
            figure: the figure to draw on.
            column: the column whose rate is drawn. Defaults to `None`, which
                uses the dataset's label, or else `_DEFAULT_RATE`.
            unit: "panels" or "votes". Defaults to `None`, for "votes" if
                `item` is a table of votes and otherwise "panels".
            bins: how many bins of the scores. Defaults to 10.
            interval: the confidence of a bootstrapped interval to draw
                around each bin's rate, or 0 for none. Defaults to 0.
            resamples: how many times to resample for the interval.
                Defaults to 1000.
            seed: the seed of the resampling. Defaults to 0.
            **kwargs: not used.

        Raises:
            KeyError: if the data lacks the scores or `column`.

        """
        data = item.data
        column = _rate_column(item, column)
        chosen = _unit(item, unit)
        scores = _score_of_unit(data, 'jcs', chosen)
        _binned_scatter(
            figure, scores, _numbers(data[column]), bins = bins,
            interval = interval, resamples = resamples, seed = seed,
            label = (
                'Judicial Common Space score of the judge' if chosen == 'votes'
                else 'Median Judicial Common Space score of the panel'),
            rate = column)


@dataclasses.dataclass
class OutcomeByBehavioralScore(amos.plots.Plot):
    """Plots the rate of a column by a behavioral score of the judges.

    A behavioral score is measured from a judge's own decisions in other
    cases, such as the share of a judge's votes to reverse in a training
    set (see `add_judge_scores`). "score" names it: a column of the data,
    or the name of a score that `add_judge_scores` added (so "reversal" is
    "judge_score_reversal" for votes, or the median of
    "judge_score_reversal1" and so on for panels). The rows are put in bins
    of equal size by the score, as `outcome_by_jcs` draws them.

    """

    """ Required Methods """

    def draw(
        self,
        item: amos.Dataset,
        figure: Any,
        *,
        score: str | None = None,
        column: str | None = None,
        unit: str | None = None,
        bins: int = 10,
        interval: float = 0.0,
        resamples: int = 1000,
        seed: int = 0,
        **kwargs: Any) -> None:
        """Draws the rate of `column` by a behavioral score.

        Args:
            item: the cases or the votes.
            figure: the figure to draw on.
            score: the score: a column of the data, or the name of a score
                that `add_judge_scores` added.
            column: the column whose rate is drawn. Defaults to `None`, which
                uses the dataset's label, or else `_DEFAULT_RATE`.
            unit: "panels" or "votes". Defaults to `None`, for "votes" if
                `item` is a table of votes and otherwise "panels".
            bins: how many bins of the scores. Defaults to 10.
            interval: the confidence of a bootstrapped interval to draw
                around each bin's rate, or 0 for none. Defaults to 0.
            resamples: how many times to resample for the interval.
                Defaults to 1000.
            seed: the seed of the resampling. Defaults to 0.
            **kwargs: not used.

        Raises:
            KeyError: if no score is named, or the data lacks it or
                `column`.

        """
        if not score:
            message = (
                'outcome_by_behavioral_score needs "score": a column of the '
                'data or the name of a score from add_judge_scores')
            raise KeyError(message)
        data = item.data
        column = _rate_column(item, column)
        chosen = _unit(item, unit)
        if score in data.columns:
            values = pd.to_numeric(data[score], errors = 'coerce')
        else:
            values = _score_of_unit(data, f'score_{score}', chosen)
        _binned_scatter(
            figure, values, _numbers(data[column]), bins = bins,
            interval = interval, resamples = resamples, seed = seed,
            label = _words(score) + (
                '' if chosen == 'votes' or score in data.columns
                else ' (median of the panel)'),
            rate = column)


@dataclasses.dataclass
class OutcomeByPanelIdeology(amos.plots.Plot):
    """Plots the rate of a column by the ideology of the panel.

    With "measure" set to "party" (the default), each bar is the rate of
    the cases (or, with "unit" set to "votes", the votes) whose panel had a
    number of judges appointed by Republican presidents, from none to all
    (see `courtpy.judges.republican_appointees`). With "jcs", the rows are
    put in bins by the median Judicial Common Space score of the panel's
    judges, as `outcome_by_jcs` draws them. A table of votes needs the
    panel's columns ("judge_party1" and so on, or "panel_party" and
    "panel_found", or "panel_jcs").

    """

    starts_at_zero: ClassVar[str] = 'y'

    """ Required Methods """

    def draw(
        self,
        item: amos.Dataset,
        figure: Any,
        *,
        column: str | None = None,
        measure: str = 'party',
        unit: str | None = None,
        size: int = 3,
        bins: int = 10,
        interval: float = 0.0,
        resamples: int = 1000,
        seed: int = 0,
        **kwargs: Any) -> None:
        """Draws the rate of `column` by the panel's ideology.

        Args:
            item: the cases or the votes.
            figure: the figure to draw on.
            column: the column whose rate is drawn. Defaults to `None`, which
                uses the dataset's label, or else `_DEFAULT_RATE`.
            measure: "party" or "jcs". Defaults to "party".
            unit: "panels" or "votes", which says only what is counted.
                Defaults to `None`, for "votes" if `item` is a table of
                votes and otherwise "panels".
            size: for "party", the number of judges on the panels to draw.
                Defaults to 3.
            bins: for "jcs", how many bins of the scores. Defaults to 10.
            interval: the confidence of a bootstrapped interval to draw
                around each rate, or 0 for none. Defaults to 0.
            resamples: how many times to resample for the interval.
                Defaults to 1000.
            seed: the seed of the resampling. Defaults to 0.
            **kwargs: not used.

        Raises:
            KeyError: if the data lacks the panel's ideology or `column`.
            ValueError: if `measure` is not "party" or "jcs".

        """
        data = item.data
        column = _rate_column(item, column)
        chosen = _unit(item, unit)
        measure = str(measure).strip().lower()
        if measure == 'jcs':
            _binned_scatter(
                figure, _score_of_unit(data, 'jcs', 'panels'),
                _numbers(data[column]), bins = bins, interval = interval,
                resamples = resamples, seed = seed,
                label = 'Median Judicial Common Space score of the panel',
                rate = column)
            return
        if measure != 'party':
            message = f'measure must be "party" or "jcs", not {measure!r}'
            raise ValueError(message)
        counts = judges.republican_appointees(data, size)
        table = pd.DataFrame({
            'count': counts.astype('float64'),
            'value': _numbers(data[column])}).dropna()
        table['count'] = table['count'].astype(int).astype(str)
        names = [str(n) for n in range(size + 1)]
        _grouped_bars(
            figure, table.assign(group = 'all'), 'count', names,
            interval = interval, resamples = resamples, seed = seed)
        axes = figure.axes[0]
        axes.set_xlabel(
            f'Judges appointed by Republican presidents (of {size})'
            + (', counting votes' if chosen == 'votes' else ''))
        axes.set_ylabel(_rate_name(column, _is_share(table['value'])))


@dataclasses.dataclass
class OutcomeByHighCourt(amos.plots.Plot):
    """Plots the yearly rate of a column and the ideology of the high court.

    The rate of the column in each year is a line on the left axis, and the
    mean ideology of the Supreme Court over the year's cases is a line on
    the right axis ("high_court_ideology", from `add_high_court_ideology`).
    If the data lacks it, it is added to a copy of the data first, with
    "measure" ("martin_quinn", "jcs", or "party"), "statistic" ("median" or
    "mean"), and "source" passed to `add_high_court_ideology`.

    """

    size: ClassVar[tuple[float, float]] = (8.0, 4.8)

    """ Required Methods """

    def draw(
        self,
        item: amos.Dataset,
        figure: Any,
        *,
        column: str | None = None,
        year: str = 'year',
        date: str = 'date_filed',
        measure: str = 'martin_quinn',
        statistic: str = 'median',
        source: Any = None,
        **kwargs: Any) -> None:
        """Draws the yearly rate of `column` and the high court's ideology.

        Args:
            item: the cases or the votes.
            figure: the figure to draw on.
            column: the column whose rate is drawn. Defaults to `None`, which
                uses the dataset's label, or else `_DEFAULT_RATE`.
            year: the column with each row's year. Defaults to "year".
            date: the column with each row's date, used if the ideology is
                added. Defaults to "date_filed".
            measure: the measure of the justices' ideology, if it is added.
                Defaults to "martin_quinn".
            statistic: "median" or "mean", if it is added. Defaults to
                "median".
            source: the source of the ideology, if it is added (see
                `add_high_court_ideology`). Defaults to `None`.
            **kwargs: not used.

        Raises:
            KeyError: if the data lacks `year` or `column`.

        """
        data = item.data
        column = _rate_column(item, column)
        if 'high_court_ideology' not in data.columns:
            added = politics.AddHighCourtIdeology().apply(
                amos.Dataset(data.copy()), source = source, date = date,
                measure = measure, statistic = statistic)
            ideology = added.data['high_court_ideology']
        else:
            ideology = data['high_court_ideology']
        cases.require_columns(data, [year], 'a plot over time')
        axes = figure.subplots()
        _over_time(
            axes, pd.to_numeric(data[year], errors = 'coerce'),
            _numbers(data[column]), pd.to_numeric(ideology, errors = 'coerce'),
            rate = column,
            ideology_label = (
                f'Supreme Court ({_words(statistic)} {_words(measure)})'))


@dataclasses.dataclass
class OutcomeByAppellate(amos.plots.Plot):
    """Plots the yearly rate of a column and the ideology of each circuit.

    Each circuit in the data has a panel with the yearly rate of the column
    (left axis) and the mean ideology of the circuit's judges over the
    year's cases (right axis). The ideology is the "statistic" ("median" or
    "mean") of the "measure" ("party" or "jcs") of the judges of the
    circuit's court of appeals on each case's date, with or without its
    senior judges ("senior"; see `courtpy.judges.court_ideology`). It is
    computed from a roster ("source", or the one that
    `courtpy.judges.find_roster` finds or makes), unless "senior" is not set
    and the data already has the column that `add_appellate_ideology`
    makes for them (such as "appellate_median_party").

    """

    size: ClassVar[tuple[float, float]] = (10.0, 7.2)

    """ Required Methods """

    def draw(
        self,
        item: amos.Dataset,
        figure: Any,
        *,
        column: str | None = None,
        measure: str = 'party',
        statistic: str = 'median',
        senior: bool | str | None = None,
        source: Any = None,
        year: str = 'year',
        date: str = 'date_filed',
        court_name: str = 'court_name',
        court_num: str = 'court_num',
        court: str = 'court',
        jurisdiction: str = 'federal',
        columns: int = 4,
        **kwargs: Any) -> None:
        """Draws the yearly rate of `column` and each circuit's ideology.

        Args:
            item: the cases or the votes.
            figure: the figure to draw on.
            column: the column whose rate is drawn. Defaults to `None`, which
                uses the dataset's label, or else `_DEFAULT_RATE`.
            measure: "party" or "jcs". Defaults to "party".
            statistic: "median" or "mean". Defaults to "median".
            senior: whether to count senior judges. Defaults to `None`, which
                uses the data's column if it has one, and otherwise does
                not count them.
            source: the roster. Defaults to `None`, for the roster that
                `courtpy.judges.find_roster` finds or makes.
            year: the column with each row's year. Defaults to "year".
            date: the column with each row's date. Defaults to "date_filed".
            court_name: the column with courtpy's name for each row's court.
                Defaults to "court_name".
            court_num: the column with courtpy's number for each row's
                court. Defaults to "court_num".
            court: the column with CourtListener's id for each row's court.
                Defaults to "court".
            jurisdiction: the folder of the jurisdiction's table of courts.
                Defaults to "federal".
            columns: the most panels in a row. Defaults to 4.
            **kwargs: not used.

        Raises:
            KeyError: if the data lacks a column that is needed.

        """
        data = item.data
        column = _rate_column(item, column)
        name = f'appellate_{statistic}_{measure}'
        if senior is None and name in data.columns:
            ideology = pd.to_numeric(data[name], errors = 'coerce')
        else:
            cases.require_columns(data, [date], 'outcome_by_appellate')
            circuit = courts.circuits(
                data, court_num = court_num, court = court)
            summary = judges.court_ideology(
                data[date], circuit, judges.find_roster(source),
                measures = measure, statistics = statistic,
                senior = utilities.to_bool(senior or False))
            ideology = pd.Series(
                summary[f'{statistic}_{measure}'].to_numpy(),
                index = data.index)
        rates = _yearly(
            data, _numbers(data[column]), year = year,
            court_name = court_name, court_num = court_num,
            jurisdiction = jurisdiction, how = 'mean')
        scores = _yearly(
            data, ideology, year = year, court_name = court_name,
            court_num = court_num, jurisdiction = jurisdiction, how = 'mean')
        panels = _court_panels(figure, rates.index, columns, share_y = False)
        years = rates.columns.to_numpy(dtype = float)
        shares = _is_share(_numbers(data[column]))
        for label, axes in panels.items():
            axes.plot(
                years, rates.loc[label].to_numpy(), color = '0.15',
                marker = '.')
            _as_percent(axes.yaxis, shares)
            right = axes.twinx()
            right.plot(
                years, scores.reindex(index = rates.index).loc[label]
                .reindex(rates.columns).to_numpy(),
                color = _PARTY_COLORS[1], linestyle = '--')
        figure.supxlabel('Year')
        figure.supylabel(_rate_name(column, shares))
        figure.legend(
            handles = [
                _line_handle('0.15', '-', _rate_name(column, shares)),
                _line_handle(
                    _PARTY_COLORS[1], '--',
                    f'Circuit ({_words(statistic)} {_words(measure)}'
                    + (', with senior judges)' if senior else ')'))],
            loc = 'outside upper center', ncols = 2)


@dataclasses.dataclass
class OutcomeByDistrictJudge(amos.plots.Plot):
    """Plots the rate of a column by the parties of the district judge and panel.

    The bars are grouped by the party of the president who appointed the
    district judge whose decision is reviewed ("trial_judge_party", from
    `add_trial_court`), and each group has a bar for the party of the
    panel's majority (or, with "unit" set to "votes", of the judge). So a
    panel that reverses judges of the other party more often than judges of
    its own shows as a gap between the bars of each group.

    """

    starts_at_zero: ClassVar[str] = 'y'

    """ Required Methods """

    def draw(
        self,
        item: amos.Dataset,
        figure: Any,
        *,
        column: str | None = None,
        unit: str | None = None,
        interval: float = 0.0,
        resamples: int = 1000,
        seed: int = 0,
        **kwargs: Any) -> None:
        """Draws the rate of `column` by the district judge's and panel's party.

        Args:
            item: the cases or the votes.
            figure: the figure to draw on.
            column: the column whose rate is drawn. Defaults to `None`, which
                uses the dataset's label, or else `_DEFAULT_RATE`.
            unit: "panels" or "votes". Defaults to `None`, for "votes" if
                `item` is a table of votes and otherwise "panels".
            interval: the confidence of a bootstrapped interval to draw
                around each rate, or 0 for none. Defaults to 0.
            resamples: how many times to resample for the interval.
                Defaults to 1000.
            seed: the seed of the resampling. Defaults to 0.
            **kwargs: not used.

        Raises:
            KeyError: if the data lacks "trial_judge_party", the panel's
                parties, or `column`.

        """
        data = item.data
        column = _rate_column(item, column)
        cases.require_columns(
            data, ['trial_judge_party'], 'outcome_by_district_judge',
            hint = 'Add it with add_trial_court')
        chosen = _unit(item, unit)
        names = {-1: 'Democratic', 1: 'Republican'}
        table = pd.DataFrame({
            'trial': pd.to_numeric(
                data['trial_judge_party'], errors = 'coerce').map(names),
            'group': _party_of_unit(data, chosen).map(names),
            'value': _numbers(data[column])}).dropna()
        who = 'judge' if chosen == 'votes' else "panel's majority"
        table['group'] = table['group'].map(
            lambda party: f"{party} {who}")
        _grouped_bars(
            figure, table, 'trial', list(names.values()),
            interval = interval, resamples = resamples, seed = seed,
            group_colors = {
                f'{party} {who}': _PARTY_COLORS[number]
                for number, party in names.items()},
            legend = 'Panel' if chosen == 'panels' else 'Judge')
        axes = figure.axes[0]
        axes.set_xlabel("Party of the district judge's appointing president")
        axes.set_ylabel(_rate_name(column, _is_share(table['value'])))


""" Private Functions """


def _amount(value: float, shares: bool) -> str:
    """Returns a rate as text for a label.

    Args:
        value: the rate.
        shares: whether the rate is a share (of cases with a flag).

    Returns:
        The rate as a percent (such as "17%") if it is a share, and otherwise
            to two decimal places.

    """
    return f'{value:.0%}' if shares else f'{value:.2f}'


def _as_percent(axis: Any, shares: bool) -> None:
    """Writes the ticks of an axis of shares as percents.

    Args:
        axis: the axis (such as `axes.xaxis`).
        shares: whether the axis shows shares; if not, it is unchanged.

    """
    if shares:
        ticker = amos.utilities.import_tool('matplotlib.ticker')
        axis.set_major_formatter(ticker.PercentFormatter(1.0, decimals = 0))


def _court_panels(
    figure: Any,
    names: Sequence[Any] | pd.Index,
    columns: int,
    *,
    share_y: bool = True) -> dict[Any, Any]:
    """Makes a panel for each court on a figure.

    Args:
        figure: the figure to draw on.
        names: the courts' labels, in order.
        columns: the most panels in a row.
        share_y: whether the panels share the range of the y axis. Defaults
            to `True`.

    Returns:
        The axes of each court's panel, by its label, each titled with it.
            Panels left over in the last row are hidden.

    """
    names = list(names)
    across = max(1, min(columns, len(names)))
    down = max(1, math.ceil(len(names) / across))
    grid = figure.subplots(
        down, across, sharex = True, sharey = share_y, squeeze = False)
    panels: dict[Any, Any] = {}
    for name, axes in itertools.zip_longest(names, grid.flat):
        if name is None:
            axes.set_visible(False)
            continue
        axes.set_title(str(name), fontsize = 'small')
        panels[name] = axes
    return panels


def _groups(data: pd.DataFrame, by: str | None) -> pd.Series:
    """Returns the group of each case for a plot split by a column.

    Args:
        data: the cases.
        by: the column to split them by, or `None`.

    Raises:
        KeyError: if `by` is not a column of the cases.

    Returns:
        The group of each case as text: "all cases" without `by`, the
            column's name and "other" for a column of flags, and the
            column's values otherwise.

    """
    if by is None:
        return pd.Series('all cases', index = data.index)
    cases.require_columns(data, [by], 'the column to split by')
    values = data[by]
    if pd.api.types.is_bool_dtype(values.dtype) or values.dropna().isin(
            [True, False]).all():
        flags = cases.column_as_flags(data, by)
        return flags.map({True: _words(by), False: 'other'})
    return values.astype('string')


def _numbers(values: pd.Series) -> pd.Series:
    """Returns a column as numbers, so that its mean is its rate.

    Args:
        values: a column of flags or numbers, which may be missing.

    Returns:
        The values as decimals (1 for true and 0 for false), with missing
            values kept missing.

    """
    if values.dtype == object:
        values = values.map(
            lambda v: float(v) if isinstance(v, bool | int | float) else v)
    if pd.api.types.is_bool_dtype(values.dtype):
        return values.astype('Float64').astype(float)
    return pd.to_numeric(values, errors = 'coerce').astype(float)


def _pairs(
    data: pd.DataFrame,
    judge: str,
    case: str,
    dissented: str | None) -> pd.DataFrame:
    """Returns how many cases join each pair of judges.

    Args:
        data: the votes, a row for each judge on each case.
        judge: the column with each judge's name.
        case: the column with each vote's case.
        dissented: the column of flags of whether each judge dissented, to
            count only the cases in which one judge of the pair dissented and
            the other did not, or `None` to count every case the pair
            decided together.

    Returns:
        A table with "first" and "second" (the pair's names, in alphabetical
            order) and "cases".

    """
    votes = pd.DataFrame({
        'case': data[case],
        'judge': data[judge].astype('string'),
        'dissented': (
            cases.column_as_flags(data, dissented) if dissented
            else pd.Series(False, index = data.index))}).dropna(
                subset = ['case', 'judge'])
    joined = votes.merge(votes, on = 'case', suffixes = ('_a', '_b'))
    joined = joined[joined['judge_a'] < joined['judge_b']]
    if dissented:
        joined = joined[joined['dissented_a'] != joined['dissented_b']]
    counted = joined.groupby(['judge_a', 'judge_b']).size()
    return counted.rename('cases').reset_index().rename(
        columns = {'judge_a': 'first', 'judge_b': 'second'})


def _is_share(values: pd.Series) -> bool:
    """Returns whether a column's rate is a share of cases.

    Args:
        values: the column, as numbers.

    Returns:
        Whether every value that is not missing is 0 or 1 (a flag), so that
            its mean is the share of the cases that have it.

    """
    return bool(values.dropna().isin([0, 1]).all())


def _rate_column(item: amos.Dataset, column: str | None) -> str:
    """Returns the column whose rate a plot draws.

    Args:
        item: the cases.
        column: the column named in the plot's parameters, or `None`.

    Raises:
        KeyError: if the column is not in the data.

    Returns:
        `column`, or else the dataset's label, or else `_DEFAULT_RATE`.

    """
    chosen = column or item.label or _DEFAULT_RATE
    cases.require_columns(item.data, [chosen], 'the column of the rate')
    return str(chosen)


def _rate_name(column: str, shares: bool) -> str:
    """Returns the name of the axis of a rate.

    Args:
        column: the column whose rate is drawn.
        shares: whether the rate is a share of cases.

    Returns:
        "Share of cases: ..." for a share, and "Mean: ..." otherwise.

    """
    kind = 'Share of cases' if shares else 'Mean'
    return f'{kind}: {_words(column)}'


def _terms(start: float, stop: float) -> list[tuple[float, float, int]]:
    """Returns the presidents' terms between two years, by party.

    Args:
        start: the first year.
        stop: the year after the last one.

    Returns:
        The start and end of each term (as decimal years, cut to the range)
            and the party of the president (-1 or 1), leaving out a term of
            another party.

    """

    def decimal(day: pd.Timestamp) -> float:
        """Returns a day as a year with a fraction.

        Args:
            day: the day.

        Returns:
            The year, plus the share of it that came before the day.

        """
        return day.year + (day.dayofyear - 1) / 365.25

    terms = politics.executives()
    parties = pd.to_numeric(terms['executive_ideology'], errors = 'coerce')
    found: list[tuple[float, float, int]] = []
    for party, began, ended in zip(
            parties.tolist(), pd.to_datetime(terms['start_date']),
            pd.to_datetime(terms['end_date']), strict = True):
        if pd.isna(party) or int(party) not in _PARTY_COLORS:
            continue
        begins = decimal(began)
        ends = stop if pd.isna(ended) else decimal(ended)
        if ends > start and begins < stop:
            found.append((max(begins, start), min(ends, stop), int(party)))
    return found


def _table(item: amos.Dataset, source: str) -> pd.DataFrame:
    """Returns a table of a dataset's `tables` to draw.

    Args:
        item: the dataset.
        source: the name of the table.

    Raises:
        KeyError: if the dataset has no table named `source`.

    Returns:
        The table.

    """
    if source not in item.tables:
        message = (
            f'there is no table named {source!r} to draw (apply '
            f'"compare_with_idb" first, or name its table as "source")'
        )
        raise KeyError(message)
    return item.tables[source]


def _words(column: str) -> str:
    """Returns the name of a column as words for a figure.

    Args:
        column: the column's name, such as "outcome_reversal".

    Returns:
        The name with spaces for underscores, such as "outcome reversal".

    """
    return str(column).replace('_', ' ')


def _yearly(
    data: pd.DataFrame,
    values: pd.Series,
    *,
    year: str,
    court_name: str,
    court_num: str,
    jurisdiction: str,
    how: Literal['sum', 'mean']) -> pd.DataFrame:
    """Returns a summary of values for each court in each year.

    Args:
        data: the cases.
        values: a value for each case.
        year: the column with each case's year.
        court_name: the column with courtpy's name for each case's court.
        court_num: the column with courtpy's number for each case's court.
        jurisdiction: the folder of the jurisdiction's table of courts.
        how: how to summarize each court's values in a year ("sum" or
            "mean").

    Raises:
        KeyError: if the cases have no `year` column.

    Returns:
        A table with a row for each court (by its label, in order) and a
            column for each year from the first to the last, with 0 for a
            sum (and missing for a mean) where a court has no cases.

    """
    cases.require_columns(data, [year], 'a plot over time')
    table = pd.DataFrame({
        'court': courts.court_labels(
            data, court_name = court_name, court_num = court_num,
            jurisdiction = jurisdiction),
        'year': pd.to_numeric(data[year], errors = 'coerce'),
        'value': values}).dropna(subset = ['court', 'year'])
    table['year'] = table['year'].astype('int64')
    summary = table.pivot_table(
        index = 'court', columns = 'year', values = 'value', aggfunc = how,
        observed = True)
    years = range(int(table['year'].min()), int(table['year'].max()) + 1)
    summary = summary.reindex(columns = years)
    return summary.fillna(0) if how == 'sum' else summary


def _appointing_presidents(
    data: pd.DataFrame,
    unit: str) -> tuple[pd.Series, dict[str, int]]:
    """Returns the appointing president of each row, and their parties.

    Args:
        data: the cases or the votes.
        unit: "votes" (each judge's president, "judge_president") or
            "panels" (the president who appointed the majority of the
            panel's judges, from "judge_president1" and so on, or
            `_NO_MAJORITY`).

    Raises:
        KeyError: if the data lacks the presidents.

    Returns:
        The president of each row (missing where none is known), and the
            party of each president that the data gives (from
            "judge_party" or "judge_party1" and so on).

    """
    hint = 'Add them with add_biographies, naming "president" in "columns"'
    parties: dict[str, int] = {}
    if unit == 'votes':
        cases.require_columns(
            data, ['judge_president'], 'the appointing presidents',
            hint = hint)
        presidents = data['judge_president'].astype('string')
        pairs = [('judge_president', 'judge_party')]
    else:
        seats = _seat_columns(data, 'president')
        if not seats:
            cases.require_columns(
                data, ['judge_president1'], 'the appointing presidents',
                hint = hint)
        named = data[seats].astype('string')
        presidents = named.apply(_majority_name, axis = 1).astype('string')
        pairs = [
            (seat, f'judge_party{seat[len("judge_president"):]}')
            for seat in seats]
    for president, party in pairs:
        if party not in data.columns:
            continue
        known = pd.DataFrame({
            'president': data[president].astype('string'),
            'party': pd.to_numeric(data[party], errors = 'coerce')}).dropna()
        for name, value in zip(
                known['president'], known['party'], strict = True):
            parties.setdefault(str(name), int(value))
    return presidents, parties


def _bars(
    axes: Any,
    rates: pd.DataFrame,
    colors: Sequence[str],
    shares: bool) -> None:
    """Draws rates as horizontal bars, with their counts and intervals.

    Args:
        axes: the axes to draw on.
        rates: a table with a row for each bar (labeled by its name), with
            "mean" and "size", and "low" and "high" for intervals.
        colors: the color of each bar.
        shares: whether the rates are shares of rows.

    """
    places = np.arange(len(rates))
    axes.barh(places, rates['mean'].to_numpy(), color = list(colors))
    if 'low' in rates.columns:
        axes.errorbar(
            rates['mean'].to_numpy(), places, xerr = _errors(rates),
            fmt = 'none', ecolor = '0.2', capsize = 3)
    axes.set_yticks(places, [str(name) for name in rates.index])
    axes.invert_yaxis()
    for place, (rate, count) in zip(
            places, rates[['mean', 'size']].itertuples(index = False),
            strict = True):
        axes.annotate(
            f' {_amount(rate, shares)} (n = {int(count):,})', (rate, place),
            va = 'center', fontsize = 'small')
    top = (rates['high'] if 'high' in rates.columns else rates['mean']).max()
    axes.set_xlim(0, (top if pd.notna(top) else 1) * 1.45 or 1)
    _as_percent(axes.xaxis, shares)


def _binned_scatter(
    figure: Any,
    scores: pd.Series,
    values: pd.Series,
    *,
    bins: int,
    interval: float,
    resamples: int,
    seed: int,
    label: str,
    rate: str) -> None:
    """Draws the rate of a column in bins of a score, with a fitted line.

    Args:
        figure: the figure to draw on.
        scores: the score of each row.
        values: the value of the column of each row, as numbers.
        bins: how many bins of equal size to make.
        interval: the confidence of a bootstrapped interval around each
            bin's rate, or 0 for none.
        resamples: how many times to resample for the interval.
        seed: the seed of the resampling.
        label: the name of the score, for its axis.
        rate: the name of the column, for its axis.

    Raises:
        ValueError: if no row has both a score and a value.

    """
    table = pd.DataFrame({
        'score': pd.to_numeric(scores, errors = 'coerce').to_numpy(),
        'value': values.to_numpy()}).dropna()
    if table.empty:
        message = f'no row has both a score ({label}) and {rate!r}'
        raise ValueError(message)
    table['group'] = pd.qcut(
        table['score'].rank(method = 'first'), q = min(bins, len(table)),
        labels = False)
    rates = _group_rates(table, interval, resamples, seed)
    centers = table.groupby('group')['score'].mean().reindex(rates.index)
    shares = _is_share(table['value'])
    axes = figure.subplots()
    axes.scatter(
        centers.to_numpy(), rates['mean'].to_numpy(),
        s = 20 + 80 * rates['size'] / rates['size'].max(), color = '0.2',
        zorder = 3)
    if 'low' in rates.columns:
        axes.errorbar(
            centers.to_numpy(), rates['mean'].to_numpy(),
            yerr = _errors(rates), fmt = 'none', ecolor = '0.5', capsize = 3)
    if (table['score'] != table['score'].iloc[0]).any():
        slope, intercept = np.polyfit(table['score'], table['value'], 1)
        ends = np.array([table['score'].min(), table['score'].max()])
        axes.plot(
            ends, intercept + slope * ends, color = _PARTY_COLORS[1],
            linestyle = '--', label = f'Fitted line (slope {slope:.3f})')
        axes.legend(loc = 'best', fontsize = 'small')
    axes.set_xlabel(label)
    axes.set_ylabel(_rate_name(rate, shares))
    _as_percent(axes.yaxis, shares)


def _bootstrap(
    values: np.ndarray,
    level: float,
    resamples: int,
    generator: np.random.Generator) -> tuple[float, float]:
    """Returns a bootstrapped interval around the mean of values.

    The values are resampled with replacement, in blocks so that a large
    group does not need all of its resamples in memory at once, and the
    interval is the percentiles of the resampled means.

    Args:
        values: the values.
        level: the confidence of the interval, such as 0.95.
        resamples: how many times to resample.
        generator: the source of random numbers.

    Returns:
        The lower and upper ends of the interval, or missing values for
            fewer than two values.

    """
    if len(values) < 2:
        return float('nan'), float('nan')
    block = max(1, min(resamples, 20_000_000 // len(values)))
    means: list[np.ndarray] = []
    left = resamples
    while left > 0:
        count = min(block, left)
        picks = generator.integers(0, len(values), size = (count, len(values)))
        means.append(values[picks].mean(axis = 1))
        left -= count
    found = np.concatenate(means)
    tail = (1 - level) / 2 * 100
    low, high = np.percentile(found, [tail, 100 - tail])
    return float(low), float(high)


def _errors(rates: pd.DataFrame) -> np.ndarray:
    """Returns the lengths of error bars below and above each rate.

    Args:
        rates: a table with "mean", "low", and "high".

    Returns:
        An array of two rows: the length below and above each rate (0 where
            the interval is missing).

    """
    below = (rates['mean'] - rates['low']).clip(lower = 0).fillna(0)
    above = (rates['high'] - rates['mean']).clip(lower = 0).fillna(0)
    return np.vstack([below.to_numpy(), above.to_numpy()])


def _group_rates(
    table: pd.DataFrame,
    interval: float,
    resamples: int,
    seed: int) -> pd.DataFrame:
    """Returns the rate of each group, with a bootstrapped interval.

    Args:
        table: a table with "group" and "value".
        interval: the confidence of the interval, or 0 for none.
        resamples: how many times to resample for the interval.
        seed: the seed of the resampling.

    Returns:
        A table labeled by each group, with "mean" and "size", and with an
            interval, "low" and "high".

    """
    rates = table.groupby('group', observed = True, sort = True)['value'].agg(
        ['mean', 'size'])
    if interval and interval > 0:
        generator = np.random.default_rng(seed)
        ends = [
            _bootstrap(
                table.loc[table['group'] == name, 'value'].to_numpy(
                    dtype = float), float(interval), int(resamples),
                generator)
            for name in rates.index]
        rates['low'] = [end[0] for end in ends]
        rates['high'] = [end[1] for end in ends]
    return rates


def _grouped_bars(
    figure: Any,
    table: pd.DataFrame,
    column: str,
    names: Sequence[str],
    *,
    interval: float,
    resamples: int,
    seed: int,
    bar_colors: Sequence[str] | None = None,
    group_colors: Mapping[str, str] | None = None,
    legend: str | None = None) -> None:
    """Draws the rate of each category, as bars, side by side by group.

    Args:
        figure: the figure to draw on.
        table: a table with `column` (the category of each row), "group",
            and "value".
        column: the column with the categories, which are the places on the
            x axis.
        names: the categories, in order.
        interval: the confidence of a bootstrapped interval around each
            rate, or 0 for none.
        resamples: how many times to resample for the interval.
        seed: the seed of the resampling.
        bar_colors: the color of each category's bar when there is one
            group. Defaults to `None`, for the default color.
        group_colors: the color of each group's bars. Defaults to `None`,
            for the default colors.
        legend: the title of the legend of the groups, or `None` for no
            legend. Defaults to `None`.

    """
    if 'group' not in table.columns:
        table = table.assign(group = 'all')
    groups = list(dict.fromkeys(table['group'].tolist()))
    axes = figure.subplots()
    width = 0.8 / max(1, len(groups))
    for place, group in enumerate(groups):
        rows = table[table['group'] == group]
        rates = _group_rates(
            rows.assign(group = rows[column]), interval, resamples, seed)
        found = rates.reindex(list(names))
        spots = np.arange(len(names)) + (
            place - (len(groups) - 1) / 2) * width
        color: Any = None
        if group_colors is not None:
            color = group_colors.get(str(group))
        elif bar_colors is not None and len(groups) == 1:
            color = list(bar_colors)
        bars = axes.bar(
            spots, found['mean'].fillna(0).to_numpy(), width, color = color,
            label = str(group) if legend else None)
        if 'low' in found.columns:
            axes.errorbar(
                spots, found['mean'].fillna(0).to_numpy(),
                yerr = _errors(found), fmt = 'none', ecolor = '0.2',
                capsize = 3)
        for bar, count in zip(bars, found['size'].fillna(0), strict = True):
            if count:
                axes.annotate(
                    f'n = {int(count):,}',
                    (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                    ha = 'center', va = 'bottom', fontsize = 'x-small')
    axes.set_xticks(np.arange(len(names)), list(names))
    _as_percent(axes.yaxis, _is_share(table['value']))
    if legend:
        axes.legend(title = legend)


def _line_handle(color: str, style: str, label: str) -> Any:
    """Returns a line for a legend.

    Args:
        color: the line's color.
        style: the line's style, such as "-" or "--".
        label: the line's label.

    Returns:
        A `matplotlib.lines.Line2D` with no data.

    """
    lines = amos.utilities.import_tool('matplotlib.lines')
    return lines.Line2D([], [], color = color, linestyle = style, label = label)


def _majority_name(row: pd.Series) -> Any:
    """Returns the name that most of a row's values are, if any is.

    Args:
        row: the names of a panel's seats, missing for an unknown one.

    Returns:
        The name that more than half of the known names are,
            `_NO_MAJORITY` if none is, or a missing value if no name is
            known.

    """
    known = row.dropna()
    if known.empty:
        return pd.NA
    counts = known.value_counts()
    return counts.index[0] if counts.iloc[0] * 2 > len(known) else _NO_MAJORITY


def _over_time(
    axes: Any,
    years: pd.Series,
    values: pd.Series,
    ideology: pd.Series,
    *,
    rate: str,
    ideology_label: str) -> None:
    """Draws the yearly rate of a column and a yearly ideology on two axes.

    Args:
        axes: the axes to draw on; the ideology gets a twin on the right.
        years: the year of each row.
        values: the value of the column of each row, as numbers.
        ideology: the ideology of each row.
        rate: the name of the column, for its axis.
        ideology_label: the name of the ideology, for its axis.

    Raises:
        ValueError: if no row has a year.

    """
    table = pd.DataFrame({
        'year': years, 'value': values, 'ideology': ideology}).dropna(
            subset = ['year'])
    if table.empty:
        message = 'no row has a year'
        raise ValueError(message)
    yearly = table.groupby(table['year'].astype(int))[
        ['value', 'ideology']].mean()
    shares = _is_share(table['value'].dropna())
    axes.plot(
        yearly.index, yearly['value'], color = '0.15', marker = '.',
        label = _rate_name(rate, shares))
    axes.set_xlabel('Year')
    axes.set_ylabel(_rate_name(rate, shares))
    _as_percent(axes.yaxis, shares)
    right = axes.twinx()
    right.plot(
        yearly.index, yearly['ideology'], color = _PARTY_COLORS[1],
        linestyle = '--', label = ideology_label)
    right.set_ylabel(ideology_label)
    axes.legend(
        handles = [
            _line_handle('0.15', '-', _rate_name(rate, shares)),
            _line_handle(_PARTY_COLORS[1], '--', ideology_label)],
        loc = 'best', fontsize = 'small')


def _party_of_unit(data: pd.DataFrame, unit: str) -> pd.Series:
    """Returns the appointing party of each vote's judge or panel's majority.

    Args:
        data: the cases or the votes.
        unit: "votes" (each judge's "judge_party") or "panels" (the party
            of the majority of the panel; see `judges.majority_party`).

    Raises:
        KeyError: if the data lacks the parties.

    Returns:
        -1 for Democratic and 1 for Republican, missing where it is not
            known.

    """
    if unit == 'votes':
        cases.require_columns(
            data, ['judge_party'], 'the parties of the judges',
            hint = 'Add them with add_biographies')
        party = pd.to_numeric(data['judge_party'], errors = 'coerce')
        return party.where(party.isin([-1, 1]))
    return judges.majority_party(data)


def _president_order(names: pd.Index) -> list[Any]:
    """Returns presidents in the order of their terms.

    Args:
        names: the presidents' names.

    Returns:
        The names of presidents in "instructions/federal/presidents.csv" in
            the order of their terms, then any others in alphabetical order,
            and `_NO_MAJORITY` last.

    """
    terms = politics.executives()['executive_name'].tolist()
    order = {_president_key(name): place for place, name in enumerate(terms)}
    listed = [name for name in names if name != _NO_MAJORITY]
    known = sorted(
        (n for n in listed if _president_key(n) in order),
        key = lambda n: order[_president_key(n)])
    others = sorted(n for n in listed if _president_key(n) not in order)
    return known + others + ([_NO_MAJORITY] if _NO_MAJORITY in names else [])


def _president_key(name: Any) -> str:
    """Returns a president's name the way that names are compared.

    The Federal Judicial Center and the table of presidents can write a name
    differently ("William J. Clinton" and "Bill Clinton"), so the last name
    and the first letter of the first name are compared.

    Args:
        name: the president's name.

    Returns:
        The first letter and the last name in capital letters, such as "W
            CLINTON", or the name itself if it has one word.

    """
    parts = str(name).replace('.', ' ').upper().split()
    if len(parts) < 2:
        return ' '.join(parts)
    last = parts[-2] if parts[-1] in ('JR', 'SR', 'II', 'III') else parts[-1]
    return f'{parts[0][0]} {last}'


def _score_of_unit(data: pd.DataFrame, stem: str, unit: str) -> pd.Series:
    """Returns a score of each vote's judge or the median of each panel's.

    Args:
        data: the cases or the votes.
        stem: the score's name after "judge_", such as "jcs" or
            "score_reversal".
        unit: "votes" ("judge_{stem}") or "panels" (the median of
            "judge_{stem}1", "judge_{stem}2", and so on, or else
            "panel_{stem}").

    Raises:
        KeyError: if the data lacks the score.

    Returns:
        The score of each row, as numbers.

    """
    if unit == 'votes':
        cases.require_columns(data, [f'judge_{stem}'], f'the score {stem!r}')
        return pd.to_numeric(data[f'judge_{stem}'], errors = 'coerce')
    seats = _seat_columns(data, stem)
    if seats:
        medians: pd.Series = data[seats].apply(
            pd.to_numeric, errors = 'coerce').median(axis = 1)
        return medians
    if f'panel_{stem}' in data.columns:
        return pd.to_numeric(data[f'panel_{stem}'], errors = 'coerce')
    cases.require_columns(
        data, [f'judge_{stem}1'], f'the score {stem!r} of the panels',
        hint = f'Or "panel_{stem}" from code_panels')
    return pd.Series(np.nan, index = data.index)


def _seat_columns(data: pd.DataFrame, stem: str) -> list[str]:
    """Returns the columns of a value of each seat of the panels.

    Args:
        data: the cases.
        stem: the value's name after "judge_", such as "party".

    Returns:
        "judge_{stem}1", "judge_{stem}2", and so on, in order of their
            seats, for those that the data has.

    """
    start = f'judge_{stem}'
    found = [
        str(c) for c in data.columns
        if str(c).startswith(start) and str(c)[len(start):].isdigit()]
    return sorted(found, key = lambda c: int(c[len(start):]))


def _unit(item: amos.Dataset, unit: str | None) -> str:
    """Returns whether a plot counts panels or votes.

    Args:
        item: the cases or the votes.
        unit: "panels", "votes", or `None`.

    Raises:
        ValueError: if `unit` is not "panels", "votes", or `None`.

    Returns:
        `unit`, or else "votes" for a table of votes (`Votes`, or a table
            with "judge_party" and no "judge_party1") and "panels" for any
            other.

    """
    if unit is None:
        data = item.data
        votes = isinstance(item, datasets.Votes) or (
            'judge_party' in data.columns
            and 'judge_party1' not in data.columns)
        return 'votes' if votes else 'panels'
    chosen = str(unit).strip().lower()
    if chosen not in ('panels', 'votes'):
        message = f'unit must be "panels" or "votes", not {unit!r}'
        raise ValueError(message)
    return chosen
