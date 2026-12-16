from types import SimpleNamespace

import pytest

from fints.client import FinTS3PinTanClient
from fints.exceptions import FinTSClientError


def _client():
    return FinTS3PinTanClient(
        '12345678', 'test1', '1234', 'https://fints.example.com/',
        product_id='TEST-123', product_version='1.2.3',
    )


def test_9010_order_rejected():
    """In an initialized dialog, 9010 rejects an order: the bank's text is
    raised, not the hint about the bank identifier"""
    dialog = SimpleNamespace(open=True, need_init=False)
    response = SimpleNamespace(code='9010', text='Ungültiger Wert in Pain Nachricht.', parameters=[])
    with pytest.raises(FinTSClientError, match='^9010 Ungültiger Wert in Pain Nachricht.$'):
        _client()._process_response(dialog, None, response)


def test_9010_dialog_initialization():
    """During the dialog initialization, 9010 still means the BPD could not
    be fetched"""
    dialog = SimpleNamespace(open=True, need_init=True)
    response = SimpleNamespace(code='9010', text='Fehler', parameters=[])
    with pytest.raises(FinTSClientError, match='could not fetch BPD'):
        _client()._process_response(dialog, None, response)
