"""The Antigravity (`agy`) card: how Google's quota summary becomes rows."""
from model_stats import reader
from model_stats.antigravity import antigravity_windows


def usage(*buckets):
    return {'groups': [{'buckets': [
        {'bucketId': model, **fields} for model, fields in buckets]}]}


def test_each_pool_shows_its_most_used_model():
    rows = antigravity_windows(usage(
        ('gemini-3.1-pro-low', {'remainingFraction': 1}),
        ('gemini-3.1-pro-high', {'remainingFraction': 0.25}),
        ('gemini-3.8-flash-low', {'remainingFraction': 0.9}),
        ('claude-opus-5-5-high', {'remainingFraction': 0.5}),
        ('gemini-4-neon-low', {'remainingFraction': 1})))
    assert {r['label']: r['used_percent'] for r in rows} == {
        'Claude / GPT': 50.0, 'Gemini Pro': 75.0,
        'Gemini Flash': 10.0, 'Gemini 4': 0.0}
    assert all(r['show_left'] for r in rows)


def test_a_bucket_with_only_a_reset_time_is_used_up():
    rows = antigravity_windows(usage(
        ('gemini-3.1-pro-low', {'resetTime': '2099-01-01T00:00:00Z'})))
    assert rows[0]['used_percent'] == 100.0


def test_a_maxed_pool_turns_the_card_red(monkeypatch):
    monkeypatch.setattr(reader, '_run_extractor', lambda *a, **k: {
        'usage': usage(('claude-opus-5-5-high', {'remainingFraction': 0}))})
    out = reader._model_stats_uncached(
        'r46-gemini', reader.MODEL_STAT_SOURCES['r46-gemini'])
    assert out['status'] == 'down'


def test_a_logged_out_host_names_the_fix(monkeypatch):
    monkeypatch.setattr(reader, '_run_extractor', lambda *a, **k: {
        'condition': 'logged_out', 'error': 'logged out'})
    out = reader._model_stats_uncached(
        'r46-gemini', reader.MODEL_STAT_SOURCES['r46-gemini'])
    assert out['logged_out'] and 'agy' in out['detail']
