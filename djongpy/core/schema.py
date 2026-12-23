"""Zero-dependency fluent schema validator (`s.*`) with JSON Schema export."""

from __future__ import annotations

import re
from typing import Any

_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
_DANGEROUS_KEYS = {"__proto__", "prototype", "constructor"}


class SchemaError(ValueError):
    """Raised when input fails schema validation."""

    def __init__(self, errors: list[dict[str, str]]) -> None:
        """Stores structured validation error details on the exception."""
        super().__init__("Validation failed")
        self.errors = errors


class BaseSchema:
    """Base validator supporting `.optional()`, `.default()`, and `.describe()`."""

    def __init__(self, kind: str) -> None:
        """Initializes base schema metadata and optional/default flags."""
        self.kind = kind
        self._optional = False
        self._has_default = False
        self._default_value: Any = None
        self.description: str = ""

    def optional(self) -> "BaseSchema":
        """Marks this field as optional (allows None/missing)."""
        self._optional = True
        return self

    def default(self, value: Any) -> "BaseSchema":
        """Provides a fallback value when input is None/missing."""
        self._has_default = True
        self._default_value = value
        self._optional = True
        return self

    def describe(self, text: str) -> "BaseSchema":
        """Attaches human/AI-readable documentation used in OpenAPI and MCP tools."""
        self.description = text
        return self

    def parse(self, value: Any, path: str = "") -> Any:
        """Validates and normalizes `value`, raising `SchemaError` on failure."""
        if value is None:
            if self._has_default:
                return self._default_value
            if self._optional:
                return None
            raise SchemaError([{"path": path or "root", "message": "Field is required"}])
        return self._validate(value, path)

    def _validate(self, value: Any, path: str) -> Any:
        """Performs type-specific validation on a non-None `value`."""
        return value

    def to_json_schema(self) -> dict[str, Any]:
        """Exports a JSON Schema representation for `/__djong/docs` and MCP."""
        schema: dict[str, Any] = {"type": "object"}
        if self.description:
            schema["description"] = self.description
        return schema


class StringSchema(BaseSchema):
    """Validates string values with length, non-empty, regex, and email checks."""

    def __init__(self) -> None:
        """Initializes a string validator with no constraints."""
        super().__init__("string")
        self._min: int | None = None
        self._max: int | None = None
        self._email = False
        self._pattern: re.Pattern[str] | None = None

    def min(self, length: int) -> "StringSchema":
        """Requires the string to have at least `length` characters."""
        self._min = length
        return self

    def max(self, length: int) -> "StringSchema":
        """Requires the string to have at most `length` characters."""
        self._max = length
        return self

    def nonempty(self) -> "StringSchema":
        """Requires the string to contain at least one character."""
        self._min = max(1, self._min or 1)
        return self

    def email(self) -> "StringSchema":
        """Requires the string to match a basic email address format."""
        self._email = True
        return self

    def pattern(self, regex: str) -> "StringSchema":
        """Requires the string to match the regular expression `regex`."""
        self._pattern = re.compile(regex)
        return self

    def _validate(self, value: Any, path: str) -> str:
        """Validates that `value` is a string satisfying all configured constraints."""
        if not isinstance(value, str):
            raise SchemaError([{"path": path or "root", "message": "Expected string"}])
        if self._min is not None and len(value) < self._min:
            raise SchemaError([{"path": path or "root", "message": f"Minimum length is {self._min}"}])
        if self._max is not None and len(value) > self._max:
            raise SchemaError([{"path": path or "root", "message": f"Maximum length is {self._max}"}])
        if self._email and not _EMAIL_RE.match(value):
            raise SchemaError([{"path": path or "root", "message": "Invalid email address"}])
        if self._pattern and not self._pattern.match(value):
            raise SchemaError([{"path": path or "root", "message": "String does not match required pattern"}])
        return value

    def to_json_schema(self) -> dict[str, Any]:
        """Exports this string schema as a JSON Schema dictionary."""
        out: dict[str, Any] = {"type": "string"}
        if self._min is not None:
            out["minLength"] = self._min
        if self._max is not None:
            out["maxLength"] = self._max
        if self._email:
            out["format"] = "email"
        if self.description:
            out["description"] = self.description
        return out


class NumberSchema(BaseSchema):
    """Validates int/float numbers with min, max, and integer constraints."""

    def __init__(self) -> None:
        """Initializes a numeric validator with no range or integer constraints."""
        super().__init__("number")
        self._min: float | None = None
        self._max: float | None = None
        self._int_only = False

    def min(self, n: float) -> "NumberSchema":
        """Requires the number to be greater than or equal to `n`."""
        self._min = n
        return self

    def max(self, n: float) -> "NumberSchema":
        """Requires the number to be less than or equal to `n`."""
        self._max = n
        return self

    def int(self) -> "NumberSchema":
        """Restricts accepted values to integers only."""
        self._int_only = True
        return self

    def _validate(self, value: Any, path: str) -> int | float:
        """Validates that `value` is a number (excluding booleans) within configured bounds."""
        # Reject booleans even though bool subclasses int in Python
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise SchemaError([{"path": path or "root", "message": "Expected number"}])
        if self._int_only and not isinstance(value, int):
            raise SchemaError([{"path": path or "root", "message": "Expected integer"}])
        if self._min is not None and value < self._min:
            raise SchemaError([{"path": path or "root", "message": f"Minimum value is {self._min}"}])
        if self._max is not None and value > self._max:
            raise SchemaError([{"path": path or "root", "message": f"Maximum value is {self._max}"}])
        return value

    def to_json_schema(self) -> dict[str, Any]:
        """Exports this numeric schema as a JSON Schema dictionary."""
        out: dict[str, Any] = {"type": "integer" if self._int_only else "number"}
        if self._min is not None:
            out["minimum"] = self._min
        if self._max is not None:
            out["maximum"] = self._max
        if self.description:
            out["description"] = self.description
        return out


class BooleanSchema(BaseSchema):
    """Validates booleans and accepts 'true'/'false' strings."""

    def __init__(self) -> None:
        """Initializes a boolean validator."""
        super().__init__("boolean")

    def _validate(self, value: Any, path: str) -> bool:
        """Validates a boolean or `'true'`/`'false'` string and returns a `bool`."""
        if isinstance(value, bool):
            return value
        if isinstance(value, str) and value.lower() in ("true", "false"):
            return value.lower() == "true"
        raise SchemaError([{"path": path or "root", "message": "Expected boolean"}])

    def to_json_schema(self) -> dict[str, Any]:
        """Exports this boolean schema as a JSON Schema dictionary."""
        out: dict[str, Any] = {"type": "boolean"}
        if self.description:
            out["description"] = self.description
        return out


class EnumSchema(BaseSchema):
    """Validates membership in a fixed set of allowed values."""

    def __init__(self, values: list[Any]) -> None:
        """Initializes an enum validator with the allowed `values`."""
        super().__init__("enum")
        self._values = list(values)

    def _validate(self, value: Any, path: str) -> Any:
        """Validates that `value` is one of the allowed enum members."""
        if value not in self._values:
            allowed = ", ".join(repr(v) for v in self._values)
            raise SchemaError([{"path": path or "root", "message": f"Expected one of: {allowed}"}])
        return value

    def to_json_schema(self) -> dict[str, Any]:
        """Exports this enum schema as a JSON Schema dictionary."""
        out: dict[str, Any] = {"enum": self._values}
        if self.description:
            out["description"] = self.description
        return out


class ArraySchema(BaseSchema):
    """Validates a list and each element using `item_schema`."""

    def __init__(self, item_schema: BaseSchema) -> None:
        """Initializes an array validator using `item_schema` for each element."""
        super().__init__("array")
        self._item_schema = item_schema

    def _validate(self, value: Any, path: str) -> list[Any]:
        """Validates that `value` is a list and parses every element against `item_schema`."""
        if not isinstance(value, list):
            raise SchemaError([{"path": path or "root", "message": "Expected array"}])
        out = []
        errors: list[dict[str, str]] = []
        for idx, item in enumerate(value):
            item_path = f"{path}[{idx}]" if path else f"[{idx}]"
            try:
                out.append(self._item_schema.parse(item, item_path))
            except SchemaError as exc:
                errors.extend(exc.errors)
        if errors:
            raise SchemaError(errors)
        return out

    def to_json_schema(self) -> dict[str, Any]:
        """Exports this array schema as a JSON Schema dictionary."""
        out: dict[str, Any] = {"type": "array", "items": self._item_schema.to_json_schema()}
        if self.description:
            out["description"] = self.description
        return out


class ObjectSchema(BaseSchema):
    """Validates a dict against a mapping of field names to schemas."""

    def __init__(self, shape: dict[str, BaseSchema]) -> None:
        """Initializes an object validator from a field-name-to-schema mapping."""
        super().__init__("object")
        self._shape = shape

    def _validate(self, value: Any, path: str) -> dict[str, Any]:
        """Validates that `value` is a dict and parses each declared field."""
        if not isinstance(value, dict):
            raise SchemaError([{"path": path or "root", "message": "Expected object"}])
        out: dict[str, Any] = {}
        errors: list[dict[str, str]] = []
        for key, schema in self._shape.items():
            if key in _DANGEROUS_KEYS:
                continue
            field_path = f"{path}.{key}" if path else key
            raw = value.get(key)
            try:
                parsed = schema.parse(raw, field_path)
                if parsed is not None or key in value or schema._has_default:
                    out[key] = parsed
            except SchemaError as exc:
                errors.extend(exc.errors)
        if errors:
            raise SchemaError(errors)
        return out

    def to_json_schema(self) -> dict[str, Any]:
        """Exports this object schema and its required fields as a JSON Schema dictionary."""
        props = {k: v.to_json_schema() for k, v in self._shape.items()}
        required = [k for k, v in self._shape.items() if not v._optional]
        out: dict[str, Any] = {"type": "object", "properties": props}
        if required:
            out["required"] = required
        if self.description:
            out["description"] = self.description
        return out


class AnySchema(BaseSchema):
    """Accepts any non-None value (or None if optional)."""

    def __init__(self) -> None:
        """Initializes a permissive schema accepting any value."""
        super().__init__("any")

    def to_json_schema(self) -> dict[str, Any]:
        """Exports an unconstrained JSON Schema dictionary."""
        out: dict[str, Any] = {}
        if self.description:
            out["description"] = self.description
        return out


class _SchemaNamespace:
    """Ergonomic factory namespace mirroring DjongJS's `s.*` API."""

    @staticmethod
    def string() -> StringSchema:
        """Returns a new `StringSchema` validator."""
        return StringSchema()

    @staticmethod
    def number() -> NumberSchema:
        """Returns a new `NumberSchema` validator."""
        return NumberSchema()

    @staticmethod
    def boolean() -> BooleanSchema:
        """Returns a new `BooleanSchema` validator."""
        return BooleanSchema()

    @staticmethod
    def enum(values: list[Any]) -> EnumSchema:
        """Returns a new `EnumSchema` validator for `values`."""
        return EnumSchema(values)

    @staticmethod
    def array(item_schema: BaseSchema) -> ArraySchema:
        """Returns a new `ArraySchema` validator for items matching `item_schema`."""
        return ArraySchema(item_schema)

    @staticmethod
    def object(shape: dict[str, BaseSchema]) -> ObjectSchema:
        """Returns a new `ObjectSchema` validator for the field mapping `shape`."""
        return ObjectSchema(shape)

    @staticmethod
    def any() -> AnySchema:
        """Returns a new `AnySchema` validator."""
        return AnySchema()


s = _SchemaNamespace()


def sanitize_dict(obj: Any) -> Any:
    """Recursively strips prototype-pollution style keys from untrusted JSON payloads."""
    if isinstance(obj, list):
        return [sanitize_dict(item) for item in obj]
    if isinstance(obj, dict):
        return {k: sanitize_dict(v) for k, v in obj.items() if k not in _DANGEROUS_KEYS}
    return obj
