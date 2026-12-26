import functools

from services.audit_log import IAuditLog

_ID_ATTRIBUTES = (
    "claim_id", "request_id", "license_id", "plan_id", "serial_number", "employee_id",
)


class Audited:
    """Wraps a service. Each successful call to a listed method is written to the audit log.

    actions maps a method name to a label, or to (label, argument_count) when more
    than the first argument should be logged. Failed calls are not logged, and
    methods that are not listed pass straight through.
    """

    def __init__(self, inner, audit: IAuditLog, actions: dict) -> None:
        self._inner = inner
        self._audit = audit
        self._actions = {
            name: spec if isinstance(spec, tuple) else (spec, 1)
            for name, spec in actions.items()
        }

    def __getattr__(self, name: str):
        attribute = getattr(self._inner, name)
        if name not in self._actions or not callable(attribute):
            return attribute
        label, count = self._actions[name]

        @functools.wraps(attribute)
        def audited_call(*args, **kwargs):
            result = attribute(*args, **kwargs)
            self._audit.record(label, _describe(args, kwargs, count, result))
            return result

        return audited_call


def _describe(args, kwargs, count: int, result) -> str:
    values = [str(v) for v in (list(args) + list(kwargs.values()))[:count]]
    text = ", ".join(values)
    if isinstance(result, list):
        return f"{text} -> {len(result)} item(s)"
    identifier = _result_id(result)
    if identifier and identifier not in values:
        return f"{text} -> {identifier}" if text else identifier
    return text


def _result_id(result) -> str | None:
    for attribute in _ID_ATTRIBUTES:
        value = getattr(result, attribute, None)
        if isinstance(value, str) and value:
            return value
    nested = getattr(result, "claim", None)  # ClaimSubmission wraps a claim
    return _result_id(nested) if nested is not None else None
