"""Model connection configuration and encrypted server-side credential storage."""

import hashlib
import ipaddress
import json
import os
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit
from uuid import uuid4

from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator

from app.costs import Money
from app.storage import now


class ConnectionStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool = Field(strict=True)


class Connection(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=100)
    kind: Literal["gemini", "openai", "anthropic", "openrouter", "ollama", "compatible"]
    model: str = Field(min_length=1, max_length=200, pattern=r"^[a-zA-Z0-9_./:@+-]+$")
    base_url: str = ""
    api_key: SecretStr | None = None
    clear_key: bool = False
    enabled: bool = True
    allow_fallback: bool = True
    usage_group: str = Field(default="", max_length=100)
    timeout_seconds: float = Field(default=60, ge=1, le=300)
    max_output_tokens: int = Field(default=2048, ge=1, le=8192)
    context_limit_chars: int | None = Field(default=None, ge=1000, le=1000000)
    task_tags: list[Literal["general", "code", "writing", "analysis"]] = Field(
        default_factory=list, max_length=4
    )
    temperature: float | None = Field(default=None, ge=0, le=2)
    system_prompt: str = Field(default="", max_length=10000)
    input_price_per_million: Money | None = None
    output_price_per_million: Money | None = None
    monthly_budget_usd: Money | None = None
    monthly_spend_limit_usd: Money | None = None
    monthly_request_limit: int | None = Field(default=None, ge=1, le=1000000)
    include_usage: bool = True
    token_parameter: Literal["max_tokens", "max_completion_tokens"] = "max_tokens"

    @field_validator("api_key")
    @classmethod
    def validate_key(cls, value):
        if value and (
            len(value.get_secret_value()) > 8192
            or any(ord(c) < 32 for c in value.get_secret_value())
        ):
            raise ValueError("Credential has invalid characters or length")
        return value

    @field_validator("task_tags")
    @classmethod
    def distinct_tags(cls, value):
        if len(set(value)) != len(value):
            raise ValueError("Task strengths must be distinct")
        return value

    @model_validator(mode="after")
    def endpoint(self):
        defaults = {
            "gemini": "https://generativelanguage.googleapis.com/v1beta",
            "openai": "https://api.openai.com/v1",
            "anthropic": "https://api.anthropic.com/v1",
            "openrouter": "https://openrouter.ai/api/v1",
        }
        if self.kind in defaults:
            if self.base_url and self.base_url.rstrip("/") != defaults[self.kind]:
                raise ValueError("Use the compatible type for custom endpoints")
            self.base_url = defaults[self.kind]
        else:
            self.base_url = self.base_url.rstrip("/")
            parts = urlsplit(self.base_url)
            if (
                parts.scheme not in {"http", "https"}
                or not parts.hostname
                or parts.username
                or parts.password
                or parts.query
                or parts.fragment
                or any(c.isspace() for c in self.base_url)
            ):
                raise ValueError("Use an HTTP(S) base URL without credentials, query, or fragment")
            if parts.scheme == "http":
                local = parts.hostname in {"localhost", "host.docker.internal"}
                try:
                    address = ipaddress.ip_address(parts.hostname)
                    local = local or address.is_loopback or address.is_private
                except ValueError:
                    pass
                if not local:
                    raise ValueError("Public endpoints must use HTTPS; HTTP is for local servers")
        if self.kind == "gemini" and ("/" in self.model or ":" in self.model):
            raise ValueError("Gemini requires a model ID without the models/ prefix")
        if self.kind == "anthropic" and self.temperature is not None and self.temperature > 1:
            raise ValueError("Claude temperature must be between 0 and 1")
        return self


RoutingPriority = Literal["balanced", "lowest_cost", "reliable", "fastest_observed", "least_used"]


class RoutingProfile(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=40)
    mode: Literal["single", "review", "split"] = "single"
    priority: RoutingPriority = "balanced"
    max_calls: int = Field(default=1, ge=1, le=4)
    max_estimated_cost_usd: Money | None = None

    @model_validator(mode="after")
    def calls_cover_workflow(self):
        required = {"single": 1, "review": 3, "split": 4}[self.mode]
        if self.max_calls < required:
            raise ValueError(f"This workflow needs a maximum of at least {required} calls")
        return self


class RelatedModel(BaseModel):
    """Only display name and model identity may change when reusing a credential."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=100)
    model: str = Field(min_length=1, max_length=200, pattern=r"^[a-zA-Z0-9_./:@+-]+$")


class Preferences(BaseModel):
    model_config = ConfigDict(extra="forbid")
    default_model_id: str | None = None
    automatic_fallback_limit: int = Field(default=3, ge=0, le=3, strict=True)
    automatic_priority: RoutingPriority = "balanced"
    automatic_default: bool = False
    automatic_multi_model: bool = False
    fallback_model_ids: list[str] = Field(default_factory=list, max_length=3)
    monthly_budget_usd: Money | None = None
    monthly_spend_limit_usd: Money | None = None
    monthly_request_limit: int | None = Field(default=None, ge=1, le=1000000)
    budget_warning_percent: int = Field(default=80, ge=1, le=100)
    max_output_tokens: int = Field(default=2048, ge=1, le=8192)
    system_prompt: str = Field(default="", max_length=10000)
    routing_profiles: list[RoutingProfile] = Field(default_factory=list, max_length=8)

    @field_validator("routing_profiles")
    @classmethod
    def distinct_profile_names(cls, value):
        names = [profile.name.casefold() for profile in value]
        if len(set(names)) != len(names):
            raise ValueError("Routing profile names must be distinct")
        return value


class Connections:
    def __init__(self, store):
        self.store = store
        key_path = Path(store.path).with_suffix(".key")
        if not key_path.exists():
            with store.connect() as db:
                existing = db.execute(
                    "SELECT 1 FROM model_connections WHERE credential != ''"
                ).fetchone()
            if existing:
                raise RuntimeError("Credential key is missing. Restore the matching .key backup.")
            fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as file:
                file.write(Fernet.generate_key())
        self.cipher = Fernet(key_path.read_bytes())

    def preferences(self):
        with self.store.connect() as db:
            row = db.execute("SELECT value FROM preferences WHERE key='workspace'").fetchone()
        return Preferences.model_validate_json(row[0]) if row else Preferences()

    def save_preferences(self, prefs):
        if len(set(prefs.fallback_model_ids)) != len(prefs.fallback_model_ids):
            raise HTTPException(422, "Fallback models must be distinct")
        for model_id in prefs.fallback_model_ids:
            if not self.get(model_id)["enabled"]:
                raise HTTPException(422, "Fallback models must be enabled")
        if prefs.default_model_id:
            model = self.get(prefs.default_model_id)
            if not model["enabled"]:
                raise HTTPException(422, "Default model must be enabled")
        with self.store.connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO preferences VALUES ('workspace',?)",
                (prefs.model_dump_json(),),
            )
        return prefs

    def list(self, with_revision=False):
        with self.store.connect() as db:
            return [
                self.public(row, with_revision)
                for row in db.execute("SELECT * FROM model_connections ORDER BY created_at,id")
            ]

    @staticmethod
    def public(row, with_revision=False):
        result = {
            **json.loads(row["config"]),
            "id": row["id"],
            "has_key": bool(row["credential"]),
            "auth_method": row["auth_method"],
            "created_at": row["created_at"],
        }

        if with_revision:
            result["revision"] = Connections.revision(row)
        return result

    @staticmethod
    def revision(row):
        # The credential column is already encrypted. Never hash the plaintext key.
        values = [row[k] for k in ("id", "config", "credential", "auth_method", "created_at")]
        return hashlib.sha256(json.dumps(values).encode()).hexdigest()

    def _row(self, model_id):
        with self.store.connect() as db:
            row = db.execute("SELECT * FROM model_connections WHERE id=?", (model_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "Model connection not found")
        return row

    def get(self, model_id, with_revision=False):
        return self.public(self._row(model_id), with_revision)

    def secret(self, model_id):
        return self._unlock(self._row(model_id)["credential"])

    def get_with_secret(self, model_id):
        """Read the destination and its matching credential from the same saved revision."""
        row = self._row(model_id)
        return self.public(row), self._unlock(row["credential"])

    def _unlock(self, credential):
        try:
            return self.cipher.decrypt(credential.encode()).decode() if credential else ""
        except InvalidToken as exc:
            raise HTTPException(
                503, "Stored credential cannot be unlocked; restore its key file"
            ) from exc

    def save(self, body, model_id=None, auth_method=None, expected_revision=None):
        config = body.model_dump(mode="json", exclude={"api_key", "clear_key"})
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            credential = ""
            auth = auth_method or "api_key"
            if model_id is not None:
                row = db.execute(
                    "SELECT * FROM model_connections WHERE id=?", (model_id,)
                ).fetchone()
                if row is None:
                    raise HTTPException(404, "Model connection not found")
                if expected_revision is not None and self.revision(row) != expected_revision:
                    raise HTTPException(
                        409, "This connection changed. Review the latest settings before saving."
                    )
                previous = json.loads(row["config"])
                if (
                    (previous["kind"] != body.kind or previous["base_url"] != body.base_url)
                    and not (body.api_key and body.api_key.get_secret_value())
                    and not body.clear_key
                ):
                    raise HTTPException(
                        422, "Changing provider or endpoint requires a new or cleared key"
                    )
                credential = row["credential"]
                auth = auth_method or row["auth_method"]
            else:
                model_id = str(uuid4())
            if body.clear_key:
                credential = ""
            elif body.api_key and body.api_key.get_secret_value():
                credential = self.cipher.encrypt(body.api_key.get_secret_value().encode()).decode()
                auth = auth_method or "api_key"
            row = db.execute(
                """INSERT INTO model_connections (id,config,credential,auth_method,created_at)
                VALUES (?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET config=excluded.config,
                credential=excluded.credential,auth_method=excluded.auth_method RETURNING *""",
                (model_id, json.dumps(config), credential, auth if credential else "none", now()),
            ).fetchone()
            return self.public(row)

    def set_enabled(self, model_id, enabled):
        with self.store.connect() as db:
            updated = db.execute(
                "UPDATE model_connections SET config=json_set(config, '$.enabled', json(?)) "
                "WHERE id=?",
                (json.dumps(enabled), model_id),
            )
            if updated.rowcount == 0:
                raise HTTPException(404, "Model connection not found")
        return {"enabled": enabled}

    def add_related(self, model_id, choice: RelatedModel):
        new_id = str(uuid4())
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            source = db.execute(
                "SELECT * FROM model_connections WHERE id=?", (model_id,)
            ).fetchone()
            if source is None:
                raise HTTPException(404, "Source connection no longer exists")
            config = json.loads(source["config"])
            if config["kind"] == "gemini" and any(c in choice.model for c in "/:"):
                raise HTTPException(422, "Choose a Gemini model ID without a prefix")
            config.update(
                name=choice.name,
                model=choice.model,
                context_limit_chars=None,
                task_tags=[],
                input_price_per_million=None,
                output_price_per_million=None,
            )
            db.execute(
                "INSERT INTO model_connections (id,config,credential,auth_method,created_at) "
                "VALUES (?,?,?,?,?)",
                (new_id, json.dumps(config), source["credential"], source["auth_method"], now()),
            )
        return self.get(new_id)

    def delete(self, model_id):
        self.get(model_id)
        with self.store.connect() as db:
            db.execute("DELETE FROM model_connections WHERE id=?", (model_id,))
            db.execute("DELETE FROM preferences WHERE key=?", ("quota:" + model_id,))
        prefs = self.preferences()
        if prefs.default_model_id == model_id:
            prefs.default_model_id = None
        prefs.fallback_model_ids = [mid for mid in prefs.fallback_model_ids if mid != model_id]
        # Deleting a connection must also work when another saved choice was disabled.
        with self.store.connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO preferences VALUES ('workspace',?)",
                (prefs.model_dump_json(),),
            )

    def import_environment(self, settings):
        # Import once; later edits are made through Settings rather than overwritten on restart.
        with self.store.connect() as db:
            imported = db.execute("SELECT 1 FROM preferences WHERE key='env_imported'").fetchone()
        if imported or not settings.gemini_model or not settings.gemini_api_key.get_secret_value():
            return
        entry = self.save(
            Connection(
                name="Gemini (imported)",
                kind="gemini",
                model=settings.gemini_model,
                api_key=settings.gemini_api_key,
                timeout_seconds=settings.provider_timeout_seconds,
            )
        )
        prefs = self.preferences()
        if not prefs.default_model_id:
            prefs.default_model_id = entry["id"]
            self.save_preferences(prefs)
        with self.store.connect() as db:
            db.execute("INSERT INTO preferences VALUES ('env_imported','true')")
