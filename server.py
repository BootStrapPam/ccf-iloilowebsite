#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import posixpath
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from xlsx_util import append_row_xlsx


ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "public"
DATA = ROOT / "data"

SCHEDULES_PATH = DATA / "schedules.json"
SIGNUPS_XLSX_PATH = DATA / "dgroup-signups.xlsx"
SIGNUPS_JSONL_PATH = DATA / "dgroup-signups.jsonl"


def _read_json(path: Path) -> Any:
  return json.loads(path.read_text(encoding="utf-8"))


def _iso_now() -> str:
  return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _norm_gender(value: str | None) -> str | None:
  if value in ("male", "female"):
    return value
  return None


def _norm_status(value: str | None) -> str | None:
  if value in ("single", "married", "solo_parent", "widow", "widower"):
    return value
  return None


def _norm_ministry(value: str | None) -> str | None:
  if value in ("nxtgen", "elevate", "b1g", "wow", "movement"):
    return value
  return None


def _audience_for(*, ministry: str, gender: str | None, status: str | None) -> str | None:
  if ministry == "nxtgen":
    return "nxtgen_info"
  if status == "married":
    return "couples_married"
  if status == "solo_parent":
    return "solo_parents"
  if status in ("widow", "widower"):
    return "widows_widowers"
  if status == "single" and gender == "male":
    return "men_single"
  if status == "single" and gender == "female":
    return "women_single"
  return None


def _load_schedules() -> list[dict[str, Any]]:
  parsed = _read_json(SCHEDULES_PATH)
  schedules = parsed.get("schedules")
  if not isinstance(schedules, list):
    raise ValueError("Invalid schedules.json")
  return [s for s in schedules if isinstance(s, dict)]


def _filter_schedules(
  schedules: list[dict[str, Any]],
  *,
  ministry: str,
  gender: str | None,
  status: str | None,
) -> list[dict[str, Any]]:
  audience = _audience_for(ministry=ministry, gender=gender, status=status)
  if audience is None:
    return []
  out: list[dict[str, Any]] = []
  for s in schedules:
    if s.get("active") is False:
      continue
    if s.get("ministry") != ministry:
      continue
    if s.get("audience") != audience:
      continue
    out.append(s)
  return out


class Handler(BaseHTTPRequestHandler):
  server_version = "CCFIloilo/0.1"

  def _send_json(self, status: int, payload: Any) -> None:
    data = json.dumps(payload).encode("utf-8")
    self.send_response(status)
    self.send_header("Content-Type", "application/json; charset=utf-8")
    self.send_header("Content-Length", str(len(data)))
    self.send_header("Cache-Control", "no-store")
    self.end_headers()
    self.wfile.write(data)

  def _send_text(self, status: int, text: str) -> None:
    data = text.encode("utf-8")
    self.send_response(status)
    self.send_header("Content-Type", "text/plain; charset=utf-8")
    self.send_header("Content-Length", str(len(data)))
    self.end_headers()
    self.wfile.write(data)

  def _read_body_json(self) -> Any:
    length = int(self.headers.get("Content-Length") or "0")
    raw = self.rfile.read(length) if length > 0 else b"{}"
    try:
      return json.loads(raw.decode("utf-8"))
    except Exception:
      return None

  def do_GET(self) -> None:
    parsed = urlparse(self.path)
    if parsed.path == "/health":
      self._send_text(200, "ok")
      return

    if parsed.path == "/api/schedules":
      qs = parse_qs(parsed.query)
      ministry = _norm_ministry((qs.get("ministry") or [""])[0])
      gender = _norm_gender((qs.get("gender") or [""])[0])
      status = _norm_status((qs.get("status") or [""])[0])

      if not ministry:
        self._send_json(200, {"schedules": []})
        return

      try:
        schedules = _load_schedules()
      except Exception:
        self._send_json(500, {"error": "Schedules config missing or invalid."})
        return

      filtered = _filter_schedules(schedules, ministry=ministry, gender=gender, status=status)
      shaped = [
        {
          "id": s.get("id", ""),
          "label": s.get("label", ""),
          "leaderName": s.get("leaderName", ""),
          "leaderContact": s.get("leaderContact", ""),
        }
        for s in filtered
      ]
      self._send_json(200, {"schedules": shaped})
      return

    self._serve_static(parsed.path)

  def do_POST(self) -> None:
    parsed = urlparse(self.path)
    if parsed.path != "/api/dgroup":
      self._send_json(404, {"error": "Not found."})
      return

    body = self._read_body_json()
    if not isinstance(body, dict):
      self._send_json(400, {"error": "Invalid JSON."})
      return

    timestamp = _iso_now()

    name = str(body.get("name") or "").strip()
    address = str(body.get("address") or "").strip()
    gender = _norm_gender(str(body.get("gender") or ""))
    status = _norm_status(str(body.get("status") or ""))
    ministry = _norm_ministry(str(body.get("ministry") or ""))
    birthday = str(body.get("birthday") or "").strip()
    age_raw = body.get("age")
    age = int(age_raw) if isinstance(age_raw, (int, float)) and 0 <= int(age_raw) <= 120 else None
    schedule_id = str(body.get("scheduleId") or "").strip()

    if not name or not address or not gender or not status or not ministry:
      self._send_json(400, {"error": "Missing required fields."})
      return

    if not birthday and age is None:
      self._send_json(400, {"error": "Please provide either birthday or age."})
      return

    schedule_label = ""
    leader_name = ""
    leader_contact = ""
    notes = ""

    if ministry == "nxtgen":
      schedule_label = "NxtGen Facebook page"
      leader_name = "NxtGen Coordinator (Sample)"
      leader_contact = "09xx-xxx-0000"
      notes = "Connect here: https://www.facebook.com/ccfnxtgen"
    else:
      try:
        schedules = _load_schedules()
      except Exception:
        self._send_json(500, {"error": "Schedules config missing or invalid."})
        return

      eligible = _filter_schedules(schedules, ministry=ministry, gender=gender, status=status)
      chosen = next((s for s in eligible if s.get("id") == schedule_id), None)
      if chosen is None:
        self._send_json(400, {"error": "Please choose a valid schedule."})
        return

      schedule_label = str(chosen.get("label") or "")
      leader_name = str(chosen.get("leaderName") or "")
      leader_contact = str(chosen.get("leaderContact") or "")

    DATA.mkdir(parents=True, exist_ok=True)
    with SIGNUPS_JSONL_PATH.open("a", encoding="utf-8") as f:
      f.write(
        json.dumps(
          {
            "timestamp": timestamp,
            "name": name,
            "gender": gender,
            "address": address,
            "birthday": birthday,
            "age": age,
            "status": status,
            "ministry": ministry,
            "scheduleId": schedule_id or None,
            "scheduleLabel": schedule_label,
            "leaderName": leader_name,
            "leaderContact": leader_contact,
            "notes": notes,
          }
        )
        + "\n"
      )

    headers = [
      "Timestamp",
      "Full Name",
      "Gender",
      "Address",
      "Birthday",
      "Age",
      "Status",
      "Ministry",
      "Schedule",
      "DLeader",
      "DLeader Contact",
      "Notes",
    ]
    row = [
      timestamp,
      name,
      gender,
      address,
      birthday,
      "" if age is None else str(age),
      status,
      ministry,
      schedule_label,
      leader_name,
      leader_contact,
      notes,
    ]

    try:
      append_row_xlsx(SIGNUPS_XLSX_PATH, headers=headers, row=row)
    except Exception:
      self._send_json(500, {"error": "Failed to save response."})
      return

    self._send_json(200, {"ok": True, "followUpWith": leader_name or "CCF Iloilo Admin"})

  def _serve_static(self, url_path: str) -> None:
    # Basic static file serving from /public with path traversal protection.
    path = urlparse(url_path).path
    if path in ("", "/"):
      path = "/index.html"

    # Normalize to a relative POSIX path.
    rel = posixpath.normpath(path).lstrip("/")
    if rel.startswith(".."):
      self._send_text(403, "forbidden")
      return

    fs_path = (PUBLIC / rel).resolve()
    if not str(fs_path).startswith(str(PUBLIC.resolve())):
      self._send_text(403, "forbidden")
      return

    if fs_path.is_dir():
      fs_path = fs_path / "index.html"

    if not fs_path.exists():
      self._send_text(404, "not found")
      return

    # Minimal content-type mapping.
    ext = fs_path.suffix.lower()
    ctype = {
      ".html": "text/html; charset=utf-8",
      ".css": "text/css; charset=utf-8",
      ".js": "application/javascript; charset=utf-8",
      ".svg": "image/svg+xml",
      ".png": "image/png",
      ".jpg": "image/jpeg",
      ".jpeg": "image/jpeg",
      ".webp": "image/webp",
      ".json": "application/json; charset=utf-8",
      ".ico": "image/x-icon",
    }.get(ext, "application/octet-stream")

    data = fs_path.read_bytes()
    self.send_response(200)
    self.send_header("Content-Type", ctype)
    self.send_header("Content-Length", str(len(data)))
    if ext in (".html", ".css", ".js"):
      self.send_header("Cache-Control", "no-store")
    self.end_headers()
    self.wfile.write(data)


def main() -> int:
  port = int(os.environ.get("PORT", "3000"))
  host = os.environ.get("HOST", "127.0.0.1")
  httpd = ThreadingHTTPServer((host, port), Handler)
  print(f"CCF Iloilo website running on http://{host}:{port}")
  try:
    httpd.serve_forever()
  except KeyboardInterrupt:
    return 0
  finally:
    httpd.server_close()
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
