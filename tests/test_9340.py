from types import SimpleNamespace

import pytest

from fints.client import FinTS3PinTanClient
from fints.exceptions import FinTSClientError, FinTSClientPINError
from fints.utils import Password


def _client():
    return FinTS3PinTanClient(
        '12345678', 'test1', Password('1234'), 'https://fints.example.com/',
        product_id='TEST-123', product_version='1.2.3',
    )


def _response(client, text, need_init=False):
    client._process_response(
        SimpleNamespace(open=True, need_init=need_init), None,
        SimpleNamespace(code='9340', text=text, parameters=[]),
    )


def test_9340_order_rejected():
    """A 9340 rejecting an order in an initialized dialog raises the bank's
    text, the PIN is not blocked"""
    client = _client()
    with pytest.raises(FinTSClientError, match='^9340 Auftrag abgelehnt.$') as error:
        _response(client, 'Auftrag abgelehnt.')
    assert not isinstance(error.value, FinTSClientPINError)
    assert not client.pin.blocked


@pytest.mark.parametrize('text, need_init', [
    ('PIN ungültig', False),
    ('Signatur/PIN-Prüfung fehlgeschlagen.', False),
    ('Auftrag abgelehnt.', True),
])
def test_9340_pin(text, need_init):
    """A 9340 about the PIN, or at the start of the dialog, is still taken as
    a wrong PIN"""
    client = _client()
    with pytest.raises(FinTSClientPINError):
        _response(client, text, need_init)
    assert client.pin.blocked
