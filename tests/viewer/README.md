# Viewer logic test

Checks that an exported viewer shows, at every tick, exactly the placements the run log says (counts, visibility, poses), using the real three.js and jsdom with the WebGL renderer stubbed. It does not test pixels.

```bash
cd tests/viewer && npm install
uv run python scripts/export_viewer.py runs/<run>.jsonl build/<puzzle> /tmp/v.html   # from repo root
uv run python -c "import json; from swarm.analysis import timeline; tl=timeline('runs/<run>.jsonl'); json.dump({str(t):[int(tl['correct'][t]),int(tl['wrong'][t])] for t in range(len(tl['correct']))}, open('/tmp/exp.json','w'))"
node harness.mjs /tmp/v.html /tmp/exp.json
```
