import datetime

import pytest

from fints.client import FinTS3PinTanClient, NeedTANResponse
from fints.exceptions import FinTSClientError
from fints.segments.accounts import HKSPA1


@pytest.fixture
def client(fints_server, monkeypatch):
    # The test bank asks for a TAN to fetch the transactions of 1999
    monkeypatch.setattr(
        FinTS3PinTanClient,
        '_need_twostep_tan_for_segment',
        lambda self, seg: seg.header.type == 'HKKAZ',
    )
    return FinTS3PinTanClient(
        '12345678',
        'test1',
        '1234',
        fints_server,
        product_id="TEST-123", product_version="1.2.3",
    )


def test_fetch_tan_rejected(client):
    """The bank rejects the TAN of a fetch without closing the dialog: its
    error is raised, instead of a result without transactions"""
    with client:
        accounts = client.get_sepa_accounts()
        challenge = client.get_transactions(accounts[0], datetime.date(1999, 1, 1))
        assert isinstance(challenge, NeedTANResponse)

        with pytest.raises(FinTSClientError, match="9941 TAN ungültig"):
            client.send_tan(challenge, '654321')

        assert client._standing_dialog.touchdown_fetch is None


def test_fetch_tan_accepted(client):
    with client:
        accounts = client.get_sepa_accounts()
        challenge = client.get_transactions(accounts[0], datetime.date(1999, 1, 1))

        assert len(client.send_tan(challenge, '123456')) == 3


def test_fetch_without_transactions(client):
    """No answer to the command and no error: an empty result as before"""
    with client:
        dialog = client._standing_dialog
        dialog.touchdown_fetch = {
            'responses': [], 'counter': 1, 'args': ('HIKAZ',), 'kwargs': {},
            'response_processor': '_response_handler_unchanged',
        }
        command_seg = HKSPA1()
        response = dialog.send(command_seg)

        assert client._continue_fetch_with_touchdowns(command_seg, response) == []
