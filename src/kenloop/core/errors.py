"""Exit contract, one meaning per code.

0  ok
1  findings: the check ran and found problems (claims violations, a refusal)
2  NOT EVALUABLE: cannot run or cannot judge; the message says which and why
3  drift: a topic's derived state disagrees with its log (``rebuild``)
64 usage error
"""
OK, FINDINGS, NOT_EVALUABLE, DRIFT, USAGE = 0, 1, 2, 3, 64


class KenloopError(Exception):
    code = FINDINGS


class Refused(KenloopError):
    code = FINDINGS


class NotEvaluable(KenloopError):
    code = NOT_EVALUABLE


class UsageError(KenloopError):
    code = USAGE


class Drifted(KenloopError):
    code = DRIFT


class NewerValue(ValueError):
    """A ledger row names a value this ken does not know (a mode, question type, result...) in a
    plain-word shape: most likely written by a newer ken. The row is kept on disk and reported, earns
    no credit here, and does not count as damage, so an older ken never locks a home a newer one wrote."""
