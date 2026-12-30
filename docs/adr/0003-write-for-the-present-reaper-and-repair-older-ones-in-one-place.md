# Write for the present REAPER, and repair older ones in one place

ReaPertino works from REAPER 7.18 on, but all scripts are written as if only the present version existed.
`scripts/reapertino_compat.lua` is loaded first and changes the functions of an older REAPER so that they answer like the new ones.
`installer/older_reaper.py` does the same for menus and keys: it replaces or leaves out what a version does not know. Asking for the
version wherever it matters would have spread these cases over all files, where nobody can test them together.

## Consequences

- A check of the version in any other script is a sign that something belongs into the compat file.
- What was wrong in which version is tried out with the real one, not read from the list of changes: `tests/test_old.py`.
