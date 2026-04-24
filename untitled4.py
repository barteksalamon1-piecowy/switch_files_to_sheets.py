# -*- coding: utf-8 -*-
"""
Created on Fri Apr 24 17:43:48 2026

@author: barte
"""

"""
cisco_to_sheets.py
------------------
Wczytuje dane z plików:
  - show_mac_address_table.txt
  - show_ip_arp.txt

Tworzy mapowanie: Port -> MAC -> IP
i wgrywa wynik do Google Sheets.

Wymagania:
  pip install gspread google-auth

Konfiguracja:
  1. Utwórz projekt w Google Cloud Console
  2. Włącz Google Sheets API i Google Drive API
  3. Utwórz Service Account i pobierz plik JSON z kluczem
  4. Udostępnij arkusz Google Sheets dla adresu e-mail Service Account
  5. Uzupełnij stałe poniżej (CREDENTIALS_FILE, SPREADSHEET_ID)
"""

import re
import gspread
from google.oauth2.service_account import Credentials

# ──────────────────────────────────────────────
# KONFIGURACJA – uzupełnij przed uruchomieniem
# ──────────────────────────────────────────────
CREDENTIALS_FILE   = "service_account.json"   # ścieżka do pliku JSON z kluczem
SPREADSHEET_ID     = "1euf6O85zagz-qRvfKY8BXYPWqt01kB94pHNTNouJQE0"    # ID arkusza z URL: /d/<ID>/edit
SHEET_NAME         = "Cisco Port-IP"          # nazwa zakładki (zostanie utworzona, jeśli nie istnieje)

MAC_TABLE_FILE     = "show_mac_address_table.txt"
ARP_TABLE_FILE     = "show_ip_arp.txt"
# ──────────────────────────────────────────────


def parse_mac_table(filepath: str) -> dict[str, dict]:
    """
    Parsuje wyjście 'show mac address-table'.
    Zwraca słownik: mac -> {"vlan": str, "type": str, "port": str}
    """
    mac_table = {}
    pattern = re.compile(
        r"^\s*(\d+)\s+([0-9a-f]{4}\.[0-9a-f]{4}\.[0-9a-f]{4})\s+(\w+)\s+(\S+)",
        re.IGNORECASE
    )
    with open(filepath, "r") as f:
        for line in f:
            m = pattern.match(line)
            if m:
                vlan, mac, entry_type, port = m.groups()
                mac_table[mac.lower()] = {
                    "vlan": vlan,
                    "type": entry_type,
                    "port": port,
                }
    return mac_table


def parse_arp_table(filepath: str) -> dict[str, str]:
    """
    Parsuje wyjście 'show ip arp'.
    Zwraca słownik: mac -> ip
    """
    arp_table = {}
    pattern = re.compile(
        r"^Internet\s+(\d+\.\d+\.\d+\.\d+)\s+\S+\s+([0-9a-f]{4}\.[0-9a-f]{4}\.[0-9a-f]{4})\s+ARPA",
        re.IGNORECASE
    )
    with open(filepath, "r") as f:
        for line in f:
            m = pattern.match(line)
            if m:
                ip, mac = m.groups()
                arp_table[mac.lower()] = ip
    return arp_table


def build_port_ip_mapping(mac_table: dict, arp_table: dict) -> list[list[str]]:
    """
    Łączy dane z obu tablic.
    Zwraca listę wierszy: [Port, VLAN, MAC, IP, Typ]
    """
    rows = [["Port", "VLAN", "Adres MAC", "Adres IP", "Typ wpisu"]]

    for mac, mac_info in mac_table.items():
        ip = arp_table.get(mac, "—")
        rows.append([
            mac_info["port"],
            mac_info["vlan"],
            mac,
            ip,
            mac_info["type"],
        ])

    rows.sort(key=lambda r: (r[1], r[0]) if r[0] != "Port" else ("", ""))
    return rows


def upload_to_sheets(rows: list[list[str]]) -> str:
    """
    Wgrywa dane do Google Sheets. Zwraca URL arkusza.
    """
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = Credentials.from_service_account_file(CREDENTIALS_FILE, scopes=scopes)
    client = gspread.authorize(creds)

    spreadsheet = client.open_by_key(SPREADSHEET_ID)

    try:
        worksheet = spreadsheet.worksheet(SHEET_NAME)
        worksheet.clear()
        print(f"Zakładka '{SHEET_NAME}' wyczyszczona.")
    except gspread.exceptions.WorksheetNotFound:
        worksheet = spreadsheet.add_worksheet(title=SHEET_NAME, rows=500, cols=10)
        print(f"Zakładka '{SHEET_NAME}' utworzona.")

    worksheet.update(range_name="A1", values=rows)

    header_format = {
        "textFormat": {"bold": True},
        "backgroundColor": {"red": 0.2, "green": 0.4, "blue": 0.8},
        "horizontalAlignment": "CENTER",
    }
    worksheet.format("A1:E1", header_format)

    url = f"https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}/edit"
    return url


def main():
    print("Parsowanie tablicy MAC...")
    mac_table = parse_mac_table(MAC_TABLE_FILE)
    print(f"  Znaleziono {len(mac_table)} wpisów MAC.")

    print("Parsowanie tablicy ARP...")
    arp_table = parse_arp_table(ARP_TABLE_FILE)
    print(f"  Znaleziono {len(arp_table)} wpisów ARP.")

    print("Budowanie mapowania Port -> IP...")
    rows = build_port_ip_mapping(mac_table, arp_table)
    data_rows = len(rows) - 1
    matched = sum(1 for r in rows[1:] if r[3] != "—")
    print(f"  Łącznie wpisów: {data_rows} | Dopasowanych do IP: {matched} | Bez IP: {data_rows - matched}")

    print("Wgrywanie do Google Sheets...")
    url = upload_to_sheets(rows)
    print(f"\nGotowe! Arkusz dostępny pod adresem:\n{url}")


if __name__ == "__main__":
    main()