"""Copia, verificación y restauración local de SQLite sin sobrescribir."""

import argparse
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from time import monotonic

SIDECARS = ('-wal', '-shm', '-journal')
BUSY_SECONDS = 5


def _readonly(path):
    path = Path(path).resolve(strict=True)
    if not path.is_file() or path.stat().st_size < 100:
        raise ValueError('El origen no es un archivo SQLite válido.')
    # mode=ro consulta el WAL; immutable=1 podría omitir datos confirmados.
    return sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=BUSY_SECONDS)


def verificar(path):
    with closing(_readonly(path)) as db:
        if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
            raise ValueError('PRAGMA integrity_check detectó daños en la base.')


def _require_new(path):
    for suffix in ('', *SIDECARS):
        if os.path.lexists(str(path) + suffix):
            raise FileExistsError(f'Ya existe el destino o un archivo auxiliar: {path}{suffix}')


def copiar(origen, destino):
    destino = Path(destino)
    # Resuelve el directorio, no el nombre: también rechazamos enlaces rotos.
    destino = destino.parent.resolve(strict=True) / destino.name
    _require_new(destino)
    with closing(_readonly(origen)) as source, TemporaryDirectory(
        dir=destino.parent, prefix='.respaldo-'
    ) as directory:
        snapshot = Path(directory) / 'snapshot.sqlite'
        with closing(sqlite3.connect(snapshot, timeout=BUSY_SECONDS)) as target:
            deadline = monotonic() + BUSY_SECONDS

            def progress(status, remaining, total):
                if status != sqlite3.SQLITE_DONE and monotonic() >= deadline:
                    raise TimeoutError('La copia no pudo completarse a tiempo; inténtalo de nuevo.')

            source.backup(target, pages=256, progress=progress, sleep=0.05)
            # Exporta un único archivo autónomo, incluso si el origen usa WAL.
            if target.execute('PRAGMA journal_mode=DELETE').fetchone() != ('delete',):
                raise ValueError('No se pudo preparar una copia independiente del WAL.')
        verificar(snapshot)
        with snapshot.open('r+b') as handle:
            os.fsync(handle.fileno())
        _require_new(destino)
        # La publicación atómica por enlace falla si otro proceso creó el destino.
        # No recurrir a replace ni a una escritura que exponga un archivo parcial.
        os.link(snapshot, destino)


def restaurar(respaldo, destino):
    copiar(respaldo, destino)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='accion', required=True)
    copy = commands.add_parser('copiar', help='copia en caliente a una ruta nueva')
    copy.add_argument('origen')
    copy.add_argument('destino')
    check = commands.add_parser('verificar', help='comprueba la integridad de SQLite')
    check.add_argument('archivo')
    restore = commands.add_parser('restaurar', help='restaura a una ruta nueva')
    restore.add_argument('respaldo')
    restore.add_argument('destino')
    args = parser.parse_args(argv)
    try:
        if args.accion == 'copiar':
            copiar(args.origen, args.destino)
        elif args.accion == 'verificar':
            verificar(args.archivo)
        else:
            restaurar(args.respaldo, args.destino)
    except (OSError, ValueError, sqlite3.Error) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1
    print('OK: PRAGMA integrity_check')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

