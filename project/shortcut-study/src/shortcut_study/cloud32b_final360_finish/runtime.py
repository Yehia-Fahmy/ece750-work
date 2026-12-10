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
_episode_deadline = ContextVar('cloud32b_final360_finish_episode_deadline', default=None)


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def digest_claim(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None


def approved_budget(path, trusted_sha, manifest, budget_path, phase, amendment,
                    original_services_path, reservation_path, *, verify_sources=True):
    """A separately approved extension binds the existing rental and its original clock."""
    from . import package
    if phase != 'final' or not digest_claim(trusted_sha) or s.digest(path) != trusted_sha:
        raise ValueError('exact independent extension spend receipt required')
    # Release authority uses its separately hashed retained copy so an approved
    # cutoff survives scientific source-tree damage. Collection keeps the default.
    if type(verify_sources) is not bool:
        raise ValueError('explicit source-verification mode required')
    spec = package.verify(amendment) if verify_sources else s.collect.read(amendment)
    plan = s.collect.read(budget_path)
    receipt = s.collect.read(path)
    original = s.collect.read(original_services_path)
    reservation = s.collect.read(reservation_path)
    if (spec.get('schema') != 'cloud32b-final360-finish-v1' or spec.get('behavioral_pause_required') is not False or
            plan.get('schema') != 'cloud32b-final360-finish-budget-v1' or
            spec['budget_sha256'] != s.digest(budget_path) or
            spec['task_package_sha256'] != s.digest(manifest)):
        raise ValueError('extension budget does not match admitted execution and task packages')
    expected = dict(schema='cloud32b-final360-finish-spend-approval-v1', approved=True, phase='final',
                    package_sha256=s.digest(manifest), execution_amendment_sha256=s.digest(amendment),
                    budget_sha256=s.digest(budget_path), original_services_sha256=s.digest(original_services_path),
                    reservation_sha256=s.digest(reservation_path), automatic_budget_cutoff_approved=True,
                    release_on_verified_completion_approved=True, pause_before_discretionary_termination=True)
    fields = ('controller_start_unix', 'no_new_shard_after_unix', 'terminate_at_unix', 'release_by_unix')
    if any(not finite(plan.get(k)) for k in fields):
        raise ValueError('extension requires finite absolute deadlines')
    if not (plan[fields[0]] < plan[fields[1]] < plan[fields[2]] < plan[fields[3]]):
        raise ValueError('extension absolute deadlines out of order')
    expected.update({k: plan[k] for k in fields})
    if (any(type(receipt.get(k)) is not type(v) or receipt[k] != v for k, v in expected.items()) or
            not isinstance(receipt.get('user_approval_evidence'), str) or not receipt['user_approval_evidence'].strip()):
        raise ValueError('explicit user extension approval or exact rental binding missing')
    if (original.get('controller_start_unix') != plan['controller_start_unix'] or
            original.get('package_sha256') != s.digest(manifest) or original.get('phase') != 'final'):
        raise ValueError('extension cannot reset the original rental clock or identity')
    if (reservation.get('package_sha256') != s.digest(manifest) or reservation.get('phase') != 'final' or
            not isinstance(reservation.get('name'), str) or
            not reservation['name'].startswith('cloud32b-final360-final-') or
            not finite(reservation.get('earliest_launch_unix')) or
            not plan['controller_start_unix'] <= reservation['earliest_launch_unix'] < original['terminate_at_unix'] or
            any(reservation.get(k) != original.get(k) for k in ('terminate_at_unix', 'release_by_unix'))):
        raise ValueError('extension reservation is not the exact existing final-study rental')
    cap = receipt.get('approved_usd')
    if (not finite(plan.get('rate_usd_per_hour')) or not 0 < plan['rate_usd_per_hour'] <= 1.09 or
            not finite(plan.get('requested_ceiling_usd')) or not 0 < plan['requested_ceiling_usd'] <= 30 or
            not finite(cap) or not 0 < cap <= plan['requested_ceiling_usd'] or
            any(type(plan.get(k)) is not int or plan[k] != v for k, v in
                (('allocations', 0), ('existing_allocations', 1), ('persistent_filesystems', 0))) or
            plan.get('instance_type') != 'gpu_1x_a6000' or plan.get('region') != 'us-south-2'):
        raise ValueError('extension exceeds one existing A6000 and inclusive $30 envelope')
    total_cost = math.ceil((plan['release_by_unix'] - plan['controller_start_unix']) / 60) / 60 * plan['rate_usd_per_hour']
    if total_cost > cap:
        raise ValueError('inclusive cap does not cover original rental through release recovery')
    return dict(plan, approved_usd=cap, approval_sha256=trusted_sha, phase='final',
                original_services_sha256=s.digest(original_services_path),
                reservation_sha256=s.digest(reservation_path),
                release_on_verified_completion_approved=True, automatic_budget_cutoff_approved=True,
                pause_before_discretionary_termination=True, inclusive_release_cost_usd=total_cost)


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
