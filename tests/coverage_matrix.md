# Precedent & Edge-Case Coverage Matrix

| Scenario | Test Case | Expected Outcome |
|----------|-----------|-----------------|
| Historical Case + Playbook Resolution | Customer reports known bug | Match bug and playbook, extract resolution steps |
| Active Incident & Concurrent Case Detection | New report matches open case | Alert TSR to active peer case and linked bug |
| Version-Mismatch & Novel-Issue Guardrail | Newer version or novel symptom | Flag outdated precedents, recommend diagnostic playbooks |

## Test Scenarios

1. **Historical Case + Playbook Resolution**: Submit a customer problem statement written in non-technical language; demonstrate the assistant matching the underlying technical bug, surfacing the corresponding playbook, and extracting the exact resolution steps.
2. **Active Incident & Concurrent Case Detection**: Submit a newly reported issue that matches an open, unresolved case from another customer; demonstrate the assistant alerting the TSR to the active peer case and linked bug status.
3. **Version-Mismatch & Novel-Issue Guardrail**: Submit a case involving a newer product version or novel symptom; demonstrate the assistant flagging outdated version precedents and recommending diagnostic playbooks without fabricating a fix.