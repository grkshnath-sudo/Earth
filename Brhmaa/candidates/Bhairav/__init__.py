# BRHMAA_CANDIDATE ts=2026-12-23T13:11:56 feedback=''
from Bhairav.guard_router import (
    backup_status,
    enforce_scope,
    fail_file_stop_and_alert,
    hook_register_for_workers,
    init_first_run_acl,
    khushi_alert,
    mark_normal,
    request_initial_project_backup,
    restore_from_backup_approved_by_earth,
    route_event,
    send_retry_to_brhmaa_approved_by_earth,
    take_project_backup_approved_by_earth,
)

def hook_worker_command(action: str, emergency: bool = False) -> dict:
    return route_event("Bhairav", "workers", "worker_cmd", {"action": action, "emergency": emergency})
