from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

import jinja2
from jinja2 import Environment, StrictUndefined, meta
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession
import yaml

from app.core.llm_gateway import RenderedPrompt
from app.core.sanitize import untrusted
from app.db.repositories import PromptVersionRepository


class PromptSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    version: int
    purpose: str
    strategy: str
    output_schema: str
    model_hint: str | None = None
    uses: list[str] = Field(default_factory=list)
    variables: list[str] = Field(default_factory=list)
    system: str = ""
    user: str = ""
    examples: list[dict[str, Any]] = Field(default_factory=list)

    def canonical_dict(self) -> dict[str, Any]:
        """Returns the dictionary with keys sorted canonically."""
        d = {
            "model_hint": self.model_hint,
            "name": self.name,
            "output_schema": self.output_schema,
            "purpose": self.purpose,
            "strategy": self.strategy,
            "system": self.system,
            "user": self.user,
            "uses": sorted(self.uses),
            "variables": sorted(self.variables),
            "version": self.version,
        }
        if self.examples:
            d["examples"] = self.examples
        return d


    def canonical_yaml(self) -> str:
        return yaml.dump(self.canonical_dict(), sort_keys=True)


def bullets_filter(items: list[Any] | None) -> str:
    if not items:
        return ""
    return "\n".join(f"- {item}" for item in items)


def tojson_filter(val: Any) -> str:
    return json.dumps(val)


class PromptRegistry:
    def __init__(self, prompts_dir: Path | str | None = None) -> None:
        self.prompts_dir = Path(prompts_dir) if prompts_dir else Path(__file__).parent
        self.prompts: dict[str, dict[int, PromptSpec]] = {}
        self.hashes: dict[tuple[str, int], str] = {}
        self._active_versions: dict[str, int] = {}
        self._jinja_env = self._build_jinja_env()

    def _build_jinja_env(self) -> Environment:
        env = Environment(
            undefined=StrictUndefined,
            autoescape=False,
            trim_blocks=True,
            lstrip_blocks=True,
        )
        env.filters["untrusted"] = lambda text, tag="untrusted_content": untrusted(text, tag)
        env.filters["bullets"] = bullets_filter
        env.filters["tojson"] = tojson_filter
        return env

    def load(self) -> None:
        """Discovers and parses all .v<N>.yaml prompt files recursively."""
        self.prompts.clear()
        self.hashes.clear()

        # Load active versions map if present
        active_path = self.prompts_dir / "versions" / "active.yaml"
        if active_path.exists():
            with open(active_path, "r", encoding="utf-8") as f:
                self._active_versions = yaml.safe_load(f) or {}

        for p_file in self.prompts_dir.rglob("*.v*.yaml"):
            if "versions" in p_file.parts and p_file.name == "active.yaml":
                continue
            with open(p_file, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
            if not isinstance(data, dict):
                continue
            spec = PromptSpec.model_validate(data)
            name_dict = self.prompts.setdefault(spec.name, {})
            name_dict[spec.version] = spec

        # Compute content hashes
        for name, versions in self.prompts.items():
            for version, spec in versions.items():
                self.hashes[(name, version)] = self._compute_hash(spec)

    def _compute_hash(self, spec: PromptSpec) -> str:
        hasher = hashlib.sha256()
        hasher.update(spec.canonical_yaml().encode("utf-8"))
        for used_name in sorted(spec.uses):
            used_ver = self.active_version(used_name)
            used_spec = self.get(used_name, used_ver)
            hasher.update(f"{used_name}@{used_ver}:{self._compute_hash(used_spec)}".encode("utf-8"))
        return hasher.hexdigest()

    def active_version(self, name: str) -> int:
        if name in self._active_versions:
            return self._active_versions[name]
        if name in self.prompts and self.prompts[name]:
            return max(self.prompts[name].keys())
        raise KeyError(f"Prompt '{name}' not found in active versions or loaded registry")

    def get(self, name: str, version: int | None = None) -> PromptSpec:
        if name not in self.prompts:
            raise KeyError(f"Unknown prompt name: '{name}'")
        ver = version if version is not None else self.active_version(name)
        if ver not in self.prompts[name]:
            raise KeyError(f"Prompt '{name}' has no version {ver}")
        return self.prompts[name][ver]

    def get_hash(self, name: str, version: int | None = None) -> str:
        ver = version if version is not None else self.active_version(name)
        if (name, ver) not in self.hashes:
            spec = self.get(name, ver)
            self.hashes[(name, ver)] = self._compute_hash(spec)
        return self.hashes[(name, ver)]

    def active_versions(self) -> dict[str, int]:
        return dict(self._active_versions)

    def render(
        self,
        name: str,
        variables: dict[str, Any],
        *,
        version: int | None = None,
        prompt_version_id: int = 1,
    ) -> RenderedPrompt:
        spec = self.get(name, version)

        # Check for missing variables
        sys_template = self._jinja_env.from_string(spec.system)
        user_template = self._jinja_env.from_string(spec.user)

        rendered_system = sys_template.render(**variables)
        rendered_user = user_template.render(**variables)

        return RenderedPrompt(
            name=spec.name,
            version=spec.version,
            prompt_version_id=prompt_version_id,
            system=rendered_system,
            user=rendered_user,
            variables=variables,
        )

    def verify_lock(self, lock_file: Path | str | None = None) -> tuple[bool, list[str]]:
        path = Path(lock_file) if lock_file else self.prompts_dir / "versions" / "prompts.lock.json"
        if not path.exists():
            return True, ["Lock file does not exist yet"]
        with open(path, "r", encoding="utf-8") as f:
            lock_data = json.load(f)

        mismatches: list[str] = []
        for key, expected_hash in lock_data.items():
            name, ver_str = key.split("@")
            ver = int(ver_str)
            try:
                actual_hash = self.get_hash(name, ver)
                if actual_hash != expected_hash:
                    mismatches.append(f"{key}: expected {expected_hash}, got {actual_hash}")
            except KeyError:
                mismatches.append(f"{key}: missing in prompt directory")

        return len(mismatches) == 0, mismatches

    def write_lock(self, lock_file: Path | str | None = None) -> None:
        path = Path(lock_file) if lock_file else self.prompts_dir / "versions" / "prompts.lock.json"
        existing: dict[str, str] = {}
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                existing = json.load(f)

        for (name, ver), h in self.hashes.items():
            key = f"{name}@{ver}"
            if key not in existing:
                existing[key] = h

        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(dict(sorted(existing.items())), f, indent=2)

    async def sync_to_db(self, session: AsyncSession) -> dict[str, int]:
        """Upserts loaded active prompt versions into the prompt_versions table."""
        version_ids: dict[str, int] = {}
        for name, ver in self.active_versions().items():
            spec = self.get(name, ver)
            content_hash = self.get_hash(name, ver)
            record = await PromptVersionRepository.upsert(
                session=session,
                name=spec.name,
                version=spec.version,
                content_hash=content_hash,
                strategy=spec.strategy,
                template=spec.canonical_yaml(),
                model_hint=spec.model_hint,
            )
            version_ids[name] = record.id
        return version_ids


registry = PromptRegistry()


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Interview Coach Prompt Registry CLI")
    parser.add_argument("--write-lock", action="store_true", help="Generate or update prompts.lock.json")
    parser.add_argument("--verify", action="store_true", help="Verify immutability against prompts.lock.json")
    args = parser.parse_args()

    reg = PromptRegistry()
    reg.load()

    if args.write_lock:
        reg.write_lock()
        print("prompts.lock.json updated successfully.")
    elif args.verify:
        passed, errors = reg.verify_lock()
        if not passed:
            print("Verification failed:\n" + "\n".join(errors), file=sys.stderr)
            sys.exit(1)
        print("All prompt hashes match prompts.lock.json.")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
