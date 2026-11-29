"""T7.2: Differential tests of isolated research-only ablations.

Tests intentionally prove that removing a guard accepts a forbidden scenario.
They do not establish security of baseline or compare gas efficiency.
"""
import pytest
from ape import accounts, project
from eth_utils import keccak


def setup(contract_name, two_projects=False, quota=2):
    admin, owner_a, owner_b = accounts.test_accounts[:3]
    c = getattr(project, contract_name).deploy(sender=admin)
    c.registerProject(1, keccak(text='T7-project-1'), sender=owner_a)
    c.approveProject(1, quota, sender=admin)
    if two_projects:
        c.registerProject(2, keccak(text='T7-project-2'), sender=owner_b)
        c.approveProject(2, quota, sender=admin)
    return c, admin, owner_a, owner_b


def test_ablation_replay_guard():
    key = keccak(text='t7-duplicate-issue')
    for variant, should_reject in [('CarbonTrace', True), ('CarbonTraceNoReplay', False)]:
        c, admin, owner, _ = setup(variant)
        c.issueCredits(1, 1001, 1, key, sender=admin)
        if should_reject:
            with pytest.raises(Exception):
                c.issueCredits(1, 1001, 1, key, sender=admin)
            assert int(c.balanceOf(owner.address, 1001)) == 1
        else:
            c.issueCredits(1, 1001, 1, key, sender=admin)
            assert int(c.balanceOf(owner.address, 1001)) == 2
    print('T7-AB-01 baseline rejects replay; no-replay variant accepts duplicate key')


def test_ablation_quota_guard():
    key = keccak(text='t7-overquota')
    for variant, should_reject in [('CarbonTrace', True), ('CarbonTraceNoQuota', False)]:
        c, admin, owner, _ = setup(variant, quota=1)
        if should_reject:
            with pytest.raises(Exception):
                c.issueCredits(1, 1001, 2, key, sender=admin)
            assert int(c.readProject(1)[4]) == 0
        else:
            c.issueCredits(1, 1001, 2, key, sender=admin)
            assert int(c.readProject(1)[4]) == 2
            assert int(c.readProject(1)[4]) > int(c.readProject(1)[3])
    print('T7-AB-02 baseline rejects over-quota; no-quota variant allows it')


def test_ablation_provenance_guard():
    for variant, should_reject in [('CarbonTrace', True), ('CarbonTraceNoProvenance', False)]:
        c, admin, owner_a, owner_b = setup(variant, two_projects=True)
        c.issueCredits(1, 1001, 1, keccak(text='t7-first'), sender=admin)
        if should_reject:
            with pytest.raises(Exception):
                c.issueCredits(2, 1001, 1, keccak(text='t7-second'), sender=admin)
            assert int(c.balanceOf(owner_b.address, 1001)) == 0
        else:
            c.issueCredits(2, 1001, 1, keccak(text='t7-second'), sender=admin)
            assert int(c.balanceOf(owner_b.address, 1001)) == 1
            # Token ID is still attributed to project 1, although project 2 issued it.
            assert int(c.batch_project(1001)) == 1
            assert int(c.readProject(2)[4]) == 1
    print('T7-AB-03 baseline prevents cross-project token reuse; no-provenance variant accepts it')
