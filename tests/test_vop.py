from types import SimpleNamespace

import pytest

from fints.client import FinTS3PinTanClient, NeedTANResponse, NeedVOPResponse
from fints.exceptions import FinTSClientError
from fints.message import FinTSInstituteMessage
from fints.segments.auth import EVPE, HIVPP1
from fints.types import SegmentSequence
from fints.vop import VoPResult


def pain002(*transactions, group_status=None, group_info=()):
    """A payment status report (pain.002) of the check of a batch"""
    group = ''.join(
        '<StsRsnInf><AddtlInf>{}</AddtlInf></StsRsnInf>'.format(info)
        for info in group_info
    )
    if group_status:
        group = '<GrpSts>{}</GrpSts>'.format(group_status) + group
    txs = ''.join(
        '<TxInfAndSts><OrgnlEndToEndId>{e2e}</OrgnlEndToEndId><TxSts>{status}</TxSts>'
        '{info}<OrgnlTxRef><Cdtr><Pty><Nm>{name}</Nm></Pty></Cdtr>'
        '<CdtrAcct><Id><IBAN>{iban}</IBAN></Id></CdtrAcct></OrgnlTxRef></TxInfAndSts>'.format(
            e2e=e2e, status=status, name=name, iban=iban,
            info='<StsRsnInf><AddtlInf>{}</AddtlInf></StsRsnInf>'.format(info) if info else '',
        )
        for e2e, status, name, iban, info in transactions
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.002.001.10"><CstmrPmtStsRpt>'
        '<GrpHdr><MsgId>VOP-1</MsgId></GrpHdr>'
        '<OrgnlGrpInfAndSts><OrgnlMsgId>MSG-1</OrgnlMsgId><OrgnlMsgNmId>pain.001.001.09</OrgnlMsgNmId>'
        '{group}</OrgnlGrpInfAndSts>'
        '<OrgnlPmtInfAndSts><OrgnlPmtInfId>PMT-1</OrgnlPmtInfId>{txs}</OrgnlPmtInfAndSts>'
        '</CstmrPmtStsRpt></Document>'
    ).format(group=group, txs=txs).encode('utf-8')


MATCH = ('E2E-1', 'RCVC', 'Max Mustermann', 'DE02120300000000202051', None)
CLOSE_MATCH = ('E2E-2', 'RVMC', 'Erika Musterfrau GmbH', 'DE02100100100006820101', 'Name abweichend')


def test_batch_result():
    """The result of a batch is in the payment status report, per transfer"""
    result = VoPResult.from_payment_status_report(pain002(
        MATCH, CLOSE_MATCH, group_info=['RVMC Der Name weicht ab.'],
    ))
    assert result.result == 'RVMC'
    assert not result.is_match
    assert result.info == ['RVMC Der Name weicht ab.']
    assert [(t.end_to_end_id, t.result, t.name, t.iban, t.info) for t in result.transactions] == [
        MATCH, CLOSE_MATCH,
    ]


@pytest.mark.parametrize('transactions, group_status, expected', [
    ([MATCH, MATCH], None, 'RCVC'),
    ([MATCH, ('E2E-2', 'PDNG', 'X', 'DE02100100100006820101', None), CLOSE_MATCH], None, 'PDNG'),
    ([MATCH, CLOSE_MATCH], 'RVNM', 'RVNM'),
    ([], 'RCVC', 'RCVC'),
    # A group status unknown to the client: the result of the transfers
    ([MATCH, CLOSE_MATCH], 'RVCM', 'RVMC'),
])
def test_batch_result_summary(transactions, group_status, expected):
    """The order only matches if all transfers match"""
    result = VoPResult.from_payment_status_report(pain002(*transactions, group_status=group_status))
    assert result.result == expected


def test_single_result():
    """The result of a single transfer is in the segment"""
    hivpp = HIVPP1(vop_id=b'1', vop_single_result=EVPE(result='RVNA', na_reason='Nicht möglich'))
    result = VoPResult.from_hivpp(hivpp)
    assert result.result == 'RVNA'
    assert result.transactions[0].info == 'Nicht möglich'


def test_batch_result_from_segment():
    """The payment status report survives the binary field of HIVPP"""
    hivpp = HIVPP1(vop_id=b'VOP-ID', payment_status_report=pain002(MATCH, CLOSE_MATCH))
    parsed = SegmentSequence(SegmentSequence([hivpp]).render_bytes()).find_segment_first(HIVPP1)
    assert VoPResult.from_hivpp(parsed).result == 'RVMC'


def test_external_entities_not_resolved():
    """The report comes from the bank: no entities are resolved from it"""
    report = (
        b'<?xml version="1.0"?><!DOCTYPE d [<!ENTITY x SYSTEM "file:///etc/hostname">]>'
        b'<Document><CstmrPmtStsRpt><OrgnlGrpInfAndSts><GrpSts>&x;</GrpSts>'
        b'</OrgnlGrpInfAndSts></CstmrPmtStsRpt></Document>'
    )
    assert not VoPResult.from_payment_status_report(report).result


def _send_batch(mocker, report, tan_codes=('0030',), command='HKCCM'):
    """Send a batch (HKCCM) or a single transfer (HKCCS) whose check the
    bank answers with the report"""
    client = FinTS3PinTanClient(
        '12345678', 'test1', '1234', 'https://fints.example.com/',
        product_id='TEST-123', product_version='1.2.3',
    )
    hivpp = HIVPP1(vop_id=b'VOP-ID', payment_status_report=report)
    response = SimpleNamespace(
        find_segment_first=lambda query, throw=False: hivpp if query is HIVPP1 else None,
        find_segments=lambda query: [],
        responses=lambda seg: [SimpleNamespace(code=code) for code in tan_codes],
    )
    dialog = mocker.MagicMock()
    dialog.__enter__.return_value = dialog
    dialog.send.return_value = response
    mocker.patch.object(client, '_find_vop_format_for_segment',
                        return_value='urn:iso:std:iso:20022:tech:xsd:pain.002.001.10')
    mocker.patch.object(client, '_need_twostep_tan_for_segment', return_value=True)
    mocker.patch.object(client, '_get_tan_segment', return_value='HKTAN')
    mocker.patch.object(client, 'is_challenge_structured', return_value=False)
    mocker.patch('fints.client.NeedTANResponse._parse_tan_challenge')
    command_seg = SimpleNamespace(header=SimpleNamespace(type=command))
    return client, client._send_pay_with_possible_retry(dialog, command_seg, client._continue_sepa_transfer)


def test_batch_mismatch(mocker):
    """A batch with a payee which does not match is shown before executing"""
    client, response = _send_batch(mocker, pain002(MATCH, CLOSE_MATCH))
    assert isinstance(response, NeedVOPResponse)
    assert response.result.result == 'RVMC'
    assert [t.result for t in response.result.transactions] == ['RCVC', 'RVMC']


def test_batch_match(mocker):
    """A batch with all payees matching goes on to the confirmation"""
    client, response = _send_batch(mocker, pain002(MATCH, MATCH))
    assert isinstance(response, NeedTANResponse)
    assert VoPResult.from_hivpp(response.vop_result).is_match


def test_single_match(mocker):
    """A single transfer whose payee matches goes on to the confirmation,
    also if the bank answers the check only with the payment status report,
    without 3945 (Commerzbank)"""
    client, response = _send_batch(mocker, pain002(MATCH), command='HKCCS')
    assert isinstance(response, NeedTANResponse)
    result = VoPResult.from_hivpp(response.vop_result)
    assert result.is_match
    assert [t.result for t in result.transactions] == ['RCVC']


@pytest.mark.parametrize('report, command', [
    (pain002(MATCH, MATCH), 'HKCCM'),
    (pain002(MATCH), 'HKCCS'),
])
def test_match_tan_with_vop_id(mocker, report, command):
    """The TAN of a batch or a single transfer with all payees matching is
    sent with the VoP id of the check (HKVPA), for the bank to execute the
    checked order: Commerzbank rejects it without (3945 "Freigabe ohne
    VOP-Bestätigung nicht möglich")"""
    client = FinTS3PinTanClient(
        '12345678', 'test1', '1234', 'https://fints.example.com/',
        product_id='TEST-123', product_version='1.2.3',
    )
    hivpp = HIVPP1(vop_id=b'VOP-ID', payment_status_report=report)
    dialog = mocker.MagicMock()
    dialog.__enter__.return_value = dialog
    dialog.send.return_value = SimpleNamespace(
        responses=lambda seg: [], find_segments=lambda query: [],
    )
    mocker.patch.object(client, '_get_dialog', return_value=dialog)
    mocker.patch.object(client, '_get_tan_segment', return_value='HKTAN')
    client._continue_sepa_transfer = mocker.Mock(return_value='executed')
    challenge = mocker.Mock(
        decoupled=False, command_seg=command, tan_request='HITAN',
        resume_method='_continue_sepa_transfer', vop_result=hivpp,
    )
    assert client.send_tan(challenge, '123456') == 'executed'
    segments = dialog.send.call_args.args
    assert segments[0].vop_id == b'VOP-ID'
    assert segments[1] == 'HKTAN'


def _order_rejected_client(mocker, answer):
    """A client whose dialog answers an order with the bank's message"""
    client = FinTS3PinTanClient(
        '12345678', 'test1', '1234', 'https://fints.example.com/',
        product_id='TEST-123', product_version='1.2.3',
    )
    dialog = mocker.MagicMock()
    dialog.__enter__.return_value = dialog
    dialog.send.return_value = FinTSInstituteMessage(None, answer.encode('iso-8859-1'))
    mocker.patch.object(client, '_get_dialog', return_value=dialog)
    mocker.patch.object(client, '_find_vop_format_for_segment',
                        return_value='urn:iso:std:iso:20022:tech:xsd:pain.002.001.10')
    mocker.patch.object(client, '_need_twostep_tan_for_segment', return_value=True)
    mocker.patch.object(client, '_get_tan_segment',
                        return_value=SimpleNamespace(header=SimpleNamespace(number=4)))
    return client, dialog


REJECTED = (
    "HIRMG:2:2+9050::Die Nachricht enthält Fehler.'"
    "HIRMS:3:2:4+9210::IBAN ungültig'"
)


def test_order_rejected(mocker):
    """The bank rejects the order instead of checking the payee: its texts
    are raised, not a missing HIVPP"""
    client, dialog = _order_rejected_client(mocker, REJECTED)
    command_seg = SimpleNamespace(header=SimpleNamespace(type='HKCCS'))
    with pytest.raises(FinTSClientError, match='^9210 IBAN ungültig; 9050 Die Nachricht enthält Fehler.$'):
        client._send_pay_with_possible_retry(dialog, command_seg, client._continue_sepa_transfer)


def test_approval_rejected(mocker):
    """The bank rejects the order executed despite a mismatch: its texts are
    raised"""
    client, dialog = _order_rejected_client(mocker, REJECTED)
    challenge = NeedVOPResponse(
        HIVPP1(vop_id=b'VOP-ID'),
        SimpleNamespace(header=SimpleNamespace(type='HKCCS')),
        '_continue_sepa_transfer',
    )
    with pytest.raises(FinTSClientError, match='^9210 IBAN ungültig'):
        client.approve_vop_response(challenge)


def _hivpp_answer(hivpp, tan_codes=()):
    return SimpleNamespace(
        find_segment_first=lambda query, throw=False: hivpp if query is HIVPP1 else None,
        find_segments=lambda query: [],
        responses=lambda seg: [SimpleNamespace(code=code) for code in tan_codes],
    )


def _send_polled(mocker, *answers):
    """Send a transfer whose check the bank answers with the answers, one
    per message: first pending, with a polling id"""
    client, dialog = _order_rejected_client(mocker, '')
    dialog.send.side_effect = [
        _hivpp_answer(HIVPP1(polling_id=b'POLL', wait_for_seconds=1)),
    ] + list(answers)
    sleep = mocker.patch('fints.client.time.sleep')
    mocker.patch.object(client, 'is_challenge_structured', return_value=False)
    mocker.patch('fints.client.NeedTANResponse._parse_tan_challenge')
    command_seg = SimpleNamespace(header=SimpleNamespace(type='HKCCS'))
    response = client._send_pay_with_possible_retry(dialog, command_seg, client._continue_sepa_transfer)
    return client, dialog, sleep, response


def test_poll_match(mocker):
    """The bank has no result yet: it is polled, after the time it asks to
    wait, then the matching order is sent with the VoP id for the TAN"""
    client, dialog, sleep, response = _send_polled(
        mocker,
        _hivpp_answer(HIVPP1(polling_id=b'POLL', vop_single_result=EVPE(result='PDNG'))),
        _hivpp_answer(HIVPP1(vop_id=b'VOP-ID', vop_single_result=EVPE(result='RCVC'))),
        _hivpp_answer(None, tan_codes=('0030',)),
    )
    assert isinstance(response, NeedTANResponse)
    # As long as the bank asks to, else 2 seconds
    assert [call.args for call in sleep.call_args_list] == [(1,), (2,)]
    polls = [call.args[0] for call in dialog.send.call_args_list[1:3]]
    assert [(p.header.type, p.polling_id) for p in polls] == [('HKVPP', b'POLL')] * 2
    execution = dialog.send.call_args_list[3].args
    assert execution[0].header.type == 'HKVPA'
    assert execution[0].vop_id == b'VOP-ID'


def test_poll_mismatch(mocker):
    """A mismatch found after polling is shown before executing"""
    client, dialog, sleep, response = _send_polled(
        mocker,
        _hivpp_answer(HIVPP1(vop_id=b'VOP-ID', vop_single_result=EVPE(result='RVNM'))),
    )
    assert isinstance(response, NeedVOPResponse)
    assert response.result.result == 'RVNM'
    assert dialog.send.call_count == 2


def test_poll_no_result(mocker):
    """No result after the polls: the transfer is not executed"""
    mocker.patch.object(FinTS3PinTanClient, 'vop_max_polls', 2)
    pending = _hivpp_answer(HIVPP1(polling_id=b'POLL'))
    with pytest.raises(FinTSClientError, match='no result of the Verification of Payee'):
        _send_polled(mocker, pending, pending)
