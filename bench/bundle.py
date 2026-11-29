"""Bundle the verified static receipt for file:// and Pages; no environment key is shipped."""
import json
from pathlib import Path
from verify import verify

root=Path(__file__).resolve().parents[1]
rows=json.loads((root/'evidence/episodes.json').read_text())
native=json.loads((root/'evidence/flagsmith.json').read_text())
verify(rows,native)
(root/'demo/data.js').write_text('window.BENCH='+json.dumps({'rows':rows,'native':native},separators=(',',':'))+';\n')
