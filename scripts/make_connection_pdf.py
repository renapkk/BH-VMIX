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
STATIC_HTML = PROJECT_DIR / "build" / "接続図_static.html"   # 図を描き終えた状態（スクリプトなし）
OUTPUT_PDF = PROJECT_DIR / "docs" / "接続図.pdf"
CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
RETRIES = 3   # Chrome が図やフォントを読み込み終える前に止まることがあるので、確かめて何回かやり直す

# 印刷用の色・書体・間隔（Mermaid の init 指定。図の先頭に付ける）
PRINT_INIT = (
    '%%{init: {"theme": "base", '
    '"flowchart": {"htmlLabels": true, "padding": 10, "nodeSpacing": 24, "rankSpacing": 26, "wrappingWidth": 400, '
    '"subGraphTitleMargin": {"top": 6, "bottom": 18}}, '
    '"themeVariables": {"fontSize": "22px", '
    '"primaryColor": "#FFFFFF", "primaryBorderColor": "#1D2433", "primaryTextColor": "#1D2433", '
    '"lineColor": "#1D2433", "clusterBkg": "#FFFFFF", "clusterBorder": "#C9C4BA", '
    '"edgeLabelBackground": "#F6F4F0", "titleColor": "#5A6170"}}}%%\n'
)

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
            .replace("{{DIAGRAM}}", html.escape(PRINT_INIT + blocks[0]))
            .replace("{{VERSION}}", read_version())
            .replace("{{DATE}}", f"{today.year}年{today.month}月{today.day}日"))
    WORK_HTML.parent.mkdir(exist_ok=True)
    WORK_HTML.write_text(page, encoding="utf-8")
    return WORK_HTML


def chrome(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([
        str(CHROME), "--headless=new", "--disable-gpu",
        # 図の描画とフォントの読み込みを待つ（ページ内の時間で 20 秒）
        "--virtual-time-budget=20000", "--run-all-compositor-stages-before-draw", *args,
    ], check=True, capture_output=True, text=True)


def render_static(page: Path) -> Path:
    """図を描き終えたページを保存する。描き終わっていなければやり直す。"""
    for _ in range(RETRIES):
        dom = chrome("--dump-dom", page.as_uri()).stdout
        if 'data-ready="1"' in dom and "<svg" in dom:
            # 図はもう描けているので、もう一度描かないようにスクリプトを外す
            dom = re.sub(r'<script type="module">.*?</script>', "", dom, flags=re.S)
            STATIC_HTML.write_text("<!doctype html>\n" + dom, encoding="utf-8")
            return STATIC_HTML
    sys.exit("図を描けませんでした（ネット接続を確認してください）")


def print_pdf(page: Path) -> None:
    """PDF に書き出す。フォントが埋め込まれていなければやり直す。"""
    if not CHROME.exists():
        sys.exit("Google Chrome が見つかりません（PDF の書き出しに使います）")
    static = render_static(page)
    for _ in range(RETRIES):
        chrome("--no-pdf-header-footer", f"--print-to-pdf={OUTPUT_PDF}", static.as_uri())
        data = OUTPUT_PDF.read_bytes()
        if b"BIZUDPGothic" in data and b"Michroma" in data:
            print(f"できました: {OUTPUT_PDF}")
            return
    sys.exit("フォントを読み込めませんでした（ネット接続を確認してください）")


if __name__ == "__main__":
    print_pdf(build_html())
