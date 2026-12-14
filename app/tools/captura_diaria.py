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
EPISODE_PAGE_SIZE = 500
MAX_EPISODE_PAGES = 100
MAX_EPISODE_BYTES = 32 * 1024 * 1024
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


def _capture_route(port, route, *, max_bytes=MAX_BYTES, with_bytes=False):
    # No URL externa, proxy de entorno, navegación, cookies ni redirecciones.
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
    code = None
    try:
        connection.request('GET', route, headers={'Accept': 'application/json'})
        with connection.getresponse() as response:
            code = response.status
            if code != 200:
                return {'code': code, 'error': 'http_status'}
            raw = response.read(max_bytes + 1)
            if len(raw) > max_bytes:
                return {'code': code, 'error': 'response_too_large'}
        body = json.loads(raw, parse_constant=_invalid_constant, parse_float=_finite_float)
        if not isinstance(body, dict):
            return {'code': code, 'error': 'invalid_json'}
        result = {'code': code, 'json': _public(body)}
        if with_bytes:
            result['received_bytes'] = len(raw)
        return result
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


def _capture_episodes(port):
    route = '/api/episodes'
    merged = {'episodes': [], 'complete': False}
    report = {'code': None, 'json': merged}
    seen = set()
    remaining = MAX_EPISODE_BYTES

    def incomplete(error, offset, code):
        report.update(error=error, failed_offset=offset, failed_code=code)
        return report

    for page in range(MAX_EPISODE_PAGES):
        offset = page * EPISODE_PAGE_SIZE
        if not remaining:
            return incomplete('episodes_bytes_limit', offset, None)
        response = _capture_route(
            port, f'{route}?limit={EPISODE_PAGE_SIZE}&offset={offset}',
            max_bytes=min(MAX_BYTES, remaining), with_bytes=True,
        )
        if page == 0:
            report['code'] = response['code']
        if 'error' in response:
            error = response['error']
            if error == 'response_too_large' and remaining <= MAX_BYTES:
                error = 'episodes_bytes_limit'
            return incomplete(error, offset, response['code'])
        remaining -= response['received_bytes']
        body = response['json']
        total = body.get('total')
        rows = body.get('episodes')
        if type(total) is not int or total < 0 or not isinstance(rows, list):
            return incomplete('episodes_invalid_page', offset, response['code'])
        if page == 0:
            merged.update({key: value for key, value in body.items()
                           if key not in ('episodes', 'complete')})
        elif total != merged['total']:
            return incomplete('episodes_total_changed', offset, response['code'])
        elif any(body.get(key) != merged.get(key) for key in ('schema', 'data_mode')):
            return incomplete('episodes_page_metadata_changed', offset, response['code'])
        if len(rows) != min(EPISODE_PAGE_SIZE, total - offset):
            return incomplete('episodes_inconsistent_page_size', offset, response['code'])
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get('id'), str) or not row['id']:
                return incomplete('episodes_invalid_id', offset, response['code'])
            if row['id'] in seen:
                return incomplete('episodes_duplicate_id', offset, response['code'])
            seen.add(row['id'])
            merged['episodes'].append(row)
        if len(merged['episodes']) == total:
            merged['complete'] = True
            return report

    return incomplete('episodes_pages_limit', MAX_EPISODE_PAGES * EPISODE_PAGE_SIZE, None)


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


def _write_evaluation(output, started, routes):
    stamp = started.strftime('%Y%m%dT%H%M%SZ')
    destination = output / stamp
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    # Stage outside the scanned directory so the evaluator never sees half a pair.
    with tempfile.TemporaryDirectory(prefix='.radar-pair-', dir=output.parent) as work:
        staging = Path(work) / stamp
        staging.mkdir(mode=0o700)
        for name in ('episodes', 'results'):
            payload = routes[f'/api/{name}']['json']
            with (staging / f'{name}.json').open(
                    'x', encoding='utf-8', newline='\n') as stream:
                json.dump(payload, stream, ensure_ascii=False, allow_nan=False, indent=2)
                stream.write('\n')
        staging.rename(destination)
    return destination


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', required=True, type=int, help='Puerto local en el que escucha el Radar.')
    parser.add_argument('--output-dir', type=Path, default=default_output(),
                        help='Carpeta privada fuera del repo; opcional.')
    parser.add_argument('--formato-evaluacion', action='store_true',
                        help='Guarda además el par JSON para evaluación si la captura está completa.')
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error('--port debe estar entre 1 y 65535')
    started = _utc()
    routes = {
        route: (_capture_episodes(args.port) if route == '/api/episodes'
                else _capture_route(args.port, route))
        for route in ROUTES
    }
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
    if args.formato_evaluacion and ok and routes['/api/episodes']['json']['complete'] is True:
        try:
            _write_evaluation(args.output_dir.resolve(), started, routes)
        except OSError as exc:
            capture['evaluation_export_error'] = (
                'destination_exists' if isinstance(exc, FileExistsError) else 'write_failed'
            )
            try:
                _write(args.output_dir, started, capture)
            except OSError:
                pass  # The first diagnostic file still exists.
            print('No se pudo guardar el par de evaluación; se conservó la captura.', file=sys.stderr)
            return 2
    print(destination)
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
