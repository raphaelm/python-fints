import pytest

from fints.client import FinTS3PinTanClient
from fints.exceptions import FinTSClientError


def make_client(fints_server, from_data=None):
    return FinTS3PinTanClient(
        '12345678', 'test1', '1234', fints_server,
        from_data=from_data,
        product_id="TEST-123", product_version="1.2.3",
    )


def test_selected_tan_mechanism_not_allowed_any_more(fints_server):
    """A client is restored with a TAN method the bank does not allow for the
    user any more, e.g. after the user changed it at the bank: the bank sends
    the allowed ones (3920) when the dialog is initialized. The error says
    so, instead of "Couldn't establish dialog with bank, Authentication data
    wrong?", and the client knows the allowed methods."""
    client = make_client(fints_server)
    client.fetch_tan_mechanisms()
    # What the client stored while the bank still allowed the method 962
    client.allowed_security_functions = ['962']
    client.set_tan_mechanism('962')
    client_data = client.deconstruct(including_private=True)

    client = make_client(fints_server, from_data=client_data)
    assert client.get_current_tan_mechanism() == '962'
    with pytest.raises(FinTSClientError, match="does not allow the selected TAN method 962.*allows: 942"):
        with client:
            pass
    assert client.allowed_security_functions == ['942']
