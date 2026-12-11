"""Validation of the microscope and model interchange."""
import re
from .contracts import MAX_PIECE_CELLS, Piece

_NAMES = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,59}\Z')


def identifier(raw, field):
    if not isinstance(raw, str) or not _NAMES.fullmatch(raw):
        raise ValueError(f'{field} requires an identifier')
    return raw


def count(raw, field, low, high):
    if type(raw) is not int or not low <= raw <= high:
        raise ValueError(f'{field} outside supported bounds [{low}, {high}]')
    return raw


def collection(raw, field, low, high):
    if not isinstance(raw, list) or not low <= len(raw) <= high:
        raise ValueError(f'{field} requires {low} to {high} entries')
    return raw


def object_of(raw, required, optional=()):
    if not isinstance(raw, dict):
        raise ValueError('expected an object')
    missing = set(required) - raw.keys()
    unexpected = raw.keys() - set(required) - set(optional)
    if missing:
        raise ValueError(f'field {min(missing)} required')
    if unexpected:
        raise ValueError(f'field {min(unexpected)} not recognized')
    return raw


def piece_from(raw):
    object_of(raw, ('id', 'stage', 'cells', 'order'))
    cells = tuple(count(value, 'gray cell', 1, 255)
                  for value in collection(raw['cells'], 'cells', 1, MAX_PIECE_CELLS))
    return Piece(identifier(raw['id'], 'piece'), identifier(raw['stage'], 'stage'), cells,
                 count(raw['order'], 'acquisition order', 0, 1_000_000))
