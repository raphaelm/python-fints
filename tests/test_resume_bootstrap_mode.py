from datetime import date

import pytest

from fints.client import FinTS3PinTanClient
from fints.exceptions import FinTSSCARequiredError


def make_client(fints_server, from_data=None):
    return FinTS3PinTanClient(
        '12345678',
        'test-sca',
        '1234',
        fints_server,
        from_data=from_data,
        product_id="TEST-123", product_version="1.2.3",
    )


def test_sca_required_in_resumed_dialog(fints_server):
    """A dialog paused e.g. for the TAN of the login is resumed by another
    client, in the next request of a web app: a 9075 response to a command
    raises FinTSSCARequiredError there as well"""
    client = make_client(fints_server)
    with client:
        accounts = client.get_sepa_accounts()
        dialog_data = client.pause_dialog()
    client_data = client.deconstruct(including_private=True)

    client = make_client(fints_server, from_data=client_data)
    with pytest.raises(FinTSSCARequiredError):
        with client.resume_dialog(dialog_data):
            client.get_transactions(accounts[0], date(2026, 10, 1), date(2026, 10, 2))
