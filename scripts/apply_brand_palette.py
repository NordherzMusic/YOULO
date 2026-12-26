"""Einmalige Farbumstellung von styles.css auf das YOULO-Marken-Design.

Nachtblau/Smaragd -> Dunkelviolett (#0E081C/#150D29), Violett-Lila
(#9D50FF/#B565FF) und Mint-Tuerkis (#1DE9B6/#00E5B0).
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = ROOT / "static" / "styles.css"

# Alt -> Neu (Hex ohne Gross-/Kleinschreibung, Ausgabe in Grossbuchstaben)
MAP = {
    # Flaechen / Dunkelviolett
    "#0F2330": "#0E081C", "#17394A": "#150D29", "#245267": "#2B1B52",
    "#102735": "#150D29", "#0C1D28": "#0E081C", "#0A1923": "#0B0616",
    "#08151D": "#0B0616", "#091923": "#0B0616", "#123044": "#170E31",
    "#143747": "#1B1038", "#15374B": "#1A1036", "#0D2331": "#120A24",
    "#153A4F": "#1E1240", "#123347": "#1C113B", "#16404A": "#23164A",
    "#173B4D": "#1B1038", "#124C60": "#2A1758", "#493378": "#2A1758",
    # Karten / helle Flaechen -> dunkle Karten
    "#FFFFFF": "#170F2E", "#F2F6F7": "#0E081C", "#F7FAFB": "#120B26",
    "#FBFDFD": "#140D2A", "#EAF1F3": "#1F143F", "#FAFCFC": "#120B26",
    "#F4F8F9": "#1E133C", "#F9FCFC": "#1E133C", "#EEF3F5": "#221740",
    "#E8EFF2": "#221740", "#F8FBFB": "#120B26", "#F5F9FA": "#1E133C",
    "#F1F5F6": "#1A1133", "#E9F0F2": "#1B1235", "#FFF8F7": "#1B1038",
    "#FDECEF": "#3A1B2E", "#F0EBF9": "#241542", "#FDEFE6": "#2E2033",
    "#EAF3F8": "#182745", "#FFF4E1": "#33260F", "#FEECEA": "#3A1A1C",
    "#FADDD9": "#4A2024",
    # Mint / Smaragd
    "#1B7F6E": "#1DE9B6", "#146556": "#00C79B", "#E4F2EF": "#0F3B35", "#B9DDD5": "#1D6E5F",
    # Schriftfarben
    "#12232C": "#F4EEFF", "#2B3F49": "#DDD2F5", "#5F737D": "#A898C9", "#81949C": "#8D7DB0",
    "#0F594C": "#6FF2D6", "#8A1C13": "#FF9A90", "#1D506C": "#8CC8F0", "#6F4204": "#FFD28A",
    "#643B04": "#FFD28A", "#B06508": "#FFB454", "#215A7A": "#8CC8F0", "#52388C": "#C9A8FF",
    "#5A4098": "#C9A8FF", "#A9481A": "#FFB18A", "#B4234A": "#FF7A9E",
    # Linien / Rahmen
    "#DCE6E9": "#2C1F4D", "#EAF0F2": "#241838", "#B9CBD1": "#3A2B60", "#C9D7DC": "#3A2B60",
    "#C7D5DA": "#3A2B60", "#C7D6DB": "#3A2B60", "#C3D3D9": "#3A2B60", "#BFD1D7": "#3A2B60",
    "#F1D5A6": "#6B4A1A", "#F4C4BE": "#6E3030", "#DACFEF": "#4A3278", "#F5D1BC": "#6B3D2A",
    "#C6DCE9": "#2B4664", "#F3C2CA": "#6E2A3E", "#F2C6C2": "#6E2A3E",
    # Sidebar / Hero / helle Texte
    "#E7F0F3": "#EDE4FF", "#A9C0CA": "#B9A9DA", "#C9DAE1": "#D3C6EC", "#7E9BA8": "#9A88BE",
    "#CFE7E1": "#B8F5E4", "#91ABB7": "#9A88BE", "#B8C9D1": "#B9A9DA", "#E8F1F4": "#EFE6FF",
    "#D9F3EE": "#B8F5E4", "#DCEAF0": "#E6DCFA", "#AAC4CF": "#B9A9DA", "#89A6B3": "#9A88BE",
    "#C5D8E0": "#D3C6EC", "#C4D8E0": "#D3C6EC", "#A9C5D0": "#B9A9DA", "#A9C4CF": "#B9A9DA",
    "#E8F2F5": "#EFE6FF", "#6D818A": "#9A88BE", "#7FDCCB": "#1DE9B6", "#31556A": "#3A2566",
    "#93A5AD": "#8D7DB0",
    # Sonstige Akzente
    "#6B4EAA": "#9D50FF", "#D9622B": "#9D50FF", "#B64F22": "#7A3EE0", "#E7A34A": "#1DE9B6",
    "#D92D20": "#E5484D", "#E0632B": "#B565FF", "#BFE3DB": "#2A1B52",
    "#B42318": "#FF6B6B", "#9A5B06": "#FFC15E",
}

RGBA = [
    ("rgba(27, 127, 110,", "rgba(29, 233, 182,"),
    ("rgba(121, 214, 196,", "rgba(29, 233, 182,"),
    ("rgba(15, 35, 48,", "rgba(5, 2, 12,"),
    ("rgba(8, 24, 34,", "rgba(0, 0, 0,"),
    ("rgba(9, 25, 34,", "rgba(5, 2, 12,"),
    ("rgba(107, 78, 170,", "rgba(157, 80, 255,"),
    ("rgba(217, 98, 43,", "rgba(181, 101, 255,"),
    ("rgba(29, 233, 182, .48)", "rgba(157, 80, 255, .45)"),
]


def main() -> None:
    text = CSS.read_text(encoding="utf-8")
    for old, new in RGBA:
        text = text.replace(old, new)

    def repl(match: re.Match[str]) -> str:
        return MAP.get(match.group(0).upper(), match.group(0))

    # #fff bleibt vorerst stehen und wird unten gezielt fuer Flaechen ersetzt
    text = re.sub(r"#[0-9A-Fa-f]{6}\b", repl, text)
    # Flaechen mit #fff -> Kartenfarbe (Textfarben #fff bleiben weiss)
    text = text.replace("background: #fff;", "background: var(--card);")
    text = text.replace("background: #FFFFFF;", "background: var(--card);")
    # Schalter-Knopf bleibt weiss
    text = text.replace(
        "border-radius: 50%; background: var(--card); box-shadow: 0 1px 4px rgba(0, 0, 0, .22);",
        "border-radius: 50%; background: #fff; box-shadow: 0 1px 4px rgba(0, 0, 0, .45);",
    )

    CSS.write_text(text, encoding="utf-8")

    remaining = sorted(set(re.findall(r"#[0-9A-Fa-f]{6}\b", text)))
    print("Verbleibende Hex-Farben:", len(remaining))
    unmapped = [c for c in remaining if c.upper() not in set(MAP.values())]
    print("Nicht zugeordnet:", unmapped)


if __name__ == "__main__":
    main()
