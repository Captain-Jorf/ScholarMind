# Vendored third-party libraries

This directory contains vendored copies of third-party libraries required
by the ScholarMind UI. Vendoring is used to guarantee offline reproducibility
for local-first execution and packaged (PyInstaller / Docker) distributions.

## vis-network

- Version: 9.1.9
- Source: https://unpkg.com/vis-network@9.1.9/standalone/umd/vis-network.min.js
- Upstream repository: https://github.com/visjs/vis-network
- License: Apache 2.0 / MIT dual license
- License file: vis-network.LICENSE
- Used by: Graph tab (src/scholarmind/ui/templates/graph.html)

### Updating

To update to a newer version:

    $url = "https://unpkg.com/vis-network@<VERSION>/standalone/umd/vis-network.min.js"
    Invoke-WebRequest -Uri $url -OutFile .\src\scholarmind\ui\static\vendor\vis-network.min.js -UseBasicParsing

Then verify all Graph tab tests still pass:

    python -m pytest tests/ui/test_graph_tab.py -q
