"""Two dispatch policies, one HTTP receiver, twelve ordered webhook messages per episode."""
import http.client
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from threading import Thread
import argparse
import os
import uuid
from pathlib import Path
from flagsmith import Flagsmith, EventProcessorConfig

SCENARIOS = ['clean','brief local pause','long local pause','global pause','repeated local pauses','staggered pauses']
def retry_at(scenario, destination, tick):
    windows = {
        0: [], 1:[(0,0,3)], 2:[(0,0,9)], 3:[(d,0,8) for d in range(3)],
        4:[(0,0,4),(0,7,12)], 5:[(0,0,6),(1,4,9),(2,8,12)],
    }
    return next((end for d,start,end in windows[scenario] if d==destination and start<=tick<end),None)

class Receiver(BaseHTTPRequestHandler):
    def do_POST(self):
        ep, scenario, msg, tick = map(int,self.path.strip('/').split('/'))
        until=retry_at(scenario,msg%3,tick)
        code=429 if until is not None else 200
        if code==200:
            self.server.accepted.setdefault(ep,[]).append(msg)
        self.send_response(code)
        if until is not None: self.send_header('Retry-After',str(until-tick))
        self.send_header('Content-Length','0')
        self.end_headers()
    def log_message(self,*args): pass

def episode(policy, ep, receiver):
    pending=list(range(12))
    blocked=[0,0,0]
    trace=[]
    conn=http.client.HTTPConnection('127.0.0.1',receiver.server_port,timeout=5)
    for tick in range(60):
        candidates = pending[:1] if policy=='control' else pending
        msg=next((m for m in candidates if blocked[m%3]<=tick),None)
        if msg is None: continue
        conn.request('POST',f'/{ep}/{ep%6}/{msg}/{tick}')
        res=conn.getresponse()
        res.read()
        trace.append(dict(tick=tick,message=msg,destination=msg%3,status=res.status))
        if res.status==429: blocked[msg%3]=tick+int(res.getheader('Retry-After'))
        else: pending.remove(msg)
        if not pending: break
    conn.close()
    ack=receiver.accepted[ep]
    if len(ack)!=len(set(ack)) or pending: raise ValueError('Duplicate or incomplete episode')
    return dict(episode=ep,scenario=SCENARIOS[ep%6],arm=policy,success=sum(t['status']==200 and t['tick']<=15 for t in trace)>=10,last_tick=trace[-1]['tick'],trace=trace)


def main():
    parser = argparse.ArgumentParser(description="Run 192 isolated webhook queues under a running Flagsmith experiment.")
    parser.add_argument("--output", type=Path, default=Path(".artifacts/episodes.json"))
    parser.add_argument("--prefix", default=None, help="Fresh experiment identity namespace; defaults to a random UUID")
    args = parser.parse_args()
    key = os.environ.get("FLAGSMITH_ENVIRONMENT_KEY")
    if not key:
        parser.error("Set FLAGSMITH_ENVIRONMENT_KEY for the running experiment.")
    options = {"api_url": os.environ["FLAGSMITH_API_URL"]} if os.environ.get("FLAGSMITH_API_URL") else {}
    events = {"events_api_url": os.environ["FLAGSMITH_EVENTS_URL"]} if os.environ.get("FLAGSMITH_EVENTS_URL") else {}
    client = Flagsmith(environment_key=key, enable_events=True, event_processor_config=EventProcessorConfig(max_buffer_items=1, **events), **options)
    receiver = HTTPServer(("127.0.0.1", 0), Receiver)
    receiver.accepted = {}
    Thread(target=receiver.serve_forever, daemon=True).start()
    prefix = args.prefix or uuid.uuid4().hex
    rows = []
    try:
        for ep in range(192):
            identity = f"{prefix}-{ep:03d}"
            flag = client.get_experiment_flag("queue_policy", identifier=identity)
            if not (flag.enabled and flag.experiment and flag.experiment.in_experiment and flag.value in ("control", "ready")):
                raise RuntimeError("Start queue_policy with keyed ready/control variations and full experiment enrollment.")
            row = episode(flag.value, ep, receiver)
            if row["success"]:
                client.track_event("within_budget", identifier=identity)
            rows.append(row)
    finally:
        receiver.shutdown()
        receiver.server_close()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(".tmp")
    temporary.write_text(json.dumps(rows, indent=2))
    temporary.replace(args.output)
    for arm in ("control", "ready"):
        subset = [r for r in rows if r["arm"] == arm]
        print(f"{arm}: {sum(r['success'] for r in subset)} / {len(subset)} within budget")
    print(f"Saved receiver traces to {args.output}. Refresh native Flagsmith results, then reconcile totals.")

if __name__ == "__main__":
    main()
