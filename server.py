#!/usr/bin/env python3
import argparse
import base64
import functools
import http.server
import os
import posixpath
import ssl
import sys
import html
from http import HTTPStatus
from pathlib import Path
from urllib.parse import unquote

# This server exposes a directory with HTTP range support (built-in to SimpleHTTPRequestHandler).
# We add optional Basic Auth and lock the root to --dir for safety.


def basic_auth_header(user: str, password: str) -> str:
    """Generates a Basic Auth header string."""
    token = f"{user}:{password}".encode("utf-8")
    return "Basic " + base64.b64encode(token).decode("ascii")


class AuthenticatedHandler(http.server.SimpleHTTPRequestHandler):
    """
    A SimpleHTTPRequestHandler with Basic Auth and directory-first sorting.
    """
    server_version = "FastSendServer/1.0"

    def __init__(self, *args, directory=None, user=None, password=None, **kwargs):
        self.shared_root = os.path.abspath(directory or os.getcwd())
        self.auth_user = user
        self.auth_pass = password
        super().__init__(*args, directory=self.shared_root, **kwargs)

    def log_message(self, format, *args):
        """Suppresses noisy logging to stderr."""
        sys.stderr.write("%s - - [%s] %s\n" % (self.client_address[0], self.log_date_time_string(), format%args))

    def do_AUTHHEAD(self):
        """Sends a 401 Unauthorized response and the WWW-Authenticate header."""
        self.send_response(HTTPStatus.UNAUTHORIZED)
        self.send_header("WWW-Authenticate", 'Basic realm="FastSend"')
        self.send_header("Content-type", "text/html")
        self.end_headers()

    def _check_auth(self):
        """Checks the Authorization header for valid credentials."""
        if self.auth_user is None and self.auth_pass is None:
            return True # No authentication required
        auth = self.headers.get("Authorization")
        if not auth or not auth.startswith("Basic "):
            return False
        try:
            raw = base64.b64decode(auth.split(" ", 1)[1]).decode("utf-8")
            user, pw = raw.split(":", 1)
            return user == self.auth_user and pw == self.auth_pass
        except Exception:
            return False

    def translate_path(self, path):
        """
        Translates a path to the local filesystem, preventing directory traversal.
        """
        path = path.split("?",1)[0].split("#",1)[0]
        path = posixpath.normpath(unquote(path))
        parts = [p for p in path.split("/") if p and p not in (".", "..")]
        resolved = self.shared_root
        for part in parts:
            resolved = os.path.join(resolved, part)
        resolved = os.path.abspath(resolved)
        # Ensure the resolved path is still within the shared root directory
        if not resolved.startswith(self.shared_root):
            return self.shared_root
        return resolved

    def list_directory(self, path):
        """
        Generates a directory listing, sorting directories before files.
        """
        try:
            with os.scandir(path) as it:
                entries = list(it)
        except OSError:
            self.send_error(HTTPStatus.NOT_FOUND, "No permission to list directory")
            return None

        directories = []
        files = []
        for entry in entries:
            if entry.is_dir():
                directories.append(entry.name)
            else:
                files.append(entry.name)

        # Sort each list alphabetically (case-insensitive)
        directories.sort(key=str.lower)
        files.sort(key=str.lower)

        # Combine the lists with directories first
        sorted_list = directories + files
        
        displaypath = html.escape(unquote(self.path))
        enc = sys.getfilesystemencoding()
        
        # Build the HTML response
        body = f"""
<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01//EN" "http://www.w3.org/TR/html4/strict.dtd">
<html>
<head>
<meta http-equiv="Content-Type" content="text/html; charset={enc}">
<title>Directory listing for {displaypath}</title>
</head><body>
<h1>Directory listing for {displaypath}</h1><hr><ul>
<li><a href="..">.. (Parent Directory)</a></li>
"""
        for name in sorted_list:
            fullname = os.path.join(path, name)
            displayname = name
            if os.path.isdir(fullname):
                displayname += "/"
            body += f'<li><a href="{name}">{html.escape(displayname)}</a></li>'
        
        body += "</ul><hr></body></html>"
        encoded = body.encode(enc, 'surrogateescape')
        
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-type", f"text/html; charset={enc}")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)
        return None

    def do_HEAD(self):
        """Handles HEAD requests after checking authentication."""
        if not self._check_auth():
            self.do_AUTHHEAD()
            return
        super().do_HEAD()

    def do_GET(self):
        """Handles GET requests after checking authentication."""
        if not self._check_auth():
            self.do_AUTHHEAD()
            return
        super().do_GET()


def main():
    """Parses arguments and starts the HTTP server."""
    ap = argparse.ArgumentParser(description="FastSend: A simple file server with Range, Auth, and optional TLS support.")
    ap.add_argument("--dir", required=True, help="Directory to serve (read-only).")
    ap.add_argument("--host", default="0.0.0.0", help="Bind address (default: 0.0.0.0).")
    ap.add_argument("--port", type=int, default=8090, help="Port to listen on (default: 8090).")
    ap.add_argument("--user", help="Basic auth username.")
    ap.add_argument("--pass", dest="password", help="Basic auth password.")
    ap.add_argument("--cert", help="Path to TLS certificate file (PEM).")
    ap.add_argument("--key", help="Path to TLS private key file (PEM).")

    args = ap.parse_args()
    directory = os.path.abspath(args.dir)
    if not os.path.isdir(directory):
        print(f"[!] Error: Not a directory: {directory}", file=sys.stderr)
        sys.exit(2)

    handler_class = functools.partial(AuthenticatedHandler, directory=directory, user=args.user, password=args.password)
    httpd = http.server.ThreadingHTTPServer((args.host, args.port), handler_class)

    scheme = "http"
    if args.cert and args.key:
        try:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.options |= ssl.OP_NO_TLSv1 | ssl.OP_NO_TLSv1_1 # Harden TLS
            context.load_cert_chain(certfile=args.cert, keyfile=args.key)
            httpd.socket = context.wrap_socket(httpd.socket, server_side=True)
            scheme = "https"
        except FileNotFoundError:
            print("[!] Error: Certificate or key file not found.", file=sys.stderr)
            sys.exit(1)
        except ssl.SSLError as e:
            print(f"[!] Error loading TLS certificate: {e}", file=sys.stderr)
            sys.exit(1)

    host_display = args.host if args.host != "0.0.0.0" else "your local IP"
    addr = f"{scheme}://{host_display}:{args.port}"
    print(f"[+] FastSend server starting...")
    print(f"[+] Serving directory: {directory}")
    print(f"[+] Listening on {addr}")
    if args.user and args.password:
        print(f"[+] Basic Auth enabled for user: '{args.user}'")
    if scheme == "https":
        print("[+] TLS encryption is ON")
        
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[+] Shutting down server...")
    except OSError as e:
        print(f"[!] Error: Could not bind to {args.host}:{args.port}. Is the port already in use? ({e})", file=sys.stderr)


if __name__ == "__main__":
    main()