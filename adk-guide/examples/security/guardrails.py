"""Deterministic security boundaries for tool-using ADK agents.

These controls are enforced in application code, outside model instructions.
They are defence in depth, not a proof that an agent is immune to prompt
injection or that a process is a security sandbox.
"""

from __future__ import annotations

import hashlib
import html
import itertools
import json
import re
import secrets
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from types import MappingProxyType
from typing import Any, Callable, Mapping

_SECRET_PATTERNS = (
    (
        re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]+?-----END [A-Z ]*PRIVATE KEY-----"),
        "[REDACTED_PRIVATE_KEY]",
    ),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b"), "[REDACTED_GOOGLE_KEY]"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b"), "[REDACTED_GITHUB_TOKEN]"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"), "[REDACTED_GITHUB_TOKEN]"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"), "[REDACTED_SLACK_TOKEN]"),
    (re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]{12,}={0,2}"), "Bearer [REDACTED_TOKEN]"),
    (
        re.compile(
            r"(?i)\b(api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|"
            r"password|passwd|secret)\s*[:=]\s*(['\"]?)[^\s,;]+\2"
        ),
        r"\1=[REDACTED]",
    ),
)
_SENSITIVE_KEYS = re.compile(
    r"(?i)(password|passwd|secret|token|api[_-]?key|credential|authorization)"
)
_TOOL_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_ARGUMENT_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_MAX_AUDIT_ARGUMENT_NAMES = 32
_MAX_AUDIT_DIGEST_BYTES = 4_096


class GuardrailError(RuntimeError):
    """Base class for policy denials and resource-limit violations."""


class ToolNotAllowedError(GuardrailError):
    """Raised when a caller requests a tool outside the fixed allow-list."""


class ToolArgumentError(GuardrailError):
    """Raised when tool arguments violate the declared schema or limits."""


class ApprovalRequiredError(GuardrailError):
    """Raised when a side-effecting operation lacks a matching human approval."""


class ResourceLimitError(GuardrailError):
    """Raised when input, tool-call, loop or output limits are exceeded."""


def redact_secrets(value: Any) -> Any:
    """Recursively redact common credentials from strings and JSON-like values."""
    if isinstance(value, str):
        redacted = value
        for pattern, replacement in _SECRET_PATTERNS:
            redacted = pattern.sub(replacement, redacted)
        return redacted
    if isinstance(value, dict):
        safe: dict[str, Any] = {}
        for key, item in value.items():
            name = str(key)
            safe[name] = "[REDACTED]" if _SENSITIVE_KEYS.search(name) else redact_secrets(item)
        return safe
    if isinstance(value, list):
        return [redact_secrets(item) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_secrets(item) for item in value)
    return value


def validate_user_input(text: str, *, max_chars: int = 8_000) -> str:
    """Enforce basic input bounds; this does not detect all prompt injections."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("user input must be a non-empty string")
    if not isinstance(max_chars, int) or isinstance(max_chars, bool) or max_chars < 1:
        raise ValueError("max_chars must be a positive integer")
    if len(text) > max_chars:
        raise ResourceLimitError(f"user input exceeds the {max_chars}-character limit")
    if "\x00" in text:
        raise ValueError("user input must not contain NUL characters")
    return text


def wrap_untrusted_content(text: str, *, max_chars: int = 8_000) -> str:
    """Escape source-controlled delimiters and mark passages as untrusted data."""
    if not isinstance(text, str):
        raise TypeError("untrusted content must be text")
    if not isinstance(max_chars, int) or isinstance(max_chars, bool) or max_chars < 1:
        raise ValueError("max_chars must be a positive integer")
    if len(text) > max_chars:
        raise ResourceLimitError(f"untrusted content exceeds the {max_chars}-character limit")
    return f"<UNTRUSTED_CONTENT>\n{html.escape(text, quote=True)}\n</UNTRUSTED_CONTENT>"


def _digest_arguments(arguments: Mapping[str, Any]) -> str:
    try:
        canonical = json.dumps(
            arguments, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        )
    except (TypeError, ValueError, RecursionError) as exc:
        raise ToolArgumentError("tool arguments must be JSON-serializable") from exc
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class GuardrailConfig:
    max_input_chars: int = 8_000
    max_untrusted_content_chars: int = 8_000
    max_tool_argument_bytes: int = 4_000
    max_tool_output_bytes: int = 16_000
    max_tool_calls_per_turn: int = 8
    max_loop_iterations: int = 4

    def __post_init__(self) -> None:
        for name in (
            "max_input_chars",
            "max_untrusted_content_chars",
            "max_tool_argument_bytes",
            "max_tool_output_bytes",
            "max_tool_calls_per_turn",
            "max_loop_iterations",
        ):
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool) or value < 1:
                raise ValueError(f"{name} must be a positive integer")


@dataclass(frozen=True, slots=True)
class SecurityContext:
    """Trusted identity and approval context supplied by the host, never the model."""

    actor_id: str
    tenant_id: str
    role: str
    session_id: str
    turn_id: str
    approval_id: str | None = None

    def __post_init__(self) -> None:
        for name in ("actor_id", "tenant_id", "role", "session_id", "turn_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if self.approval_id is not None and (
            not isinstance(self.approval_id, str) or not self.approval_id.strip()
        ):
            raise ValueError("approval_id must be a non-empty string when provided")


@dataclass(frozen=True, slots=True)
class ToolSpec:
    """One tool's fixed schema, role allow-list and execution handler."""

    name: str
    handler: Callable[[dict[str, Any], SecurityContext], Any]
    allowed_roles: frozenset[str]
    required_args: frozenset[str] = field(default_factory=frozenset)
    allowed_args: frozenset[str] = field(default_factory=frozenset)
    argument_types: Mapping[str, type] = field(default_factory=dict)
    argument_validator: Callable[[dict[str, Any]], None] | None = None
    side_effect: bool = False
    requires_approval: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not _TOOL_NAME_RE.fullmatch(self.name):
            raise ValueError("tool name must be a lowercase identifier")
        if not callable(self.handler):
            raise ValueError("tool handler must be callable")
        if not isinstance(self.allowed_roles, frozenset):
            raise ValueError("allowed_roles must be an immutable frozenset")
        if not isinstance(self.required_args, frozenset) or not isinstance(
            self.allowed_args, frozenset
        ):
            raise ValueError("required_args and allowed_args must be immutable frozensets")
        if not isinstance(self.argument_types, Mapping):
            raise ValueError("argument_types must be a mapping")
        object.__setattr__(self, "argument_types", MappingProxyType(dict(self.argument_types)))
        if not self.allowed_roles or not all(
            isinstance(role, str) and role for role in self.allowed_roles
        ):
            raise ValueError("allowed_roles must contain at least one role")
        if any(
            not isinstance(name, str) or not _TOOL_NAME_RE.fullmatch(name)
            for name in self.allowed_args
        ):
            raise ValueError("tool argument names must be lowercase identifiers")
        if not self.required_args.issubset(self.allowed_args):
            raise ValueError("required_args must be a subset of allowed_args")
        if not set(self.argument_types).issubset(self.allowed_args):
            raise ValueError("argument_types keys must be declared in allowed_args")
        if not all(isinstance(expected, type) for expected in self.argument_types.values()):
            raise ValueError("argument_types values must be Python types")
        if self.side_effect and not self.requires_approval:
            raise ValueError("side-effecting tools must require approval")
        if self.argument_validator is not None and not callable(self.argument_validator):
            raise ValueError("argument_validator must be callable")


@dataclass(frozen=True, slots=True)
class AuditEvent:
    timestamp: str
    event_type: str
    actor_id: str
    tenant_id: str
    session_id: str
    turn_id: str
    tool_name: str
    status: str
    reason: str
    argument_names: tuple[str, ...]
    argument_digest: str | None
    approved_by: str | None = None
    error_type: str | None = None


class AuditLog:
    """Thread-safe structured audit sink that never records raw argument values."""

    def __init__(self) -> None:
        self._events: list[AuditEvent] = []
        self._lock = threading.Lock()
        self._salt = secrets.token_bytes(32)

    def _fingerprint(self, value: str) -> str:
        """Create a process-local pseudonymous reference for log correlation."""
        return hashlib.sha256(self._salt + value.encode("utf-8")).hexdigest()[:20]

    def record(
        self,
        *,
        context: SecurityContext,
        tool_name: str,
        status: str,
        reason: str,
        arguments: Mapping[str, Any] | None = None,
        approved_by: str | None = None,
        error_type: str | None = None,
        include_argument_digest: bool = False,
    ) -> None:
        names: tuple[str, ...] = ()
        if isinstance(arguments, dict):
            selected_names = list(itertools.islice(arguments, _MAX_AUDIT_ARGUMENT_NAMES + 1))
            safe_names = [
                name
                if isinstance(name, str)
                and _ARGUMENT_NAME_RE.fullmatch(name)
                and not _SENSITIVE_KEYS.search(name)
                else "[REDACTED_ARGUMENT_NAME]"
                for name in selected_names[:_MAX_AUDIT_ARGUMENT_NAMES]
            ]
            if len(arguments) > _MAX_AUDIT_ARGUMENT_NAMES:
                safe_names.append("[TRUNCATED]")
            names = tuple(sorted(safe_names))

        digest: str | None = None
        if include_argument_digest and isinstance(arguments, dict):
            try:
                encoded = json.dumps(
                    arguments,
                    sort_keys=True,
                    separators=(",", ":"),
                    ensure_ascii=False,
                    allow_nan=False,
                ).encode("utf-8")
                if len(encoded) <= _MAX_AUDIT_DIGEST_BYTES:
                    digest = hashlib.sha256(encoded).hexdigest()
            except (TypeError, ValueError, RecursionError):
                digest = None
        event = AuditEvent(
            timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            event_type="tool_execution",
            actor_id=self._fingerprint(context.actor_id),
            tenant_id=self._fingerprint(context.tenant_id),
            session_id=self._fingerprint(context.session_id),
            turn_id=self._fingerprint(context.turn_id),
            tool_name=tool_name[:64],
            status=status,
            reason=reason[:160],
            argument_names=names,
            argument_digest=self._fingerprint(digest) if digest else None,
            approved_by=self._fingerprint(approved_by) if approved_by else None,
            error_type=error_type,
        )
        with self._lock:
            self._events.append(event)

    def snapshot(self) -> list[AuditEvent]:
        with self._lock:
            return list(self._events)


@dataclass(frozen=True, slots=True)
class ApprovalRequest:
    approval_id: str
    actor_id: str
    tenant_id: str
    role: str
    session_id: str
    turn_id: str
    tool_name: str
    argument_digest: str
    expires_at: datetime


class ApprovalManager:
    """One-time, argument-, tenant-, actor- and session-bound host approvals."""

    def __init__(self) -> None:
        self._requests: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()

    def request(
        self,
        *,
        context: SecurityContext,
        tool_name: str,
        arguments: Mapping[str, Any],
        ttl_seconds: int = 300,
    ) -> ApprovalRequest:
        if not _TOOL_NAME_RE.fullmatch(tool_name):
            raise ValueError("a valid tool name is required")
        if (
            not isinstance(ttl_seconds, int)
            or isinstance(ttl_seconds, bool)
            or not 1 <= ttl_seconds <= 900
        ):
            raise ValueError("approval TTL must be between 1 and 900 seconds")
        request = ApprovalRequest(
            approval_id=uuid.uuid4().hex,
            actor_id=context.actor_id,
            tenant_id=context.tenant_id,
            role=context.role,
            session_id=context.session_id,
            turn_id=context.turn_id,
            tool_name=tool_name,
            argument_digest=_digest_arguments(arguments),
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds),
        )
        with self._lock:
            self._requests[request.approval_id] = {"request": request, "status": "pending"}
        return request

    def approve(
        self,
        approval_id: str,
        *,
        context: SecurityContext,
        approved_by: str,
    ) -> None:
        if not isinstance(approved_by, str) or not approved_by.strip():
            raise ValueError("approved_by is required")
        if approved_by == context.actor_id:
            raise ApprovalRequiredError("the initiating actor cannot approve their own side effect")
        with self._lock:
            entry = self._requests.get(approval_id)
            if entry is None:
                raise ApprovalRequiredError(
                    "approval request does not exist or was already consumed"
                )
            request: ApprovalRequest = entry["request"]
            if not self._matches(request, context):
                raise ApprovalRequiredError(
                    "approval request does not match this actor, tenant, role, session and turn"
                )
            if request.expires_at <= datetime.now(timezone.utc):
                del self._requests[approval_id]
                raise ApprovalRequiredError("approval request has expired")
            if entry["status"] != "pending":
                raise ApprovalRequiredError("approval request is not pending")
            entry["status"] = "approved"
            entry["approved_by"] = approved_by

    def deny(self, approval_id: str, *, context: SecurityContext) -> None:
        """Record a final host denial bound to the requesting actor and tenant."""
        with self._lock:
            entry = self._requests.get(approval_id)
            if entry is None:
                raise ApprovalRequiredError(
                    "approval request does not exist or was already consumed"
                )
            request: ApprovalRequest = entry["request"]
            if not self._matches(request, context):
                raise ApprovalRequiredError(
                    "approval request does not match this actor, tenant, role, session and turn"
                )
            if request.expires_at <= datetime.now(timezone.utc):
                del self._requests[approval_id]
                raise ApprovalRequiredError("approval request has expired")
            if entry["status"] != "pending":
                raise ApprovalRequiredError("approval request is not pending")
            entry["status"] = "denied"

    def consume(
        self,
        approval_id: str,
        *,
        context: SecurityContext,
        tool_name: str,
        arguments: Mapping[str, Any],
    ) -> str:
        with self._lock:
            entry = self._requests.get(approval_id)
            if entry is None:
                raise ApprovalRequiredError("a valid one-time approval is required")
            request: ApprovalRequest = entry["request"]
            if not self._matches(request, context) or request.tool_name != tool_name:
                raise ApprovalRequiredError("approval request does not match this action")
            if request.argument_digest != _digest_arguments(arguments):
                raise ApprovalRequiredError("approved arguments differ from the requested action")
            if request.expires_at <= datetime.now(timezone.utc):
                del self._requests[approval_id]
                raise ApprovalRequiredError("approval request has expired")
            if entry["status"] == "denied":
                del self._requests[approval_id]
                raise ApprovalRequiredError("human approval was denied")
            if entry["status"] != "approved":
                raise ApprovalRequiredError("human approval has not been granted")
            approved_by = entry["approved_by"]
            del self._requests[approval_id]
            return approved_by

    @staticmethod
    def _matches(request: ApprovalRequest, context: SecurityContext) -> bool:
        return (
            request.actor_id == context.actor_id
            and request.tenant_id == context.tenant_id
            and request.role == context.role
            and request.session_id == context.session_id
            and request.turn_id == context.turn_id
        )


class SecureToolExecutor:
    """Execute only pre-registered tools after schema, rate and approval checks."""

    def __init__(
        self,
        tools: list[ToolSpec],
        *,
        config: GuardrailConfig | None = None,
        approvals: ApprovalManager | None = None,
        audit_log: AuditLog | None = None,
    ) -> None:
        names = [tool.name for tool in tools]
        if len(names) != len(set(names)):
            raise ValueError("tool allow-list contains duplicate names")
        self._tools = {tool.name: tool for tool in tools}
        self.config = config or GuardrailConfig()
        self.approvals = approvals or ApprovalManager()
        self.audit_log = audit_log or AuditLog()
        self._calls: dict[tuple[str, str], int] = {}
        self._iterations: dict[tuple[str, str], int] = {}
        self._lock = threading.Lock()

    @property
    def allowed_tool_names(self) -> frozenset[str]:
        return frozenset(self._tools)

    def validate_input(self, text: str) -> str:
        return validate_user_input(text, max_chars=self.config.max_input_chars)

    def wrap_untrusted(self, text: str) -> str:
        return wrap_untrusted_content(text, max_chars=self.config.max_untrusted_content_chars)

    def record_loop_iteration(self, *, context: SecurityContext) -> int:
        key = (context.session_id, context.turn_id)
        with self._lock:
            count = self._iterations.get(key, 0) + 1
            if count > self.config.max_loop_iterations:
                self.audit_log.record(
                    context=context,
                    tool_name="<loop>",
                    status="denied",
                    reason="loop iteration limit exceeded",
                    error_type=ResourceLimitError.__name__,
                )
                raise ResourceLimitError("loop iteration limit exceeded")
            self._iterations[key] = count
            return count

    def invoke(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        *,
        context: SecurityContext,
    ) -> Any:
        """Validate and execute one tool call; audit metadata but never raw values."""
        if not isinstance(context, SecurityContext):
            raise TypeError("a trusted SecurityContext is required")
        if not isinstance(tool_name, str) or not _TOOL_NAME_RE.fullmatch(tool_name):
            self._record_denial(
                context, "invalid_tool_name", {}, ToolNotAllowedError, "invalid tool identifier"
            )
            raise ToolNotAllowedError("tool name must be a lowercase identifier")
        tool = self._tools.get(tool_name)
        if tool is None:
            self._record_denial(
                context, tool_name, arguments, ToolNotAllowedError, "tool not allow-listed"
            )
            raise ToolNotAllowedError(f"tool is not allow-listed: {tool_name}")
        if context.role not in tool.allowed_roles:
            self._record_denial(
                context, tool_name, arguments, ToolNotAllowedError, "role not permitted"
            )
            raise ToolNotAllowedError("role is not permitted to use this tool")

        call_key = (context.session_id, context.turn_id)
        with self._lock:
            next_count = self._calls.get(call_key, 0) + 1
            if next_count > self.config.max_tool_calls_per_turn:
                self._record_denial(
                    context, tool_name, arguments, ResourceLimitError, "tool-call limit exceeded"
                )
                raise ResourceLimitError("tool-call limit exceeded for this turn")
            self._calls[call_key] = next_count

        if not isinstance(arguments, dict):
            self._record_denial(
                context, tool_name, arguments, ToolArgumentError, "arguments must be an object"
            )
            raise ToolArgumentError("tool arguments must be an object")
        if not all(isinstance(name, str) for name in arguments):
            self._record_denial(
                context, tool_name, arguments, ToolArgumentError, "argument names must be strings"
            )
            raise ToolArgumentError("tool argument names must be strings")
        try:
            serialized_arguments = json.dumps(arguments, ensure_ascii=False, allow_nan=False)
            argument_bytes = len(serialized_arguments.encode("utf-8"))
            argument_snapshot = json.loads(serialized_arguments)
        except (TypeError, ValueError, RecursionError) as exc:
            self._record_denial(
                context,
                tool_name,
                arguments,
                ToolArgumentError,
                "arguments are not JSON serializable",
            )
            raise ToolArgumentError("tool arguments must be JSON-serializable") from exc
        if argument_bytes > self.config.max_tool_argument_bytes:
            self._record_denial(
                context, tool_name, arguments, ResourceLimitError, "argument size limit exceeded"
            )
            raise ResourceLimitError("tool arguments exceed the configured size limit")

        unknown = set(argument_snapshot) - tool.allowed_args
        missing = tool.required_args - set(argument_snapshot)
        if unknown or missing:
            self._record_denial(
                context, tool_name, arguments, ToolArgumentError, "argument schema mismatch"
            )
            raise ToolArgumentError(
                f"invalid arguments; missing={sorted(missing)}, unexpected={sorted(unknown)}"
            )
        for name, expected_type in tool.argument_types.items():
            if name in argument_snapshot and (
                not isinstance(argument_snapshot[name], expected_type)
                or (expected_type is int and isinstance(argument_snapshot[name], bool))
            ):
                self._record_denial(
                    context, tool_name, arguments, ToolArgumentError, "argument type mismatch"
                )
                raise ToolArgumentError(f"argument {name!r} has an invalid type")
        if tool.argument_validator is not None:
            try:
                tool.argument_validator(json.loads(serialized_arguments))
            except Exception as exc:
                self._record_denial(
                    context, tool_name, arguments, ToolArgumentError, "domain validation failed"
                )
                raise ToolArgumentError("tool arguments failed domain validation") from exc

        approved_by: str | None = None
        if tool.requires_approval:
            if context.approval_id is None:
                self._record_denial(
                    context, tool_name, arguments, ApprovalRequiredError, "approval required"
                )
                raise ApprovalRequiredError(
                    "side-effecting tool requires host-approved confirmation"
                )
            try:
                approved_by = self.approvals.consume(
                    context.approval_id,
                    context=context,
                    tool_name=tool_name,
                    arguments=argument_snapshot,
                )
            except ApprovalRequiredError:
                self._record_denial(
                    context, tool_name, arguments, ApprovalRequiredError, "approval invalid"
                )
                raise

        try:
            raw_result = tool.handler(json.loads(serialized_arguments), context)
            try:
                serialized_result = json.dumps(raw_result, ensure_ascii=False, allow_nan=False)
            except (TypeError, ValueError, RecursionError) as exc:
                raise ToolArgumentError("tool result must be JSON-serializable") from exc
            safe_result = redact_secrets(json.loads(serialized_result))
            output_bytes = len(
                json.dumps(safe_result, ensure_ascii=False, allow_nan=False).encode("utf-8")
            )
            if output_bytes > self.config.max_tool_output_bytes:
                raise ResourceLimitError("tool output exceeds the configured size limit")
        except Exception as exc:
            self.audit_log.record(
                context=context,
                tool_name=tool_name,
                status="failed",
                reason="tool handler or output validation failed",
                arguments=argument_snapshot,
                approved_by=approved_by,
                error_type=type(exc).__name__,
                include_argument_digest=True,
            )
            raise

        self.audit_log.record(
            context=context,
            tool_name=tool_name,
            status="success",
            reason="policy checks passed",
            arguments=argument_snapshot,
            approved_by=approved_by,
            include_argument_digest=True,
        )
        return safe_result

    def finish_turn(self, *, context: SecurityContext) -> None:
        """Release per-turn counters after the host runtime finishes the turn."""
        with self._lock:
            key = (context.session_id, context.turn_id)
            self._calls.pop(key, None)
            self._iterations.pop(key, None)

    def _record_denial(
        self,
        context: SecurityContext,
        tool_name: str,
        arguments: Any,
        error_type: type[Exception],
        reason: str,
    ) -> None:
        self.audit_log.record(
            context=context,
            tool_name=tool_name,
            status="denied",
            reason=reason,
            arguments=arguments if isinstance(arguments, Mapping) else None,
            error_type=error_type.__name__,
        )
