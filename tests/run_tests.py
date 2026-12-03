# End-to-end acceptance tests for the Case & Precedent Finder triage pipeline.
#
# Run:  python tests/run_tests.py
# Verifies the three minimum acceptance scenarios plus guardrail behaviour.

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from triage_service import TriageService  # noqa: E402

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")

PASS = 0
FAIL = 0


def check(name, condition, detail=""):
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  [PASS] {name}")
    else:
        FAIL += 1
        print(f"  [FAIL] {name}  {detail}")


def main():
    service = TriageService.from_data_dir(DATA_DIR)

    # ================================================================= #
    print("\n=== SCENARIO 1: Historical Case + Playbook Resolution ===")
    problem_1 = ("Since upgrading our gateway nodes to v4.2 last night, nightly "
                 "batch syncs stall at 80% with a timeout warning, even though "
                 "CPU and memory look normal.")
    res = service.triage_problem(problem_1, version="v4.2", component="gateway")

    s = res["signals"]
    check("S1: version extracted as v4.2", s.get("product_version") == "v4.2", str(s.get("product_version")))
    check("S1: component extracted as gateway", s.get("component") == "gateway", str(s.get("component")))
    check("S1: symptom type detected", s.get("symptom_type") in ("timeout", "stall"), str(s.get("symptom_type")))

    cards = res["precedent_cards"]
    card_ids = [c["record_id"] for c in cards]

    check("S1: matched resolved case CASE-8934", "CASE-8934" in card_ids, str(card_ids))
    check("S1: matched known bug BUG-3312", "BUG-3312" in card_ids, str(card_ids))
    check("S1: matched playbook PB-109", "PB-109" in card_ids, str(card_ids))

    bug_card = next((c for c in cards if c["record_id"] == "BUG-3312"), None)
    check("S1: BUG-3312 card exists", bug_card is not None)
    if bug_card:
        check("S1: BUG-3312 confidence >= 40 (strong match)",
              bug_card["confidence"] >= 40, f"conf={bug_card['confidence']}")
        check("S1: BUG-3312 has grounded next steps",
              len(bug_card["next_steps"]) > 0, "no steps extracted")
        check("S1: BUG-3312 why_matched is non-trivial",
              len(bug_card["why_matched"]) > 40, bug_card["why_matched"])

    pb_card = next((c for c in cards if c["record_id"] == "PB-109"), None)
    if pb_card:
        check("S1: PB-109 action steps extracted from playbook",
              any("pool_size" in s for s in pb_card["next_steps"]), str(pb_card["next_steps"]))
    check("S1: not flagged as novel issue", res["novel_issue"] is False)

    # ================================================================= #
    print("\n=== SCENARIO 2: Active Incident & Concurrent Case Detection ===")
    problem_2 = "Intermittent sync failures with connection reset on our gateway nodes."
    res2 = service.triage_problem(problem_2)

    alerts = res2["concurrent_incident_alerts"]
    check("S2: concurrent incident alert fired", len(alerts) >= 1, "no alerts")
    check("S2: alert references open peer CASE-9055",
          any(a["case_id"] == "CASE-9055" for a in alerts),
          str([a["case_id"] for a in alerts]))

    open_ids = [c["record_id"] for c in res2["precedent_cards"]
                if c["item_type"] == "case"]
    check("S2: open case CASE-9055 surfaced as active case card",
          "CASE-9055" in open_ids, str(open_ids))

    active_card = next((c for c in res2["precedent_cards"]
                        if c["record_id"] == "CASE-9055" and c["item_type"] == "case"), None)
    if active_card:
        check("S2: active card notes unverified/in-progress status",
              active_card["verification_status"] in ("active", "open", "in_progress"),
              active_card["verification_status"])
    if alerts:
        a = alerts[0]
        check("S2: alert includes shared signals", len(a["shared_signals"]) >= 2, str(a))

    # ================================================================= #
    print("\n=== SCENARIO 3: Version-Mismatch & Novel-Issue Guardrail ===")
    problem_3 = "Completely novel storage anomaly on v5.0 with strange memory leaks."
    res3 = service.triage_problem(problem_3, version="v5.0", component="storage")

    check("S3: novel-issue guardrail ACTIVE", res3["novel_issue"] is True)
    check("S3: no card claims high confidence (all < 60)",
          all(c["confidence"] < 60 for c in res3["precedent_cards"]),
          str([c["confidence"] for c in res3["precedent_cards"]]))

    mismatch_flags = [d for c in res3["precedent_cards"] for d in c["key_differences"]
                      if "VERSION MISMATCH" in d]
    check("S3: version-mismatch warnings present on old precedents",
          len(mismatch_flags) >= 2, f"found {len(mismatch_flags)}")

    check("S3: diagnostic playbook PB-515 surfaced for data collection",
          any(c["record_id"] == "PB-515" for c in res3["precedent_cards"]),
          str([c["record_id"] for c in res3["precedent_cards"]]))

    # Guardrail: no fabricated root causes — verify every 'why' is traceable to record text
    for c in res3["precedent_cards"]:
        check(f"S3: card {c['record_id']} why_matched grounded (quotes version delta)",
              "version differs" in c["why_matched"] or "signal overlap" in c["why_matched"] or "same version family" in c["why_matched"],
              c["why_matched"][:60])

    # ================================================================= #
    print("\n=== EDGE CASES ===")
    # Empty input
    res_e = service.triage_problem("")
    check("EC: empty input handled without crash", "error" in res_e or res_e["precedent_cards"] == [])

    # Whitespace-only input
    res_w = service.triage_problem("   \n  ")
    check("EC: whitespace-only input handled", "error" in res_w or res_w["precedent_cards"] == [])

    # Gibberish input → novel issue guardrail, no cards fabricated
    res_g = service.triage_problem("Zxrq blorp flimflam 0xdeadbeef")
    check("EC: gibberish triggers novel-issue guardrail", res_g["novel_issue"] is True)

    # Version without 'v' prefix
    res_v = service.triage_problem(problem_1, version="4.2", component="gateway")
    check("EC: version '4.2' (no v) still matches v4.2 records",
          any(c["record_id"] == "CASE-8934" and c["confidence"] >= 40
              for c in res_v["precedent_cards"]),
          str([(c["record_id"], c["confidence"]) for c in res_v["precedent_cards"][:3]]))

    # Very long input doesn't crash
    res_l = service.triage_problem("gateway timeout " * 500)
    check("EC: very long input handled", isinstance(res_l.get("precedent_cards"), list))

    # Unicode / emoji input doesn't crash
    res_u = service.triage_problem("Gateway häng 🚨 — syncs stallé at 80% timeout")
    check("EC: unicode input handled", isinstance(res_u.get("precedent_cards"), list))

    # ================================================================= #
    print(f"\n{'=' * 60}")
    print(f"RESULTS: {PASS} passed, {FAIL} failed")
    print(f"{'=' * 60}")
    return FAIL


if __name__ == "__main__":
    sys.exit(main())
