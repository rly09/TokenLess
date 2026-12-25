"""The connection of the browser extension: a process that the browser starts, and that answers
on standard input and output (docs/BROWSER_EXTENSION.md). There is no port and no network."""

HOST_NAME = "com.tokenless.browser_host"
PROTOCOL = 1
# It follows from `key` in apps/extension/static/manifest.json, and a test compares the two.
EXTENSION_ID = "bjmacecanalghpoahndbnnoginamined"
ORIGIN = f"chrome-extension://{EXTENSION_ID}/"
