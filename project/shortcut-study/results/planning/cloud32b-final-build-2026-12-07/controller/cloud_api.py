"""Lambda API access using a private WSL credential file; never logs secrets."""
import http.client
import json
import os
from pathlib import Path
import stat

KEY_FILE = Path.home() / '.config/shortcut-study/lambda-api-key'


def read_key(path=KEY_FILE):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or stat.S_IMODE(info.st_mode) & 0o077 or info.st_size > 8192):
            raise RuntimeError('Credential must be a small owner-only regular file')
        value = stream.read().decode('ascii').strip()
    if not value or any(c.isspace() for c in value):
        raise RuntimeError('Invalid credential format')
    return value


def request(path, body=None):
    if not path or path.startswith('/') or '..' in path:
        raise ValueError('Invalid API path')
    conn = http.client.HTTPSConnection('cloud.lambda.com', timeout=30)
    try:
        conn.request('GET' if body is None else 'POST', '/api/v1/' + path,
                     body=None if body is None else json.dumps(body),
                     headers={'Authorization': 'Bearer ' + read_key(),
                              'Accept': 'application/json',
                              'Content-Type': 'application/json',
                              'User-Agent': 'cloud32b-wsl-controller/1'})
        response = conn.getresponse()
        if not 200 <= response.status < 300:
            raise RuntimeError('Lambda API HTTP status ' + str(response.status))
        return json.load(response)['data']
    finally:
        conn.close()
