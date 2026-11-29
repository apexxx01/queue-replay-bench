# Queue Replay Bench

[Open the replay](https://apexxx01.github.io/queue-replay-bench/) · [Native Flagsmith result](evidence/flagsmith.json) · [HTTP receipts](evidence/episodes.json) · [Build checks](https://github.com/apexxx01/queue-replay-bench/actions/workflows/check.yml)

Receiver A asks for nine ticks of breathing room. By tick eight, global FIFO has delivered zero messages. A scheduler that skips temporarily unavailable destinations has delivered eight to B and C. Scrub the replay to see both recorded runs, then open the receipts to inspect the HTTP responses.

### What did we test?

Can a webhook dispatcher honor each destination’s retry window and deliver more messages before a deadline? Global FIFO preserves the order of the entire queue. Ready-first picks the oldest message whose own destination can accept it. Both get one attempt per logical tick.

Flagsmith assigned **one independent queue episode** to an arm, using the multivariate flag `queue_policy`. The Python SDK recorded the exposure when the dispatcher selected its scheduler. At the end of each episode, the application recorded `within_budget` under the same identity if at least ten of twelve distinct messages had received HTTP 200 through tick 15. The native occurrence metric counts episodes meeting that target.

| Frozen trial | Global FIFO | Ready-first |
|---|---:|---:|
| Episodes meeting deadline | 33 / 109 | 70 / 83 |
| Success rate | 30.3% | 84.3% |
| Episodes delivering out of global order | 0 / 109 | 54 / 83 |

The receiver accepted all **2,304** messages exactly once in this run. Both policies preserved each destination’s own message order. Flagsmith estimated **178.6% relative lift**, with a 95% credible interval from **+94.7% to +262.4%**. Its native sample-ratio check returned null for this configuration. The app reports actual allocation counts and a separate equal-weight scenario check. Ready-first improved three scenarios and tied three. Weighting all six equally gives 33.3% versus 83.3%, so the advantage persists after removing differences in the arms’ scenario mix. [Frozen protocol](evidence/protocol.md)

We completed the experiment in the isolated Flagsmith environment and rolled out the keyed ready-first variant. Twenty new SDK identities subsequently received that value. For a service that requires global order, the replay recommends FIFO. The ordering switch on the public site explores that decision locally. [Rollout verification](evidence/rollout.json)

### Try it

Open the [hosted replay](https://apexxx01.github.io/queue-replay-bench/), or open `index.html` from a downloaded checkout for offline use. No account or key is required to inspect the archived run. Try **Long local pause**, **Global pause**, and **Clean**. Click **Play replay**, scrub the tick slider, and open **Inspect HTTP receipts**. Press Escape to pause. The receipts table provides a text equivalent of the chart.

```sh
git clone https://github.com/apexxx01/queue-replay-bench.git
cd queue-replay-bench
python3 bench/verify.py
```

The verifier reconstructs every primary outcome from individual HTTP acknowledgements, checks completion and ordering, then compares its counts with the exported native metric. To serve the offline site locally, run `python3 -m http.server 8100 --bind 127.0.0.1` and open http://127.0.0.1:8100.

### Run a fresh Flagsmith experiment

With Docker Desktop or Docker Engine and Compose v2 running, execute:

```sh
./run-benchmark
```

The command starts a loopback-only Flagsmith instance and PostgreSQL, provisions a new isolated project and environment, starts a 50/50 experiment, makes real HTTP attempts against a local receiver, and compares the warehouse result to the new traces. It writes the output under `.artifacts/` and leaves the instance available on port 18179. Use `docker compose stop` when finished. Each invocation gets a fresh experiment and identities. Assignment counts and resulting estimates can vary.

For an existing test environment, create a running `queue_policy` experiment with string default `control`, keyed variation `ready`, 100% enrollment and 50% treatment allocation. Connect a warehouse and attach an occurrence metric on `within_budget`. Install `requirements.txt` into a Python virtual environment. Set `FLAGSMITH_ENVIRONMENT_KEY` in the shell. For self-hosting also set `FLAGSMITH_API_URL` ending in `/api/v1/` and `FLAGSMITH_EVENTS_URL` ending in `/api/` for the built-in database. Run `python bench/replay.py`. Refresh results in Flagsmith after ingestion.

### How to interpret the evidence

Six scripted receiver conditions are equally represented across the full trial. Runs in a given arm and scenario repeat the same deterministic behavior. The interval describes Flagsmith’s model on these exposures. It does not establish the prevalence of outages in production. Logical ticks describe scheduling opportunities. Local HTTP wall-clock latency is outside the experiment.

The two rows in the replay are separate assigned episodes with the same fault profile. The independent unit in the experiment is the whole queue, because messages in a queue affect one another. A real adoption decision needs representative delivery traces and an explicit order contract.

```text
Flagsmith environment → SDK experiment assignment → queue scheduler
                                                      ↓
Native Bayesian result ← same-identity event ← HTTP receiver ledger
          ↓
Local rollout → twenty new SDK evaluations
```

Sponsor version 2.295.2, Python SDK 6.3.0. The public app reads the frozen JSON without credentials. [SDK instrumentation](https://docs.flagsmith.com/experimentation/run-an-experiment) · [Native analysis](https://docs.flagsmith.com/experimentation/analyse-an-experiment) · [HTTP 429](https://www.rfc-editor.org/rfc/rfc6585#section-4)
