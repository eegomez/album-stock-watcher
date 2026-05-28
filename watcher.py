"""MercadoLibre product-page stock watcher.

Polls a specific product page and notifies (native OS notification + opens
the URL in browser) every time stock is detected — via the presence of the
"Comprar ahora" buy button.

Supports macOS and Windows.
"""

import random
import subprocess
import sys
import time
import webbrowser
from datetime import datetime

from playwright.sync_api import TimeoutError as PWTimeout, sync_playwright

URL = "https://www.mercadolibre.com.ar/album-tapa-dura-panini-mundial-fifa-2026--tienda-oficial/up/MLAU3940615094"
CHECK_INTERVAL_SECONDS = 40
CHECK_INTERVAL_JITTER_SECONDS = 5
ERROR_BACKOFF_SECONDS = 300
ERROR_BACKOFF_THRESHOLD = 3
PAGE_LOAD_TIMEOUT_MS = 30_000

# Product title element confirms the PDP rendered (vs captcha/interstitial).
TITLE_SELECTOR = "h1.ui-pdp-title"
TITLE_WAIT_TIMEOUT_MS = 20_000
# Buy button is rendered only when there's stock on the winning listing.
BUY_BUTTON_SELECTOR = (
    'button:has-text("Comprar ahora"), a:has-text("Comprar ahora")'
)
BUY_BUTTON_WAIT_TIMEOUT_MS = 5_000


def log(msg: str) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


ALERT_SOUNDS = [
    "/System/Library/Sounds/Sosumi.aiff",
    "/System/Library/Sounds/Submarine.aiff",
    "/System/Library/Sounds/Funk.aiff",
]
ALERT_DURATION_SECONDS = 30
ALERT_VOLUME = "8"  # afplay overdrive (>1 amplifies past source level)
SPEAK_TEXT = "Atencion. Hay stock del album del mundial en Mercado Libre. Comprar ahora."


def notify_macos(title: str, message: str) -> None:
    # 0) Force system volume to max so nothing is muted
    subprocess.run(
        ["osascript", "-e", "set volume output volume 100 without output muted"],
        check=False,
    )

    # 1) Banner notification
    banner = (
        f'display notification "{message}" with title "{title}" '
        f'sound name "Sosumi"'
    )
    subprocess.run(["osascript", "-e", banner], check=False)

    # 2) Sustained alarm: sound loop + voice loop + modal dialog.
    # Pressing OK on the dialog kills the loops immediately.
    sounds_shell = " ".join(f'"{s}"' for s in ALERT_SOUNDS)
    dialog_as = (
        f'tell application "System Events" to display dialog "{message}" '
        f'with title "{title}" buttons {{"OK"}} default button "OK" '
        f'with icon caution'
    )
    combined = (
        # sound loop
        f"( end=$(($(date +%s) + {ALERT_DURATION_SECONDS})); "
        f"while [ $(date +%s) -lt $end ]; do "
        f"for s in {sounds_shell}; do afplay -v {ALERT_VOLUME} \"$s\"; done; "
        f"done ) & SOUND_PID=$!; "
        # voice loop
        f"( end=$(($(date +%s) + {ALERT_DURATION_SECONDS})); "
        f"while [ $(date +%s) -lt $end ]; do "
        f'say -v Diego -r 220 "{SPEAK_TEXT}"; '
        f"done ) & SAY_PID=$!; "
        # dialog blocks until OK
        f"osascript -e '{dialog_as}' >/dev/null 2>&1; "
        # OK pressed (or dialog closed) → silence everything now
        f"kill $SOUND_PID $SAY_PID 2>/dev/null; "
        f"pkill -x afplay 2>/dev/null; pkill -x say 2>/dev/null; "
        f"wait 2>/dev/null"
    )
    subprocess.Popen(
        ["bash", "-c", combined],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def notify_windows(title: str, message: str) -> None:
    # Sustained alarm: looping system sound + TTS + blocking MessageBox.
    # Closing the MessageBox kills the background job and silences everything.
    safe_msg = message.replace('"', "'").replace("`", "'")
    safe_title = title.replace('"', "'").replace("`", "'")
    safe_speak = SPEAK_TEXT.replace('"', "'").replace("`", "'")
    ps = f"""
$ErrorActionPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.Windows.Forms | Out-Null
$endTime = (Get-Date).AddSeconds({ALERT_DURATION_SECONDS})
$job = Start-Job -ScriptBlock {{
    param($end, $text)
    Add-Type -AssemblyName System.Speech | Out-Null
    $tts = New-Object System.Speech.Synthesis.SpeechSynthesizer
    $tts.Volume = 100
    $tts.Rate = 2
    while ((Get-Date) -lt $end) {{
        [System.Media.SystemSounds]::Exclamation.Play()
        $tts.Speak($text)
    }}
}} -ArgumentList $endTime, "{safe_speak}"
[System.Windows.Forms.MessageBox]::Show("{safe_msg}", "{safe_title}", 'OK', 'Warning') | Out-Null
Stop-Job $job 2>$null | Out-Null
Remove-Job $job -Force 2>$null | Out-Null
"""
    creationflags = 0
    if sys.platform == "win32":
        creationflags = subprocess.CREATE_NO_WINDOW  # type: ignore[attr-defined]
    subprocess.Popen(
        ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creationflags,
    )


def notify(title: str, message: str) -> None:
    if sys.platform == "darwin":
        notify_macos(title, message)
    elif sys.platform == "win32":
        notify_windows(title, message)
    else:
        log(f"notify: unsupported platform {sys.platform!r} — message: {message}")


def open_in_browser(url: str) -> None:
    webbrowser.open(url)


USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)

# Without these, headless chromium gets redirected to ML's /captcha/wall.
BROWSER_ARGS = [
    "--disable-blink-features=AutomationControlled",
    "--disable-features=IsolateOrigins,site-per-process",
]
STEALTH_INIT_SCRIPT = """
Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
Object.defineProperty(navigator, 'languages', {get: () => ['es-AR', 'es', 'en']});
Object.defineProperty(navigator, 'plugins', {get: () => [1,2,3,4,5]});
window.chrome = {runtime: {}};
"""
EXTRA_HEADERS = {
    "Accept-Language": "es-AR,es;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "Upgrade-Insecure-Requests": "1",
}


def check_stock(page) -> bool | None:
    """Return True if in stock, False if out of stock, None on error."""
    try:
        page.goto(URL, wait_until="domcontentloaded", timeout=PAGE_LOAD_TIMEOUT_MS)
    except PWTimeout:
        return None

    # Confirm the PDP rendered (not a captcha/interstitial).
    try:
        page.wait_for_selector(TITLE_SELECTOR, timeout=TITLE_WAIT_TIMEOUT_MS)
    except PWTimeout:
        return None

    # Buy button is present iff the winning listing has stock.
    try:
        page.wait_for_selector(BUY_BUTTON_SELECTOR, timeout=BUY_BUTTON_WAIT_TIMEOUT_MS)
        return True
    except PWTimeout:
        return False


def main() -> None:
    log(f"watcher starting — url={URL}")
    consecutive_errors = 0

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=BROWSER_ARGS)

        try:
            while True:
                # Fresh context per check — ML soft-blocks reused sessions
                # (redirects to homepage after first hit).
                context = browser.new_context(
                    user_agent=USER_AGENT,
                    locale="es-AR",
                    viewport={"width": 1366, "height": 768},
                    extra_http_headers=EXTRA_HEADERS,
                )
                context.add_init_script(STEALTH_INIT_SCRIPT)
                page = context.new_page()
                try:
                    in_stock = check_stock(page)
                except Exception as exc:
                    log(f"error: unexpected exception: {exc!r}")
                    in_stock = None
                finally:
                    context.close()

                if in_stock is None:
                    log("error: page load failed or product title not found")
                    consecutive_errors += 1
                else:
                    consecutive_errors = 0
                    if in_stock:
                        log("STOCK AVAILABLE → notifying")
                        notify(
                            "ML Stock Watcher",
                            "¡Hay stock! Album Panini Mundial FIFA 2026",
                        )
                        open_in_browser(URL)
                    else:
                        log("no stock")

                if consecutive_errors >= ERROR_BACKOFF_THRESHOLD:
                    sleep_for = ERROR_BACKOFF_SECONDS
                else:
                    sleep_for = CHECK_INTERVAL_SECONDS + random.uniform(
                        -CHECK_INTERVAL_JITTER_SECONDS, CHECK_INTERVAL_JITTER_SECONDS
                    )
                log(f"sleeping {sleep_for:.0f}s")
                time.sleep(sleep_for)
        except KeyboardInterrupt:
            log("watcher stopping (Ctrl+C)")
        finally:
            browser.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        log(f"fatal: {exc!r}")
        sys.exit(1)
