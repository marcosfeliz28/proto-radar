"""Captura diagnósticos del Radar local sin abrir su base ni usar credenciales."""
import argparse
import http.client
import json
import math
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROUTES = ('/health', '/api/state', '/api/episodes', '/api/results')
MAX_BYTES = 16 * 1024 * 1024
_SECRET_FIELDS = {
    'authorization', 'cookie', 'setcookie', 'credentials', 'password', 'passwd',
    'apikey', 'secret', 'apisecret', 'lansecret', 'lankey', 'lantoken',
    'radarlankey', 'session', 'sessionid', 'sessiontoken', 'sessioncookie',
    'token', 'accesstoken', 'refreshtoken', 'telegramtoken', 'telegramchat',
}


def _public(value):
    """Descarta campos de credenciales si aparecen en una respuesta JSON."""
    if isinstance(value, dict):
        return {
            key: _public(item) for key, item in value.items()
            if ''.join(c for c in key.lower() if c.isalnum()) not in _SECRET_FIELDS
        }
    if isinstance(value, list):
        return [_public(item) for item in value]
    return value


def _utc():
    return datetime.now(timezone.utc)


def _capture_route(port, route):
    # No URL externa, proxy de entorno, navegación, cookies ni redirecciones.
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
    code = None
    try:
        connection.request('GET', route, headers={'Accept': 'application/json'})
        with connection.getresponse() as response:
            code = response.status
            if code != 200:
                return {'code': code, 'error': 'http_status'}
            raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                return {'code': code, 'error': 'response_too_large'}
        body = json.loads(raw, parse_constant=_invalid_constant, parse_float=_finite_float)
        if not isinstance(body, dict):
            return {'code': code, 'error': 'invalid_json'}
        return {'code': code, 'json': _public(body)}
    except TimeoutError:
        return {'code': code, 'error': 'timeout'}
    except ConnectionRefusedError:
        return {'code': code, 'error': 'connection_refused'}
    except (ValueError, RecursionError):
        return {'code': code, 'error': 'invalid_json'}
    except (OSError, http.client.HTTPException):
        return {'code': code, 'error': 'connection_or_protocol'}
    finally:
        connection.close()


def _finite_float(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError('non-finite JSON number')
    return value


def _invalid_constant(text):
    raise ValueError('non-finite JSON constant')


def default_output():
    if os.name == 'nt' and os.environ.get('LOCALAPPDATA'):
        return Path(os.environ['LOCALAPPDATA']) / 'ProtoRadar' / 'capturas'
    return Path.home() / '.local' / 'state' / 'ProtoRadar' / 'capturas'


def _write(output, started, capture):
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    stamp = started.strftime('%Y%m%dT%H%M%S.%fZ')
    destination = output / f'captura-{stamp}.json'
    fd, temp_name = tempfile.mkstemp(prefix='.captura-', suffix='.tmp', dir=output)
    temporary = Path(temp_name)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as stream:
            json.dump(capture, stream, ensure_ascii=False, allow_nan=False, indent=2)
            stream.write('\n')
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
    return destination


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', required=True, type=int, help='Puerto local en el que escucha el Radar.')
    parser.add_argument('--output-dir', type=Path, default=default_output(),
                        help='Carpeta privada fuera del repo; opcional.')
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error('--port debe estar entre 1 y 65535')
    started = _utc()
    routes = {route: _capture_route(args.port, route) for route in ROUTES}
    ok = all('error' not in result for result in routes.values())
    capture = {
        'schema': 1, 'started_utc': started.isoformat(), 'finished_utc': _utc().isoformat(),
        'ok': ok, 'routes': routes,
    }
    try:
        destination = _write(args.output_dir, started, capture)
    except OSError:
        print('No se pudo guardar la captura local.', file=sys.stderr)
        return 2
    print(destination)
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
