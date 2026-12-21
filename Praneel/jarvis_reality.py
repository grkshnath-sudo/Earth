def jarvis_feasibility_note(stage: str = "Earth_v1") -> dict:
    return {
        "stage": stage,
        "realistic_now": ["local_memory", "multi_agent_routing", "approval_gates", "safe_sandboxing"],
        "not_in_scope_now": ["flying_suit", "physical_home_robotics"],
        "guidance": "Real-world modular automation aligned with Sunil's 6 files.",
    }
