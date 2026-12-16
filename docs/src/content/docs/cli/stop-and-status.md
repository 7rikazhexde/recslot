---
title: Stop and show the state
---

```powershell
recslot stop            # ask the running recslot to stop
recslot stop --force    # send the stop hotkey once even if no recslot run is active
```

- If the run is still **waiting**, the reservation is cancelled and no key is sent.
- If it is **recording**, the run sends the stop hotkey and exits.
- `stop` waits up to 5 seconds for the run to finish and prints the result.
- `--force` sends the stop hotkey (from the config file, or `alt+f9`) directly
  when no run is active. Use it to stop a recording you started by hand.

Pressing Ctrl+C in the `run` terminal behaves the same way: before recording nothing is sent;
during recording the stop hotkey is sent once so the recording is not left running.

## `recslot status`: show the state

```powershell
recslot status
recslot status --watch-dir "$env:USERPROFILE\Videos"
```

Shows whether a run is active, its status (`waiting` / `recording` / `stopping`), the start and
stop times, the remaining time and the PID. If a watch folder is configured, the estimated
recording state is shown as well.

Only one `recslot run` can be active at a time.
