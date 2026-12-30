# Copyright 2026 The TensorBoard fork contributors.
# Licensed under the Apache License, Version 2.0. See LICENSE.
"""Run the fork with a log directory or an existing local TensorBoard server."""

import argparse
from pathlib import Path
import sys

from tensorboard import program
from tensorboard.plugins import base_plugin
from tensorboard.plugins.core import core_plugin
from werkzeug.exceptions import NotFound
from werkzeug.middleware.http_proxy import ProxyMiddleware
from werkzeug.serving import run_simple


ROOT = Path(__file__).resolve().parents[1]


def webfiles():
    for path in (
        ROOT / "bazel-bin/tensorboard/webfiles.zip",
        ROOT / ".build/webfiles.zip",
    ):
        if path.is_file():
            return path.open("rb")
    sys.exit("Build the UI first with bazel build //tensorboard:webfiles.zip")


def serve_existing(upstream_port, port):
    """Serve local fork assets and reuse the existing server's data routes."""
    context = base_plugin.TBContext(assets_zip_provider=webfiles)
    resources = core_plugin.CorePlugin(context).get_resource_apps()

    def serve_asset(environ, start_response):
        handler = resources.get(environ["PATH_INFO"], NotFound())
        return handler(environ, start_response)

    app = ProxyMiddleware(
        serve_asset,
        {
            prefix: {"target": f"http://127.0.0.1:{upstream_port}"}
            for prefix in ("/data", "/experiment")
        },
        timeout=60,
    )
    run_simple("127.0.0.1", port, app, threaded=True)


def main():
    if "--upstream-port" in sys.argv or any(
        a.startswith("--upstream-port=") for a in sys.argv
    ):
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--upstream-port", required=True, type=int)
        parser.add_argument("--port", default=6114, type=int)
        args = parser.parse_args()
        if not (0 < args.upstream_port <= 65535 and 0 < args.port <= 65535):
            parser.error("Port numbers must be in the range 1–65535")
        if args.port == args.upstream_port:
            parser.error("Choose a different port from the existing server")
        serve_existing(args.upstream_port, args.port)
    else:
        from absl import app
        from tensorboard import main_lib

        main_lib.global_init()
        tb = program.TensorBoard(assets_zip_provider=webfiles)
        try:
            app.run(tb.main, flags_parser=tb.configure)
        except base_plugin.FlagsError as e:
            sys.exit(str(e))


if __name__ == "__main__":
    main()
