"""Section 2 · autoscaling policies.  YOU EDIT THIS FILE (policy_queue).

A policy is called every DECIDE_EVERY seconds with an observation and a dict it may use
as memory. It returns the number of workers it wants (the controller clamps to [MIN, MAX]).

    Obs fields:
      t            seconds since start
      waiting      tasks in the queue, not started
      running      tasks being served right now
      ready        workers that finished cold start and take work
      starting     workers still in cold start (they cost money, serve nothing)
      cpu          mean CPU utilisation of ready workers, 0..1
      cold_s       cold start of one worker, seconds (from your Section 1 result)
      capacity     tasks/s one ready worker can serve
"""
from __future__ import annotations

import math
from dataclasses import dataclass

MIN_WORKERS, MAX_WORKERS = 1, 16
DECIDE_EVERY = 5


@dataclass
class Obs:
    t: float
    waiting: int
    running: int
    ready: int
    starting: int
    cpu: float
    cold_s: float
    capacity: float


def policy_cpu(obs: Obs, mem: dict) -> int:
    """Baseline, shaped like the Kubernetes HPA: desired = ceil(current * metric / target),
    tolerance 10 %, scale-down only after the recommendation has stayed lower for 30 s."""
    target, tol, window = 0.60, 0.10, 30
    current = obs.ready + obs.starting
    ratio = obs.cpu / target
    desired = current if abs(ratio - 1) <= tol else math.ceil(current * ratio)
    hist = mem.setdefault("recs", [])
    hist.append((obs.t, desired))
    mem["recs"] = hist = [(t, d) for t, d in hist if obs.t - t <= window]
    if desired < current:
        desired = max(d for _, d in hist)
    return desired


def policy_queue(obs: Obs, mem: dict) -> int:
    """TODO (section 2, stage 6): scale on the work that is waiting, not on CPU.

    Things a good answer thinks about (no formula given on purpose):
      * how much work one worker clears per decision interval
      * workers that are still starting will help soon, but not now
      * a burst that lasts less than one cold start
      * scaling down too eagerly, then paying the cold start again
    """
    per_worker = obs.capacity                      # tasks/s one READY worker clears
    # arrival-rate estimate: what was served this second + how fast the queue grew since last decision
    prev_wait = mem.get("prev_wait", obs.waiting)
    rate_now = obs.running + max(0.0, (obs.waiting - prev_wait) / DECIDE_EVERY)
    mem["prev_wait"] = obs.waiting
    rate = mem["rate"] = 0.5 * rate_now + 0.5 * mem.get("rate", rate_now)   # smooth Poisson noise

    current = obs.ready + obs.starting             # starting workers are already paid for: count them once
    # backlog: clear it within ~one cold start (new workers only help after cold_s anyway)
    drain_s = max(DECIDE_EVERY, obs.cold_s)
    need = math.ceil((rate + obs.waiting / drain_s) / (per_worker * 0.85))   # rho = 0.85 target utilisation

    # burst shorter than a cold start: if workers already ready/starting clear the backlog in time, do not add
    spare = current * per_worker - rate
    if need > current and spare > 0 and obs.waiting / spare <= obs.cold_s:
        need = current

    # scale-down: only after demand stayed low for one cold start (re-adding costs cold_s worker-seconds each)
    hist = [(t, d) for t, d in mem.get("recs", []) if obs.t - t < max(obs.cold_s, 2 * DECIDE_EVERY)]
    hist.append((obs.t, need))
    mem["recs"] = hist
    if need < current:
        need = max(d for _, d in hist)
    return need


POLICIES = {"cpu": policy_cpu, "queue": policy_queue}
