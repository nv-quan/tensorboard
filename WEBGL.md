# TensorBoard with WebGL chart recovery

This fork is based on TensorBoard 2.20.0. It keeps the Time Series
WebGL renderer and worker pool. The scalar API, point sampling, smoothing and
training logs are unchanged.

## Install the Python package

Run the following commands in a virtual environment. This wheel provides the
usual `tensorboard` command and Python API. It requires `setuptools<82`
because TensorBoard 2.20 imports `pkg_resources`.

```sh
python -m pip install 'https://raw.githubusercontent.com/nv-quan/tensorboard/030c7646e5f5e9a63b733b455742b7e00f3408e9/tensorboard-2.20.0%2Bwebgl.1-py3-none-any.whl#sha256=ad37e7ee5bd0a99c677973a6c1ce4f731bb463e8394f70e3bfc099974ccba58e'
tensorboard --logdir /path/to/events
```

The wheel includes the compiled frontend and is pinned to a commit on the
[`wheels` branch](https://github.com/nv-quan/tensorboard/tree/wheels). The remaining steps are for development.

## Preview a source build

Build the assets using the [rebuild instructions](#rebuild) first.

From the checkout, run the following command to view a TensorBoard server already
available on localhost, including one reached through an SSH tunnel.

```sh
.venv/bin/python tools/run_dashboard.py --upstream-port 6014 --port 6114
```

Open [Time Series](http://127.0.0.1:6114/#timeseries). Keep the original server
and tunnel running. This preview serves the fork's assets on IPv4 loopback and
forwards `/data/` and `/experiment/` to the local port. It expects the existing
server at the root URL. Use a trusted local TensorBoard server. Browser settings
are separate for the new port. Omit `forceSVG=true` to use WebGL.

To read event files directly, supply a log directory instead. This mode runs
the standard TensorBoard 2.20.0 Python backend with the fork's frontend.

```sh
.venv/bin/python tools/run_dashboard.py --logdir /path/to/events --port 6114
```

Stop a foreground instance with Ctrl+C.

## Rebuild

Use Python 3.13, uv and Bazel 6.5.0 (the version in `.bazelversion`).
From the repository root, run the following commands.

```sh
uv venv --python 3.13 .venv
uv pip install --python .venv/bin/python tensorboard==2.20.0 'setuptools<81'
source .venv/bin/activate
bazel build --action_env=PATH --host_action_env=PATH --jobs=4 \
  //tensorboard:webfiles.zip \
  //tensorboard/webapp/widgets/line_chart_v2:line_chart_v2_tests \
  //tensorboard/webapp/widgets/line_chart_v2/lib:lib_tests
```

The launcher reads `bazel-bin/tensorboard/webfiles.zip` and falls back to
`.build/webfiles.zip` if a copy has been saved there.
Restart it after rebuilding. The last two build targets type-check the tests.
See [DEVELOPMENT.md](DEVELOPMENT.md) for the full Karma test runner.

To package the frontend and Python backend together, run the following from
the same environment.

```sh
uv pip install virtualenv
bazel build --action_env=PATH --host_action_env=PATH --jobs=4 \
  //tensorboard/pip_package:build_pip_package
mkdir -p .build
./bazel-bin/tensorboard/pip_package/build_pip_package "$PWD/.build"
```

## What changed

- Probe WebGL support once and release the probe contexts. A worker that has
  already received an offscreen canvas can identify it without creating another.
- On disposal, cancel pending draws, close the worker message port, detach the
  loss callback and explicitly release the canvas context when the browser
  supports it. This avoids waiting for garbage collection.
- Three.js 0.137.0 calls `animation.stop()` during teardown. Its WebGL renderer
  assigns the animation context only if `window` exists, so disposal throws in a
  dedicated worker. The patch in `patches/three+0.137.0.patch` makes the bundled
  ES module use `self`, which works in both environments. Recheck this patch
  when updating Three.js.
- Recover a visible chart on the next animation frame even if the data stream is
  idle. Hidden charts wait for an update. After a second visible loss on the
  same chart instance, that card alone uses SVG until it is recreated. This
  bounds retries if active charts exceed the browser's own limit.

## Manual regression check

Use a multi-page group containing metrics that are present in only some runs.
Choose a page with several line charts, then deselect and reselect the last run
that supplies those metrics. Repeat quickly, including a page change. After
each selection settles, check that each populated chart has its line, that the
tooltip follows it and that Chrome reports no WebGL context-limit warnings.
A chart with no matching selected runs is expected to have no line.
