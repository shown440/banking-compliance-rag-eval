"""The shared base models every API schema inherits.

One base class per direction, so the policy for untrusted input and the
policy for outbound responses are stated once and cannot drift apart.

**Requests forbid unknown fields.** A client sending ``top_k_`` instead of
``top_k`` gets a 422 naming the field, rather than silently receiving
results computed with the default. In a financial API, silently ignoring
part of a request is the worse failure.

**Responses allow attribute population**, so an ORM row or a dataclass can
be returned directly without a hand-written mapping step.

Request-এ অজানা field মানেই 422 — চুপচাপ উপেক্ষা করা হয় না, কারণ তাহলে
ব্যবহারকারী ভাববে তার চাওয়া মানা হয়েছে।
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class _Response(BaseModel):
    model_config = ConfigDict(extra="ignore")


def cacheable_dump(model: BaseModel) -> dict[str, Any]:
    """Serialize a model so that ``model_validate`` can read it back.

    ``model_dump`` includes computed fields, and the domain models in this
    project set ``extra="forbid"`` on purpose, so feeding a plain dump
    back into ``model_validate`` raises one validation error per computed
    field. That turned every answer-cache *hit* into a 500 while every
    miss succeeded — the failure only appears on the second identical
    question, which is why it survived the unit suite.

    Computed fields are derived from stored fields, so dropping them
    loses nothing: they are recomputed on validation.

    Dump করার সময় computed field গুলো বাদ দেওয়া হয়, কারণ আমাদের domain
    model গুলোতে ``extra="forbid"`` — না বাদ দিলে cache hit-এ 500 আসে।
    Computed field গুলো stored field থেকেই হিসাব হয়, তাই কিছুই হারায় না।
    """
    return _strip_computed(model, model.model_dump(mode="json"))


def _strip_computed(model: BaseModel, data: Any) -> Any:
    """Remove every computed field of ``model`` and of its nested models."""
    if not isinstance(data, dict):
        return data
    for name in type(model).model_computed_fields:
        data.pop(name, None)
    for name in type(model).model_fields:
        if name in data:
            data[name] = _strip_nested(getattr(model, name, None), data[name])
    return data


def _strip_nested(value: Any, data: Any) -> Any:
    """Walk models, lists and dicts; anything else is returned unchanged."""
    if isinstance(value, BaseModel):
        return _strip_computed(value, data)
    if isinstance(value, (list, tuple)) and isinstance(data, list):
        return [_strip_nested(item, part) for item, part in zip(value, data, strict=False)]
    if isinstance(value, dict) and isinstance(data, dict):
        return {key: _strip_nested(value.get(key), part) for key, part in data.items()}
    return data
