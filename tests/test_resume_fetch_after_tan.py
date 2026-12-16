import datetime
from decimal import Decimal

import pytest

from fints.client import FinTS3PinTanClient, NeedRetryResponse, NeedTANResponse
from fints.exceptions import FinTSClientError
from fints.segments.statement import HKKAZ7


@pytest.fixture
def make_client(fints_server, monkeypatch):
    # The test bank asks for a TAN to fetch the transactions of 1999
    monkeypatch.setattr(
        FinTS3PinTanClient,
        '_need_twostep_tan_for_segment',
        lambda self, seg: seg.header.type == 'HKKAZ',
    )

    def make_client(from_data=None):
        return FinTS3PinTanClient(
            '12345678',
            'test1',
            '1234',
            fints_server,
            from_data=from_data,
            product_id="TEST-123", product_version="1.2.3",
        )

    return make_client


def test_fetch_tan_same_client(make_client):
    client = make_client()
    with client:
        accounts = client.get_sepa_accounts()
        challenge = client.get_transactions(accounts[0], datetime.date(1999, 1, 1))
        assert isinstance(challenge, NeedTANResponse)

        transactions = client.send_tan(challenge, '123456')

        assert len(transactions) == 3
        assert client._standing_dialog.touchdown_fetch is None


def test_fetch_tan_other_client(make_client):
    """The TAN arrives in another process, e.g. in the next request of a web
    app: the fetch is continued by a client restored from the stored data,
    up to its last touchdown"""
    client = make_client()
    with client:
        accounts = client.get_sepa_accounts()
        challenge = client.get_transactions(accounts[0], datetime.date(1999, 1, 1))
        assert isinstance(challenge, NeedTANResponse)
        dialog_data = client.pause_dialog()
    client_data = client.deconstruct(including_private=True)
    challenge_data = challenge.get_data()

    client = make_client(from_data=client_data)
    with client.resume_dialog(dialog_data):
        challenge = NeedRetryResponse.from_data(challenge_data)
        transactions = client.send_tan(challenge, '123456')

    assert [t.data['amount'].amount for t in transactions] == [
        Decimal('182.34'), Decimal('100.03'), Decimal('100.00'),
    ]


def test_fetch_tan_other_client_callable(make_client):
    """A callable as response processor is not stored with the dialog: the
    fetch can not be continued by another client, which says so"""
    client = make_client()
    with client:
        accounts = client.get_sepa_accounts()
        challenge = client._fetch_with_touchdowns(
            client._standing_dialog,
            lambda touchdown: HKKAZ7(
                account=HKKAZ7._fields['account'].type.from_sepa_account(accounts[0]),
                all_accounts=False,
                date_start=datetime.date(1999, 1, 1),
                touchdown_point=touchdown,
            ),
            lambda responses: responses,
            'HIKAZ',
        )
        assert isinstance(challenge, NeedTANResponse)
        dialog_data = client.pause_dialog()
    client_data = client.deconstruct(including_private=True)

    client = make_client(from_data=client_data)
    with client.resume_dialog(dialog_data):
        with pytest.raises(FinTSClientError, match="not known to the dialog"):
            client.send_tan(challenge, '123456')
