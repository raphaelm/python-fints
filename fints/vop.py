"""Results of the Verification of Payee (VoP, Namensabgleich)

The bank answers the check of an order with HIVPP: for a single transfer with
the result in the segment (``vop_single_result``), for a batch with a payment
status report (pain.002) with the result per transfer.
"""
from dataclasses import dataclass, field
from typing import List, Optional

from lxml import etree

#: The payee matches
VOP_MATCH = 'RCVC'
#: Close match, the bank knows the payee by another name
VOP_CLOSE_MATCH = 'RVMC'
#: No match
VOP_NO_MATCH = 'RVNM'
#: The check was not possible
VOP_NOT_APPLICABLE = 'RVNA'
#: The check is not finished yet
VOP_PENDING = 'PDNG'


@dataclass
class VoPTransactionResult:
    """Result of the check of one transfer"""
    result: Optional[str] = None
    end_to_end_id: Optional[str] = None
    iban: Optional[str] = None
    #: Name of the payee as sent, or as known by the bank for a close match
    name: Optional[str] = None
    #: Additional information of the bank, e.g. the reason of a RVNA
    info: Optional[str] = None


@dataclass
class VoPResult:
    """Result of the check of an order, single transfer or batch"""
    #: Result of the whole order: RCVC only if all transfers match, PDNG if
    #: one is still pending, otherwise the result of the bank for the group,
    #: or the first result which is not a match
    result: Optional[str] = None
    transactions: List[VoPTransactionResult] = field(default_factory=list)
    #: Additional information of the bank on the whole order
    info: List[str] = field(default_factory=list)

    @property
    def is_match(self):
        return self.result == VOP_MATCH

    @classmethod
    def from_hivpp(cls, hivpp):
        """Return the result of a HIVPP segment"""
        single = hivpp.vop_single_result
        if single is not None and single.result:
            info = single.na_reason or single.info_IBAN or single.other_identification
            transaction = VoPTransactionResult(
                result=single.result,
                iban=single.recipient_IBAN,
                name=single.close_match_name,
                info=info,
            )
            return cls(result=single.result, transactions=[transaction])
        if hivpp.payment_status_report:
            return cls.from_payment_status_report(hivpp.payment_status_report)
        return cls()

    @classmethod
    def from_payment_status_report(cls, report):
        """Return the result of a payment status report (pain.002)"""
        if isinstance(report, str):
            report = report.encode('utf-8')
        parser = etree.XMLParser(resolve_entities=False, no_network=True)
        root = etree.fromstring(report, parser=parser)

        def find(node, path):
            return node.xpath(
                '/'.join("*[local-name()='{}']".format(name) for name in path.split('/'))
            )

        def text(node, path):
            found = find(node, path)
            return found[0].text.strip() if found and found[0].text else None

        def infos(node):
            return [
                info.text.strip()
                for info in find(node, 'StsRsnInf/AddtlInf')
                if info.text and info.text.strip()
            ]

        report_node = find(root, 'CstmrPmtStsRpt')
        report_node = report_node[0] if report_node else root
        result = cls()
        group_status = None
        for group in find(report_node, 'OrgnlGrpInfAndSts'):
            group_status = text(group, 'GrpSts') or group_status
            result.info += infos(group)
        for payment in find(report_node, 'OrgnlPmtInfAndSts'):
            result.info += infos(payment)
            for transaction in find(payment, 'TxInfAndSts'):
                result.transactions.append(VoPTransactionResult(
                    result=text(transaction, 'TxSts'),
                    end_to_end_id=text(transaction, 'OrgnlEndToEndId'),
                    iban=text(transaction, 'OrgnlTxRef/CdtrAcct/Id/IBAN'),
                    name=text(transaction, 'OrgnlTxRef/Cdtr/Pty/Nm') or text(transaction, 'OrgnlTxRef/Cdtr/Nm'),
                    info=' '.join(infos(transaction)) or None,
                ))
        result.result = cls._summarize(group_status, [t.result for t in result.transactions])
        return result

    @staticmethod
    def _summarize(group_status, results):
        if not results:
            return group_status
        if all(result == VOP_MATCH for result in results):
            return VOP_MATCH
        if VOP_PENDING in results:
            return VOP_PENDING
        # Only a known result of the group: Atruvia sends e.g. RVCM, which
        # says nothing more than the results of the transfers
        if group_status in (VOP_CLOSE_MATCH, VOP_NO_MATCH, VOP_NOT_APPLICABLE):
            return group_status
        return next(result for result in results if result != VOP_MATCH)
