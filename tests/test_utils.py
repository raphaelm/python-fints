import pytest
from fints.utils import decode_phototan_image


# HITAN3:
#  'challenge' contains a HHD 1.3 code embedded in the normal text payload
#  field.
#  Example: 'CHLGUC  00312908881344731012345678900515,00CHLGTEXT0292Sie haben eine ...'
#    The code in NeedTANResponse._parse_tan_challenge extracts
#     '2908881344731012345678900515,00'
#    from this, as a version 1.3 code. parse() should accept it
#    (start code: '88134473', IBAN: '1234567890', amount: '15,00')

# HITAN6:
# 'challenge' contains 4 fields:
#   2 bytes: mime type length
#   x bytes (see above): mime type
#   2 bytes: data length
#   y bytes: image data

CHALLENGE = b'\x00\timage/png\x0e\x82\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\xc8\x00\x00\x00\xc8\x08\x06\x00\x00\x00\xadX\xae\x9e\x00\x00\x00\x06bKGD\x00\xff\x00\xff\x00\xff\xa0\xbd\xa7\x93\x00\x00\x02MIDATx\x9c\xed\xdd\xb1\r\xc40\x0c\x04A\xea\xe1\xfe[\xf6w\xb0\x89\x023\x98\xa9@ \xb0Pxgf\xdeY\xec}W?o\xce9_?!\xb9\xdf\x9d\xdf\xd7\x0f\x80\xcd\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x1e;\xdaw\xdc\xef\xce\xf6\xfb\xf9A \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x9c\x99Y=T\xbd}G\xdb\x0e\xf9\x9d\xed\xf7\xf3\x83@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@x\xech\xdfq\xbf;\xdb\xef\xe7\x07\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81pff\xf5P\xf5\xf6\x1dm;\xe4w\xb6\xdf\xcf\x0f\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02\xe1\x0fp-(\x89A#\xd8\xc6\x00\x00\x00\x00IEND\xaeB`\x82'

def test_decode_phototan_image():
    data = decode_phototan_image(CHALLENGE)

    assert data["mime_type"] == "image/png"
    assert data["image"] == b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\xc8\x00\x00\x00\xc8\x08\x06\x00\x00\x00\xadX\xae\x9e\x00\x00\x00\x06bKGD\x00\xff\x00\xff\x00\xff\xa0\xbd\xa7\x93\x00\x00\x02MIDATx\x9c\xed\xdd\xb1\r\xc40\x0c\x04A\xea\xe1\xfe[\xf6w\xb0\x89\x023\x98\xa9@ \xb0Pxgf\xdeY\xec}W?o\xce9_?!\xb9\xdf\x9d\xdf\xd7\x0f\x80\xcd\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x1e;\xdaw\xdc\xef\xce\xf6\xfb\xf9A \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x08\x04\x82@ \x9c\x99Y=T\xbd}G\xdb\x0e\xf9\x9d\xed\xf7\xf3\x83@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@\x10\x08\x04\x81@x\xech\xdfq\xbf;\xdb\xef\xe7\x07\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81 \x10\x08\x02\x81pff\xf5P\xf5\xf6\x1dm;\xe4w\xb6\xdf\xcf\x0f\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02A \x10\x04\x02\xe1\x0fp-(\x89A#\xd8\xc6\x00\x00\x00\x00IEND\xaeB`\x82'


def _make_pain(version, bic='GENODE23X42', payments=1):
    import datetime
    from sepaxml import SepaTransfer

    sepa = SepaTransfer({'name': 'Test Sender', 'IBAN': 'DE111234567800000001', 'BIC': 'GENODE23X42',
                         'batch': False, 'currency': 'EUR'}, version)
    for i in range(payments):
        payment = {'name': 'Test Receiver', 'IBAN': 'DE111234567800000002', 'amount': 123,
                   'execution_date': datetime.date(1999, 1, 1), 'description': 'Old reason'}
        if bic:
            payment['BIC'] = bic
        sepa.add_payment(payment)
    return sepa.export()


def _remove_from_pain(pain, name):
    from lxml import etree

    root = etree.fromstring(pain)
    for element in root.xpath('//*[local-name()="{}"]'.format(name)):
        element.getparent().remove(element)
    return etree.tostring(root, xml_declaration=True, encoding='UTF-8')


@pytest.mark.parametrize("version, bic_tag", [('pain.001.001.03', 'BIC'), ('pain.001.001.09', 'BICFI')])
def test_modify_sepa_transfer_pain(version, bic_tag):
    from decimal import Decimal
    from lxml import etree
    from sepaxml.validation import try_valid_xml
    from fints.utils import modify_sepa_transfer_pain

    def values(xml, name):
        return [e.text for e in etree.fromstring(xml).xpath('//*[local-name()="{}"]'.format(name))]

    original = _make_pain(version)

    # Change amount and reason: control sums follow, message id is renewed, everything else stays
    changed = modify_sepa_transfer_pain(original, amount=Decimal('30'), reason='New reason')
    try_valid_xml(changed, version)
    assert values(changed, 'InstdAmt') == ['30.00']
    assert set(values(changed, 'CtrlSum')) == {'30.00'}
    assert values(changed, 'Ustrd') == ['New reason']
    assert values(changed, 'MsgId') != values(original, 'MsgId')
    assert values(changed, 'ReqdExctnDt') == values(original, 'ReqdExctnDt') or \
        values(changed, 'Dt') == values(original, 'Dt')

    # New IBAN without BIC removes the old recipient BIC (the debtor BIC stays)
    changed = modify_sepa_transfer_pain(original.decode(), iban='DE02120300000000202051')
    try_valid_xml(changed, version)
    assert 'DE02120300000000202051' in values(changed, 'IBAN')
    assert not etree.fromstring(changed).xpath('//*[local-name()="CdtrAgt"]')
    assert len(values(changed, bic_tag)) == 1

    # BIC for a message without recipient BIC: CdtrAgt is created with the tag of the schema version
    changed = modify_sepa_transfer_pain(_make_pain(version, bic=None), bic='COBADEFFXXX')
    try_valid_xml(changed, version)
    assert 'COBADEFFXXX' in values(changed, bic_tag)

    changed = modify_sepa_transfer_pain(original, endtoend_id='NEW-E2E-ID')
    try_valid_xml(changed, version)
    assert values(changed, 'EndToEndId') == ['NEW-E2E-ID']

    # Recipient name: only the creditor name changes, the debtor name stays
    changed = modify_sepa_transfer_pain(original, recipient_name='New Receiver')
    try_valid_xml(changed, version)
    assert 'New Receiver' in values(changed, 'Nm')
    assert 'Test Receiver' not in values(changed, 'Nm')
    assert 'Test Sender' in values(changed, 'Nm')

    # Reason for a message without remittance information: RmtInf/Ustrd is created
    changed = modify_sepa_transfer_pain(_remove_from_pain(original, 'RmtInf'), reason='New reason')
    try_valid_xml(changed, version)
    assert values(changed, 'Ustrd') == ['New reason']

    with pytest.raises(ValueError):
        modify_sepa_transfer_pain(_make_pain(version, payments=2), amount=Decimal('1'))


def _set_remittance(pain, unstructured=(), references=()):
    from lxml import etree

    root = etree.fromstring(pain)
    remittance = root.xpath('//*[local-name()="RmtInf"]')[0]
    namespace = etree.QName(root).namespace
    for element in list(remittance):
        remittance.remove(element)
    for text in unstructured:
        etree.SubElement(remittance, '{%s}Ustrd' % namespace).text = text
    for reference in references:
        structured = etree.SubElement(remittance, '{%s}Strd' % namespace)
        creditor_reference = etree.SubElement(structured, '{%s}CdtrRefInf' % namespace)
        etree.SubElement(creditor_reference, '{%s}Ref' % namespace).text = reference
    return etree.tostring(root, xml_declaration=True, encoding='UTF-8')


def _get_remittance(pain):
    # One list of (tag, text) per RmtInf element
    from lxml import etree

    return [[(etree.QName(e).localname, ''.join(e.itertext())) for e in remittance]
            for remittance in etree.fromstring(pain).xpath('//*[local-name()="RmtInf"]')]


@pytest.mark.parametrize("version", ['pain.001.001.03', 'pain.001.001.09'])
@pytest.mark.parametrize("unstructured, references, reason, expected", [
    # New reason: exactly one Ustrd, everything else is replaced
    (['Miete', 'Vertrag 7'], [], 'New reason', [[('Ustrd', 'New reason')]]),
    ([], ['RF18539007547034'], 'New reason', [[('Ustrd', 'New reason')]]),
    (['Miete', 'Vertrag 7'], ['RF18539007547034'], 'New reason', [[('Ustrd', 'New reason')]]),
    # Empty reason: Ustrd is removed, Strd is kept
    (['Miete'], [], '', []),
    (['Miete', 'Vertrag 7'], [], '', []),
    ([], ['RF18539007547034'], '', [[('Strd', 'RF18539007547034')]]),
    (['Miete', 'Vertrag 7'], ['RF18539007547034'], '', [[('Strd', 'RF18539007547034')]]),
    # No reason: unchanged
    (['Miete', 'Vertrag 7'], [], None, [[('Ustrd', 'Miete'), ('Ustrd', 'Vertrag 7')]]),
    ([], ['RF18539007547034'], None, [[('Strd', 'RF18539007547034')]]),
])
def test_modify_sepa_transfer_pain_remittance(version, unstructured, references, reason, expected):
    from decimal import Decimal
    from sepaxml.validation import try_valid_xml
    from fints.utils import modify_sepa_transfer_pain

    original = _set_remittance(_make_pain(version), unstructured, references)
    changed = modify_sepa_transfer_pain(original, amount=Decimal('30'), reason=reason)
    try_valid_xml(changed, version)
    assert _get_remittance(changed) == expected


@pytest.mark.parametrize("version", ['pain.001.001.03', 'pain.001.001.09'])
def test_modify_sepa_transfer_pain_empty_reason_without_remittance(version):
    from sepaxml.validation import try_valid_xml
    from fints.utils import modify_sepa_transfer_pain

    changed = modify_sepa_transfer_pain(_remove_from_pain(_make_pain(version), 'RmtInf'), reason='')
    try_valid_xml(changed, version)
    assert _get_remittance(changed) == []


@pytest.mark.parametrize("version", ['pain.001.001.03', 'pain.001.001.09'])
def test_modify_sepa_transfer_pain_write_back_reason(version):
    from sepaxml.validation import try_valid_xml
    from fints.utils import modify_sepa_transfer_pain, parse_sepa_transfer_pain

    pain = _set_remittance(_make_pain(version), ['Miete', 'Vertrag 7'])
    for _ in range(2):
        payment = parse_sepa_transfer_pain(pain)
        assert payment.reason == 'Miete Vertrag 7'
        pain = modify_sepa_transfer_pain(pain, amount=payment.amount.amount, reason=payment.reason,
                                         recipient_name=payment.recipient_name, iban=payment.iban, bic=payment.bic,
                                         endtoend_id=payment.endtoend_id)
        try_valid_xml(pain, version)
    assert parse_sepa_transfer_pain(pain).reason == 'Miete Vertrag 7'


@pytest.fixture
def validated(monkeypatch):
    # Records the (message, version) pairs passed to the schema validation, which is still executed
    import fints.utils

    calls = []
    original = fints.utils.try_valid_xml

    def try_valid_xml(xml, version):
        calls.append((xml, version))
        return original(xml, version)

    monkeypatch.setattr(fints.utils, 'try_valid_xml', try_valid_xml)
    return calls


@pytest.mark.parametrize("version", ['pain.001.001.03', 'pain.001.001.09', 'pain.001.001.10', 'pain.001.001.11'])
def test_modify_sepa_transfer_pain_rejects_invalid_result(version):
    import traceback
    from fints.utils import modify_sepa_transfer_pain

    # sepaxml cannot create all of these versions, but they only differ in the namespace here
    pain = _make_pain('pain.001.001.03' if version == 'pain.001.001.03' else 'pain.001.001.09')
    pain = pain.replace(b'pain.001.001.09', version.encode())
    assert modify_sepa_transfer_pain(pain, reason='x' * 140)

    with pytest.raises(ValueError) as excinfo:
        modify_sepa_transfer_pain(pain, reason='Secret reason ' * 15)

    # No account data, neither in the message nor in a chained exception
    assert excinfo.value.__cause__ is None and excinfo.value.__context__ is None
    text = ''.join(traceback.format_exception_only(excinfo.value))
    for secret in ('Secret', 'DE111234567800000001', 'DE111234567800000002', 'Test Receiver', 'Test Sender'):
        assert secret not in text


@pytest.mark.parametrize("namespace", [
    'urn:iso:std:iso:20022:tech:xsd:pain.001.003.03',
    'urn:iso:std:iso:20022:tech:xsd:pain.008.001.02',
    'urn:iso:std:iso:20022:tech:xsd:../schemas/pain.001.001.03',
    'http://example.invalid/pain.001.001.03',
])
def test_modify_sepa_transfer_pain_only_validates_known_versions(validated, namespace):
    from fints.utils import modify_sepa_transfer_pain

    original = _make_pain('pain.001.001.03')
    pain = original.replace(b'urn:iso:std:iso:20022:tech:xsd:pain.001.001.03', namespace.encode())
    changed = modify_sepa_transfer_pain(pain, reason='x' * 200)
    assert _get_remittance(changed) == [[('Ustrd', 'x' * 200)]]
    assert validated == []

    modify_sepa_transfer_pain(original, reason='New reason')
    assert [version for _, version in validated] == ['pain.001.001.03']


def test_modify_sepa_transfer_pain_accepts_invalid_original(validated):
    from fints.utils import modify_sepa_transfer_pain

    pain = _remove_from_pain(_make_pain('pain.001.001.03'), 'PmtMtd')
    changed = modify_sepa_transfer_pain(pain, reason='New reason')
    assert _get_remittance(changed) == [[('Ustrd', 'New reason')]]
    assert validated


def test_modify_sepa_transfer_pain_ignores_schema_location(validated):
    import http.server
    import threading
    from lxml import etree
    from fints.utils import modify_sepa_transfer_pain

    requests = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            self.send_error(404)

    server = http.server.HTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = 'http://127.0.0.1:{}/schema.xsd'.format(server.server_address[1])
        xsi = '{http://www.w3.org/2001/XMLSchema-instance}'
        root = etree.fromstring(_make_pain('pain.001.001.03'))
        for element in (root, root[0]):
            element.set(xsi + 'schemaLocation', '{} {} urn:other {}'.format(etree.QName(root).namespace, url, url))
            element.set(xsi + 'noNamespaceSchemaLocation', url)
        changed = modify_sepa_transfer_pain(etree.tostring(root), reason='New reason')
    finally:
        server.shutdown()
        server.server_close()

    assert len(validated) == 1
    assert requests == []
    # The message itself is kept as it is
    assert url.encode() in changed


def _add_recipient_details(pain):
    # Address, identification and country of the recipient, agent account and ultimate creditor, plus an address of
    # the debtor that must never be touched
    from lxml import etree

    root = etree.fromstring(pain)
    namespace = etree.QName(root).namespace

    def element(xml):
        return etree.fromstring('<x xmlns="{}">{}</x>'.format(namespace, xml))[0]

    def first(name):
        return root.xpath('//*[local-name()="{}"]'.format(name))[0]

    address = '<PstlAdr><Ctry>DE</Ctry><AdrLine>{}</AdrLine></PstlAdr>'
    first('Dbtr').append(element(address.format('Sender Street 1')))
    creditor = first('Cdtr')
    creditor.append(element(address.format('Old Street 1')))
    creditor.append(element('<Id><OrgId><Othr><Id>OLD-ID</Id></Othr></OrgId></Id>'))
    creditor.append(element('<CtryOfRes>DE</CtryOfRes>'))
    creditor.addprevious(element('<CdtrAgtAcct><Id><IBAN>DE02500105170137075030</IBAN></Id></CdtrAgtAcct>'))
    first('CdtrAcct').addnext(element('<UltmtCdtr><Nm>Old Ultimate</Nm></UltmtCdtr>'))
    return etree.tostring(root, xml_declaration=True, encoding='UTF-8')


def _get_recipient_details(pain):
    from lxml import etree

    root = etree.fromstring(pain)
    creditor = root.xpath('//*[local-name()="Cdtr"]')[0]
    return [etree.QName(e).localname for e in creditor] + [
        name for name in ('UltmtCdtr', 'CdtrAgtAcct') if root.xpath('//*[local-name()="{}"]'.format(name))
    ]


@pytest.mark.parametrize("version", ['pain.001.001.03', 'pain.001.001.09'])
@pytest.mark.parametrize("name, iban, is_new", [
    ('New Receiver', 'DE02120300000000202051', True),
    # Only one of them differs, the other one is given unchanged or not at all
    ('Test Reciever', 'DE111234567800000002', False),
    ('Test Receiver', 'DE02120300000000202051', False),
    ('New Receiver', None, False),
    (None, 'DE02120300000000202051', False),
    # Nothing differs
    ('Test Receiver', 'DE111234567800000002', False),
    (None, None, False),
])
def test_modify_sepa_transfer_pain_new_recipient(version, name, iban, is_new):
    from decimal import Decimal
    from sepaxml.validation import try_valid_xml
    from fints.utils import modify_sepa_transfer_pain, parse_sepa_transfer_pain

    original = _add_recipient_details(_make_pain(version))
    try_valid_xml(original, version)
    details = ['Nm', 'PstlAdr', 'Id', 'CtryOfRes', 'UltmtCdtr', 'CdtrAgtAcct']
    assert _get_recipient_details(original) == details

    changed = modify_sepa_transfer_pain(original, amount=Decimal('30'), recipient_name=name, iban=iban,
                                        bic='COBADEFFXXX')
    try_valid_xml(changed, version)
    assert _get_recipient_details(changed) == (['Nm'] if is_new else details)
    assert b'Sender Street 1' in changed

    payment = parse_sepa_transfer_pain(changed)
    assert payment.recipient_name == (name or 'Test Receiver')
    assert payment.iban == (iban or 'DE111234567800000002')
    assert payment.bic == 'COBADEFFXXX'


@pytest.mark.parametrize("old_iban, new_iban", [
    ('DE11 1234 5678 0000 0002', 'DE111234567800000002'),
    ('DE111234567800000002', 'DE11 1234 5678 0000 0002'),
])
def test_modify_sepa_transfer_pain_compares_iban_without_spaces(old_iban, new_iban):
    from fints.utils import modify_sepa_transfer_pain

    # No schema check for this version, an IBAN with spaces is not valid
    pain = _add_recipient_details(_make_pain('pain.001.001.03')).replace(b'pain.001.001.03', b'pain.001.003.03')
    pain = pain.replace(b'DE111234567800000002', old_iban.encode())
    changed = modify_sepa_transfer_pain(pain, recipient_name='New Receiver', iban=new_iban)
    assert _get_recipient_details(changed) == _get_recipient_details(pain)


@pytest.mark.parametrize("namespace", ['http://www.w3.org/1999/xhtml', 'http://www.w3.org/1999/xlink'])
def test_modify_sepa_transfer_pain_does_not_load_schemas_for_supplementary_data(monkeypatch, namespace):
    import socket
    from decimal import Decimal
    from fints.utils import modify_sepa_transfer_pain

    lookups = []

    def getaddrinfo(host, *args, **kwargs):
        lookups.append(host)
        raise OSError('No network access in tests')

    monkeypatch.setattr(socket, 'getaddrinfo', getaddrinfo)

    # xmlschema knows web addresses of the schemas for these namespaces
    data = '<SplmtryData><Envlp><x xmlns="{}"/></Envlp></SplmtryData>'.format(namespace).encode()
    pain = _make_pain('pain.001.001.09').replace(b'</CdtTrfTxInf>', data + b'</CdtTrfTxInf>')
    changed = modify_sepa_transfer_pain(pain, amount=Decimal('30'))
    assert lookups == []
    assert data in changed

    # The rest of the message is still checked
    with pytest.raises(ValueError):
        modify_sepa_transfer_pain(pain, reason='x' * 200)
    assert lookups == []


@pytest.mark.parametrize("has_remittance", [True, False])
def test_modify_sepa_transfer_pain_reason_before_supplementary_data(has_remittance):
    from lxml import etree
    from sepaxml.validation import try_valid_xml
    from fints.utils import modify_sepa_transfer_pain

    pain = _make_pain('pain.001.001.09')
    if not has_remittance:
        pain = _remove_from_pain(pain, 'RmtInf')
    data = b'<SplmtryData><Envlp><x xmlns="urn:example"/></Envlp></SplmtryData>'
    pain = pain.replace(b'</CdtTrfTxInf>', data * 2 + b'</CdtTrfTxInf>')
    try_valid_xml(pain, 'pain.001.001.09')

    changed = modify_sepa_transfer_pain(pain, reason='New reason')
    # Check the complete message, modify_sepa_transfer_pain() does not validate supplementary data
    try_valid_xml(changed, 'pain.001.001.09')
    assert _get_remittance(changed) == [[('Ustrd', 'New reason')]]
    payment = etree.fromstring(changed).xpath('//*[local-name()="CdtTrfTxInf"]')[0]
    assert [etree.QName(e).localname for e in payment][-3:] == ['RmtInf', 'SplmtryData', 'SplmtryData']


@pytest.mark.parametrize("version", ['pain.001.001.03', 'pain.001.001.09'])
def test_modify_sepa_transfer_pain_accepts_unknown_xsi_type(version):
    from decimal import Decimal
    from lxml import etree
    from fints.utils import modify_sepa_transfer_pain

    xsi_type = '{http://www.w3.org/2001/XMLSchema-instance}type'
    root = etree.fromstring(_make_pain(version))
    root.xpath('//*[local-name()="RmtInf"]')[0].set(xsi_type, 'Unknown')
    pain = etree.tostring(root)

    changed = etree.fromstring(modify_sepa_transfer_pain(pain, amount=Decimal('30')))
    assert changed.xpath('//*[local-name()="InstdAmt"]')[0].text == '30.00'
    assert changed.xpath('//*[local-name()="RmtInf"]')[0].get(xsi_type) == 'Unknown'

    # The rest of the message is still checked
    with pytest.raises(ValueError):
        modify_sepa_transfer_pain(pain, reason='x' * 200)


@pytest.mark.parametrize("version", ['pain.001.001.03', 'pain.001.001.09'])
def test_parse_sepa_transfer_pain(version):
    from decimal import Decimal
    from fints.models import Amount
    from fints.utils import modify_sepa_transfer_pain, parse_sepa_transfer_pain

    payment = parse_sepa_transfer_pain(_make_pain(version))
    assert payment.recipient_name == 'Test Receiver'
    assert payment.iban == 'DE111234567800000002'
    assert payment.bic == 'GENODE23X42'
    assert payment.amount == Amount(Decimal('1.23'), 'EUR')
    assert payment.reason == 'Old reason'
    assert payment.endtoend_id == 'NOTPROVIDED'

    # Reads back what modify_sepa_transfer_pain changed, also from a str
    changed = modify_sepa_transfer_pain(_make_pain(version), amount=Decimal('30'), reason='New reason', bic='COBADEFFXXX',
                                        endtoend_id='NEW-E2E-ID')
    payment = parse_sepa_transfer_pain(changed.decode())
    assert payment.amount == Amount(Decimal('30.00'), 'EUR')
    assert payment.reason == 'New reason'
    assert payment.bic == 'COBADEFFXXX'
    assert payment.endtoend_id == 'NEW-E2E-ID'

    assert parse_sepa_transfer_pain(_make_pain(version, bic=None)).bic is None

    # Missing values are None
    payment = parse_sepa_transfer_pain(_remove_from_pain(_make_pain(version), 'Amt'))
    assert payment.amount is None
    assert payment.recipient_name == 'Test Receiver'

    with pytest.raises(ValueError):
        parse_sepa_transfer_pain(_make_pain(version, payments=2))
