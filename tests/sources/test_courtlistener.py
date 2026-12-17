"""Tests the courtlistener module."""

from __future__ import annotations

import json
import pathlib
import urllib.parse
from typing import Any

import pytest
from conftest import FakeResponse, FakeSession, make_cluster, make_opinion, write_case

import courtpy
from courtpy import courtlistener

API = 'https://www.courtlistener.com/api/rest/v4/'


@pytest.fixture(autouse = True)
def no_sleeping(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Records pauses instead of sleeping."""
    pauses: list[float] = []
    monkeypatch.setattr(courtlistener.time, 'sleep', pauses.append)
    return pauses


def client(handler: Any) -> courtlistener.CourtListener:
    return courtlistener.CourtListener(
        api_key = 'secret', session = FakeSession(handler), min_interval = 0)


class FakeAPI:
    """Answers cluster, opinion, court, and docket requests like the API."""

    def __init__(self, clusters: list[dict[str, Any]], opinions: list[dict[str, Any]],
                 page_size: int = 2) -> None:
        self.clusters = clusters
        self.opinions = opinions
        self.page_size = page_size

    def __call__(self, url: str, params: dict[str, Any] | None) -> FakeResponse:
        parsed = urllib.parse.urlparse(url)
        query = dict(urllib.parse.parse_qsl(parsed.query))
        query.update(params or {})
        path = parsed.path.split('/rest/v4/')[-1]
        if path.startswith('courts/'):
            return FakeResponse({'id': 'ca1', 'full_name': 'Court of Appeals for the First Circuit'})
        if path.startswith('dockets/'):
            return FakeResponse({
                'id': 10, 'court_id': 'ca1', 'docket_number': '19-1234', 'pacer_case_id': '44',
                'view_count': 3})
        if path == 'clusters/':
            return self._page('clusters/', self.clusters, query)
        if path == 'opinions/':
            low, high = (int(v) for v in query['cluster__id__range'].split(','))
            found = [o for o in self.opinions if low <= o['cluster_id'] <= high]
            return FakeResponse({'next': None, 'results': found})
        if path.startswith('clusters/'):
            cluster_id = int(path.split('/')[1])
            return FakeResponse(next(c for c in self.clusters if c['id'] == cluster_id))
        return FakeResponse({'detail': 'Not found.'}, 404)

    def _page(self, path: str, items: list[dict[str, Any]], query: dict[str, Any]) -> FakeResponse:
        start = int(query.get('cursor', 0))
        page = items[start:start + self.page_size]
        more = start + self.page_size < len(items)
        next_url = f'{API}{path}?cursor={start + self.page_size}' if more else None
        return FakeResponse({'next': next_url, 'results': page})


def test_download_saves_cases_and_resumes(tmp_path: pathlib.Path) -> None:
    clusters = [make_cluster(i) for i in (1, 2, 3)]
    opinions = [make_opinion(10 + i, i) for i in (1, 2, 3)]
    api = client(FakeAPI(clusters, opinions))
    saved = api.download('ca1', '2020-01-01', '2020-12-31', tmp_path, method = 'api')
    assert sorted(p.name for p in saved) == ['1.json', '2.json', '3.json']
    record = json.loads((tmp_path / 'ca1' / '1.json').read_text(encoding = 'utf-8'))
    assert record['court']['full_name'] == 'Court of Appeals for the First Circuit'
    assert record['citations'] == ['950 F.3d 12']
    assert [o['id'] for o in record['opinions']] == [11]
    assert 'plain_text' not in record['opinions'][0]
    first_call = urllib.parse.urlparse(api.session.calls[1][0])
    filters = dict(urllib.parse.parse_qsl(first_call.query))
    assert first_call.path.endswith('/clusters/')
    assert filters['docket__court'] == 'ca1'
    assert filters['date_filed__gte'] == '2020-01-01'
    assert filters['order_by'] == 'id'
    assert api.session.sent_headers[0]['Authorization'] == 'Token secret'
    # Running it again reads only the last page, and saves only new cases.
    again = client(FakeAPI(clusters, opinions))
    assert again.download('ca1', '2020-01-01', '2020-12-31', tmp_path, method = 'api') == []
    assert again.requests_made == 1
    clusters.append(make_cluster(4))
    opinions.append(make_opinion(14, 4))
    later = client(FakeAPI(clusters, opinions))
    assert later.download('ca1', '2020-01-01', '2020-12-31', tmp_path, method = 'API') == [
        tmp_path / 'ca1' / '4.json']
    # One request for the last page and one for the new case's opinions.
    assert later.requests_made == 2


def test_max_cases_resumes_on_the_same_page(tmp_path: pathlib.Path) -> None:
    clusters = [make_cluster(i) for i in (1, 2, 3, 4)]
    opinions = [make_opinion(10 + i, i) for i in (1, 2, 3, 4)]
    fake = FakeAPI(clusters, opinions, page_size = 3)
    first = client(fake).download('ca1', folder = tmp_path, method = 'api', max_cases = 2)
    assert sorted(p.name for p in first) == ['1.json', '2.json']
    second = client(fake).download('ca1', folder = tmp_path, method = 'api')
    assert sorted(p.name for p in second) == ['3.json', '4.json']


def test_rate_limit_waits_then_stops(tmp_path: pathlib.Path, no_sleeping: list[float]) -> None:
    responses = [
        FakeResponse({'detail': 'Request was throttled.'}, 429, {'Retry-After': '30'}),
        FakeResponse({'results': [], 'next': None})]
    api = client(lambda url, params: responses.pop(0))
    assert api.get('clusters/') == {'results': [], 'next': None}
    assert no_sleeping == [30.0]
    daily = client(lambda url, params: FakeResponse(
        {'detail': 'Request was throttled. Expected available in 85774 seconds.'}, 429))
    with pytest.raises(courtlistener.RateLimitError, match = 'resumes where it stopped') as error:
        daily.get('clusters/')
    assert error.value.seconds == 85774


def test_errors() -> None:
    rejected = client(lambda url, params: FakeResponse({'detail': 'Invalid token.'}, 401))
    with pytest.raises(courtlistener.CourtListenerError, match = 'courtpy key show'):
        rejected.get('clusters/')
    missing = client(lambda url, params: FakeResponse({'detail': 'Not found.'}, 404))
    with pytest.raises(courtlistener.CourtListenerError, match = '404'):
        missing.get('clusters/0/')
    flaky = [FakeResponse({}, 503), FakeResponse({'ok': True})]
    assert client(lambda url, params: flaky.pop(0)).get('x/') == {'ok': True}


def test_unfiltered_opinions_raise(tmp_path: pathlib.Path) -> None:
    def handler(url: str, params: dict[str, Any] | None) -> FakeResponse:
        if 'opinions' in url:
            return FakeResponse({'next': None, 'results': [make_opinion(99, 500)]})
        if 'courts' in url:
            return FakeResponse({'id': 'ca1'})
        return FakeResponse({'next': None, 'results': [make_cluster(1)]})
    with pytest.raises(courtlistener.CourtListenerError, match = 'not asked for'):
        client(handler).download('ca1', folder = tmp_path, method = 'api')


def test_api_key_is_found_only_for_the_api(monkeypatch: pytest.MonkeyPatch) -> None:
    looked: list[bool] = []
    monkeypatch.setattr(
        courtlistener.secrets, 'get_api_key', lambda: looked.append(True) or 'found')
    api = courtlistener.CourtListener(
        session = FakeSession(lambda url, params: FakeResponse({'ok': True})), min_interval = 0)
    assert not looked
    api.get('x/')
    assert looked == [True]
    assert api.session.sent_headers[0]['Authorization'] == 'Token found'
    assert 'Authorization' not in api.session.headers


def test_unknown_method(tmp_path: pathlib.Path) -> None:
    with pytest.raises(ValueError, match = 'method must be "bulk" or "api"'):
        courtlistener.CourtListener().download('ca1', folder = tmp_path, method = 'ftp')


def test_download_case(tmp_path: pathlib.Path) -> None:
    api = client(FakeAPI([make_cluster(7)], [make_opinion(70, 7)]))
    path = api.download_case(7, tmp_path)
    assert path == tmp_path / 'ca1' / '7.json'
    case = courtlistener.read_case(path)
    assert case.metadata['court'] == 'ca1'


def one_page_pdf(text: str) -> bytes:
    """Returns a PDF of one page with a line of text."""
    stream = f'BT /F1 12 Tf 72 720 Td ({text}) Tj ET'.encode('latin-1')
    objects = [
        b'<< /Type /Catalog /Pages 2 0 R >>',
        b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
        b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R '
        b'/Resources << /Font << /F1 5 0 R >> >> >>',
        b'<< /Length ' + str(len(stream)).encode() + b' >>\nstream\n' + stream + b'\nendstream',
        b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>']
    pdf = bytearray(b'%PDF-1.4\n')
    offsets = []
    for number, body in enumerate(objects, start = 1):
        offsets.append(len(pdf))
        pdf += f'{number} 0 obj\n'.encode() + body + b'\nendobj\n'
    start = len(pdf)
    pdf += f'xref\n0 {len(objects) + 1}\n0000000000 65535 f \n'.encode()
    for offset in offsets:
        pdf += f'{offset:010d} 00000 n \n'.encode()
    pdf += (
        f'trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n'
        f'startxref\n{start}\n%%EOF\n').encode()
    return bytes(pdf)


def test_fetch_pdf_headers(tmp_path: pathlib.Path, no_sleeping: list[float]) -> None:
    moved = 'http://www.ca9.uscourts.gov/datastore/memoranda/2011/1.pdf'
    addresses = [moved, 'https://court.example/2.pdf', None, 'https://court.example/4.pdf']
    paths = [
        write_case(
            tmp_path, make_cluster(number, judges = 'Doe, Roe, Smith'),
            [make_opinion(number * 10, number, download_url = address,
                          html_with_citations = '<p>MEMORANDUM Doe appeals.</p>')])
        for number, address in enumerate(addresses, start = 1)]
    pages = {
        'https://cdn.ca9.uscourts.gov/datastore/memoranda/2011/1.pdf': (
            200, one_page_pdf('Before: DOE, ROE, and M. SMITH, Circuit Judges.')),
        'https://court.example/2.pdf': (200, b'<html>Not here</html>')}

    def handler(url: str, params: Any) -> FakeResponse:
        status, content = pages.get(url, (404, b''))
        response = FakeResponse(status_code = status)
        response.content = content  # type: ignore[attr-defined]
        return response

    session = FakeSession(handler)
    api = courtlistener.CourtListener(session = session, min_interval = 0)
    table = api.fetch_pdf_headers(paths, workers = 1)
    assert list(table['status']) == ['no url', 'ok', 'not a pdf', 'http 404']
    # The old address of the Ninth Circuit's PDFs is tried at the new one,
    # one request at a time with a pause, and the API key is never sent.
    assert [url for url, _ in session.calls][:2] == [
        moved, 'https://cdn.ca9.uscourts.gov/datastore/memoranda/2011/1.pdf']
    assert all(headers is None for headers in session.sent_headers)
    assert no_sleeping
    header = courtlistener.read_case(paths[0]).sections['pdf_header']
    assert header.startswith('Before: DOE, ROE, and M. SMITH')
    assert 'pdf_header' not in courtlistener.read_case(paths[1]).sections
    # Cases that were fetched are not fetched again.
    asked = len(session.calls)
    again = api.fetch_pdf_headers(paths, workers = 1)
    assert list(again['status']).count('saved before') == 3
    assert len(session.calls) == asked
    # The panel is found in the header before CourtListener's list of judges.
    parsed = courtpy.parse(paths[:2], source = 'courtlistener', rulebooks = [])
    assert list(parsed['panel_judges']) == ['DOE; ROE; M SMITH', 'DOE; ROE; SMITH']
    assert 'pdf_header' not in parsed.columns


def test_read_case(court_listener_folder: pathlib.Path) -> None:
    case = courtlistener.read_case(court_listener_folder / 'ca1' / '2.json')
    assert case.id == '2'
    assert case.sections['party'].startswith('Mary SMITH, Plaintiff-Appellant')
    assert case.sections['dissenting_lines'] == 'Thompson'
    assert case.sections['opinion'].startswith('Smith appeals')
    assert 'I would reverse.' in case.sections['opinion']
    assert case.metadata['published'] is False
    assert case.metadata['year'] == 2020
    assert case.metadata['panel_ids'] == [101, 102, 103]
    assert case.metadata['url'] == 'https://www.courtlistener.com/opinion/2/united-states-v-doe/'
    first = courtlistener.read_case(court_listener_folder / 'ca1' / '1.json')
    assert '*14' not in first.sections['opinion']
    assert '§ 922(g)' in first.sections['opinion']


@pytest.mark.parametrize(('docket', 'lower'), [
    # The API names the court appealed from by its address, and the bulk data
    # by its id.
    ({'appeal_from': 'https://www.courtlistener.com/api/rest/v4/courts/mad/'},
     (1026, 'district_of_massachusetts')),
    ({'appeal_from_id': 'NYSD'}, (1104, 'southern_district_of_new_york')),
    ({'appeal_from_id': 'nowhere'}, (None, None)),
    (None, (None, None))])
def test_read_case_finds_the_courts(
    tmp_path: pathlib.Path,
    docket: dict[str, Any] | None,
    lower: tuple[int | None, str | None]) -> None:
    path = tmp_path / 'ca1' / '1.json'
    courtlistener.save_case(path, {
        'source': 'courtlistener', 'court': {'id': 'ca1'}, 'cluster': make_cluster(1),
        'docket': docket, 'citations': [], 'opinions': [make_opinion(11, 1)]})
    metadata = courtlistener.read_case(path).metadata
    assert (metadata['court_num'], metadata['court_name']) == (1, 'first_circuit')
    assert (metadata['lower_court_num'], metadata['lower_court_name']) == lower


@pytest.mark.parametrize(('kind', 'role'), [
    ('010combined', 'majority'), ('020lead', 'majority'), ('Lead Opinion', 'majority'),
    ('030concurrence', 'concurrence'), ('035concurrenceinpart', 'mixed'),
    ('040dissent', 'dissent'), ('050addendum', 'other'), (None, 'majority')])
def test_opinion_role(kind: str | None, role: str) -> None:
    assert courtlistener.opinion_role(kind) == role


def test_add_opinions_replaces_by_id(tmp_path: pathlib.Path) -> None:
    path = tmp_path / 'case.json'
    courtlistener.save_case(path, {'opinions': [{'id': 1, 'text': 'old'}]})
    courtlistener.add_opinions(path, [{'id': 1, 'text': 'new'}, {'id': 2}])
    record = json.loads(path.read_text(encoding = 'utf-8'))
    assert record['opinions'] == [{'id': 1, 'text': 'new'}, {'id': 2}]
    assert courtlistener.is_complete(path)
    assert not courtlistener.is_complete(tmp_path / 'nothing.json')


class FakeAppealAPI(FakeAPI):
    """Answers like `FakeAPI`, with a record of the court below the docket's."""

    def __call__(self, url: str, params: dict[str, Any] | None) -> FakeResponse:
        path = urllib.parse.urlparse(url).path.split('/rest/v4/')[-1]
        if path.startswith('dockets/'):
            return FakeResponse({
                'id': 10, 'court_id': 'ca1', 'docket_number': '19-1234',
                'originating_court_information': f'{API}originating-court-information/5/'})
        if path == 'originating-court-information/5/':
            return FakeResponse({
                'id': 5, 'docket_number': '1:15-cv-01234', 'assigned_to_str': 'Dana P. Woods'})
        return super().__call__(url, params)


def test_originating_court(tmp_path: pathlib.Path) -> None:
    # The docket's record of the court below is downloaded with it, and gives
    # the docket number and judge there.
    api = client(FakeAppealAPI([make_cluster(7)], [make_opinion(70, 7)]))
    path = api.download_case(7, tmp_path)
    saved = json.loads(path.read_text(encoding = 'utf-8'))
    assert saved['originating_court']['docket_number'] == '1:15-cv-01234'
    metadata = courtlistener.read_case(path).metadata
    assert metadata['originating_docket'] == '1:15-cv-01234'
    assert metadata['originating_judge'] == 'Dana P. Woods'
    # A case without one has neither.
    plain = client(FakeAPI([make_cluster(8)], [make_opinion(80, 8)])).download_case(8, tmp_path)
    assert 'originating_docket' not in courtlistener.read_case(plain).metadata
