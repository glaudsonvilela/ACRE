"""ST040 R0: independent scientific scheduling kernel, NOT the R4 cognitive lab.

The adapter owns cognition and scientific validation. This module knows nothing
about biology, physical location, markets, or the content of a research question.
All external effects must be declared and bounded by the adapter before dispatch.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import random
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

SCHEMA = 'acre.athena.runtime.v1'
DIMENSIONS = ('work', 'simulations', 'api_calls', 'tokens')
ACTIONS = frozenset({'investigate', 'hypothesize', 'decompose', 'create', 'calculate',
                     'simulate', 'critique', 'replicate', 'revise', 'teach', 'acquire',
                     'consult', 'predict', 'read', 'synthesize', 'transfer'})


class IntegrationError(RuntimeError):
    """The adapter violated the contract. Stop rather than inventing a result."""


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'),
                      allow_nan=False).encode('utf-8')


def digest(value: object) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def atomic_json(path: Path, value: object) -> None:
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_bytes(canonical(value) + b'\n')
    tmp.replace(path)


def check_text(value: str, name: str, limit: int = 200) -> None:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise IntegrationError(f'invalid {name}')


@dataclass(frozen=True)
class Cost:
    work: int = 0
    simulations: int = 0
    api_calls: int = 0
    tokens: int = 0

    def __post_init__(self):
        for name in DIMENSIONS:
            v = getattr(self, name)
            if type(v) is not int or v < 0:
                raise ValueError(f'{name} must be a nonnegative integer')

    def __add__(self, other: Cost) -> Cost:
        return Cost(*(getattr(self, n) + getattr(other, n) for n in DIMENSIONS))

    def __sub__(self, other: Cost) -> Cost:
        return Cost(*(getattr(self, n) - getattr(other, n) for n in DIMENSIONS))

    def covers(self, other: Cost) -> bool:
        return all(getattr(self, n) >= getattr(other, n) for n in DIMENSIONS)

    def json(self):
        return dataclasses.asdict(self)


@dataclass
class Ledger:
    limit: Cost
    spent: Cost = field(default_factory=Cost)
    reservations: dict[str, Cost] = field(default_factory=dict)

    @property
    def reserved(self) -> Cost:
        return sum(self.reservations.values(), Cost())

    @property
    def available(self) -> Cost:
        return self.limit - (self.spent + self.reserved)

    def reserve(self, job: str, ceiling: Cost) -> bool:
        if job in self.reservations:
            raise IntegrationError('duplicate reservation')
        if not self.available.covers(ceiling):
            return False
        self.reservations[job] = ceiling
        self.audit()
        return True

    def settle(self, job: str, actual: Cost) -> Cost:
        if job not in self.reservations:
            raise IntegrationError('unknown or already settled reservation')
        ceiling = self.reservations[job]
        if not ceiling.covers(actual):
            raise IntegrationError('reported resource use exceeds reservation')
        del self.reservations[job]
        self.spent += actual
        self.audit()
        return ceiling - actual

    def charge_ceiling(self, job: str) -> Cost:
        ceiling = self.reservations[job]
        self.settle(job, ceiling)
        return ceiling

    def audit(self) -> None:
        if not self.limit.covers(self.spent + self.reserved):
            raise IntegrationError('resource conservation violated')

    def json(self):
        return {k: v.json() for k, v in [('limit', self.limit), ('spent', self.spent),
                                        ('reserved', self.reserved), ('available', self.available)]}


class Journal:
    """Local runtime audit journal, not a replacement for ACRE-Chain/PoW."""
    def __init__(self, path: Path, buffered=False):
        self.buffered=buffered;self.flushes=0
        self.path = path
        self.handle = path.open('x', encoding='utf-8')
        self.seq = 0
        self.tail = '0' * 64

    def append(self, tick: int, event: str, /, **payload) -> str:
        record = {'seq': self.seq + 1, 'tick': tick, 'event': event,
                  'previous': self.tail, 'payload': payload}
        h = digest(record)
        self.handle.write(canonical({**record, 'hash': h}).decode() + '\n')
        if not self.buffered or (self.seq+1)%256==0:self.flush()
        self.seq += 1
        self.tail = h
        return h

    def flush(self):
        if not self.handle.closed:self.handle.flush();self.flushes+=1
    def close(self):
        self.flush();self.handle.close()

    @staticmethod
    def audit(path: Path, expected_tail: str | None = None) -> dict:
        prev, n = '0' * 64, 0
        with path.open(encoding='utf-8') as f:
            for line in f:
                row = json.loads(line)
                h = row.pop('hash')
                if row['seq'] != n + 1 or row['previous'] != prev or digest(row) != h:
                    raise IntegrationError(f'journal integrity failure at record {n+1}')
                prev, n = h, n + 1
        if expected_tail is not None and prev != expected_tail:
            raise IntegrationError('journal tail does not match checkpoint')
        return {'entries': n, 'tail': prev, 'verified': True}


@dataclass(frozen=True)
class AgentView:
    id: int
    parent: int | None
    generation: int
    born: int
    project: str | None
    last_offered: int
    completed: int
    pending: str | None


@dataclass
class Agent:
    id: int
    parent: int | None = None
    generation: int = 0
    born: int = 0
    project: str | None = None
    last_offered: int = -1
    completed: int = 0
    pending: str | None = None
    last_result: dict | None = None

    def view(self) -> AgentView:
        return AgentView(self.id, self.parent, self.generation, self.born, self.project,
                         self.last_offered, self.completed, self.pending)


@dataclass(frozen=True)
class Context:
    tick: int
    available: Cost
    mode: str


@dataclass(frozen=True)
class Plan:
    action: str
    project: str
    ceiling: Cost

    def validate(self):
        if self.action not in ACTIONS:
            raise IntegrationError('unsupported scientific action')
        check_text(self.project, 'project id', 120)
        if not isinstance(self.ceiling, Cost) or self.ceiling.work < 1:
            raise IntegrationError('dispatch requires a positive work reservation')
        if self.ceiling.tokens and not self.ceiling.api_calls:
            raise IntegrationError('token reservation without API-call reservation')
        if self.action != 'consult' and (self.ceiling.api_calls or self.ceiling.tokens):
            raise IntegrationError('external LLM budget is restricted to voluntary consult actions')


@dataclass(frozen=True)
class Outcome:
    status: str
    actual: Cost
    summary: str
    evidence: tuple[str, ...] = ()

    def validate(self):
        if self.status not in {'completed', 'failed', 'inconclusive'}:
            raise IntegrationError('unsupported outcome status')
        if not isinstance(self.actual, Cost) or self.actual.work < 1:
            raise IntegrationError('outcome must account for dispatch work')
        check_text(self.summary, 'sanitized result summary', 500)
        if not isinstance(self.evidence, tuple) or len(self.evidence) > 16:
            raise IntegrationError('invalid evidence reference collection')
        for ref in self.evidence:
            check_text(ref, 'evidence reference', 200)
        if self.actual.tokens and not self.actual.api_calls:
            raise IntegrationError('reported tokens without an API call')


@dataclass(frozen=True)
class Lifecycle:
    action: str  # retire or birth, chosen by the scientific selection adapter
    agent: int   # retiring scientist or parent scientist
    evidence: str


class Adapter(Protocol):
    """A tested port of R4 must implement this interface; no such port is bundled."""
    name: str
    mode: str

    def decide(self, agent: AgentView, context: Context) -> Plan | None: ...
    def submit(self, job: str, agent: AgentView, plan: Plan, tick: int) -> Outcome | None: ...
    def poll(self, job: str, tick: int) -> Outcome | None: ...
    def cancel(self, job: str, tick: int) -> None: ...
    def lifecycle(self, tick: int, agents: tuple[AgentView, ...]) -> tuple[Lifecycle, ...]: ...
    def on_birth(self, parent: AgentView, child: AgentView, evidence: str) -> None: ...
    def on_retire(self, agent: AgentView, evidence: str) -> None: ...


@dataclass(frozen=True)
class Pending:
    id: str
    agent: int
    plan: Plan
    start: int
    deadline: int


@dataclass(frozen=True)
class Config:
    population: int = 40
    max_population: int = 80
    ticks: int = 80
    slots: int = 40
    max_wait: int = 8
    checkpoint: int = 10
    seed: int = 42
    max_lifecycle: int = 8
    limit: Cost = field(default_factory=lambda: Cost(10_000, 1_000, 0, 0))

    def validate(self):
        for k in ('population', 'max_population', 'ticks', 'slots', 'max_wait',
                  'checkpoint', 'max_lifecycle'):
            if type(getattr(self, k)) is not int or getattr(self, k) < 1:
                raise ValueError(f'invalid {k}')
        if self.population > self.max_population:
            raise ValueError('initial population exceeds cap')
        if not isinstance(self.limit, Cost):
            raise ValueError('invalid resource cap')


class Runtime:
    """Single-owner scheduler. Adapters own asynchronous workers, never the journal.

    This release intentionally accepts fixture adapters only. The integration gate
    must be reviewed after the actual R4 port, API budgets and Cinematic schema
    are verified. A fixture cannot be presented as a scientific campaign.
    """
    def __init__(self, config: Config, adapter: Adapter, output: Path):
        config.validate()
        if adapter.mode != 'fixture':
            raise IntegrationError('R4 integration gate closed: only explicit fixture mode is supported in R0')
        check_text(adapter.name, 'adapter name')
        self.cfg, self.adapter = config, adapter
        self.output = Path(output)
        self.output.mkdir(parents=True, exist_ok=False)
        self.journal = Journal(self.output / 'runtime_events.jsonl')
        self.ledger = Ledger(config.limit)
        self.rng = random.Random(config.seed)
        self.agents = {i: Agent(i) for i in range(1, config.population + 1)}
        self.next_id = config.population + 1
        self.pending: dict[str, Pending] = {}
        self.tick = 0
        self.status = 'initialized'
        self.error_type: str | None = None
        self.stats = dict(decisions=0, idle=0, rejected_budget=0, dispatched=0,
                          completed=0, failed=0, inconclusive=0, unknown_cost=0,
                          timeouts=0, births=0, retirements=0, contract_violations=0)
        self.action_counts: dict[str, int] = {}
        self.offers = {i: 0 for i in self.agents}
        self.current_frame = {}
        self.start = time.monotonic()
        atomic_json(self.output / 'manifest.json', {'schema': SCHEMA,
                    'stage': 'R0_CORE_FIXTURE_ONLY', 'mode': adapter.mode,
                    'adapter': adapter.name, 'config': dataclasses.asdict(config),
                    'r4_port': False, 'cinematic_verified': False,
                    'real_api': False, 'real_neat': False, 'scientific_campaign': False})
        self.log('runtime_initialized', population=len(self.agents), limits=config.limit.json())
        self.publish()

    def log(self, event, **payload):
        return self.journal.append(self.tick, event, **payload)

    def publish(self):
        self.current_frame = self.frame()

    def frame(self) -> dict:
        ants = []
        for a in sorted(self.agents.values(), key=lambda a: a.id):
            current = a.last_result if a.last_result and a.last_result['tick'] == self.tick else None
            ants.append({'id': a.id, 'parent': a.parent, 'generation': a.generation,
                         'born': a.born, 'project': a.project, 'pending': a.pending,
                         'activity': current['action'] if current else None,
                         'activity_tick': current['tick'] if current else None,
                         'status': 'waiting' if a.pending else ('acted' if current else 'available'),
                         'last_result': a.last_result, 'completed_dispatches': a.completed})
        return {'schema': SCHEMA, 'mode': 'fixture', 'scientific_campaign': False,
                'stage': 'ST040_R0', 'status': self.status, 'tick': self.tick,
                'population': len(ants), 'ants': ants, 'budget': self.ledger.json(),
                'stats': dict(self.stats), 'actions': dict(self.action_counts),
                'pending_jobs': len(self.pending), 'audit_tail': self.journal.tail,
                'cinematic_contract_verified': False}

    def checkpoint(self):
        self.publish()
        atomic_json(self.output / 'last_frame.json', self.current_frame)
        atomic_json(self.output / 'progress.json', {'tick': self.tick, 'status': self.status,
                    'budget': self.ledger.json(), 'pending_jobs': sorted(self.pending),
                    'entries': self.journal.seq, 'tail': self.journal.tail,
                    'resume_supported': False})

    def finish(self, p: Pending, outcome: Outcome):
        if not isinstance(outcome, Outcome):
            raise IntegrationError('adapter returned an invalid outcome object')
        outcome.validate()
        if not p.plan.ceiling.covers(outcome.actual):
            # The internal reserved cap is NOT represented as actual provider usage.
            self.log('reported_overrun', job=p.id, reported=outcome.actual.json(),
                     reserved=p.plan.ceiling.json())
            raise IntegrationError('adapter exceeded declared budget')
        refund = self.ledger.settle(p.id, outcome.actual)
        del self.pending[p.id]
        a = self.agents[p.agent]
        a.pending = None
        a.completed += 1
        a.last_result = {'action': p.plan.action, 'project': p.plan.project,
                         'tick': self.tick, 'status': outcome.status, 'summary': outcome.summary,
                         'evidence': list(outcome.evidence), 'fixture': True}
        self.stats[outcome.status] += 1
        self.action_counts[p.plan.action] = self.action_counts.get(p.plan.action, 0) + 1
        self.log('dispatch_result', job=p.id, agent=a.id, result=a.last_result,
                 actual=outcome.actual.json(), released=refund.json())

    def abandon(self, p: Pending, reason: str):
        # Cancellation is a request. It does not prove provider cancellation or a refund.
        cancel_ok = True
        try:
            self.adapter.cancel(p.id, self.tick)
        except Exception:
            cancel_ok = False
        charged = self.ledger.charge_ceiling(p.id)
        del self.pending[p.id]
        if p.agent in self.agents:
            self.agents[p.agent].pending = None
        self.stats['unknown_cost'] += 1
        if reason == 'timeout':
            self.stats['timeouts'] += 1
        self.log('dispatch_unconfirmed', job=p.id, agent=p.agent, reason=reason,
                 charged_ceiling=charged.json(), actual_known=False, cancel_requested=cancel_ok)

    def poll(self):
        for p in tuple(self.pending.values()):
            if self.tick >= p.deadline:
                self.abandon(p, 'timeout')
                continue
            outcome = self.adapter.poll(p.id, self.tick)
            if outcome is not None:
                self.finish(p, outcome)

    def offer(self, a: Agent):
        # Fixed abstract scheduler/decision charge. It is not a CPU-time measurement.
        decision_id = f'decision:{self.tick}:{a.id}'
        if not self.ledger.reserve(decision_id, Cost(work=1)):
            return False
        self.ledger.settle(decision_id, Cost(work=1))
        self.stats['decisions'] += 1
        a.last_offered = self.tick
        self.offers[a.id] += 1
        self.log('decision_offered', agent=a.id, cost=Cost(work=1).json())
        plan = self.adapter.decide(a.view(), Context(self.tick, self.ledger.available, self.adapter.mode))
        if plan is None:
            self.stats['idle'] += 1
            self.log('decision_idle', agent=a.id)
            return True
        if not isinstance(plan, Plan):
            raise IntegrationError('adapter returned an invalid plan object')
        plan.validate()
        job_id = f'job:{self.tick}:{a.id}'
        if not self.ledger.reserve(job_id, plan.ceiling):
            self.stats['rejected_budget'] += 1
            self.log('dispatch_denied_budget', agent=a.id, action=plan.action,
                     ceiling=plan.ceiling.json())
            return True
        p = Pending(job_id, a.id, plan, self.tick, self.tick + self.cfg.max_wait)
        self.pending[job_id] = p
        a.pending, a.project = job_id, plan.project
        self.stats['dispatched'] += 1
        self.log('dispatch_started', agent=a.id, job=job_id, action=plan.action,
                 project=plan.project, reserved=plan.ceiling.json())
        outcome = self.adapter.submit(job_id, a.view(), plan, self.tick)
        if outcome is not None:
            self.finish(p, outcome)
        return True

    def lifecycle(self):
        events = self.adapter.lifecycle(self.tick, tuple(a.view() for a in self.agents.values()))
        if not isinstance(events, tuple) or len(events) > self.cfg.max_lifecycle:
            raise IntegrationError('invalid or excessive lifecycle proposals')
        for event in events:
            if not isinstance(event, Lifecycle) or event.action not in {'birth', 'retire'}:
                raise IntegrationError('invalid lifecycle proposal')
            check_text(event.evidence, 'lifecycle evidence reference')
            if event.agent not in self.agents:
                raise IntegrationError('lifecycle references nonexistent scientist')
            a = self.agents[event.agent]
            if event.action == 'retire':
                if a.pending:
                    self.abandon(self.pending[a.pending], 'retired')
                self.adapter.on_retire(a.view(), event.evidence)
                del self.agents[a.id]
                self.stats['retirements'] += 1
                self.log('retired', agent=a.id, evidence=event.evidence)
            elif len(self.agents) < self.cfg.max_population:
                child = Agent(self.next_id, a.id, a.generation + 1, self.tick)
                # Newly born scientists receive a fresh runtime identity, not a copied brain.
                self.adapter.on_birth(a.view(), child.view(), event.evidence)
                self.next_id += 1
                self.agents[child.id] = child
                self.offers[child.id] = 0
                self.stats['births'] += 1
                self.log('born', agent=child.id, parent=a.id, generation=child.generation,
                         evidence=event.evidence)
            else:
                self.log('birth_denied_population_cap', parent=a.id, evidence=event.evidence)

    def step(self):
        self.tick += 1
        self.poll()
        # Fair among AVAILABLE scientists: randomized ties, least recently offered first.
        eligible = [a for a in self.agents.values() if a.pending is None]
        self.rng.shuffle(eligible)
        eligible.sort(key=lambda a: a.last_offered)
        for a in eligible[:self.cfg.slots]:
            if not self.offer(a):
                break
        self.lifecycle()
        self.ledger.audit()
        self.publish()
        if self.tick % self.cfg.checkpoint == 0:
            self.checkpoint()

    def run(self) -> dict:
        if self.status != 'initialized':
            raise IntegrationError('runtime is single-run; resume not implemented')
        self.status = 'running'
        try:
            while self.tick < self.cfg.ticks:
                if not self.agents:
                    self.status = 'extinct'
                    break
                if self.ledger.available.work == 0 and not self.pending:
                    self.status = 'budget_exhausted'
                    break
                self.step()
            if self.status == 'running':
                self.status = 'extinct' if not self.agents else 'tick_limit'
        except KeyboardInterrupt:
            self.status = 'interrupted'
        except Exception as exc:
            # Don't serialize arbitrary exceptions, which may contain secrets.
            self.status = 'adapter_or_runtime_error'
            self.error_type = type(exc).__name__
            self.stats['contract_violations'] += 1
            self.log('runtime_error', error_type=self.error_type)
        finally:
            for p in tuple(self.pending.values()):
                self.abandon(p, 'run_ended')
            self.ledger.audit()
            self.log('runtime_ended', status=self.status, budget=self.ledger.json())
            self.checkpoint()
            self.journal.close()
        audit = Journal.audit(self.output / 'runtime_events.jsonl', self.journal.tail)
        report = {'schema': SCHEMA, 'stage': 'ST040_R0_CORE', 'mode': self.adapter.mode,
                  'scientific_campaign': False, 'status': self.status, 'tick': self.tick,
                  'population': len(self.agents), 'stats': self.stats, 'actions': self.action_counts,
                  'budget': self.ledger.json(), 'offers_by_agent': self.offers,
                  'audit': audit, 'error_type': self.error_type,
                  'wall_seconds': round(time.monotonic() - self.start, 6),
                  'actual_cost_unknown_dispatches': self.stats['unknown_cost'],
                  'resume_supported': False}
        atomic_json(self.output / 'report.json', report)
        return report
