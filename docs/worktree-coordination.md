# Cross-machine worktree coordination

Register repositories and their machine identities in `~/machine-flows/repos/repos.toml`. Set `MACH_MACHINE` consistently on each device when the machine identity differs from its hostname. Keep each Git checkout and worktree outside shared folders; sync the machine-flows coordination folder between trusted devices.

Use `mach worktree create` to create a worktree and purpose record, `describe` for an existing worktree, `update` when the scope changes, `handoff` on pause or completion, and `show` for descriptions. Run `python3 ~/machine-flows/scripts/project-activity.py show` to combine descriptions with Git observations. Commands refresh the current machine's report; observations and descriptions may arrive late and are advisory, not locks. Avoid concurrent writers to the same description. Do not include credentials in records.

On a machine without the updated Mach release, `python3 ~/machine-flows/scripts/worktree-lifecycle.py --help` provides the same actions. Use Python 3.11 or newer. Worktrees created with the helper go under `~/work` and use a name such as `example--feature`. Normal edits, tests and directory changes do not require updates. Never sync `.git`. For a multi-file handoff verify the complete transfer; Syncthing is not a backup.
