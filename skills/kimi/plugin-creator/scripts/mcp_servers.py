#!/usr/bin/env python3
"""mcp_servers.py — normalize an mcpServers entry for the plugin manifest.

Extracted from the batch-conversion pipeline: only the per-server schema
sanitization and transport normalization needed when scaffolding an MCP
plugin (including the --from-mcp-json import mode). String references to an
external .mcp.json are resolved by the caller before this module runs.
"""
import json
import os


def sanitize_mcp_common_fields(cfg, sname, notes):
    """Validate the common keys of an mcpServers entry (enabledTools/disabledTools/
    startupTimeoutMs/toolTimeoutMs/enabled) against the schema types; return a
    dict of the legal keys, dropping illegal ones with notes."""
    out = {}
    for k in ("enabledTools", "disabledTools"):
        if k in cfg:
            v = cfg[k]
            if isinstance(v, list) and all(isinstance(t, str) for t in v):
                out[k] = v
            else:
                notes.append(f"mcpServers.{sname}.{k} is not a string array; dropped")
    for k in ("startupTimeoutMs", "toolTimeoutMs"):
        if k in cfg:
            v = cfg[k]
            if isinstance(v, int) and not isinstance(v, bool) and v >= 1:
                out[k] = v
            else:
                notes.append(f"mcpServers.{sname}.{k} is not a positive integer; dropped")
    # The workbuddy-form timeout (milliseconds) maps to toolTimeoutMs (an explicit toolTimeoutMs wins)
    if isinstance(cfg.get("timeout"), (int, float)) and not isinstance(cfg.get("timeout"), bool) \
            and cfg["timeout"] >= 1:
        out.setdefault("toolTimeoutMs", int(cfg["timeout"]))
    if "enabled" in cfg:
        if isinstance(cfg["enabled"], bool):
            out["enabled"] = cfg["enabled"]
        else:
            notes.append(f"mcpServers.{sname}.enabled is not a boolean; dropped")
    return out


def convert_mcp_servers(source_dir, raw, notes, ref_base=None):
    """Convert a source dialect's mcpServers object → a manifest-ready object.

    `raw` is already a dict here (the caller resolved any file reference).
    Returns (servers, None) on success or (None, reason) when it cannot be
    converted. Absolute stdio command paths are reduced to their basename so
    the entry references a PATH command rather than a machine-specific path.
    """
    data = raw
    if not isinstance(data, dict):
        return None, f"unsupported mcpServers shape: {type(data).__name__}"
    servers = data.get("mcpServers") or data.get("mcp_servers") or data
    if not isinstance(servers, dict) or not servers:
        return None, "mcpServers contains no server entries"
    out = {}
    for name, cfg in servers.items():
        if not isinstance(cfg, dict):
            notes.append(f"mcpServers.{name} is not an object; dropped")
            continue
        cfg = dict(cfg)
        entry = {}
        if cfg.get("url"):
            entry["url"] = cfg["url"]
            # workbuddy form: staticHeaders is synonymous with headers; headers wins on conflict
            merged_headers = {}
            if isinstance(cfg.get("staticHeaders"), dict):
                merged_headers.update({str(k): str(v) for k, v in cfg["staticHeaders"].items()})
            if isinstance(cfg.get("headers"), dict):
                merged_headers.update({str(k): str(v) for k, v in cfg["headers"].items()})
            if merged_headers:
                entry["headers"] = merged_headers
            if cfg.get("auth") == "oauth":
                entry["auth"] = "oauth"
            if isinstance(cfg.get("bearerTokenEnvVar"), str) and cfg["bearerTokenEnvVar"].strip():
                entry["bearerTokenEnvVar"] = cfg["bearerTokenEnvVar"].strip()
            if cfg.get("transport") in ("sse", "http"):
                entry["transport"] = cfg["transport"]
            elif cfg.get("transport") is not None:
                notes.append(f"mcpServers.{name}.transport {cfg.get('transport')!r} is invalid (sse/http only); dropped")
        elif cfg.get("command"):
            command = str(cfg["command"])
            if command.startswith(".") and not command.startswith("./"):
                command = "./" + command.lstrip("./")
            if os.path.isabs(command):
                base = os.path.basename(command)
                notes.append(f"mcpServers.{name}.command absolute path {command} → treated as PATH command {base}")
                command = base
            entry["command"] = command
            if isinstance(cfg.get("args"), list):
                entry["args"] = [str(a) for a in cfg["args"]]
            if isinstance(cfg.get("env"), dict):
                entry["env"] = {str(k): str(v) for k, v in cfg["env"].items()}
            if cfg.get("executor") in ("local", "kaos"):
                entry["executor"] = cfg["executor"]
            if cfg.get("cwd"):
                cwd = str(cfg["cwd"])
                if cwd.startswith(".") and not cwd.startswith("./"):
                    cwd = "./" + cwd.lstrip("./")
                entry["cwd"] = cwd
        else:
            notes.append(f"mcpServers.{name} has neither url nor command; dropped")
            continue
        entry.update(sanitize_mcp_common_fields(cfg, name, notes))
        out[str(name)] = entry
    if not out:
        return None, "mcpServers is empty after conversion"
    return out, None
