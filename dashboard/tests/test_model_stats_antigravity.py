"""The Antigravity (`agy`) card: how `agy -p /usage` becomes rows."""
from model_stats import reader
from model_stats.antigravity import antigravity_windows


def usage(**left):
    return {'groups': [{'buckets': [
        {'id': key.replace('_', '-').replace('g3p', '3p'),
         'remaining_fraction': value} for key, value in left.items()]}]}


def read(monkeypatch, payload):
    monkeypatch.setattr(reader, '_run_extractor', lambda *a, **k: payload)
    return reader._model_stats_uncached(
        'r46-gemini', reader.MODEL_STAT_SOURCES['r46-gemini'])


def test_rows_show_the_used_share_with_five_hour_first():
    rows = antigravity_windows(usage(
        gemini_weekly=0.9878587, gemini_5h=0.9899333,
        g3p_weekly=0.5, g3p_5h=1))
    assert [(r['label'], r['used_percent']) for r in rows] == [
        ('Gemini 5-hour', 1.0), ('Gemini weekly', 1.2),
        ('Claude / GPT 5-hour', 0.0), ('Claude / GPT weekly', 50.0)]


def test_a_maxed_bucket_turns_the_card_red(monkeypatch):
    assert read(monkeypatch, {'usage': usage(g3p_5h=0)})['status'] == 'down'


def test_a_logged_out_host_names_the_fix(monkeypatch):
    out = read(monkeypatch, {'condition': 'logged_out', 'error': 'sign in'})
    assert out['logged_out'] and 'agy' in out['detail']
