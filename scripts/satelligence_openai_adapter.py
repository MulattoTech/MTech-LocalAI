"""Slice 04: offline Responses request/stream adapter and fixture billing integration.

Not an OpenAI client: no SDK import, network transport, credential retrieval,
production switch, retry or settlement authority. Only literal in-memory test
exchanges may be dispatched. Published prices below are reference estimates,
not authenticated billing evidence or proof of an account's model eligibility.
"""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
import hashlib
import json
import re

from satelligence_budget import BudgetDenied, CATEGORY_CAPS, text_cost_bound
from satelligence_credit_gate import FixtureLedger, TextRequest

# 2026-11-24 UTC; official model/pricing and prompt-caching docs.
# Standard short-context; 30-minute cache writes are a total input rate,
# not an additional surcharge. Assume every bounded input token is written.
PRICE_REFERENCE_DATE = "2026-11-24"
REFERENCE_RATES = MappingProxyType({
    "gpt-6.2-sol": (2_500_000, 10_000_000),
    "gpt-6.2-astra": (10_000_000, 40_000_000),
})
_FIXTURE_MODELS = MappingProxyType({
    "gpt-6.2-sol": "fixture-gpt-6-2-sol",
    "gpt-6.2-astra": "fixture-gpt-6-2-astra",
})
_EFFORT = frozenset(("low", "medium", "high", "xhigh"))
_MAX_INPUT_TOKENS = 32768
_MAX_OUTPUT_TOKENS = 3072
_MAX_BODY = 30000
_MAX_LINE = 262144
_MAX_STREAM = 2*1024*1024
_MAX_EVENTS = 8192
_MAX_VISIBLE = 131072
_ID = re.compile(r"[A-Za-z0-9_-]{1,128}", re.ASCII)
_HEX = re.compile(r"[0-9a-f]{64}", re.ASCII)


class AdapterDenied(BudgetDenied):
    """Offline admission or protocol failure; no cloud execution allowed."""


def production_transport(*_args, **_kwargs):
    """Intentionally impossible to enable, including via env or supplied key."""
    raise AdapterDenied("production transport is not implemented or authorized")


def _need(condition, reason):
    if not condition:
        raise AdapterDenied(reason)


def _integer(value, low, high):
    return type(value) is int and low <= value <= high


def _match(pattern, value):
    return type(value) is str and pattern.fullmatch(value) is not None


def _text(value, maximum, *, allow_empty=True):
    _need(type(value) is str and "\0" not in value, "invalid text field")
    try:
        length = len(value.encode("utf-8", "strict"))
    except UnicodeError:
        raise AdapterDenied("invalid Unicode text field") from None
    _need(length <= maximum and (allow_empty or length > 0), "text field exceeds budget")
    return length


def _canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("ascii")


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        _need(key not in result, "duplicate JSON member")
        result[key] = value
    return result


def _constant(_):
    raise AdapterDenied("nonfinite JSON value")


def _decode(data):
    try:
        return json.loads(data.decode("utf-8", "strict"), object_pairs_hook=_pairs,
                          parse_constant=_constant)
    except (UnicodeError, ValueError, TypeError, RecursionError, OverflowError):
        raise AdapterDenied("invalid bounded JSON") from None


def _model(model):
    _need(type(model) is str and model in REFERENCE_RATES, "model not in fixture allowlist")
    return model


def estimate_reference_micros(model, input_token_bound, max_output_tokens):
    """Conservative short-context reference estimate, NOT spending authorization.

    Token counts must be independently established for real requests. This
    offline adapter takes explicit fixture bounds, not bytes-as-token proofs.
    The output limit includes reasoning and nonvisible output tokens.
    """
    model = _model(model)
    _need(_integer(input_token_bound, 1, _MAX_INPUT_TOKENS) and
          _integer(max_output_tokens, 1, _MAX_OUTPUT_TOKENS),
          "invalid fixture token limits")
    return text_cost_bound(input_token_bound, max_output_tokens, *REFERENCE_RATES[model])


def _body(model, effort, messages, max_output_tokens):
    _model(model)
    _need(type(effort) is str and effort in _EFFORT, "unsupported reasoning effort")
    _need(type(messages) is list and 1 <= len(messages) <= 64, "bounded text conversation required")
    clean = []
    size = 0
    for msg in messages:
        _need(type(msg) is dict and set(msg) == {"role", "content"} and
              type(msg["role"]) is str and msg["role"] in ("user", "assistant", "developer", "system"),
              "unsupported message fields or role")
        size += _text(msg["content"], _MAX_BODY)
        _need(size <= _MAX_BODY, "conversation too large")
        clean.append({"role": msg["role"], "content": msg["content"]})
    _need(clean[-1]["role"] == "user", "conversation must end with user text")
    _need(_integer(max_output_tokens, 1, _MAX_OUTPUT_TOKENS), "invalid output budget")
    result = _canonical({
        "model": model, "input": clean, "reasoning": {"effort": effort},
        "max_output_tokens": max_output_tokens, "stream": True, "store": False,
        "background": False, "tools": [], "tool_choice": "none",
        "service_tier": "default", "truncation": "disabled",
        "prompt_cache_options": {"ttl": "30m"},
    })
    _need(len(result) <= _MAX_BODY, "serialized request exceeds budget")
    return result


@dataclass(frozen=True)
class PreparedRequest:
    key: str
    category: str
    model: str
    effort: str
    input_token_bound: int
    max_output_tokens: int
    deadline_seconds: int
    body: bytes
    payload_sha256: str

    def validate(self):
        _need(_match(_ID, self.key) and type(self.category) is str and
              self.category in CATEGORY_CAPS and
              _integer(self.deadline_seconds, 1, 300), "invalid request scope or deadline")
        estimate_reference_micros(self.model, self.input_token_bound, self.max_output_tokens)
        _need(type(self.body) is bytes and 0 < len(self.body) <= _MAX_BODY and
              _match(_HEX, self.payload_sha256) and
              hashlib.sha256(self.body).hexdigest() == self.payload_sha256,
              "serialized request digest mismatch")
        value = _decode(self.body)
        _need(type(value) is dict and "input" in value, "invalid serialized request")
        _need(self.body == _body(self.model, self.effort, value["input"], self.max_output_tokens),
              "serialized request differs from fixed policy")
        return self

    def fixture_request(self):
        self.validate()
        return TextRequest(self.key, self.category, self.payload_sha256,
                           _FIXTURE_MODELS[self.model], "/v1/responses",
                           self.input_token_bound, self.max_output_tokens, self.deadline_seconds)


def build_request(*, key, category, model, effort, messages, input_token_bound,
                  max_output_tokens, deadline_seconds=30):
    """Prepare exact immutable request bytes. No API or credential operation."""
    body = _body(model, effort, messages, max_output_tokens)
    return PreparedRequest(key, category, model, effort, input_token_bound,
                           max_output_tokens, deadline_seconds, body,
                           hashlib.sha256(body).hexdigest()).validate()


@dataclass(frozen=True)
class Terminal:
    model: str
    status: str
    reason: str
    usage: dict | None = None
    response_id: str | None = None

    def to_json(self):
        return {"providerId": "openai-responses-fixture", "model": self.model,
                "status": self.status, "reason": self.reason,
                "responseId": self.response_id, "usage": self.usage,
                "testOnly": True, "external_api_used": False}


def _usage(value, plan, *, required):
    if value is None:
        _need(not required, "completed fixture missing usage")
        return None
    _need(type(value) is dict, "invalid fixture usage")
    i, o, total = (value.get(k) for k in ("input_tokens", "output_tokens", "total_tokens"))
    _need(_integer(i, 0, plan.input_token_bound) and
          _integer(o, 0, plan.max_output_tokens) and
          _integer(total, 0, plan.input_token_bound+plan.max_output_tokens) and
          total == i+o, "reported usage exceeds fixture reservation or is inconsistent")
    inputs, outputs = value.get("input_tokens_details"), value.get("output_tokens_details")
    _need(type(inputs) is dict and type(outputs) is dict and
          _integer(inputs.get("cached_tokens"), 0, i) and
          _integer(outputs.get("reasoning_tokens"), 0, o), "invalid usage details")
    # Report only these known counts. Never derive a financial settlement from them.
    return {"input_tokens": i, "output_tokens": o, "total_tokens": total,
            "input_tokens_details": {"cached_tokens": inputs["cached_tokens"]},
            "output_tokens_details": {"reasoning_tokens": outputs["reasoning_tokens"]}}


@dataclass
class _Item:
    identity: str
    kind: str
    text: str = ""
    part: bool = False
    text_done: bool = False
    part_done: bool = False
    done: bool = False
    final_status: str | None = None


class ResponseStream:
    """Incremental bounded SSE subset; all emitted deltas remain provisional.

    The synthetic schema exercises message/opaque reasoning item lifecycles,
    visible text, failures and usage. Unknown event families fail closed.
    Completion requires matching final output, terminal event and clean EOF.
    This is not a full implementation of the live API event catalog.
    """

    def __init__(self, plan):
        _need(type(plan) is PreparedRequest, "prepared fixture request required")
        self.plan = plan.validate()
        self._pending = bytearray()
        self._data = []
        self._data_bytes = 0
        self._event = None
        self._raw = self._events = self._visible = 0
        self._sequence = None
        self._response_id = None
        self._progress = False
        self._items = []
        self._terminal = None
        self._failed = self._finished = False

    def _reject(self):
        self._failed = True
        self._pending.clear()
        self._data.clear()

    def feed(self, chunk):
        try:
            _need(not self._failed and not self._finished, "fixture stream is closed")
            _need(type(chunk) is bytes and len(chunk) <= _MAX_STREAM-self._raw,
                  "fixture stream exceeds byte budget")
            self._raw += len(chunk)
            self._pending.extend(chunk)
            visible = []
            while True:
                index = self._pending.find(b"\n")
                if index < 0:
                    _need(len(self._pending) <= _MAX_LINE, "oversize SSE line")
                    break
                _need(index <= _MAX_LINE, "oversize SSE line")
                line = bytes(self._pending[:index])
                del self._pending[:index+1]
                if line.endswith(b"\r"):
                    line = line[:-1]
                visible.extend(self._line(line))
            return visible
        except AdapterDenied:
            self._reject()
            raise

    def _line(self, line):
        _need(b"\r" not in line and b"\0" not in line, "invalid SSE framing")
        if not line:
            if not self._data:
                _need(self._event is None, "empty named SSE event")
                return []
            raw = b"\n".join(self._data)
            event_name = self._event
            self._data, self._data_bytes, self._event = [], 0, None
            return self._dispatch(_decode(raw), event_name)
        _need(self._terminal is None, "trailing event after terminal")
        if line.startswith(b":"):
            return []
        name, separator, value = line.partition(b":")
        _need(bool(separator), "invalid SSE field")
        if value.startswith(b" "):
            value = value[1:]
        if name == b"event":
            _need(self._event is None and 0 < len(value) <= 128, "invalid SSE event name")
            try:
                self._event = value.decode("ascii")
            except UnicodeError:
                raise AdapterDenied("invalid SSE event name") from None
        elif name == b"data":
            self._data_bytes += len(value)+1
            _need(self._data_bytes <= _MAX_LINE and len(self._data) < 4096, "oversize SSE event")
            self._data.append(value)
        else:
            raise AdapterDenied("unsupported SSE field")
        return []

    def _response(self, value, expected_status, *, initial=False):
        _need(type(value) is dict and _match(_ID, value.get("id")) and
              value.get("model") == self.plan.model and value.get("status") == expected_status and
              value.get("service_tier") == "default" and value.get("store") is False and
              value.get("tools") == [] and value.get("background", False) is False and
              type(value.get("output")) is list, "unexpected response identity, mode or shape")
        if initial:
            _need(self._response_id is None and not value["output"] and value.get("usage") is None,
                  "invalid initial fixture response")
            self._response_id = value["id"]
        else:
            _need(value["id"] == self._response_id, "response identity changed")
        return value

    def _item_at(self, e):
        index = e.get("output_index")
        _need(_integer(index, 0, len(self._items)-1), "unknown output item")
        item = self._items[index]
        _need(not item.done, "event after item completion")
        return item

    def _part_at(self, e):
        item = self._item_at(e)
        _need(item.kind == "message" and e.get("item_id") == item.identity and
              _integer(e.get("content_index"), 0, 0), "unexpected message part identity")
        return item

    @staticmethod
    def _part(value, expected_text):
        _need(type(value) is dict and value.get("type") == "output_text" and
              value.get("annotations") == [] and value.get("text") == expected_text,
              "unexpected output content part")
        _text(value["text"], _MAX_VISIBLE)

    @staticmethod
    def _opaque_reasoning(value):
        # Never expose, retain, or replay reasoning summaries or encrypted content.
        _need(type(value) is dict and value.get("summary") == [] and
              "content" not in value, "unsupported reasoning item content")

    def _check_item(self, value, item, *, complete):
        _need(type(value) is dict and value.get("id") == item.identity and
              value.get("type") == item.kind, "output item identity changed")
        if item.kind == "reasoning":
            self._opaque_reasoning(value)
            return
        _need(value.get("role") == "assistant" and type(value.get("content")) is list and
              value.get("status") in (("completed",) if complete else ("completed", "incomplete", "in_progress")),
              "unexpected assistant item status")
        if item.part:
            _need(len(value["content"]) == 1, "unexpected assistant part count")
            self._part(value["content"][0], item.text)
        else:
            _need(not value["content"], "undelivered assistant content")
        if complete:
            _need(item.part and item.text_done and item.part_done, "unfinished assistant part")

    def _dispatch(self, e, event_name):
        _need(self._terminal is None and self._events < _MAX_EVENTS and type(e) is dict and
              type(e.get("type")) is str, "invalid or trailing fixture event")
        kind, seq = e["type"], e.get("sequence_number")
        _need(event_name is None or event_name == kind, "SSE event/type mismatch")
        _need(_integer(seq, 0, _MAX_EVENTS+1) and
              (seq in (0,1) if self._sequence is None else seq == self._sequence+1),
              "duplicate or unordered SSE event")
        self._sequence = seq
        self._events += 1
        if kind == "response.created":
            self._response(e.get("response"), "in_progress", initial=True)
            return []
        _need(self._response_id is not None, "missing response creation event")
        if kind == "response.in_progress":
            r = self._response(e.get("response"), "in_progress")
            _need(not self._progress and not self._items and not r["output"] and r.get("usage") is None,
                  "unexpected response progress event")
            self._progress = True
        elif kind == "response.output_item.added":
            value, index = e.get("item"), e.get("output_index")
            _need(_integer(index, len(self._items), len(self._items)) and len(self._items) < 16 and
                  type(value) is dict and value.get("type") in ("reasoning", "message") and
                  _match(_ID, value.get("id")) and
                  all(x.identity != value["id"] for x in self._items),
                  "unsupported output item or index")
            if value["type"] == "message":
                _need(value.get("role") == "assistant" and value.get("status") == "in_progress" and
                      value.get("content") == [] and all(x.kind != "message" for x in self._items),
                      "unexpected assistant item")
            else:
                self._opaque_reasoning(value)
            self._items.append(_Item(value["id"], value["type"]))
        elif kind == "response.content_part.added":
            item = self._part_at(e)
            _need(not item.part, "duplicate output part")
            self._part(e.get("part"), "")
            item.part = True
        elif kind == "response.output_text.delta":
            item = self._part_at(e)
            _need(item.part and not item.text_done, "text delta outside open part")
            delta = e.get("delta")
            self._visible += _text(delta, _MAX_VISIBLE-self._visible, allow_empty=False)
            item.text += delta
            return [delta]
        elif kind == "response.output_text.done":
            item = self._part_at(e)
            _need(item.part and not item.text_done and e.get("text") == item.text,
                  "finalized text differs from visible stream")
            item.text_done = True
        elif kind == "response.content_part.done":
            item = self._part_at(e)
            _need(item.part and item.text_done and not item.part_done, "part completion out of order")
            self._part(e.get("part"), item.text)
            item.part_done = True
        elif kind == "response.output_item.done":
            item = self._item_at(e)
            value = e.get("item")
            self._check_item(value, item, complete=value.get("status") == "completed" if type(value) is dict else True)
            if item.kind == "message":
                _need(value.get("status") in ("completed", "incomplete"), "invalid finalized item status")
                item.final_status = value["status"]
            item.done = True
        elif kind in ("response.completed", "response.incomplete", "response.failed"):
            status = kind.removeprefix("response.")
            r = self._response(e.get("response"), status)
            complete = status == "completed"
            _need(len(r["output"]) == len(self._items), "terminal output does not match stream")
            for value, item in zip(r["output"], self._items):
                self._check_item(value, item, complete=complete)
                _need(not complete or item.done, "completion before item finalized")
                if item.kind == "message" and item.done:
                    _need(value.get("status") == item.final_status, "contradictory terminal item status")
            usage = _usage(r.get("usage"), self.plan, required=complete)
            if complete:
                _need(r.get("error") is None and r.get("incomplete_details") is None and
                      self._visible > 0, "invalid successful fixture terminal")
                label, reason = "complete", "stop"
            elif status == "incomplete":
                details = r.get("incomplete_details")
                _need(type(details) is dict and details.get("reason") in ("max_output_tokens","content_filter") and
                      r.get("error") is None, "unsupported incomplete reason")
                label, reason = ("incomplete", "token_limit") if details["reason"] == "max_output_tokens" else ("failed", "content_filter")
            else:
                label, reason = "failed", "transport_failed"
            self._terminal = Terminal(self.plan.model, label, reason, usage, self._response_id)
        else:
            # Tools, audio, refusals, reasoning summaries and unknown schemas
            # are not supported by this narrow fixture adapter.
            raise AdapterDenied("unsupported Responses fixture event")
        return []

    def finish(self):
        try:
            _need(not self._failed and not self._finished and not self._pending and
                  not self._data and self._event is None and self._terminal is not None,
                  "missing terminal or incomplete fixture SSE framing")
            self._finished = True
            return self._terminal
        except AdapterDenied:
            self._reject()
            raise


@dataclass(frozen=True)
class FixtureExchange:
    expected_sha256: str
    chunks: tuple[bytes, ...]
    http_status: int = 200
    cancel_after_chunks: int | None = None

    def validate(self, plan):
        _need(_match(_HEX, self.expected_sha256) and self.expected_sha256 == plan.payload_sha256 and
              type(self.chunks) is tuple and len(self.chunks) <= 16384 and
              all(type(chunk) is bytes for chunk in self.chunks) and
              sum(map(len, self.chunks)) <= _MAX_STREAM and
              _integer(self.http_status, 100, 599) and
              (self.cancel_after_chunks is None or
               _integer(self.cancel_after_chunks, 0, len(self.chunks))),
              "invalid or mismatched offline exchange")


@dataclass(frozen=True)
class FixtureResult:
    terminal: Terminal
    reserved_micros: int
    dispatch_token: str
    visible_deltas: tuple[str, ...]


def _quote_copy(evidence, plan):
    # Validate only pricing/profile here. Authentication and all credit decisions
    # remain with FixtureLedger; do not treat this check as financial authority.
    _need(type(evidence) is dict and set(evidence) == {"kind","payload","mac"} and
          type(evidence["payload"]) is dict and type(evidence["kind"]) is str and
          type(evidence["mac"]) is str and
          all(type(k) is str and type(v) in (str,int,bool) for k,v in evidence["payload"].items()),
          "invalid offline pricing evidence")
    copy = {"kind": evidence["kind"], "mac": evidence["mac"], "payload": dict(evidence["payload"])}
    p = copy["payload"]
    rates = REFERENCE_RATES[plan.model]
    _need(type(p.get("input_price")) is int and type(p.get("output_price")) is int and
          (p["input_price"], p["output_price"]) == rates, "fixture pricing differs from reference plan")
    return copy


class FixtureResponsesAdapter:
    """Only the concrete in-memory fixture exchange can be used; no live transport."""

    def __init__(self, ledger):
        _need(type(ledger) is FixtureLedger, "synthetic ledger required")
        self._ledger = ledger

    def run(self, plan, evidence, exchange):
        _need(type(plan) is PreparedRequest and type(exchange) is FixtureExchange,
              "offline plan and literal fixture exchange required")
        plan.validate()
        exchange.validate(plan)
        quote = _quote_copy(evidence, plan)
        req = plan.fixture_request()
        held = self._ledger.reserve(req, quote)
        dispatch = self._ledger.claim(req, quote)
        # After a durable claim, every path retains the hold until independent
        # signed reconciliation. Neither successful nor failed response usage
        # is a settlement receipt. No automatic retry or credit release.
        visible = []
        if exchange.http_status != 200:
            terminal = Terminal(plan.model, "failed", "transport_failed")
        else:
            stream = ResponseStream(plan)
            try:
                for index, chunk in enumerate(exchange.chunks):
                    if exchange.cancel_after_chunks == index:
                        break
                    visible.extend(stream.feed(chunk))
                if exchange.cancel_after_chunks is not None:
                    terminal = Terminal(plan.model, "cancelled", "cancelled")
                else:
                    terminal = stream.finish()
            except AdapterDenied:
                terminal = Terminal(plan.model, "failed", "invalid_stream")
        if terminal.status not in ("complete","incomplete"):
            visible = []
        return FixtureResult(terminal, held, dispatch, tuple(visible))
