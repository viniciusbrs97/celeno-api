from typing import Any


def to_camel(data: Any) -> Any:
    """Recursively convert dict keys from snake_case to camelCase (the external contract)."""
    if isinstance(data, list):
        return [to_camel(item) for item in data]
    if isinstance(data, dict):
        return {_camel_key(key): to_camel(value) for key, value in data.items()}
    return data


def _camel_key(key: str) -> str:
    head, *rest = key.split('_')
    return head + ''.join(word.capitalize() for word in rest)
