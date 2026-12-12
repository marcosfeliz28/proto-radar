"""Servidor HTTP local de solo lectura: panel estático y API JSON."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import logging
import math
import os
import re
import secrets
import socket
import stat
import sys
import threading
import time
import urllib.parse
from http.cookies import CookieError, SimpleCookie
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__
from .analysis import BLOCKED, CONFIRMED, WATCH
from .config import Config, ConfigError, WEB, lan_address, private_lan
from .storage import CATEGORIES

log = logging.getLogger('radar.http')
STATIC = {
    '/': ('next/index.html', 'text/html; charset=utf-8'),
    '/app.js': ('next/app.js', 'text/javascript; charset=utf-8'),
    '/style.css': ('next/style.css', 'text/css; charset=utf-8'),
    '/clasico/': ('index.html', 'text/html; charset=utf-8'),
    '/clasico/app.js': ('app.js', 'text/javascript; charset=utf-8'),
    '/clasico/style.css': ('style.css', 'text/css; charset=utf-8'),
    '/next/app.js': ('next/app.js', 'text/javascript; charset=utf-8'),
    '/next/style.css': ('next/style.css', 'text/css; charset=utf-8'),
    '/favicon.svg': ('favicon.svg', 'image/svg+xml'),
}
SECURITY_HEADERS = {
    'Content-Security-Policy': "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
                               "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    'X-Content-Type-Options': 'nosniff',
    'X-Frame-Options': 'DENY',
    'Referrer-Policy': 'no-referrer',
    'Cross-Origin-Resource-Policy': 'same-origin',
    'Cross-Origin-Opener-Policy': 'same-origin',
    'Permissions-Policy': 'camera=(), microphone=(), geolocation=(), payment=()',
}
CSV_COLUMNS = ('symbol', 'status', 'score', 'grade', 'candle', 'live', 'stop', 'riskpct', 'day', 'h1', 'h4',
               'rsi', 'rvol', 'pull', 'funding', 'oi', 'spread', 'taker')


LAN_COOKIE = 'proto_radar_lan'
LAN_TTL = 7 * 24 * 60 * 60
LAN_LOGIN = '/next/login'
LAN_LOGIN_SCRIPT = '/next/lan-login.js'
LAN_MAX_BODY = 16_384


def _windows_lan_key_fd(path, create):
    # ACL protegida desde la creación: ACE única para OWNER RIGHTS (Windows).
    # En aperturas posteriores se verifica el descriptor del mismo handle.
    import ctypes as c
    import msvcrt
    from ctypes import wintypes as w

    class SecurityAttributes(c.Structure):
        _fields_ = [('length', w.DWORD), ('descriptor', c.c_void_p), ('inherit', w.BOOL)]

    k = c.WinDLL('kernel32', use_last_error=True)
    a = c.WinDLL('advapi32', use_last_error=True)

    def bind(dll, name, result, *args):
        fn = getattr(dll, name)
        fn.restype, fn.argtypes = result, args
        return fn

    release = bind(k, 'LocalFree', w.HLOCAL, w.HLOCAL)
    close = bind(k, 'CloseHandle', w.BOOL, w.HANDLE)
    open_file = bind(k, 'CreateFileW', w.HANDLE, w.LPCWSTR, w.DWORD, w.DWORD,
                     c.POINTER(SecurityAttributes), w.DWORD, w.DWORD, w.HANDLE)
    parse = bind(a, 'ConvertStringSecurityDescriptorToSecurityDescriptorW', w.BOOL,
                 w.LPCWSTR, w.DWORD, c.POINTER(c.c_void_p), c.POINTER(w.DWORD))
    get_security = bind(a, 'GetSecurityInfo', w.DWORD, w.HANDLE, w.DWORD, w.DWORD,
                        c.c_void_p, c.c_void_p, c.c_void_p, c.c_void_p, c.POINTER(c.c_void_p))
    render = bind(a, 'ConvertSecurityDescriptorToStringSecurityDescriptorW', w.BOOL,
                  c.c_void_p, w.DWORD, w.DWORD, c.POINTER(w.LPWSTR), c.POINTER(w.DWORD))
    owner_only = 'D:P(A;;FA;;;OW)'
    descriptor = c.c_void_p()
    access = 0x40000000 if create else 0x80020000  # GENERIC_WRITE / GENERIC_READ + READ_CONTROL
    if create and not parse(owner_only, 1, c.byref(descriptor), None):
        raise c.WinError(c.get_last_error())
    try:
        attrs = SecurityAttributes(c.sizeof(SecurityAttributes), descriptor, False) if create else None
        handle = open_file(str(path), access, 1, c.byref(attrs) if attrs else None,
                           1 if create else 3, 0x00200080, None)  # no sigue reparse points
        if handle == c.c_void_p(-1).value:
            err = c.get_last_error()
            if err in (80, 183):
                raise FileExistsError()
            raise c.WinError(err)
    finally:
        if descriptor:
            release(descriptor)
    try:
        if not create:
            descriptor = c.c_void_p()
            result = get_security(handle, 1, 4, None, None, None, None, c.byref(descriptor))
            if result:
                raise c.WinError(result)
            try:
                acl = w.LPWSTR()
                if not render(descriptor, 1, 4, c.byref(acl), None):
                    raise c.WinError(c.get_last_error())
                try:
                    if acl.value != owner_only:
                        raise ConfigError('La clave LAN no tiene un ACL exclusivo del propietario')
                finally:
                    release(c.cast(acl, w.HLOCAL))
            finally:
                release(descriptor)
        return msvcrt.open_osfhandle(handle, os.O_BINARY | (os.O_WRONLY if create else os.O_RDONLY))
    except BaseException:
        close(handle)
        raise


def _lan_key(cfg):
    if cfg.lan_key:
        return cfg.lan_key.encode('utf-8')
    path = Path(cfg.db_path).resolve().parent / '.env.radar-lan-key'
    if os.name == 'nt':
        open_key = lambda create: _windows_lan_key_fd(path, create)
    else:
        def open_key(create):
            flags = os.O_NOFOLLOW | os.O_NONBLOCK
            if create:
                return os.open(path, flags | os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            return os.open(path, flags | os.O_RDONLY)
    try:
        fd = open_key(True)
    except FileExistsError:
        pass
    else:
        key = secrets.token_urlsafe(24).encode('ascii')
        with os.fdopen(fd, 'wb') as file:
            file.write(key)
        return key
    with os.fdopen(open_key(False), 'rb') as file:
        meta = os.fstat(file.fileno())
        if (not stat.S_ISREG(meta.st_mode) or
                (os.name != 'nt' and (meta.st_uid != os.geteuid() or meta.st_mode & 0o077))):
            raise ConfigError('El archivo de clave LAN debe ser privado y del propietario')
        key = file.read(64)
        if not re.fullmatch(rb'[A-Za-z0-9_-]{32}', key):
            raise ConfigError('Archivo de clave LAN incompleto o inválido')
        return key


def _format_host(addr, port):
    return f'[{addr}]:{port}' if addr.version == 6 else f'{addr}:{port}'


class _LanAccess:
    def __init__(self, cfg, clock):
        self.key = _lan_key(cfg)
        self.clock = clock
        self.failures = {}
        self.sessions = {}
        self.lock = threading.Lock()

    def authorized(self, peer, header):
        cookies = SimpleCookie()
        try:
            cookies.load(header)
        except CookieError:
            return False
        token = cookies.get(LAN_COOKIE)
        if not token:
            return False
        with self.lock:
            session = self.sessions.get(token.value)
            return session is not None and session[0] == peer and self.clock() < session[1]

    def authenticate(self, peer, submitted):
        with self.lock:
            now = self.clock()
            self.failures = {addr: state for addr, state in self.failures.items() if state[1] > now}
            count, until = self.failures.get(peer, (0, 0))
            if count >= 5:
                return 429, max(1, math.ceil(until - now)), None
            if not secrets.compare_digest(self.key, submitted):
                if len(self.failures) < 4096 or peer in self.failures:
                    self.failures[peer] = (count + 1, now + 60)
                else:
                    # Saturación: no aceptar nuevos intentos hasta liberar una entrada.
                    return 429, 60, None
                return 401, None, None
            self.failures.pop(peer, None)
            self.sessions = {token: session for token, session in self.sessions.items() if session[1] > now}
            if len(self.sessions) >= 128:
                self.sessions.pop(next(iter(self.sessions)))
            token = secrets.token_urlsafe(32)
            self.sessions[token] = (peer, now + LAN_TTL)
            return 204, None, token

    def announce(self, host, port):
        bound = lan_address(host)
        addresses = {bound} if private_lan(bound) else set()
        if not addresses:
            family = socket.AF_INET if host == '0.0.0.0' else socket.AF_UNSPEC
            try:
                infos = socket.getaddrinfo(socket.gethostname(), None, family, socket.SOCK_STREAM)
            except OSError:
                infos = []
            for info in infos:
                raw_host = info[4][0]
                addr = lan_address(raw_host)
                # Se prefiere una IP del Wi-Fi a una URL IPv6 con ámbito obligatorio.
                if private_lan(addr) and not (addr.version == 6 and addr.is_link_local):
                    addresses.add(addr)
        print('Modo LAN: HTTP sin cifrar. Solo Wi-Fi privado; no abras puertos del router.', flush=True)
        for addr in sorted(addresses, key=lambda a: (a.version, int(a))):
            if addr.version == 6 and addr.is_link_local:
                continue
            print(f'Panel para el iPhone: http://{_format_host(addr, port)}/', flush=True)
        if not any(a.version == 4 or not a.is_link_local for a in addresses):
            print(f'No se detectó IP para el iPhone; consulta ipconfig (Wi-Fi), puerto {port}.', flush=True)
        if sys.stdout.isatty():
            print(f'Clave LAN (solo consola): {self.key.decode("utf-8")}', flush=True)
        else:
            print('Clave LAN oculta: arranca en una consola interactiva, sin redirigir la salida.', flush=True)



class BadRequest(ValueError):
    pass


def _int(query, name, default, low, high):
    raw = query.get(name, [None])[0]
    if raw is None or raw == '':
        return default
    try:
        value = int(raw)
    except ValueError:
        raise BadRequest(f'{name} inválido') from None
    if not low <= value <= high:
        raise BadRequest(f'{name} fuera de rango')
    return value


def csv_cell(value):
    """Neutraliza fórmulas al abrir el CSV en una hoja de cálculo."""
    text = '' if value is None else str(value)
    stripped = text.lstrip()
    prefix = text[:len(text) - len(stripped)]
    control_prefix = any(char in '\t\r\n' for char in prefix)
    formula_prefix = stripped[:1] in ('=', '+', '-', '@', '＝', '＋', '－', '＠') and not _is_number(stripped)
    return "'" + text if control_prefix or formula_prefix else text


def _is_number(text):
    try:
        float(text)
        return True
    except ValueError:
        return False


def history_filters(query):
    status = query.get('status', [''])[0]
    if status and status not in (CONFIRMED, WATCH, BLOCKED):
        raise BadRequest('status inválido')
    symbol = query.get('symbol', [''])[0].upper()[:20]
    if symbol and not symbol.isalnum():
        raise BadRequest('symbol inválido')
    return dict(symbol=symbol or None, status=status or None,
                since=_int(query, 'since', None, 0, 10 ** 14),
                min_score=_int(query, 'min_score', None, 0, 100))


def make_handler(scanner, store, port, cfg=None, lan=None):
    cfg = cfg or getattr(scanner, 'cfg', None) or Config()
    api_host = urllib.parse.urlparse(cfg.api_base).hostname
    data_mode = 'simulated' if api_host in ('localhost', '127.0.0.1', '::1') else 'live'
    allowed_hosts = {f'{h}:{port}' for h in ('127.0.0.1', 'localhost', '[::1]')}
    if port == 80:
        allowed_hosts |= {'127.0.0.1', 'localhost', '[::1]'}
    interface = lan_address(cfg.host)
    static_cache = {}
    instance_id = secrets.token_hex(16)  # distinto incluso tras reinicios en el mismo segundo

    def market_now_ms():
        state = scanner.snapshot()
        market_ms = state.get('server_now_ms')
        if market_ms is None:
            market_ms = time.time() * 1000 + state.get('clock_offset_ms', 0)
        return int(market_ms)

    def static(path):
        name, mime = STATIC[path]
        file = WEB / name
        mtime = file.stat().st_mtime_ns
        cached = static_cache.get(path)
        if not cached or cached[0] != mtime:
            data = file.read_bytes()
            if path == '/':
                # El panel servido por el radar nunca debe recurrir a fixtures.
                data = data.replace(b'<html ', b'<html data-radar-api="true" ', 1)
            cached = (mtime, data, '"' + hashlib.sha256(data).hexdigest()[:16] + '"')
            static_cache[path] = cached
        return cached[1], mime, cached[2]

    class Handler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'
        server_version = 'ProtoRadar'
        sys_version = ''
        timeout = 15  # corta clientes lentos en lugar de retener hilos

        def log_message(self, fmt, *args):
            if lan is None:
                log.debug('%s %s', self.address_string(), fmt % args)

        def reply(self, code, data, mime='application/json', etag=None, extra=None):
            if etag and self.headers.get('If-None-Match') == etag:
                code, data = 304, b''
            self.send_response(code)
            if code != 304:
                self.send_header('Content-Type', mime)
                self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-cache' if etag else 'no-store')
            if etag:
                self.send_header('ETag', etag)
            for key, value in {**SECURITY_HEADERS, **(extra or {})}.items():
                self.send_header(key, value)
            self.end_headers()
            if self.command != 'HEAD' and code != 304:
                self.wfile.write(data)

        def error(self, code, message, extra=None):
            self.reply(code, json.dumps({'error': message}).encode(), extra=extra)

        def send_error(self, code, message=None, explain=None):
            if lan is None or self.request_version == 'HTTP/0.9':
                return super().send_error(code, message, explain)
            self.close_connection = True
            self.error(code, 'Petición HTTP rechazada', extra={'Connection': 'close'})

        def handle_expect_100(self):
            if lan is None:
                return super().handle_expect_100()
            self.send_error(417)
            return False

        def address_on_server(self):
            return self.connection.getsockname()[0]

        def lan_gate(self):
            if not super().parse_request():
                return False
            peer = lan_address(self.client_address[0])
            if peer is None or not (peer.is_loopback or private_lan(peer)):
                self.send_error(403)
                return False
            host = self.headers.get('Host', '').lower()
            local = lan_address(self.address_on_server())
            if (len(self.headers.get_all('Host', [])) != 1 or
                    (host not in allowed_hosts and not
                     (private_lan(local) and host == _format_host(local, port)))):
                self.send_error(403)
                return False
            if private_lan(interface) and not (local == interface or local.is_loopback):
                self.send_error(403)
                return False
            # El «Host» reservado para loopback no describe conexiones LAN.
            if host in allowed_hosts and not local.is_loopback:
                self.send_error(403)
                return False
            self.lan_peer = peer
            if peer.is_loopback or lan.authorized(peer, self.headers.get('Cookie', '')):
                return True
            if self.command in ('GET', 'HEAD') and self.path in (LAN_LOGIN, LAN_LOGIN_SCRIPT):
                return True
            if self.command == 'POST' and self.path == LAN_LOGIN:
                return True
            self.close_connection = True
            headers = {'Connection': 'close'}
            if (urllib.parse.urlparse(self.path).path in ('/', '/next', '/next/', '/clasico', '/clasico/')
                    and self.command in ('GET', 'HEAD')):
                self.reply(401, (WEB / 'next/lan-login.html').read_bytes(),
                           'text/html; charset=utf-8', extra=headers)
            else:
                self.error(401, 'Hace falta una sesión LAN', extra=headers)
            return False

        def lan_login(self):
            self.close_connection = True
            headers = {'Connection': 'close'}
            host = self.headers.get('Host', '')
            if (self.headers.get_all('Origin', []) != [f'http://{host.lower()}'] or
                    self.headers.get_all('Content-Type', []) != ['application/x-www-form-urlencoded'] or
                    self.headers.get_all('Transfer-Encoding', [])):
                return self.error(403, 'Formulario LAN no permitido', extra=headers)
            lengths = self.headers.get_all('Content-Length', [])
            if len(lengths) != 1 or not re.fullmatch(r'[0-9]{1,5}', lengths[0]):
                return self.error(400, 'Formulario LAN inválido', extra=headers)
            n = int(lengths[0])
            if not 0 < n <= LAN_MAX_BODY:
                return self.error(400, 'Formulario LAN inválido', extra=headers)
            raw = self.rfile.read(n)
            if len(raw) != n:
                return self.error(400, 'Formulario LAN inválido', extra=headers)
            try:
                fields = urllib.parse.parse_qs(raw.decode('ascii'), keep_blank_values=True,
                                               strict_parsing=True, max_num_fields=1, errors='strict')
                submitted, = fields['key']
            except (ValueError, KeyError):
                return self.error(400, 'Formulario LAN inválido', extra=headers)
            code, retry, token = lan.authenticate(self.lan_peer, submitted.encode('utf-8'))
            if code == 429:
                headers['Retry-After'] = str(retry)
                return self.error(429, 'Demasiados intentos; vuelve en un minuto', extra=headers)
            if code == 401:
                return self.error(401, 'Clave incorrecta', extra=headers)
            headers['Set-Cookie'] = (f'{LAN_COOKIE}={token}; Path=/; Max-Age={LAN_TTL}; '
                                     'HttpOnly; SameSite=Strict')
            return self.reply(204, b'', extra=headers)



        def route(self):
            # Anti DNS-rebinding: solo se atienden peticiones dirigidas a localhost.
            if lan is None and (len(self.headers.get_all('Host', [])) != 1 or
                                self.headers.get('Host', '').lower() not in allowed_hosts):
                return self.error(403, 'Host no permitido')
            url = urllib.parse.urlparse(self.path)
            path, query = url.path, urllib.parse.parse_qs(url.query)
            if lan is not None:
                if self.path == LAN_LOGIN:
                    return self.reply(200, (WEB / 'next/lan-login.html').read_bytes(), 'text/html; charset=utf-8')
                if self.path == LAN_LOGIN_SCRIPT:
                    return self.reply(200, (WEB / 'next/lan-login.js').read_bytes(), 'text/javascript; charset=utf-8')
            # Leave the fragment out of Location: browsers inherit the bookmark fragment.
            if path in ('/next', '/next/', '/clasico'):
                target = '/clasico/' if path == '/clasico' else '/'
                return self.reply(307, b'', extra={'Location': target})
            if path in STATIC:
                return self.reply(200, *static(path))
            if path == '/api/state':
                state = scanner.snapshot()
                # El reloj viaja en una cabecera renovada también en 304. No
                # cambia el cuerpo/versionado protegido por el ETag fuerte.
                market_ms = state.pop('server_now_ms', None)
                if market_ms is None:
                    market_ms = time.time() * 1000 + state.get('clock_offset_ms', 0)
                return self.reply(200, json.dumps(state).encode(), etag=f'"s{instance_id}-{state["version"]}"',
                                  extra={'X-Radar-Market-Time-Ms': str(int(market_ms))})
            if path == '/health':
                s = scanner.snapshot()
                clock = getattr(getattr(scanner, 'client', None), 'clock', time.time)
                now = clock()
                age = None if s['updated'] is None else round(now - s['updated'], 1)
                db_ok = store.healthy()
                active = s['status'] in ('Conectado', 'Parcial') and s.get('pause_until', 0) <= now
                ok = db_ok and active and age is not None and 0 <= age < 3 * s['interval'] + 60
                body = dict(ok=ok, status=s['status'], age_seconds=age, version=__version__, db=db_ok,
                            used_weight_1m=s.get('used_weight_1m'), pause_until=s.get('pause_until'),
                            api_requests=s.get('api_requests'), api_errors=s.get('api_errors'),
                            uptime_seconds=round(now - s['started']))
                for name in ('data_requests_5m', 'data_limit_5m', 'data_window_seconds',
                             'data_remaining_5m', 'data_reset_at', 'data_quota_persisted', 'data_quota_scope',
                             'transport_mode', 'transport_connect_attempts', 'transport_connections',
                             'transport_reused_requests', 'transport_reconnects', 'transport_proxy',
                             'tracking_requests', 'tracking_deferred', 'tracking_request_budget',
                             'clock_offset_ms', 'api_paused'):
                    if name in s:
                        body[name] = s[name]
                return self.reply(200 if ok else 503, json.dumps(body).encode())
            if path == '/api/history':
                rows = store.history(limit=_int(query, 'limit', 100, 1, 500),
                                     offset=_int(query, 'offset', 0, 0, 10 ** 6), **history_filters(query))
                return self.reply(200, json.dumps(rows).encode())
            if path == '/api/history.csv':
                out = io.StringIO()
                writer = csv.writer(out)
                writer.writerow(CSV_COLUMNS + ('reasons', 'blocks', 'targets'))
                for r in store.history(limit=5000, **history_filters(query)):
                    writer.writerow([csv_cell(r.get(c)) for c in CSV_COLUMNS]
                                    + [csv_cell(' | '.join(map(str, r.get(c) or []))) for c in ('reasons', 'blocks', 'targets')])
                return self.reply(200, out.getvalue().encode('utf-8-sig'), 'text/csv; charset=utf-8',
                                  extra={'Content-Disposition': 'attachment; filename="proto-radar-historial.csv"'})
            if path == '/api/stats':
                return self.reply(200, json.dumps(store.stats()).encode())
            if path == '/api/outcomes':
                return self.reply(200, json.dumps(store.outcomes(limit=_int(query, 'limit', 100, 1, 500))).encode())
            if path == '/api/episodes':
                category = query.get('category', [None])[0]
                if category is not None and category not in CATEGORIES:
                    raise BadRequest('category inválida')
                symbol = query.get('symbol', [None])[0]
                if symbol is not None:
                    symbol = symbol.upper()
                    if not symbol or len(symbol) > 20 or not symbol.isalnum():
                        raise BadRequest('symbol inválido')
                body = store.episodes_v4(market_now_ms(),
                                         limit=_int(query, 'limit', 100, 1, 500),
                                         offset=_int(query, 'offset', 0, 0, 10 ** 9),
                                         category=category, symbol=symbol, data_mode=data_mode)
                return self.reply(200, json.dumps(body, allow_nan=False).encode())
            if path == '/api/results':
                since = _int(query, 'since', None, 0, 10 ** 14)
                until = _int(query, 'until', None, 0, 10 ** 14)
                if since is not None and until is not None and since > until:
                    raise BadRequest('since posterior a until')
                body = store.results_v4(market_now_ms(), cfg,
                                        since=since, until=until, data_mode=data_mode)
                return self.reply(200, json.dumps(body, allow_nan=False).encode())
            return self.error(404, 'No encontrado')

        def do_GET(self):
            try:
                self.route()
            except BadRequest as e:
                self.error(400, str(e))
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception:
                if lan is None:
                    log.exception('Error atendiendo %s', self.path.split('?')[0])
                else:
                    log.error('Error interno atendiendo petición LAN')
                try:
                    self.error(500, 'Error interno')
                except OSError:
                    pass

        do_HEAD = do_GET

        def refuse(self):
            self.error(405, 'Solo lectura: método no permitido', extra={'Allow': 'GET, HEAD', 'Connection': 'close'})
            self.close_connection = True

        def do_POST(self):
            if lan is not None and self.path == LAN_LOGIN:
                try:
                    return self.lan_login()
                except (BrokenPipeError, ConnectionResetError, TimeoutError):
                    return
            return self.refuse()

        do_PUT = do_DELETE = do_PATCH = do_OPTIONS = refuse

    if lan is not None:
        Handler.parse_request = Handler.lan_gate
    return Handler


def make_server(cfg, scanner, store, *, clock=time.monotonic):
    lan = _LanAccess(cfg, clock) if cfg.lan else None
    interface = lan_address(cfg.host)
    # El filtro admite la interfaz elegida y conserva la entrada por loopback.
    bind_host = cfg.host
    if lan is not None and private_lan(interface):
        bind_host = '::' if interface.version == 6 else '0.0.0.0'

    class RadarServer(ThreadingHTTPServer):
        def serve_forever(self, poll_interval=0.5):
            if lan is not None:
                lan.announce(cfg.host, self.server_port)
            return super().serve_forever(poll_interval)

    if ':' in bind_host:
        class IPv6Server(RadarServer):
            address_family = socket.AF_INET6

            def server_bind(self):
                if lan is not None and bind_host == '::':
                    self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
                super().server_bind()
        server_type = IPv6Server
    else:
        server_type = RadarServer
    server = server_type((bind_host, cfg.port), make_handler(scanner, store, cfg.port, cfg, lan))
    server.daemon_threads = True
    if cfg.port == 0:
        server.RequestHandlerClass = make_handler(scanner, store, server.server_port, cfg, lan)
    return server
