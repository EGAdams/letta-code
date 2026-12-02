"""Exercise the dashboard handoff against the actual printer request/catalog contract."""
import json
from concurrent.futures import ThreadPoolExecutor

from monitoring import printer_panel as pp


def test_note_attachment_reaches_the_real_printer_catalog(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(pp.AGENT_BLOCKS / 'lancedb_memory'))
    from printer_agent.catalog import OutboxCatalog
    from printer_agent.models import PrintRequest

    enabled = tmp_path / 'enabled'
    enabled.touch()
    monkeypatch.setattr(pp, 'ENABLED_FLAG', enabled)
    monkeypatch.setattr(pp, 'OUTBOX', tmp_path / 'outbox', raising=False)
    source = tmp_path / 'attachment.pdf'
    source.write_bytes(b'%PDF-1.4 test attachment %%EOF')
    sent = []
    result = pp.start_document_print(
        {'confirm': True, 'printer_id': 'hp_8120e'},
        resolve=lambda _: (str(source), 'Review copy'),
        launch=lambda job, stdin: sent.append(json.loads(stdin)),
    )
    assert result['ok'] and len(sent) == 1
    request = PrintRequest.model_validate(sent[0])
    assert request.kind == 'document'
    document, content = OutboxCatalog(pp.OUTBOX, 1_000_000).read(request.document_id)
    assert content == source.read_bytes()
    assert document.mime == 'application/pdf'


def test_simultaneous_staging_is_atomic_and_private(monkeypatch, tmp_path):
    monkeypatch.setattr(pp, 'OUTBOX', tmp_path / 'outbox', raising=False)
    source = tmp_path / 'attachment.pdf'
    source.write_bytes(b'%PDF-1.4 concurrent attachment %%EOF')
    with ThreadPoolExecutor(max_workers=6) as pool:
        ids = list(pool.map(lambda _: pp.stage_in_outbox(str(source)), range(12)))
    assert len(set(ids)) == 1
    files = list(pp.OUTBOX.iterdir())
    assert len(files) == 1 and files[0].read_bytes() == source.read_bytes()
    assert files[0].stat().st_mode & 0o777 == 0o600


def test_missing_attachment_does_not_launch_a_false_print(monkeypatch, tmp_path):
    enabled = tmp_path / 'enabled'
    enabled.touch()
    monkeypatch.setattr(pp, 'ENABLED_FLAG', enabled)
    monkeypatch.setattr(pp, 'OUTBOX', tmp_path / 'outbox', raising=False)
    launched = []
    result = pp.start_document_print(
        {'confirm': True, 'printer_id': 'hp_8120e'},
        resolve=lambda _: (str(tmp_path / 'gone.pdf'), 'Missing'),
        launch=lambda *args: launched.append(args),
    )
    assert not result['ok'] and launched == []
