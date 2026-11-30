"""FR-1..FR-9: same HTTP checks against isolated SQLite or a running Compose app.
Live mode: run ONLY this file with RELEASE_BASE_URL and RELEASE_ADMIN_PASSWORD.
"""
import os
import re
import uuid

import httpx
import pytest

LIVE = os.getenv('RELEASE_BASE_URL')
if not LIVE:
    from test_api import client as sqlite_client


@pytest.fixture
def release_client(request):
    if LIVE:
        with httpx.Client(base_url=LIVE, timeout=15) as client:
            yield client
    else:
        yield request.getfixturevalue('sqlite_client')


def call(client, method, path, *, status=200, actor=None, body=None, headers=None):
    headers = dict(headers or {})
    if actor is not None:
        headers['X-Player-Token'] = actor['token']
    response = client.request(method, path, json=body, headers=headers)
    assert response.status_code == status, response.text
    return response.json()


def snapshot(client, actor):
    return call(client, 'GET', f'/api/rooms/{actor["id"]}', actor=actor)


def command(client, actor, kind, data=None, status=200):
    return call(client, 'POST', f'/api/rooms/{actor["id"]}/command', actor=actor,
                body={'type': kind, 'data': data or {}}, status=status)


def enter(client, host, nickname, spectator=False, status=200):
    return call(client, 'POST', f'/api/rooms/{host["id"]}/join',
                body={'nickname': nickname, 'spectator': spectator}, status=status)


def vote(client, actor, target, status=200):
    return call(client, 'POST', f'/api/rooms/{actor["id"]}/vote', actor=actor,
                body={'target': target}, status=status)


@pytest.fixture
def room(release_client):
    host = call(release_client, 'POST', '/api/rooms', body={
        'title': 'ЛР6 ' + uuid.uuid4().hex[:8], 'nickname': 'Ведущий',
        'pack_id': 'basic', 'config': {}})
    try:
        yield host
    finally:
        call(release_client, 'DELETE', f'/api/rooms/{host["id"]}', actor=host)


def test_release_fr1_create_room(release_client, room):
    c, host = release_client, room
    assert call(c, 'GET', '/api/health') == {'ok': True}
    assert re.fullmatch('[0-9A-F]{6}', host['id']) and host['token'] and host['player_id']
    s = snapshot(c, host)
    assert s['phase'] == 'lobby' and s['me']['host'] and s['me']['id'] == host['player_id']
    assert any(r['id'] == host['id'] for r in call(c, 'GET', '/api/rooms'))
    before = call(c, 'GET', '/api/rooms')
    assert call(c, 'POST', '/api/rooms', body={'title': 'Без пака', 'nickname': 'Друг',
        'pack_id': 'missing'}, status=404) == {'detail': 'Пак не найден'}
    assert call(c, 'GET', '/api/rooms') == before


def test_release_fr2_join_and_duplicate(release_client, room):
    c, host = release_client, room
    alice = enter(c, host, 'Алиса')
    assert alice['id'] == host['id'] and alice['token'] and not alice['spectator']
    assert enter(c, host, 'Алиса', status=400) == {'detail': 'Такой ник уже занят'}
    assert len(snapshot(c, host)['players']) == 2
    command(c, host, 'start')
    assert enter(c, host, 'Поздний')['spectator'] is True


def test_release_fr3_start_with_minimum_players(release_client, room):
    c, host = release_client, room
    assert command(c, host, 'start', status=400) == {'detail': 'Для старта нужно хотя бы 2 игрока'}
    assert snapshot(c, host)['phase'] == 'lobby'
    alice = enter(c, host, 'Алиса')
    command(c, host, 'start')
    for actor in (host, alice):
        s = snapshot(c, actor)
        assert s['phase'] == 'round' and s['own_hand']
        assert all(not p['revealed'] for p in s['players'])


def test_release_fr4_private_cards_and_reveal(release_client, room):
    c, host = release_client, room
    alice = enter(c, host, 'Алиса')
    command(c, host, 'start')
    hand = snapshot(c, alice)['own_hand']
    job = next(card for card in hand if card['category_id'] == 'job')
    host_view = snapshot(c, host)
    assert all(card['id'] != job['id'] for card in host_view['own_hand'])
    assert not next(p for p in host_view['players'] if p['id'] == alice['player_id'])['revealed']
    foreign = snapshot(c, host)['own_hand'][0]['id']
    assert command(c, alice, 'reveal', {'card_id': foreign}, status=400) == {'detail': 'Карта не найдена'}
    command(c, alice, 'reveal', {'card_id': job['id']})
    public = next(p for p in snapshot(c, host)['players'] if p['id'] == alice['player_id'])['revealed']
    assert [(x['id'], x['value']) for x in public] == [(job['id'], job['value'])]


def test_release_fr5_vote_replace_and_privacy(release_client, room):
    c, host = release_client, room
    alice, observer = enter(c, host, 'Алиса'), enter(c, host, 'Борис')
    command(c, host, 'start')
    assert vote(c, alice, 'skip', status=400) == {'detail': 'Голосовать сейчас нельзя'}
    assert snapshot(c, alice)['state']['vote_count'] == 0
    command(c, host, 'open_vote')
    assert vote(c, alice, 'skip') == {'ok': True}
    assert snapshot(c, alice)['state']['my_vote'] == 'skip'
    assert vote(c, alice, host['player_id']) == {'ok': True}
    own, other = snapshot(c, alice)['state'], snapshot(c, observer)['state']
    assert own['my_vote'] == host['player_id'] and own['vote_count'] == 1
    assert other['my_vote'] is None and other['vote_count'] == 1
    assert 'votes' not in own and 'votes' not in other


def test_release_fr6_round_skip_tie_and_elimination(release_client, room):
    c, host = release_client, room
    players = [host] + [enter(c, host, f'Игрок {i}') for i in range(1, 4)]
    command(c, host, 'start')
    assert command(c, host, 'resolve_vote', status=400) == {'detail': 'Сейчас нет голосования'}
    command(c, host, 'next_round')
    assert snapshot(c, host)['state']['round'] == 2
    command(c, host, 'open_vote')
    for actor in players:
        vote(c, actor, 'skip')
    command(c, host, 'resolve_vote')
    s = snapshot(c, host)
    assert s['phase'] == 'round' and all(p['alive'] for p in s['players'])
    command(c, host, 'open_vote')
    a, b = players[1]['player_id'], players[2]['player_id']
    for i, actor in enumerate(players):
        vote(c, actor, (a, b)[i % 2])
    command(c, host, 'resolve_vote')
    s = snapshot(c, host)
    assert s['phase'] == 'voting' and s['state']['vote_attempt'] == 2
    assert set(s['state']['voting_candidates']) == {a, b} and s['state']['vote_count'] == 0
    for actor in players:
        vote(c, actor, a)
    command(c, host, 'resolve_vote')
    s = snapshot(c, host)
    assert s['phase'] == 'round' and s['state']['vote_count'] == 0
    assert not next(p for p in s['players'] if p['id'] == a)['alive']
    assert sum(p['alive'] for p in s['players']) == 3


def test_release_fr7_spectator_permissions(release_client, room):
    c, host = release_client, room
    enter(c, host, 'Алиса')
    observer = enter(c, host, 'Зритель', spectator=True)
    command(c, host, 'start')
    s = snapshot(c, observer)
    assert s['me']['spectator'] and s['own_hand'] == []
    assert all(not p['revealed'] for p in s['players'])
    assert command(c, observer, 'start', status=403) == {'detail': 'Зрители не могут управлять игрой'}
    command(c, host, 'open_vote')
    assert vote(c, observer, 'skip', status=400) == {'detail': 'Голосовать сейчас нельзя'}
    assert snapshot(c, host)['state']['vote_count'] == 0


def test_release_fr8_pack_crud_and_password(release_client):
    c = release_client
    password = os.environ['RELEASE_ADMIN_PASSWORD'] if LIVE else 'test-secret-password'
    auth = {'X-Admin-Password': password}
    content = call(c, 'GET', '/api/packs/basic')['content']
    content['title'] = 'ЛР6 пак ' + uuid.uuid4().hex[:8]
    before = call(c, 'GET', '/api/packs')
    assert call(c, 'POST', '/api/packs', body={'content': content},
        headers={'X-Admin-Password': password + '-wrong'}, status=403) == {'detail': 'Неверный пароль администратора'}
    assert call(c, 'GET', '/api/packs') == before
    created = call(c, 'POST', '/api/packs', body={'content': content}, headers=auth)
    pid = created['id']
    try:
        assert created['revision'] == 1
        assert any(p['id'] == pid and p['title'] == content['title'] for p in call(c, 'GET', '/api/packs'))
        content['title'] += ' обновлён'
        assert call(c, 'PUT', f'/api/packs/{pid}', body={'content': content}, headers=auth)['revision'] == 2
        assert call(c, 'GET', f'/api/packs/{pid}')['content']['title'] == content['title']
    finally:
        assert call(c, 'DELETE', f'/api/packs/{pid}', headers=auth) == {'ok': True}
    assert not any(p['id'] == pid for p in call(c, 'GET', '/api/packs'))
    assert call(c, 'GET', f'/api/packs/{pid}', status=404) == {'detail': 'Пак не найден'}


def test_release_fr9_undo_and_finish(release_client, room):
    c, host = release_client, room
    alice = enter(c, host, 'Алиса')
    command(c, host, 'start')
    command(c, host, 'next_round')
    assert snapshot(c, host)['state']['round'] == 2
    command(c, alice, 'undo', status=403)
    assert snapshot(c, host)['state']['round'] == 2
    command(c, host, 'undo')
    assert snapshot(c, host)['state']['round'] == 1
    command(c, alice, 'finish', status=403)
    assert snapshot(c, host)['phase'] == 'round'
    command(c, host, 'finish')
    assert snapshot(c, host)['phase'] == 'finished'
