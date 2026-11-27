"""接続図の印刷用 PDF（A4 横・1枚）を作る。

docs/接続図.md の最初の Mermaid 図を scripts/connection_print.html に埋め込み、
Google Chrome の印刷機能（ヘッドレス）で docs/接続図.pdf に書き出す。
図を直すときは docs/接続図.md だけを直し、このスクリプトを実行し直す。

使い方: python3 scripts/make_connection_pdf.py
（ネットに接続した状態で実行する。図の描画とフォントをネットから読み込むため）
"""

from __future__ import annotations

import datetime
import html
import re
import subprocess
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
SOURCE_MD = PROJECT_DIR / "docs" / "接続図.md"
TEMPLATE = PROJECT_DIR / "scripts" / "connection_print.html"
WORK_HTML = PROJECT_DIR / "build" / "接続図_print.html"
OUTPUT_PDF = PROJECT_DIR / "docs" / "接続図.pdf"
CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")

# 印刷用の色・書体・間隔（Mermaid の init 指定。図の先頭に付ける）
PRINT_INIT = (
    '%%{init: {"theme": "base", '
    '"flowchart": {"htmlLabels": true, "padding": 8, "nodeSpacing": 24, "rankSpacing": 30, '
    '"subGraphTitleMargin": {"top": 6, "bottom": 10}}, '
    '"themeVariables": {"fontSize": "17px", '
    '"primaryColor": "#FFFFFF", "primaryBorderColor": "#1D2433", "primaryTextColor": "#1D2433", '
    '"lineColor": "#1D2433", "clusterBkg": "#FFFFFF", "clusterBorder": "#C9C4BA", '
    '"edgeLabelBackground": "#F6F4F0", "titleColor": "#5A6170"}}}%%\n'
)

# 印刷用だけに足す色の指定（大事な3つの箱をアクセントの赤で囲み、CUT する経路は灰色の点線にする）
PRINT_STYLE = """
    classDef key stroke:#A01E23,stroke-width:2px
    class vmix,bh,callapp key
    classDef cut stroke:#8A8F99,stroke-dasharray:4 3,color:#5A6170
    class mon cut
"""
EDGE_PATTERN = re.compile(r"--|-\.|==")   # 線を書いている行（--> / -.-> / <--> など）


def dotted_link_style(diagram: str) -> str:
    """点線（-.->）が上から何本目の線かを数え、灰色にする linkStyle を作る。"""
    edges = [line for line in diagram.splitlines()
             if EDGE_PATTERN.search(line) and not line.strip().startswith("%%")]
    dotted = [str(i) for i, line in enumerate(edges) if "-." in line]
    return f"    linkStyle {','.join(dotted)} stroke:#8A8F99\n" if dotted else ""


def read_version() -> str:
    text = (PROJECT_DIR / "ssl_mixer" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'__version__ = "([^"]+)"', text)
    return match.group(1) if match else "?"


def build_html() -> Path:
    blocks = re.findall(r"```mermaid\n(.*?)```", SOURCE_MD.read_text(encoding="utf-8"), re.S)
    if not blocks:
        sys.exit(f"Mermaid の図が見つかりません: {SOURCE_MD}")
    today = datetime.date.today()
    page = (TEMPLATE.read_text(encoding="utf-8")
            .replace("{{DIAGRAM}}", html.escape(PRINT_INIT + blocks[0].rstrip() + "\n" + PRINT_STYLE + dotted_link_style(blocks[0])))
            .replace("{{VERSION}}", read_version())
            .replace("{{DATE}}", f"{today.year}年{today.month}月{today.day}日"))
    WORK_HTML.parent.mkdir(exist_ok=True)
    WORK_HTML.write_text(page, encoding="utf-8")
    return WORK_HTML


def print_pdf(page: Path) -> None:
    if not CHROME.exists():
        sys.exit("Google Chrome が見つかりません（PDF の書き出しに使います）")
    subprocess.run([
        str(CHROME), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
        # 図の描画とフォントの読み込みを待ってから印刷する
        "--virtual-time-budget=20000", "--run-all-compositor-stages-before-draw",
        f"--print-to-pdf={OUTPUT_PDF}", page.as_uri(),
    ], check=True, capture_output=True)
    print(f"できました: {OUTPUT_PDF}")


if __name__ == "__main__":
    print_pdf(build_html())
