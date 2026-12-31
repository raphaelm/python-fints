import base64
import decimal
import json
import re
import threading
import zlib
from contextlib import contextmanager
from datetime import datetime
try:
    from enum import Enum, EnumType
except ImportError:
    from enum import Enum, EnumMeta as EnumType

import mt940.models
from lxml import etree
from sepaxml.utils import make_msg_id
from sepaxml.validation import ValidationError, try_valid_xml

from .models import Amount, Holding, SEPATransferPayment


def mt940_to_array(data):
    data = data.replace("@@", "\r\n")
    data = data.replace("-0000", "+0000")
    transactions = mt940.models.Transactions()
    return transactions.parse(data)


# pain.001 versions sepaxml has a schema for. The namespace is sent by the bank, so it must never be used to build
# the path of a schema file.
_SEPA_TRANSFER_SCHEMAS = {
    'urn:iso:std:iso:20022:tech:xsd:' + version: version
    for version in ('pain.001.001.03', 'pain.001.001.09', 'pain.001.001.10', 'pain.001.001.11')
}


def _is_valid_sepa_transfer_pain(pain_message):
    """
    Check a pain.001 message against its schema.

    :param pain_message: pain.001 message as ``bytes``
    :return: Whether the message is valid, or ``None`` if there is no schema for its version
    """
    root = etree.fromstring(pain_message)
    version = _SEPA_TRANSFER_SCHEMAS.get(etree.QName(root).namespace)
    if version is None:
        return None

    # Never let the message choose what is loaded: attributes with a namespace (xsi:schemaLocation, xsi:type) do not
    # belong to pain.001, and SplmtryData may hold any element, for which xmlschema may load a schema from the web
    for element in root.iter(etree.Element):
        for name in [name for name in element.attrib if name.startswith('{')]:
            del element.attrib[name]
    for element in root.xpath('//*[local-name()="SplmtryData"]'):
        element.getparent().remove(element)
    try:
        try_valid_xml(etree.tostring(root, xml_declaration=True, encoding='UTF-8'), version)
    except ValidationError:
        return False
    return True


def modify_sepa_transfer_pain(pain_message, amount=None, reason=None, recipient_name=None, iban=None, bic=None,
                              endtoend_id=None):
    """
    Change values of a SEPA pain.001 credit transfer message with exactly one payment, e.g. one returned by
    ``get_standing_orders``.

    Only the given values are changed, the schema and all other values of the message are kept. The message
    gets a new message id and creation timestamp, and the control sums are updated to a new amount. If the IBAN
    is changed without giving a BIC, an existing BIC of the recipient is removed.

    If both the recipient name and the IBAN differ from the existing ones, the payment goes to a new recipient, and
    the remaining data of the old one is removed (address and other details, ultimate creditor, agent account).

    The changed message is checked against its schema (pain.001.001.03, .09, .10 and .11 only). The check is
    skipped if the original message does not comply with the schema either.

    :param pain_message: pain.001 message as ``bytes`` or ``str``
    :param amount: New amount as a ``Decimal``
    :param reason: New transfer reason. Replaces the whole remittance information, including multiple reason lines
        and structured references. An empty string removes the reason, but keeps structured references.
    :param recipient_name: New recipient name
    :param iban: New recipient IBAN
    :param bic: New recipient BIC
    :param endtoend_id: New End-to-end-Id
    :return: The changed pain.001 message as ``bytes``
    :raises ValueError: If a new value makes the message invalid, e.g. a reason with more than 140 characters
    """
    if isinstance(pain_message, str):
        pain_message = pain_message.encode('utf-8')
    root = etree.fromstring(pain_message)
    namespace = etree.QName(root).namespace

    def find(node, path):
        # Namespace-agnostic, since the pain.001 version depends on the bank
        return node.xpath('./' + '/'.join('*[local-name()="{}"]'.format(p) for p in path.split('/')))

    def new_element(parent, tag, index=None):
        element = etree.Element('{{{}}}{}'.format(namespace, tag) if namespace else tag)
        if index is None:
            parent.append(element)
        else:
            parent.insert(index, element)
        return element

    transactions = root.xpath('//*[local-name()="CdtTrfTxInf"]')
    if len(transactions) != 1:
        raise ValueError("Only pain messages with exactly one payment are supported.")
    tx = transactions[0]

    if amount is not None:
        amount = "{:.2f}".format(decimal.Decimal(amount))
        find(tx, 'Amt/InstdAmt')[0].text = amount
        for ctrl_sum in root.xpath('//*[local-name()="CtrlSum"]'):
            ctrl_sum.text = amount

    if reason is not None:
        remittances = find(tx, 'RmtInf')
        if reason:
            # RmtInf is the last element of a payment, except for SplmtryData
            supplementary = find(tx, 'SplmtryData')
            index = tx.index(supplementary[0]) if supplementary else None
            remittance = remittances[0] if remittances else new_element(tx, 'RmtInf', index)
            for element in remittances[1:]:
                tx.remove(element)
            for element in list(remittance):
                remittance.remove(element)
            new_element(remittance, 'Ustrd').text = reason
        else:
            for remittance in remittances:
                for element in find(remittance, 'Ustrd'):
                    remittance.remove(element)
                if len(remittance) == 0:
                    tx.remove(remittance)

    # Compare before anything is overwritten, unchanged values may be given as well
    if recipient_name is not None and iban is not None:
        old_name = (find(tx, 'Cdtr/Nm')[0].text or '').strip()
        old_iban = find(tx, 'CdtrAcct/Id/IBAN')[0].text or ''
        if recipient_name.strip() != old_name and ''.join(iban.split()) != ''.join(old_iban.split()):
            creditor = find(tx, 'Cdtr')[0]
            for element in creditor.xpath('./*[local-name()!="Nm"]'):
                creditor.remove(element)
            for element in find(tx, 'UltmtCdtr') + find(tx, 'CdtrAgtAcct'):
                tx.remove(element)

    if recipient_name is not None:
        find(tx, 'Cdtr/Nm')[0].text = recipient_name

    if iban is not None:
        find(tx, 'CdtrAcct/Id/IBAN')[0].text = iban
        if bic is None:
            for creditor_agent in find(tx, 'CdtrAgt'):
                tx.remove(creditor_agent)

    if bic is not None:
        creditor_agent = find(tx, 'CdtrAgt')
        if creditor_agent:
            institution = find(creditor_agent[0], 'FinInstnId')[0]
            for element in list(institution):
                institution.remove(element)
        else:
            creditor = find(tx, 'Cdtr')[0]
            institution = new_element(new_element(tx, 'CdtrAgt', tx.index(creditor)), 'FinInstnId')
        # pain.001.001.03 and the older German schemas use <BIC>, later versions use <BICFI>
        version = re.search(r'pain\.001\.(\d{3})\.(\d{2})', namespace or '')
        use_bicfi = version is not None and version.group(1) == '001' and int(version.group(2)) >= 4
        new_element(institution, 'BICFI' if use_bicfi else 'BIC').text = bic

    if endtoend_id is not None:
        find(tx, 'PmtId/EndToEndId')[0].text = endtoend_id

    for message_id in root.xpath('//*[local-name()="GrpHdr"]/*[local-name()="MsgId"]'):
        message_id.text = make_msg_id()
    for creation_time in root.xpath('//*[local-name()="GrpHdr"]/*[local-name()="CreDtTm"]'):
        creation_time.text = datetime.now().strftime('%Y-%m-%dT%H:%M:%S')

    changed_message = etree.tostring(root, xml_declaration=True, encoding='UTF-8')
    if _is_valid_sepa_transfer_pain(changed_message) is False and _is_valid_sepa_transfer_pain(pain_message):
        # Do not include or chain the validation error, it contains account data
        raise ValueError("The changed pain message does not comply with its schema, please check the new values.")
    return changed_message


def parse_sepa_transfer_pain(pain_message):
    """
    Read the payment of a SEPA pain.001 credit transfer message with exactly one payment, e.g. one returned by
    ``get_standing_orders``. This is the counterpart to ``modify_sepa_transfer_pain``.

    :param pain_message: pain.001 message as ``bytes`` or ``str``
    :return: ``SEPATransferPayment`` object. Values that are missing in the message are ``None``.
    """
    if isinstance(pain_message, str):
        pain_message = pain_message.encode('utf-8')
    root = etree.fromstring(pain_message)

    def find(node, path):
        # Namespace-agnostic, since the pain.001 version depends on the bank
        return node.xpath('./' + '/'.join('*[local-name()="{}"]'.format(p) for p in path.split('/')))

    def text(node, path):
        found = find(node, path)
        return found[0].text.strip() if found and found[0].text else None

    transactions = root.xpath('//*[local-name()="CdtTrfTxInf"]')
    if len(transactions) != 1:
        raise ValueError("Only pain messages with exactly one payment are supported.")
    tx = transactions[0]

    instructed_amount = find(tx, 'Amt/InstdAmt')
    if instructed_amount and instructed_amount[0].text:
        amount = Amount(decimal.Decimal(instructed_amount[0].text.strip()), instructed_amount[0].get('Ccy'))
    else:
        amount = None

    purposes = [e.text.strip() for e in find(tx, 'RmtInf/Ustrd') if e.text]

    return SEPATransferPayment(
        recipient_name=text(tx, 'Cdtr/Nm'),
        iban=text(tx, 'CdtrAcct/Id/IBAN'),
        # pain.001.001.03 and the older German schemas use <BIC>, later versions use <BICFI>
        bic=text(tx, 'CdtrAgt/FinInstnId/BIC') or text(tx, 'CdtrAgt/FinInstnId/BICFI'),
        amount=amount,
        reason=' '.join(purposes) or None,
        endtoend_id=text(tx, 'PmtId/EndToEndId'),
    )


def classproperty(f):
    class fx:
        def __init__(self, getter):
            self.getter = getter
        def __get__(self, obj, type=None):
            return self.getter(type)
    return fx(f)


def compress_datablob(magic: bytes, version: int, data: dict):
    data = dict(data)
    for k, v in data.items():
        if k.endswith("_bin"):
            if v:
                data[k] = base64.b64encode(v).decode("us-ascii")
    serialized = json.dumps(data).encode('utf-8')
    compressed = zlib.compress(serialized, 9)
    return b';'.join([magic, b'1', str(version).encode('us-ascii'), compressed])


def decompress_datablob(magic: bytes, blob: bytes, obj: object = None):
    """
    `blob` **MUST NOT** be from an untrusted source.
    """
    if not blob.startswith(magic):
        raise ValueError("Incorrect data blob")
    s = blob.split(b';', 3)
    if len(s) != 4:
        raise ValueError("Incorrect data blob")
    if not s[1].isdigit() or not s[2].isdigit():
        raise ValueError("Incorrect data blob")
    encoding_version = int(s[1].decode('us-ascii'), 10)
    blob_version = int(s[2].decode('us-ascii'), 10)

    if encoding_version != 1:
        raise ValueError("Unsupported encoding version {}".format(encoding_version))

    decompressed = zlib.decompress(s[3])
    data = json.loads(decompressed.decode('utf-8'))
    for k, v in data.items():
        if k.endswith("_bin"):
            if v:
                data[k] = base64.b64decode(v.encode('us-ascii'))

    if obj:
        setfunc = getattr(obj, "_set_data_v{}".format(blob_version), None)
        if not setfunc:
            raise ValueError("Unknown data blob version")

        setfunc(data)
    else:
        return blob_version, data


class SubclassesMixin:
    @classmethod
    def _all_subclasses(cls):
        for subcls in cls.__subclasses__():
            yield from subcls._all_subclasses()
        yield cls


class DocTypeMixin:
    _DOC_TYPE = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        type_ = self._DOC_TYPE
        if type_ is None:
            if isinstance(getattr(self, 'type', None), type):
                type_ = getattr(self, 'type')

        if type_ is not None:
            if not self.__doc__:
                self.__doc__ = ""

            name = type_.__name__
            if type_.__module__ != 'builtins':
                name = "{}.{}".format(type_.__module__, name)

            self.__doc__ = self.__doc__ + "\n\n:type: :class:`{}`".format(name)


class FieldRenderFormatStringMixin:
    _FORMAT_STRING = None

    def _render_value(self, value):
        retval = self._FORMAT_STRING.format(value)
        self._check_value_length(retval)

        return retval


class FixedLengthMixin:
    _FIXED_LENGTH = [None, None, None]
    _DOC_TYPE = str

    def __init__(self, *args, **kwargs):
        for i, a in enumerate(('length', 'min_length', 'max_length')):
            kwargs[a] = self._FIXED_LENGTH[i] if len(self._FIXED_LENGTH) > i else None

        super().__init__(*args, **kwargs)


class ShortReprMixin:
    def __repr__(self):
        return "{}{}({})".format(
            "{}.".format(self.__class__.__module__),
            self.__class__.__name__,
            ", ".join(
                ("{!r}".format(value) if not name.startswith("_") else "{}={!r}".format(name, value))
                for (name, value) in self._repr_items
            )
        )

    def print_nested(self, stream=None, level=0, indent="    ", prefix="", first_level_indent=True, trailer="", print_doc=True, first_line_suffix=""):
        stream.write(
            ( (prefix + level*indent) if first_level_indent else "")
            + "{!r}{}{}\n".format(self, trailer, first_line_suffix)
        )


class MT535_Miniparser:
    re_identification = re.compile(r"^:35B:ISIN\s(.*)\|(.*)\|(.*)$")
    re_marketprice = re.compile(r"^:90B::MRKT\/\/ACTU\/([A-Z]{3})(\d*),{1}(\d*)$")
    re_pricedate = re.compile(r"^:98A::PRIC\/\/(\d*)$")
    re_pieces = re.compile(r"^:93B::AGGR\/\/UNIT\/(\d*),(\d*)$")
    re_totalvalue = re.compile(r"^:19A::HOLD\/\/([A-Z]{3})(\d*),{1}(\d*)$")
    re_acquisitionprice = re.compile(r"^:70E::HOLD\/\/\d*STK\|2(\d*?),{1}(\d*?)\+([A-Z]{3})$")

    def parse(self, lines):
        retval = []
        # First: Collapse multiline clauses into one clause
        clauses = self.collapse_multilines(lines)
        # Second: Scan sequence of clauses for financial instrument
        # sections
        finsegs = self.grab_financial_instrument_segments(clauses)
        # Third: Extract financial instrument data
        for finseg in finsegs:
            isin, name, market_price, price_symbol, price_date, pieces, acquisitionprice = (None,)*7
            for clause in finseg:
                # identification of instrument
                # e.g. ':35B:ISIN LU0635178014|/DE/ETF127|COMS.-MSCI EM.M.T.U.ETF I'
                m = self.re_identification.match(clause)
                if m:
                    isin = m.group(1)
                    name = m.group(3)
                # current market price
                # e.g. ':90B::MRKT//ACTU/EUR38,82'
                m = self.re_marketprice.match(clause)
                if m:
                    price_symbol = m.group(1)
                    market_price = float(m.group(2) + "." + m.group(3))
                # date of market price
                # e.g. ':98A::PRIC//20170428'
                m = self.re_pricedate.match(clause)
                if m:
                    price_date = datetime.strptime(m.group(1), "%Y%m%d").date()
                # number of pieces
                # e.g. ':93B::AGGR//UNIT/16,8211'
                m = self.re_pieces.match(clause)
                if m:
                    pieces = float(m.group(1) + "." + m.group(2))
                # total value of holding
                # e.g. ':19A::HOLD//EUR970,17'
                m = self.re_totalvalue.match(clause)
                if m:
                    total_value = float(m.group(2) + "." + m.group(3))
                # Acquisition price
                # e.g ':70E::HOLD//1STK23,968293+EUR'
                m = self.re_acquisitionprice.match(clause)
                if m:
                    acquisitionprice = float(m.group(1) + '.' + m.group(2))

            # processed all clauses
            retval.append(
                Holding(
                    ISIN=isin, name=name, market_value=market_price,
                    value_symbol=price_symbol, valuation_date=price_date,
                    pieces=pieces, total_value=total_value,
                    acquisitionprice=acquisitionprice))
        return retval

    def collapse_multilines(self, lines):
        clauses = []
        prevline = ""
        for line in lines:
            if line.startswith(":"):
                if prevline != "":
                    clauses.append(prevline)
                prevline = line
            elif line.startswith("-"):
                # last line
                clauses.append(prevline)
                clauses.append(line)
            else:
                prevline += "|{}".format(line)
        return clauses

    def grab_financial_instrument_segments(self, clauses):
        retval = []
        stack = []
        within_financial_instrument = False
        for clause in clauses:
            if clause.startswith(":16R:FIN"):
                # start of financial instrument
                within_financial_instrument = True
            elif clause.startswith(":16S:FIN"):
                # end of financial instrument - move stack over to
                # return value
                retval.append(stack)
                stack = []
                within_financial_instrument = False
            else:
                if within_financial_instrument:
                    stack.append(clause)
        return retval


class Password(str):
    protected = False

    def __init__(self, value):
        self.value = value
        self.blocked = False

    @classmethod
    @contextmanager
    def protect(cls):
        try:
            cls.protected = True
            yield None
        finally:
            cls.protected = False

    def block(self):
        self.blocked = True

    def __str__(self):
        if self.blocked and not self.protected:
            raise Exception("Refusing to use PIN after block")
        return '***' if self.protected else str(self.value)

    def __repr__(self):
        return self.__str__().__repr__()

    def __add__(self, other):
        return self.__str__().__add__(other)

    def replace(self, *args, **kwargs):
        return self.__str__().replace(*args, **kwargs)


class RepresentableEnum(Enum):
    def __repr__(self):
        return "{}.{}.{}".format(self.__class__.__module__, self.__class__.__name__, self.name)

    def __str__(self):
        return self.value


def minimal_interactive_cli_bootstrap(client):
    """
    This is something you usually implement yourself to ask your user in a nice, user-friendly way about these things.
    This is mainly included to keep examples in the documentation simple and allow you to get started quickly.
    """
    # Fetch available TAN mechanisms by the bank, if we don't know it already. If the client was created with cached data,
    # the function is already set.
    if not client.get_current_tan_mechanism():
        client.fetch_tan_mechanisms()
        mechanisms = list(client.get_tan_mechanisms().items())
        if len(mechanisms) > 1:
            print("Multiple tan mechanisms available. Which one do you prefer?")
            for i, m in enumerate(mechanisms):
                print(i, "Function {p.security_function}: {p.name}".format(p=m[1]))
            choice = input("Choice: ").strip()
            client.set_tan_mechanism(mechanisms[int(choice)][0])

    if client.selected_tan_medium is None and client.is_tan_media_required():
        print("We need the name of the TAN medium, let's fetch them from the bank")
        m = client.get_tan_media()
        if len(m[1]) == 1:
            client.set_tan_medium(m[1][0])
        elif len(m[1]) == 0:
            # This is a workaround for when the dialog already contains return code 3955.
            # This occurs with e.g. Sparkasse Heidelberg, which apparently does not require us to choose a
            # medium for pushTAN but is totally fine with keeping "" as a TAN medium.
            client.selected_tan_medium = ""
        else:
            print("Multiple tan media available. Which one do you prefer?")
            for i, mm in enumerate(m[1]):
                print(i,
                      "Medium {p.tan_medium_name}: Phone no. {p.mobile_number_masked}, Last used {p.last_use}".format(
                          p=mm))
            choice = input("Choice: ").strip()
            client.set_tan_medium(m[1][int(choice)])


class LogConfiguration(threading.local):
    """Thread-local configuration object to guide log output.

    reduced: Reduce verbosity of logging output by suppressing the encrypting/signature elements and outputting the payload only.
    """
    def __init__(self, reduced=False):
        super().__init__()
        self.reduced = reduced

    @staticmethod
    def set(reduced=False):
        """Permanently change the log configuration for this thread."""
        log_configuration.reduced = reduced

    @staticmethod
    @contextmanager
    def changed(reduced=False):
        """Temporarily change the log configuration for this thread."""
        old_reduced = log_configuration.reduced
        log_configuration.set(reduced=reduced)
        yield
        log_configuration.set(reduced=old_reduced)


log_configuration = LogConfiguration()

try:
    from enum_tools import document_enum

    doc_enum = document_enum
except ImportError:
    def doc_enum(an_enum: EnumType) -> EnumType:
        return an_enum


def decode_phototan_image(data):
    """
    This decodes photoTAN data sent as challenge_hhduc into its mime type and the actual image data.

    :returns: a dictionary with two values, 'mime_type' and 'image'
    :rtype: dict

    The markup of the data is taken from https://github.com/hbci4j/hbci4java/blob/c8eabe6809e8d0271f944ea28a59ed6b736af56e/src/main/java/org/kapott/hbci/manager/MatrixCode.java#L61-L97
    The encoding is taken from https://github.com/hbci4j/hbci4java/blob/c8eabe6809e8d0271f944ea28a59ed6b736af56e/src/main/java/org/kapott/hbci/comm/Comm.java#L46
    """
    # Mime type length is the first two bytes of data
    mime_type_length = int.from_bytes(data[:2], byteorder='big')

    # The mime type follows from byte three to (mime_type_length - 1)
    mime_type = data[2:2 + mime_type_length].decode("iso-8859-1")

    # The image length is coded in the next two bytes
    image_length_start = 2 + mime_type_length
    image_length = int.from_bytes(data[image_length_start:2 + image_length_start], byteorder='big')

    # The actual image data is everything that follows.
    # To be compatible with possible future extensions, we still slice the data
    image = data[2 + image_length_start: 2 + image_length_start + image_length]

    return {
        "mime_type": mime_type,
        "image": image
    }

