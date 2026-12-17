from types import SimpleNamespace

import pytest

from fints.client import FinTS3PinTanClient, NeedTANResponse, NeedVOPResponse
from fints.segments.auth import EVPE, HIVPP1

HITAN = SimpleNamespace(task_reference='REF', challenge='Bitte in der App freigeben')
CONSORSBANK = '76030080'
OTHER_BANK = '12345678'


def answer(hivpp=None, **codes):
    """An answer of the bank with the codes per segment, e.g. HKCCS=['0025']"""
    return SimpleNamespace(
        find_segment_first=lambda query, throw=False: hivpp if query is HIVPP1 else HITAN,
        find_segments=lambda query: [],
        responses=lambda seg: [SimpleNamespace(code=code) for code in codes.get(seg.header.type, [])],
    )


def make_client(mocker, bank_code, *answers):
    client = FinTS3PinTanClient(
        bank_code, 'test1', '1234', 'https://fints.example.com/',
        product_id='TEST-123', product_version='1.2.3',
    )
    dialog = mocker.MagicMock()
    dialog.__enter__.return_value = dialog
    dialog.send.side_effect = list(answers)
    mocker.patch.object(client, '_get_dialog', return_value=dialog)
    mocker.patch.object(client, '_find_vop_format_for_segment',
                        return_value='urn:iso:std:iso:20022:tech:xsd:pain.002.001.10')
    mocker.patch.object(client, '_need_twostep_tan_for_segment', return_value=True)
    mocker.patch.object(
        client, '_get_tan_segment',
        side_effect=lambda *args: SimpleNamespace(header=SimpleNamespace(type='HKTAN')),
    )
    mocker.patch.object(client, 'is_challenge_structured', return_value=False)
    mocker.patch('fints.client.NeedTANResponse._parse_tan_challenge')
    return client, dialog


def sent(dialog, index):
    return [seg.header.type for seg in dialog.send.call_args_list[index].args]


def send_transfer(client, dialog):
    command_seg = SimpleNamespace(header=SimpleNamespace(type='HKCCS'))
    return client._send_pay_with_possible_retry(dialog, command_seg, client._continue_sepa_transfer)


def test_match_only_checked(mocker):
    """Consorsbank only answers the check of a matching payee (0025): the
    transfer is not executed yet. The checked order is sent with the TAN
    segment first, the only order Consorsbank accepts, which asks for the
    confirmation in its answer to the order."""
    match = HIVPP1(vop_id=b'VOP-ID', vop_single_result=EVPE(result='RCVC'))
    client, dialog = make_client(
        mocker, CONSORSBANK,
        answer(match, HKCCS=['0025']),
        answer(HKVPA=['0020'], HKCCS=['0030', '3955']),
        answer(HKTAN=['3956']),
    )
    response = send_transfer(client, dialog)

    assert sent(dialog, 0) == ['HKVPP', 'HKCCS', 'HKTAN']
    assert sent(dialog, 1) == ['HKTAN', 'HKVPA', 'HKCCS']
    assert isinstance(response, NeedTANResponse)
    assert response.decoupled

    # The status poll does not repeat the confirmation of the check
    assert isinstance(client.send_tan(response, ''), NeedTANResponse)
    assert sent(dialog, 2) == ['HKTAN']


def test_mismatch_approved(mocker):
    """A payee which does not match is shown first. Its approval is sent
    with the TAN segment first to Consorsbank, in the order of the
    specification to other banks."""
    for bank_code, expected in (
        (CONSORSBANK, ['HKTAN', 'HKVPA', 'HKCCS']),
        (OTHER_BANK, ['HKVPA', 'HKCCS', 'HKTAN']),
    ):
        close_match = HIVPP1(vop_id=b'VOP-ID', vop_single_result=EVPE(result='RVMC'))
        client, dialog = make_client(
            mocker, bank_code,
            answer(close_match, HKCCS=['3090']),
            answer(HKCCS=['0030', '3955']) if bank_code == CONSORSBANK else answer(HKTAN=['0030']),
        )
        response = send_transfer(client, dialog)
        assert isinstance(response, NeedVOPResponse)
        assert dialog.send.call_count == 1

        response = client.approve_vop_response(response)
        assert sent(dialog, 1) == expected
        assert isinstance(response, NeedTANResponse)
        assert response.decoupled == (bank_code == CONSORSBANK)


@pytest.mark.parametrize('codes', [['0010'], ['0020']])
def test_executed_order_not_sent_again(mocker, codes):
    """An order the bank accepted or executed with the check is done"""
    match = HIVPP1(vop_id=b'VOP-ID', vop_single_result=EVPE(result='RCVC'))
    client, dialog = make_client(mocker, OTHER_BANK, answer(match, HKCCS=codes, HKTAN=['3076']))
    mocker.patch.object(client, '_continue_sepa_transfer', return_value='done')

    assert send_transfer(client, dialog) == 'done'
    assert dialog.send.call_count == 1
