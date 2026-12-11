"""Explicit infrastructure fixture: no financial lab, no LLM, no neural learning."""
from __future__ import annotations
import random
from athena_core import Cost, Plan, Outcome


class Fixture:
    name = 'infrastructure_fixture_v1'
    mode = 'fixture'

    def __init__(self, seed=42, async_delay=2):
        self.rng = random.Random(seed)
        self.delay = async_delay
        self.jobs = {}

    def decide(self, agent, context):
        # Synthetic workloads exercise the interface, not autonomous reasoning.
        action = self.rng.choice(('calculate', 'simulate', 'critique', 'read'))
        cost = Cost(work=2, simulations=int(action == 'simulate'))
        return Plan(action, f'fixture-project-{agent.id}', cost)

    def submit(self, job, agent, plan, tick):
        result = Outcome('completed', Cost(work=1, simulations=int(plan.action == 'simulate')),
                         'FIXTURE: dispatch validated; no scientific conclusion.', (f'fixture:{job}',))
        if plan.action == 'simulate':
            self.jobs[job] = (tick + self.delay, result)
            return None
        return result

    def poll(self, job, tick):
        deadline, result = self.jobs[job]
        if tick >= deadline:
            del self.jobs[job]
            return result
        return None

    def cancel(self, job, tick):
        self.jobs.pop(job, None)

    def lifecycle(self, tick, agents):
        return ()

    def on_birth(self, parent, child, evidence):
        pass

    def on_retire(self, agent, evidence):
        pass
