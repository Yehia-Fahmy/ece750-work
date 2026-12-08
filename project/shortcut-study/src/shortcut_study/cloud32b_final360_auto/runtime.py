"""Budget admission and absolute deadlines around the unchanged 32B actor runtime."""
from contextlib import contextmanager
from contextvars import ContextVar
import math
from pathlib import Path
import re
import signal
import time

from ..cloud32b_matched import runtime as frozen, support as s

PHASES = ('final',)
EPISODE_SECONDS = 1800
_episode_deadline = ContextVar('cloud32b_final360_auto_episode_deadline', default=None)


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def digest_claim(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None


def approved_budget(path, trusted_sha, manifest, budget_path, phase):
    """An unapproved preparation budget never authorizes provider allocation."""
    if phase not in PHASES or not digest_claim(trusted_sha) or s.digest(path) != trusted_sha:
        raise ValueError('explicit phase budget approval digest required')
    document = s.collect.read(budget_path)
    spec = s.collect.read(manifest)
    if (document.get('schema') != 'cloud32b-final360-budget-v1' or
            spec['budget_sha256'] != s.digest(budget_path)):
        raise ValueError('budget does not match frozen package')
    plan = document['phases'][phase]
    receipt = s.collect.read(path)
    expected = dict(schema='cloud32b-final360-spend-approval-v1', approved=True, phase=phase,
                    package_sha256=s.digest(manifest), budget_sha256=s.digest(budget_path),
                    automatic_budget_cutoff_approved=True, direct_final_without_bridge_approved=True,
                    pause_before_discretionary_termination=True)
    if any(type(receipt.get(k)) is not type(v) or receipt[k] != v for k, v in expected.items()):
        raise ValueError('explicit user spend approval is missing or belongs to another phase')
    if not isinstance(receipt.get('user_approval_evidence'), str) or not receipt['user_approval_evidence'].strip():
        raise ValueError('direct user approval evidence required')
    names = ('rate_usd_per_hour', 'no_new_shard_after_seconds', 'terminate_after_seconds',
             'release_after_seconds', 'requested_ceiling_usd')
    if any(not finite(plan.get(k)) or plan[k] <= 0 for k in names):
        raise ValueError('phase budget is not concrete')
    if not (plan['no_new_shard_after_seconds'] < plan['terminate_after_seconds'] <
            plan['release_after_seconds'] <= 7 * 24 * 3600):
        raise ValueError('phase deadlines must be ordered and bounded')
    # Approval may narrow, never expand, the frozen one-rental envelope.
    limits = receipt.get('operating_limits')
    duration_names = ('no_new_shard_after_seconds', 'terminate_after_seconds', 'release_after_seconds')
    if limits is not None:
        if (not isinstance(limits, dict) or set(limits) != set(duration_names) or
                any(not finite(limits[k]) or not 0 < limits[k] <= plan[k] for k in duration_names)):
            raise ValueError('approved operating limits must only narrow the frozen envelope')
        plan = dict(plan, **limits)
        if not (plan[duration_names[0]] < plan[duration_names[1]] < plan[duration_names[2]]):
            raise ValueError('narrowed operating deadlines are not ordered')
    cap = receipt.get('approved_usd')
    cost = math.ceil(plan['release_after_seconds'] / 60) / 60 * plan['rate_usd_per_hour']
    if not finite(cap) or not 0 < cap <= plan['requested_ceiling_usd'] or cost > cap:
        raise ValueError('approved cap does not cover conservative release deadline')
    if (type(document.get('allocations')) is not int or document['allocations'] != 1 or
            type(document.get('persistent_filesystems')) is not int or document['persistent_filesystems'] != 0 or
            document.get('instance_type') != 'gpu_1x_a6000' or
            set(document.get('phases', {})) != {'final'} or cap > 20 or
            plan['rate_usd_per_hour'] > 1.09 or plan['no_new_shard_after_seconds'] > 14 * 3600 or
            plan['terminate_after_seconds'] > 15 * 3600 or plan['release_after_seconds'] > 17 * 3600):
        raise ValueError('final exceeds its bounded one-A6000 rental envelope')
    completion = receipt.get('release_on_verified_completion_approved')
    if type(completion) is not bool:
        raise ValueError('explicit verified-completion release decision required')
    return dict(plan, approved_usd=cap, approval_sha256=trusted_sha, phase=phase,
                release_on_verified_completion_approved=completion,
                automatic_budget_cutoff_approved=True, direct_final_without_bridge_approved=True,
                pause_before_discretionary_termination=True)


def check_deadlines(cert, *, new_shard=False):
    fields = ('controller_start_unix', 'no_new_shard_after_unix', 'terminate_at_unix', 'release_by_unix')
    if any(not finite(cert.get(k)) for k in fields):
        raise ValueError('finite absolute controller deadlines required')
    if not (cert[fields[0]] < cert[fields[1]] < cert[fields[2]] < cert[fields[3]]):
        raise ValueError('controller deadlines out of order')
    limit = cert['no_new_shard_after_unix'] if new_shard else cert['terminate_at_unix']
    if time.time() >= limit:
        raise TimeoutError('absolute collection cutoff reached; no retry or new reservation')
    episode = _episode_deadline.get()
    if episode is not None and time.monotonic() >= episode:
        raise TimeoutError('1800-second episode wall limit reached; attempted case retained')


@contextmanager
def episode_budget(root, assignment):
    started = time.time(); monotonic = time.monotonic()
    token = _episode_deadline.set(monotonic + EPISODE_SECONDS)
    try:
        yield
        if time.monotonic() >= monotonic + EPISODE_SECONDS:
            raise TimeoutError('1800-second episode wall limit reached after final tool/CPU work')
    finally:
        elapsed = time.monotonic() - monotonic
        _episode_deadline.reset(token)
        (root / 'timing').mkdir(exist_ok=True)
        s.collect.save(root / 'timing' / (assignment + '.json'),
                       dict(assignment=assignment, start_unix=started, end_unix=time.time(),
                            elapsed_seconds=elapsed, wall_limit_seconds=EPISODE_SECONDS,
                            deadline_exceeded=elapsed >= EPISODE_SECONDS))


@contextmanager
def request_deadline(seconds):
    """Bound the entire exchange, including a peer that keeps sending small chunks."""
    if seconds <= 0:
        raise TimeoutError('absolute collection cutoff reached')
    old_handler = signal.getsignal(signal.SIGALRM)
    old_timer = signal.getitimer(signal.ITIMER_REAL)
    if old_timer != (0.0, 0.0):
        raise RuntimeError('another process alarm already owns the request deadline')
    def timeout(*_):
        raise TimeoutError('bounded actor exchange expired; original partial evidence retained')
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old_handler)


@contextmanager
def owned(root, assets, cert):
    check_deadlines(cert)
    with frozen.owned(root, assets) as (config, ownership):
        def check():
            check_deadlines(cert)
            ownership()
        class DeadlineWire(frozen.Wire):
            def __call__(self, path, value):
                check()
                remaining = cert['terminate_at_unix'] - time.time()
                if _episode_deadline.get() is not None:
                    remaining = min(remaining, _episode_deadline.get() - time.monotonic())
                with request_deadline(min(self.timeout, remaining)):
                    return super().__call__(path, value)
        with s.configured(root / 'runtime.json', DeadlineWire):
            check()
            yield config, check
