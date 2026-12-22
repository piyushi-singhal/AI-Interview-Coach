"""File-based, versioned prompt registry (Spec §11.3, §12).

Prompt files live in `app/prompts/<group>/<name>.v<N>.yaml`. `rubrics/` and `versions/`
hold non-prompt assets and are skipped by the loader.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml
from jinja2 import Environment, StrictUndefined, meta
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.llm_gateway import RenderedPrompt
from app.core.sanitize import untrusted
from app.db.repositories import PromptVersionRepository

PROMPTS_DIR = Path(__file__).parent
NON_PROMPT_DIRS = {"rubrics", "versions"}
_VERSION_IN_FILENAME = re.compile(r"\.v(\d+)\.yaml$")


class PromptRegistryError(Exception):
    """Raised on invalid prompt files, hash mismatches or missing prompts (startup error)."""


class PromptSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    version: int = Field(ge=1)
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
        d: dict[str, Any] = {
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
        return yaml.safe_dump(self.canonical_dict(), sort_keys=True, allow_unicode=True)


def bullets_filter(items: list[Any] | None) -> str:
    if not items:
        return ""
    return "\n".join(f"- {item}" for item in items)


def tojson_filter(val: Any) -> str:
    return json.dumps(val, separators=(",", ":"), ensure_ascii=False)


def build_jinja_env() -> Environment:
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


class PromptRegistry:
    def __init__(self, prompts_dir: Path | str | None = None) -> None:
        self.prompts_dir = Path(prompts_dir) if prompts_dir else PROMPTS_DIR
        self.prompts: dict[str, dict[int, PromptSpec]] = {}
        self.hashes: dict[tuple[str, int], str] = {}
        self.version_ids: dict[tuple[str, int], int] = {}
        self._active_versions: dict[str, int] = {}
        self._jinja_env = build_jinja_env()
        self.loaded = False

    @property
    def lock_path(self) -> Path:
        return self.prompts_dir / "versions" / "prompts.lock.json"

    def prompt_files(self) -> list[Path]:
        files = []
        for path in sorted(self.prompts_dir.rglob("*.v*.yaml")):
            rel = path.relative_to(self.prompts_dir)
            if rel.parts and rel.parts[0] in NON_PROMPT_DIRS:
                continue
            files.append(path)
        return files

    def load(self) -> None:
        """Parse and validate every prompt file, compute content hashes."""
        self.prompts.clear()
        self.hashes.clear()
        active_path = self.prompts_dir / "versions" / "active.yaml"
        if active_path.exists():
            self._active_versions = yaml.safe_load(active_path.read_text(encoding="utf-8")) or {}

        for p_file in self.prompt_files():
            data = yaml.safe_load(p_file.read_text(encoding="utf-8"))
            try:
                spec = PromptSpec.model_validate(data)
            except Exception as exc:
                raise PromptRegistryError(f"{p_file}: invalid prompt file: {exc}") from exc
            match = _VERSION_IN_FILENAME.search(p_file.name)
            if not match or int(match.group(1)) != spec.version:
                raise PromptRegistryError(
                    f"{p_file}: file name suffix must match version {spec.version}"
                )
            versions = self.prompts.setdefault(spec.name, {})
            if spec.version in versions:
                raise PromptRegistryError(f"duplicate prompt {spec.name}@{spec.version}")
            versions[spec.version] = spec

        for name, ver in self._active_versions.items():
            if name not in self.prompts or ver not in self.prompts[name]:
                raise PromptRegistryError(f"active.yaml references missing prompt {name}@{ver}")

        for name, versions in self.prompts.items():
            for version in versions:
                self.hashes[(name, version)] = self._compute_hash(self.prompts[name][version])
        self.loaded = True

    def _compute_hash(self, spec: PromptSpec) -> str:
        hasher = hashlib.sha256()
        hasher.update(spec.canonical_yaml().encode("utf-8"))
        for used_name in sorted(spec.uses):
            used_ver = self.active_version(used_name)
            used_spec = self.get(used_name, used_ver)
            hasher.update(f"{used_name}@{used_ver}:{self._compute_hash(used_spec)}".encode())
        return hasher.hexdigest()

    def active_version(self, name: str) -> int:
        if name in self._active_versions:
            return int(self._active_versions[name])
        if self.prompts.get(name):
            return max(self.prompts[name])
        raise KeyError(f"Prompt '{name}' not found")

    def get(self, name: str, version: int | None = None) -> PromptSpec:
        if name not in self.prompts:
            raise KeyError(f"Unknown prompt name: '{name}'")
        ver = version if version is not None else self.active_version(name)
        if ver not in self.prompts[name]:
            raise KeyError(f"Prompt '{name}' has no version {ver}")
        return self.prompts[name][ver]

    def get_hash(self, name: str, version: int | None = None) -> str:
        ver = version if version is not None else self.active_version(name)
        return self.hashes[(name, ver)]

    def active_versions(self) -> dict[str, int]:
        return {k: int(v) for k, v in self._active_versions.items()}

    def referenced_variables(self, spec: PromptSpec) -> set[str]:
        found: set[str] = set()
        for template in (spec.system, spec.user):
            found |= meta.find_undeclared_variables(self._jinja_env.parse(template))
        return found

    def render(
        self, name: str, variables: dict[str, Any], *, version: int | None = None
    ) -> RenderedPrompt:
        spec = self.get(name, version)
        rendered_system = self._jinja_env.from_string(spec.system).render(**variables)
        rendered_user = self._jinja_env.from_string(spec.user).render(**variables)
        return RenderedPrompt(
            name=spec.name,
            version=spec.version,
            prompt_version_id=self.version_ids.get((spec.name, spec.version)),
            system=rendered_system,
            user=rendered_user,
            variables=variables,
        )

    def prompt_version_id(self, name: str, version: int | None = None) -> int | None:
        ver = version if version is not None else self.active_version(name)
        return self.version_ids.get((name, ver))

    # ------------------------------------------------------------- immutability

    def verify_lock(self, lock_file: Path | str | None = None) -> tuple[bool, list[str]]:
        path = Path(lock_file) if lock_file else self.lock_path
        if not path.exists():
            return False, [f"lock file {path} does not exist (run --write-lock)"]
        lock_data: dict[str, str] = json.loads(path.read_text(encoding="utf-8"))
        problems: list[str] = []
        for key, expected in lock_data.items():
            name, ver_str = key.rsplit("@", 1)
            actual = self.hashes.get((name, int(ver_str)))
            if actual is None:
                problems.append(f"{key}: released prompt file is missing")
            elif actual != expected:
                problems.append(f"{key}: content changed after release (create a new version)")
        for name, ver in self.hashes:
            if f"{name}@{ver}" not in lock_data:
                problems.append(f"{name}@{ver}: not recorded in lock file (run --write-lock)")
        return not problems, problems

    def write_lock(self, lock_file: Path | str | None = None) -> list[str]:
        """Record hashes for NEW versions only; never rewrite existing entries."""
        path = Path(lock_file) if lock_file else self.lock_path
        existing: dict[str, str] = {}
        if path.exists():
            existing = json.loads(path.read_text(encoding="utf-8"))
        added = []
        for (name, ver), h in self.hashes.items():
            key = f"{name}@{ver}"
            if key not in existing:
                existing[key] = h
                added.append(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(dict(sorted(existing.items())), indent=2) + "\n", encoding="utf-8"
        )
        return added

    async def sync_to_db(self, session: AsyncSession) -> dict[tuple[str, int], int]:
        """Upsert every loaded prompt into prompt_versions; hash mismatch is a startup error."""
        for name, versions in self.prompts.items():
            for version, spec in versions.items():
                content_hash = self.hashes[(name, version)]
                existing = await PromptVersionRepository.get_by_name_version(session, name, version)
                if existing is not None and existing.content_hash != content_hash:
                    raise PromptRegistryError(
                        f"{name}@{version}: content hash differs from the stored prompt_versions row"
                    )
                if existing is None:
                    existing = await PromptVersionRepository.create(
                        session,
                        name=name,
                        version=version,
                        content_hash=content_hash,
                        strategy=spec.strategy,
                        template=spec.canonical_yaml(),
                        model_hint=spec.model_hint,
                    )
                self.version_ids[(name, version)] = existing.id
        return dict(self.version_ids)


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Interview Coach prompt registry CLI")
    parser.add_argument("--write-lock", action="store_true", help="Record hashes of new versions")
    parser.add_argument(
        "--verify", action="store_true", help="Verify released prompts are unchanged"
    )
    args = parser.parse_args()

    reg = PromptRegistry()
    reg.load()
    if args.write_lock:
        added = reg.write_lock()
        print(f"prompts.lock.json updated ({len(added)} new): {', '.join(added) or 'none'}")
    elif args.verify:
        ok, problems = reg.verify_lock()
        if not ok:
            print("Verification failed:\n" + "\n".join(problems), file=sys.stderr)
            sys.exit(1)
        print("All prompt hashes match prompts.lock.json.")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
