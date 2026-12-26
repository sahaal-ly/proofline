"""Pull the action references out of a workflow file. The file itself is not kept."""

from typing import Any

import yaml

MAX_FILE_BYTES = 100_000


class _NoAliases(yaml.SafeLoader):
    """Aliases allow tiny files that expand enormously, so they are refused."""

    def compose_node(self, parent: Any, index: Any) -> Any:
        if self.check_event(yaml.AliasEvent):
            raise yaml.YAMLError("aliases are not accepted")
        return super().compose_node(parent, index)


def references(source: bytes) -> list[str]:
    """Every `uses:` of a job or step. Raises ValueError when the file cannot be read."""
    if len(source) > MAX_FILE_BYTES:
        raise ValueError("workflow file too large")
    try:
        document = yaml.load(source, Loader=_NoAliases)  # noqa: S506 - a SafeLoader subclass
    except (yaml.YAMLError, RecursionError) as error:
        raise ValueError("workflow file is not readable YAML") from error
    if not isinstance(document, dict) or not isinstance(document.get("jobs"), dict):
        raise ValueError("workflow file has no jobs")
    found = []
    for job in document["jobs"].values():
        if not isinstance(job, dict):
            raise ValueError("a job is not a mapping")
        steps = job.get("steps") or []
        if not isinstance(steps, list):
            raise ValueError("steps is not a list")
        for item in [job, *steps]:
            if isinstance(item, dict) and "uses" in item:
                found.append(str(item["uses"])[:300])
    return found
