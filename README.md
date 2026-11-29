# Queue Replay Bench

**One webhook receiver throttles. Should everyone else wait?**

[Open the interactive replay](https://apexxx01.github.io/queue-replay-bench/) · [Watch the walkthrough](https://github.com/apexxx01/queue-replay-bench/releases/tag/toggle-wars-demo) · [Read the frozen protocol](evidence/protocol.md)

[![Replay and fresh experiment checks](https://github.com/apexxx01/queue-replay-bench/actions/workflows/check.yml/badge.svg)](https://github.com/apexxx01/queue-replay-bench/actions/workflows/check.yml)

[![Replay at tick eight. FIFO has accepted zero of twelve, while ready-first has accepted eight of twelve.](docs/screenshots/replay.png)](https://apexxx01.github.io/queue-replay-bench/)

## See the decision in 30 seconds

1. Open **Long local pause**. Receiver A returns HTTP 429. B and C are available. At tick 8, FIFO has delivered **0 of 12** and ready-first has delivered **8 of 12**.
2. Scrub to tick 15 and open **Inspect HTTP receipts**. FIFO reached **7 of 12**, ready-first reached **12 of 12**, and the frozen target was **10 of 12**.
3. Go to **Results** and change the ordering requirement to **Across all destinations**. The recommendation switches to FIFO. Ready-first changed global order in **54 of 83** treatment runs while preserving order within each destination.

## What the experiment found

| Measured outcome | Global FIFO | Ready-first |
|---|---:|---:|
| Met the deadline in the native Flagsmith result | 33 / 109 | 70 / 83 |
| Pooled success rate | 30.3% | 84.3% |
| Success rate with equal weight per scenario | 33.3% | 83.3% |
| Delivered out of global order | 0 / 109 | 54 / 83 |

All **2,304** messages were acknowledged once in the trial. Ready-first improved three scenarios and tied three. In a global pause, both policies missed the target. Flagsmith estimated **178.6% relative lift**, with a 95% credible interval of **+94.7% to +262.4%**. The native sample-ratio check returned null for this configuration. The interval describes the pooled result over six repeatable, scripted workloads.

<details>
<summary>View the results and mobile screenshots</summary>

![Experiment results, ordering control and scenario breakdown](docs/screenshots/results.png)

<img src="docs/screenshots/mobile.png" width="340" alt="Replay screen on a 390-pixel mobile viewport">

</details>

## How Flagsmith drives the workflow

```mermaid
flowchart LR
    Q["Independent queue episode"] --> F["Flagsmith queue_policy assignment"]
    F --> X["SDK exposure"]
    F --> S{"Scheduler"}
    S --> A["Global FIFO"]
    S --> B["Ready-first"]
    A --> H["Local HTTP receiver"]
    B --> H
    H --> L["HTTP acknowledgement ledger"]
    L --> E["within_budget event if 10 of 12 arrive through tick 15"]
    X --> W["Warehouse joins by episode identity"]
    E --> W
    W --> N["Native Flagsmith experiment result"]
    N --> R["Local rollout and 20 fresh SDK evaluations"]
    L --> D["Public replay explorer"]
    N --> D
    R --> D
```

Global FIFO waits when the first message's destination is blocked. Ready-first takes the oldest message whose destination can receive it. Both policies get one HTTP attempt per logical tick. Flagsmith assigns the entire queue, so the related messages share one experimental unit.

| Inspect | What it proves |
|---|---|
| [Frozen protocol](evidence/protocol.md) | Workloads, deadline, conditions for rollout |
| [HTTP receipts](evidence/episodes.json) | Per-episode delivery attempts, status and order |
| [Native Flagsmith result](evidence/flagsmith.json) | Arm counts, relative lift and credible interval |
| [Rollout receipt](evidence/rollout.json) | Local experiment completion and 20 fresh identities assigned to ready-first |
| [Verifier](bench/verify.py) | Recounts outcomes, checks ordering and compares against Flagsmith |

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

Sponsor version 2.295.2, Python SDK 6.3.0. The public app reads the frozen JSON without credentials. [SDK instrumentation](https://docs.flagsmith.com/experimentation/run-an-experiment) · [Native analysis](https://docs.flagsmith.com/experimentation/analyse-an-experiment) · [HTTP 429](https://www.rfc-editor.org/rfc/rfc6585#section-4)
