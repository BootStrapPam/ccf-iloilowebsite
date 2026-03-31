from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path
from typing import Iterable
from xml.etree import ElementTree as ET


_NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_NS_REL = "http://schemas.openxmlformats.org/package/2006/relationships"


def _qname(ns: str, tag: str) -> str:
  return f"{{{ns}}}{tag}"


def _col_letter(idx: int) -> str:
  # 1-based to A, B, ..., Z, AA, AB...
  if idx <= 0:
    raise ValueError("idx must be >= 1")
  out = ""
  n = idx
  while n:
    n, rem = divmod(n - 1, 26)
    out = chr(65 + rem) + out
  return out


def _make_minimal_xlsx(headers: list[str]) -> bytes:
  # Minimal XLSX with one sheet and inline strings (no sharedStrings.xml).
  ct = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
</Types>
""".strip()

  rels = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>
""".strip()

  workbook = """<?xml version="1.0" encoding="UTF-8"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
  xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheets>
    <sheet name="Signups" sheetId="1" r:id="rId1"/>
  </sheets>
</workbook>
""".strip()

  wb_rels = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>
""".strip()

  styles = """<?xml version="1.0" encoding="UTF-8"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <fonts count="1"><font><sz val="11"/><color theme="1"/><name val="Calibri"/><family val="2"/></font></fonts>
  <fills count="1"><fill><patternFill patternType="none"/></fill></fills>
  <borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
  <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
  <cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/></cellXfs>
  <cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>
""".strip()

  # Build sheet1.xml
  ET.register_namespace("", _NS_MAIN)
  worksheet = ET.Element(_qname(_NS_MAIN, "worksheet"))
  sheet_data = ET.SubElement(worksheet, _qname(_NS_MAIN, "sheetData"))
  _append_row(sheet_data, 1, headers)
  xml_bytes = ET.tostring(worksheet, encoding="utf-8", xml_declaration=True)

  buf = io.BytesIO()
  with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
    z.writestr("[Content_Types].xml", ct)
    z.writestr("_rels/.rels", rels)
    z.writestr("xl/workbook.xml", workbook)
    z.writestr("xl/_rels/workbook.xml.rels", wb_rels)
    z.writestr("xl/styles.xml", styles)
    z.writestr("xl/worksheets/sheet1.xml", xml_bytes)
  return buf.getvalue()


def _append_row(sheet_data: ET.Element, row_index: int, values: list[str]) -> None:
  row_el = ET.SubElement(sheet_data, _qname(_NS_MAIN, "row"), {"r": str(row_index)})
  for i, value in enumerate(values, start=1):
    cell_ref = f"{_col_letter(i)}{row_index}"
    cell = ET.SubElement(row_el, _qname(_NS_MAIN, "c"), {"r": cell_ref, "t": "inlineStr"})
    is_el = ET.SubElement(cell, _qname(_NS_MAIN, "is"))
    t_el = ET.SubElement(is_el, _qname(_NS_MAIN, "t"))
    # Preserve leading/trailing spaces per spec when present.
    if value != value.strip():
      t_el.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    t_el.text = value


def append_row_xlsx(path: Path, *, headers: list[str], row: list[str]) -> None:
  path = Path(path)
  path.parent.mkdir(parents=True, exist_ok=True)

  if not path.exists():
    path.write_bytes(_make_minimal_xlsx(headers))

  with zipfile.ZipFile(path, "r") as z:
    existing = {name: z.read(name) for name in z.namelist()}

  sheet_xml = existing.get("xl/worksheets/sheet1.xml")
  if sheet_xml is None:
    raise ValueError("Invalid xlsx: missing sheet1.xml")

  root = ET.fromstring(sheet_xml)
  sheet_data = root.find(_qname(_NS_MAIN, "sheetData"))
  if sheet_data is None:
    raise ValueError("Invalid xlsx: missing sheetData")

  # Determine next row index from the last <row r="...">.
  rows = sheet_data.findall(_qname(_NS_MAIN, "row"))
  if rows:
    last_r = rows[-1].get("r") or str(len(rows))
    try:
      next_r = int(last_r) + 1
    except ValueError:
      next_r = len(rows) + 1
  else:
    next_r = 1

  _append_row(sheet_data, next_r, [str(v) for v in row])

  new_sheet_xml = ET.tostring(root, encoding="utf-8", xml_declaration=True)
  existing["xl/worksheets/sheet1.xml"] = new_sheet_xml

  tmp_bytes = io.BytesIO()
  with zipfile.ZipFile(tmp_bytes, "w", compression=zipfile.ZIP_DEFLATED) as z:
    for name, data in existing.items():
      z.writestr(name, data)

  path.write_bytes(tmp_bytes.getvalue())

