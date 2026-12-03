"""Verify the live catalog/account/review flow, then remove only the test account.

Run with npm run check:cloud -- https://your-domain.example. Requires the same
DATABASE_URL_UNPOOLED as that deployment for verification and cleanup.
"""
import http.client
import json
import os
import secrets
import sys
from urllib.parse import urlsplit
sys.path.insert(0, os.getcwd())
from app.data.cloud_postgres import connect

base = sys.argv[1]
parsed = urlsplit(base)
name = 'check_' + secrets.token_hex(5)
password = secrets.token_urlsafe(24)
user_id = None

def request(path, payload=None, cookie=None):
    cls = http.client.HTTPSConnection if parsed.scheme == 'https' else http.client.HTTPConnection
    conn = cls(parsed.netloc, timeout=60)
    headers = {'Origin': base}
    if cookie:
        headers['Cookie'] = cookie
    data = None
    if payload is not None:
        data = json.dumps(payload)
        headers['Content-Type'] = 'application/json'
    conn.request('POST' if payload is not None else 'GET', path, data, headers)
    response = conn.getresponse()
    raw = response.read()
    status, response_headers = response.status, dict(response.getheaders())
    conn.close()
    if status != 200:
        raise RuntimeError(f'{path}: HTTP {status}')
    return response_headers, json.loads(raw)

try:
    _, catalog = request('/api/map/bootstrap')
    assert catalog['count'] == 470
    print('PASS catalog: HTTP 200, 470 restaurants', flush=True)
    _, matches = request('/api/map/matches', {'max_price': 100})
    assert matches['dish_count'] > 0
    _, result = request('/api/map/spin', {'max_price': 100})
    assert result['selected']['price_thb'] <= 100
    restaurant_id = result['selected']['restaurant_id']
    print('PASS budget filter and spin: selected dish <= 100 THB', flush=True)
    headers, signed_up = request('/api/auth/signup', {'username': name, 'password': password})
    user_id = signed_up['user']['id']
    cookie = headers['Set-Cookie'].split(';', 1)[0]
    if parsed.scheme == 'https':
        assert 'Secure' in headers['Set-Cookie']
    _, me = request('/api/auth/me', cookie=cookie)
    assert me['user']['id'] == user_id and me['accounts_saved'] and me['can_manage']
    print('PASS signup and persisted session: signed-in management access', flush=True)
    _, managed = request('/api/manage/bootstrap', cookie=cookie)
    assert managed['total_count'] == 470
    _, changes = request('/api/manage/changes', cookie=cookie)
    assert changes['needed'] == 5
    print('PASS management and five-vote queue available to signed-in members', flush=True)
    request('/api/reviews/save', {'restaurant_id': restaurant_id, 'rating': 4, 'comment': 'Temporary deployment check'}, cookie)
    _, reviews = request('/api/reviews/mine', cookie=cookie)
    assert 'Temporary deployment check' in json.dumps(reviews)
    request('/api/auth/logout', {}, cookie)
    _, me = request('/api/auth/me', cookie=cookie)
    assert me['user'] is None
    headers, _ = request('/api/auth/login', {'username': name, 'password': password})
    cookie = headers['Set-Cookie'].split(';', 1)[0]
    _, reviews = request('/api/reviews/mine', cookie=cookie)
    assert 'Temporary deployment check' in json.dumps(reviews)
    print('PASS review persisted across logout/login; old session revoked', flush=True)
    with connect(os.environ['DATABASE_URL_UNPOOLED']) as connection:
        row = connection.execute('SELECT password_hash FROM public.app_users WHERE id=%s AND username=%s', (user_id, name)).fetchone()
        assert row and row[0].startswith('scrypt$') and password not in row[0]
        assert connection.execute('SELECT count(*) FROM public.restaurant_reviews WHERE user_id=%s', (user_id,)).fetchone()[0] == 1
    print('PASS direct database verification: hashed password and saved review', flush=True)
finally:
    with connect(os.environ['DATABASE_URL_UNPOOLED']) as connection:
        connection.execute('DELETE FROM public.app_users WHERE username=%s', (name,))
        connection.execute('DELETE FROM public.login_attempts WHERE username=%s', (name,))
    print('Temporary verification account, sessions and review removed.', flush=True)
