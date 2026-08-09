import os, sys, json, io
from pathlib import Path

os.environ['CURL_CA_BUNDLE'] = 'C:\\certs\\cacert.pem'
sys.path.insert(0, str(Path(__file__).resolve().parent))

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

import sso_to_auth_json

pending = Path('accounts/sso_pending.txt')
lines = [l.strip() for l in pending.read_text(encoding='utf-8').splitlines() if l.strip()]
if not lines:
    print('No pending SSO entries')
    sys.exit(0)

entry = lines[0]
parts = entry.split('----', 1)
sso_cookie = parts[0].strip() if len(parts) == 1 else (parts[1].strip() if len(parts) > 1 else '')
email = parts[0].strip() if len(parts) > 1 else ''

if not sso_cookie and len(parts) == 1:
    sso_cookie = parts[0].strip()
    email = ''

print(f'Email: {email}')
print(f'SSO length: {len(sso_cookie)}')

config = json.loads(Path('config.json').read_text(encoding='utf-8'))
proxy = config.get('proxy', '')
prefer = config.get('cpa_token_mode', 'device_protocol')

print(f'Proxy: {proxy}')
print(f'Mode: {prefer}')
print('Starting token conversion...')

token = sso_to_auth_json.sso_to_token(
    sso_cookie,
    proxy=proxy,
    log=print,
    prefer=prefer,
    allow_fallback=True,
)
if token:
    print('SUCCESS: Token obtained!')
    access_token = token.get('access_token', '')
    print(f'  access_token length: {len(access_token)}')
    print(f'  email: {token.get("email", "")}')
else:
    print('FAILED: Token conversion returned None')